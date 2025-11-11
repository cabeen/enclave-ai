# Admin Control Service for Enclave AI
# Handles privacy-aware routing, role-based permissions, and multi-modal controls

from fastapi import FastAPI, Request, HTTPException
import httpx
from langfuse import Langfuse
from datetime import datetime
import os
import sys
import redis

app = FastAPI(title="Enclave AI Admin Control Service")

# Configuration
LITELLM_URL = os.getenv("LITELLM_URL", "http://localhost:4000")
LITELLM_MASTER_KEY = os.getenv("LITELLM_MASTER_KEY")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://host.docker.internal:11434")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

# LiteLLM routing restored - master key configured in litellm-config.yaml
# User keys generated via /key/generate API and stored in organization_config.py
USE_OLLAMA_DIRECT = False

# Initialize Langfuse (optional - disable if keys not provided or initialization fails)
langfuse = None
LANGFUSE_ENABLED = False

if LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY:
    try:
        langfuse = Langfuse(
            public_key=LANGFUSE_PUBLIC_KEY,
            secret_key=LANGFUSE_SECRET_KEY,
            enabled=True,
            flush_at=1,  # Flush immediately to catch errors early
            flush_interval=1
        )
        # Test connection
        langfuse.auth_check()
        LANGFUSE_ENABLED = True
        print("Langfuse observability enabled", file=sys.stderr)
    except Exception as e:
        print(f"WARNING: Langfuse disabled due to error: {e}", file=sys.stderr)
        langfuse = None
        LANGFUSE_ENABLED = False
else:
    print("Langfuse disabled (no keys provided)", file=sys.stderr)

# Initialize Redis connection
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD if REDIS_PASSWORD else None,
    decode_responses=True
)

# Load organization configuration
try:
    from organization_config import ORGANIZATION_CONFIG
except ImportError:
    print("WARNING: organization_config.py not found. Using default config.", file=sys.stderr)
    ORGANIZATION_CONFIG = {
        "admin@example.com": {
            "role": "admin",
            "litellm_key": "sk-admin-001",
            "allowed_models": ["*"],
            "monthly_budget": 1000.00,
            "privacy_mode": "flexible",
            "cloud_allowed": True,
            "signal_enabled": True,
            "signal_phone_numbers": ["+12125551234"],
            "signal_rate_limits": {
                "messages_per_hour": 50,
                "messages_per_day": 500
            }
        }
    }


def get_user_by_phone(phone_number: str):
    """Find user configuration by Signal phone number"""
    for email, config in ORGANIZATION_CONFIG.items():
        phone_numbers = config.get("signal_phone_numbers", [])
        if phone_number in phone_numbers:
            return {"email": email, **config}
    return None


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    """
    Main proxy endpoint that enforces organization rules, privacy, and multi-modal controls
    """
    # Extract user from LibreChat's auth header
    user_email = request.headers.get("X-User-Email", "admin@organization.com")  # Default for testing

    if user_email not in ORGANIZATION_CONFIG:
        raise HTTPException(status_code=401, detail="Unauthorized user")

    user_config = ORGANIZATION_CONFIG[user_email]
    body = await request.json()
    model = body.get("model")
    messages = body.get("messages", [])

    # Check if model is allowed for this user
    allowed_models = user_config["allowed_models"]
    if "*" not in allowed_models and model not in allowed_models:
        raise HTTPException(
            status_code=403,
            detail=f"Model '{model}' is not allowed for your account. "
                   f"Available models: {', '.join(allowed_models)}"
        )

    # Create Langfuse trace (if enabled)
    trace = None
    if LANGFUSE_ENABLED and langfuse:
        try:
            trace = langfuse.trace(
                name="admin-chat",
                user_id=user_email,
                metadata={
                    "role": user_config["role"],
                    "model": model,
                    "privacy_mode": user_config.get("privacy_mode")
                }
            )
        except Exception as e:
            print(f"WARNING: Langfuse trace creation failed: {e}", file=sys.stderr)

    # Choose backend: Ollama direct or LiteLLM
    if USE_OLLAMA_DIRECT and model.startswith("ollama/"):
        # Direct Ollama call (temporary workaround)
        ollama_model = model.replace("ollama/", "")
        ollama_body = {
            "model": ollama_model,
            "messages": messages,
            "stream": False
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{OLLAMA_HOST}/v1/chat/completions",
                    json=ollama_body,
                    timeout=120.0
                )
                response.raise_for_status()
                result = response.json()

                # Log to Langfuse if enabled
                if LANGFUSE_ENABLED and trace:
                    try:
                        trace.generation(
                            name="llm-call",
                            model=model,
                            input=messages,
                            output=result.get("choices", [{}])[0].get("message"),
                            usage={
                                "input": result.get("usage", {}).get("prompt_tokens"),
                                "output": result.get("usage", {}).get("completion_tokens")
                            }
                        )
                    except Exception as e:
                        print(f"WARNING: Langfuse logging failed: {e}", file=sys.stderr)

                return result

        except httpx.HTTPStatusError as e:
            raise HTTPException(status_code=e.response.status_code, detail=f"Ollama error: {str(e)}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Ollama connection error: {str(e)}")
    else:
        # Forward to LiteLLM with user's individual key for budget tracking
        headers = {
            "Authorization": f"Bearer {user_config['litellm_key']}",
            "Content-Type": "application/json"
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{LITELLM_URL}/chat/completions",
                    json=body,
                    headers=headers,
                    timeout=60.0
                )

                response.raise_for_status()
                result = response.json()

                # Log to Langfuse
                if LANGFUSE_ENABLED and trace:
                    try:
                        trace.generation(
                            name="llm-call",
                            model=model,
                            input=messages,
                            output=result.get("choices", [{}])[0].get("message"),
                            usage={
                                "input": result.get("usage", {}).get("prompt_tokens"),
                                "output": result.get("usage", {}).get("completion_tokens")
                            }
                        )
                    except Exception as e:
                        print(f"WARNING: Langfuse logging failed: {e}", file=sys.stderr)

                return result

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                raise HTTPException(
                    status_code=429,
                    detail="Monthly budget exceeded. Please contact admin."
                )
            raise HTTPException(status_code=e.response.status_code, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "admin-control"}


@app.get("/user/{user_email}/stats")
async def get_user_stats(user_email: str):
    """Get usage statistics for a user"""
    if user_email not in ORGANIZATION_CONFIG:
        raise HTTPException(status_code=404, detail="User not found")

    user_config = ORGANIZATION_CONFIG[user_email]

    # Query LiteLLM spend API
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                f"{LITELLM_URL}/spend/user",
                params={"user_id": user_email}
            )
            spend_data = response.json()
        except:
            spend_data = {}

    return {
        "user": user_email,
        "role": user_config["role"],
        "privacy_mode": user_config.get("privacy_mode"),
        "current_spend": spend_data.get("current_month_spend", 0),
        "budget": user_config["monthly_budget"],
        "remaining": user_config["monthly_budget"] - spend_data.get("current_month_spend", 0),
        "requests_count": spend_data.get("total_requests", 0)
    }


@app.get("/user/{user_email}")
async def get_user_by_email(user_email: str):
    """Get user configuration by email"""
    if user_email not in ORGANIZATION_CONFIG:
        raise HTTPException(status_code=404, detail="User not found")

    user_config = ORGANIZATION_CONFIG[user_email]
    # Don't expose sensitive keys
    response = {k: v for k, v in user_config.items() if k not in ["litellm_key", "registration_password"]}
    response["email"] = user_email
    return response


@app.post("/signal/verify-password")
async def verify_registration_password(request: Request):
    """Verify a registration password and return user if valid and unused"""
    body = await request.json()
    password = body.get("password", "").strip()

    # Search for user with matching unused password
    for email, config in ORGANIZATION_CONFIG.items():
        if not config.get("signal_enabled", False):
            continue

        reg_password = config.get("registration_password")

        # Check Redis for password_used status instead of config file
        password_used_key = f"signal:password_used:{email}"
        password_used = redis_client.get(password_used_key) == "true"

        if reg_password and reg_password == password and not password_used:
            # Found matching unused password
            return {
                "email": email,
                "role": config.get("role"),
                "allowed_models": config.get("allowed_models", [])
            }

    raise HTTPException(status_code=404, detail="Invalid or already used registration password")


@app.post("/signal/mark-password-used")
async def mark_password_as_used(request: Request):
    """Mark a user's registration password as used"""
    body = await request.json()
    email = body.get("email")

    if email not in ORGANIZATION_CONFIG:
        raise HTTPException(status_code=404, detail="User not found")

    # Mark password as used in Redis (persistent)
    password_used_key = f"signal:password_used:{email}"
    redis_client.set(password_used_key, "true")

    return {"status": "success", "email": email}


@app.get("/signal/user/{phone_number}")
async def get_user_by_phone_number(phone_number: str):
    """Get user configuration by Signal phone number"""
    user = get_user_by_phone(phone_number)

    if not user:
        raise HTTPException(status_code=404, detail="Phone number not authorized")

    # Don't expose the litellm_key in the response
    response = {k: v for k, v in user.items() if k != "litellm_key"}

    return response


@app.get("/models")
async def list_available_models():
    """Get list of all available models from LiteLLM"""
    try:
        async with httpx.AsyncClient() as client:
            # Query LiteLLM for model info
            response = await client.get(
                f"{LITELLM_URL}/model/info",
                headers={"Authorization": f"Bearer {LITELLM_MASTER_KEY}"},
                timeout=10.0
            )

            if response.status_code == 200:
                model_info = response.json()
                # Extract model names from the response
                models = []
                if "data" in model_info and isinstance(model_info["data"], list):
                    # Response format: {"data": [{"model_name": "...", ...}, ...]}
                    models = [m.get("model_name") for m in model_info["data"] if m.get("model_name")]

                if models:
                    print(f"Successfully loaded {len(models)} models from LiteLLM", file=sys.stderr)
                    return {"models": models}
                else:
                    print("WARNING: No models found in LiteLLM response, using fallback", file=sys.stderr)
                    # Fallback: return hardcoded list from common models
                    return {
                        "models": [
                            "ollama/llama3.1:8b",
                            "anthropic/claude-sonnet-4-5-20250929",
                            "anthropic/claude-opus-4-1-20250805",
                            "anthropic/claude-haiku-4-5-20251001",
                            "bedrock/anthropic.claude-sonnet-4-5-20250929-v1:0",
                            "bedrock/anthropic.claude-opus-4-1-20250805-v1:0",
                            "bedrock/anthropic.claude-haiku-4-5-20251001-v1:0"
                        ]
                    }
            else:
                print(f"WARNING: LiteLLM returned status {response.status_code}, using fallback", file=sys.stderr)
                # Fallback: return hardcoded list from common models
                return {
                    "models": [
                        "ollama/llama3.1:8b",
                        "anthropic/claude-sonnet-4-5-20250929",
                        "anthropic/claude-opus-4-1-20250805",
                        "anthropic/claude-haiku-4-5-20251001",
                        "bedrock/anthropic.claude-sonnet-4-5-20250929-v1:0",
                        "bedrock/anthropic.claude-opus-4-1-20250805-v1:0",
                        "bedrock/anthropic.claude-haiku-4-5-20251001-v1:0"
                    ]
                }
    except Exception as e:
        print(f"WARNING: Failed to get models from LiteLLM: {e}", file=sys.stderr)
        # Return fallback list
        return {
            "models": [
                "ollama/llama3.1:8b",
                "anthropic/claude-sonnet-4-5-20250929",
                "anthropic/claude-opus-4-1-20250805",
                "anthropic/claude-haiku-4-5-20251001",
                "bedrock/anthropic.claude-sonnet-4-5-20250929-v1:0",
                "bedrock/anthropic.claude-opus-4-1-20250805-v1:0",
                "bedrock/anthropic.claude-haiku-4-5-20251001-v1:0"
            ]
        }


@app.get("/user/{user_email}/models")
async def get_user_models(user_email: str):
    """Get list of models available to a specific user"""
    if user_email not in ORGANIZATION_CONFIG:
        raise HTTPException(status_code=404, detail="User not found")

    user_config = ORGANIZATION_CONFIG[user_email]
    allowed_models = user_config.get("allowed_models", [])

    # If user has "*" access, get all models
    if "*" in allowed_models:
        all_models_response = await list_available_models()
        return {
            "user": user_email,
            "models": all_models_response["models"],
            "has_full_access": True
        }
    else:
        return {
            "user": user_email,
            "models": allowed_models,
            "has_full_access": False
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
