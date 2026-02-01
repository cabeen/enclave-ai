# Admin Control Service for Enclave AI
# Handles privacy-aware routing, role-based permissions, and multi-modal controls

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
import httpx
from langfuse import Langfuse
from datetime import datetime
import os
import sys
import json
import redis
import asyncpg
import asyncio
from typing import Optional, Dict, Any, List

# Import RAG service
try:
    from rag_service import ingest_document, query_documents, get_document_stats
    HAS_RAG = True
except ImportError as e:
    print(f"WARNING: RAG service not available: {e}", file=sys.stderr)
    HAS_RAG = False

app = FastAPI(title="Enclave AI Admin Control Service")

# Configuration
LITELLM_URL = os.getenv("LITELLM_URL", "http://localhost:4000")
LITELLM_MASTER_KEY = os.getenv("LITELLM_MASTER_KEY")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://host.docker.internal:11434")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "http://langfuse-server:3000")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")

# LiteLLM routing restored - master key configured in litellm-config.yaml
# User keys generated via /key/generate API and stored in PostgreSQL (or organization_config.py as fallback)
USE_OLLAMA_DIRECT = False

# Initialize Langfuse (optional - disable if keys not provided or initialization fails)
langfuse = None
LANGFUSE_ENABLED = False

if LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY:
    try:
        langfuse = Langfuse(
            public_key=LANGFUSE_PUBLIC_KEY,
            secret_key=LANGFUSE_SECRET_KEY,
            host=LANGFUSE_HOST,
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

# Database connection pool
_db_pool: Optional[asyncpg.Pool] = None
USE_DATABASE = bool(DATABASE_URL)

# Organization config fallback
ORGANIZATION_CONFIG = {}

# Load fallback configuration from file
try:
    from organization_config import ORGANIZATION_CONFIG as FILE_CONFIG
    ORGANIZATION_CONFIG = FILE_CONFIG
    print(f"Loaded {len(ORGANIZATION_CONFIG)} users from organization_config.py (fallback)", file=sys.stderr)
except ImportError:
    print("WARNING: organization_config.py not found. Will use database only.", file=sys.stderr)


async def get_db_pool() -> Optional[asyncpg.Pool]:
    """Get or create database connection pool."""
    global _db_pool
    if not USE_DATABASE:
        return None
    if _db_pool is None:
        try:
            _db_pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
            print("Database connection pool created", file=sys.stderr)
        except Exception as e:
            print(f"WARNING: Failed to create database pool: {e}", file=sys.stderr)
            return None
    return _db_pool


async def get_user_config(email: str) -> Optional[Dict[str, Any]]:
    """Get user configuration from database, falling back to config file."""
    pool = await get_db_pool()

    if pool:
        try:
            async with pool.acquire() as conn:
                row = await conn.fetchrow('''
                    SELECT email, role, litellm_key, monthly_budget, privacy_mode,
                           cloud_allowed, signal_enabled, registration_password,
                           registration_password_used, messages_per_hour, messages_per_day,
                           allowed_models, is_active
                    FROM users
                    WHERE email = $1 AND is_active = true
                ''', email)

                if row:
                    return {
                        "role": row["role"],
                        "litellm_key": row["litellm_key"],
                        "allowed_models": row["allowed_models"] or ["*"],
                        "monthly_budget": float(row["monthly_budget"]),
                        "privacy_mode": row["privacy_mode"],
                        "cloud_allowed": row["cloud_allowed"],
                        "signal_enabled": row["signal_enabled"],
                        "registration_password": row["registration_password"],
                        "registration_password_used": row["registration_password_used"],
                        "signal_rate_limits": {
                            "messages_per_hour": row["messages_per_hour"],
                            "messages_per_day": row["messages_per_day"]
                        }
                    }
        except Exception as e:
            print(f"WARNING: Database query failed: {e}, falling back to config file", file=sys.stderr)

    # Fallback to config file
    if email in ORGANIZATION_CONFIG:
        return ORGANIZATION_CONFIG[email]

    return None


async def get_all_users_for_password_check() -> Dict[str, Dict[str, Any]]:
    """Get all users for password verification, from database or config file."""
    result = {}
    pool = await get_db_pool()

    if pool:
        try:
            async with pool.acquire() as conn:
                rows = await conn.fetch('''
                    SELECT email, role, litellm_key, registration_password,
                           registration_password_used, signal_enabled, allowed_models
                    FROM users
                    WHERE is_active = true AND signal_enabled = true
                ''')

                for row in rows:
                    result[row["email"]] = {
                        "role": row["role"],
                        "litellm_key": row["litellm_key"],
                        "registration_password": row["registration_password"],
                        "registration_password_used": row["registration_password_used"],
                        "signal_enabled": row["signal_enabled"],
                        "allowed_models": row["allowed_models"] or ["*"]
                    }

                if result:
                    return result
        except Exception as e:
            print(f"WARNING: Database query failed: {e}, falling back to config file", file=sys.stderr)

    # Fallback to config file
    return {email: config for email, config in ORGANIZATION_CONFIG.items()
            if config.get("signal_enabled", False)}


async def mark_password_used_in_db(email: str) -> bool:
    """Mark registration password as used in database."""
    pool = await get_db_pool()

    if pool:
        try:
            async with pool.acquire() as conn:
                await conn.execute('''
                    UPDATE users SET registration_password_used = true
                    WHERE email = $1
                ''', email)
                return True
        except Exception as e:
            print(f"WARNING: Failed to update database: {e}", file=sys.stderr)

    return False


@app.on_event("startup")
async def startup():
    """Initialize database connection on startup."""
    if USE_DATABASE:
        await get_db_pool()


@app.on_event("shutdown")
async def shutdown():
    """Close database connection on shutdown."""
    global _db_pool
    if _db_pool:
        await _db_pool.close()


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    """
    Main proxy endpoint that enforces organization rules, privacy, and multi-modal controls
    """
    # Extract user from LibreChat's auth header
    user_email = request.headers.get("X-User-Email", "admin@organization.com")  # Default for testing

    user_config = await get_user_config(user_email)
    if not user_config:
        raise HTTPException(status_code=401, detail="Unauthorized user")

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
                    timeout=120.0  # Increased for vision models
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
            # Log detailed error for debugging
            error_detail = str(e)
            try:
                error_body = e.response.json()
                error_detail = f"{e} - Response: {error_body}"
                print(f"LiteLLM error response: {error_body}", file=sys.stderr)
            except:
                error_detail = f"{e} - Response: {e.response.text[:500]}"
                print(f"LiteLLM error text: {e.response.text[:500]}", file=sys.stderr)

            if e.response.status_code == 429:
                raise HTTPException(
                    status_code=429,
                    detail="Monthly budget exceeded. Please contact admin."
                )
            raise HTTPException(status_code=e.response.status_code, detail=error_detail)


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    db_status = "connected" if await get_db_pool() else "not configured"
    return {"status": "healthy", "service": "admin-control", "database": db_status}


@app.get("/user/{user_email}/stats")
async def get_user_stats(user_email: str):
    """Get usage statistics for a user"""
    user_config = await get_user_config(user_email)
    if not user_config:
        raise HTTPException(status_code=404, detail="User not found")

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
    user_config = await get_user_config(user_email)
    if not user_config:
        raise HTTPException(status_code=404, detail="User not found")

    # Don't expose sensitive keys
    response = {k: v for k, v in user_config.items() if k not in ["litellm_key", "registration_password"]}
    response["email"] = user_email
    return response


@app.post("/signal/verify-password")
async def verify_registration_password(request: Request):
    """Verify a registration password and return user if valid and unused"""
    body = await request.json()
    password = body.get("password", "").strip()

    # Get all users for password check
    users = await get_all_users_for_password_check()

    # Search for user with matching unused password
    for email, config in users.items():
        if not config.get("signal_enabled", False):
            continue

        reg_password = config.get("registration_password")

        # Check Redis for password_used status (for backwards compatibility)
        password_used_key = f"signal:password_used:{email}"
        redis_password_used = redis_client.get(password_used_key) == "true"

        # Check database password_used field
        db_password_used = config.get("registration_password_used", False)

        password_used = redis_password_used or db_password_used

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

    user_config = await get_user_config(email)
    if not user_config:
        raise HTTPException(status_code=404, detail="User not found")

    # Mark password as used in database
    await mark_password_used_in_db(email)

    # Also mark in Redis (for backwards compatibility)
    password_used_key = f"signal:password_used:{email}"
    redis_client.set(password_used_key, "true")

    return {"status": "success", "email": email}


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
                            "ollama/moondream",
                            "anthropic/claude-sonnet-4-20250514",
                            "anthropic/claude-opus-4-20250514",
                            "gemini/gemini-2.5-pro",
                            "gemini/gemini-2.5-flash",
                            "gemini/gemini-2.0-flash",
                            "gemini/gemini-2.0-flash-lite"
                        ]
                    }
            else:
                print(f"WARNING: LiteLLM returned status {response.status_code}, using fallback", file=sys.stderr)
                # Fallback: return hardcoded list from common models
                return {
                    "models": [
                        "ollama/llama3.1:8b",
                        "ollama/moondream",
                        "anthropic/claude-sonnet-4-20250514",
                        "anthropic/claude-opus-4-20250514",
                        "gemini/gemini-2.5-pro",
                        "gemini/gemini-2.5-flash",
                        "gemini/gemini-2.0-flash",
                        "gemini/gemini-2.0-flash-lite"
                    ]
                }
    except Exception as e:
        print(f"WARNING: Failed to get models from LiteLLM: {e}", file=sys.stderr)
        # Return fallback list
        return {
            "models": [
                "ollama/llama3.1:8b",
                "ollama/moondream",
                "anthropic/claude-sonnet-4-20250514",
                "anthropic/claude-opus-4-20250514",
                "gemini/gemini-2.5-pro",
                "gemini/gemini-2.5-flash",
                "gemini/gemini-2.0-flash",
                "gemini/gemini-2.0-flash-lite"
            ]
        }


@app.get("/user/{user_email}/models")
async def get_user_models(user_email: str):
    """Get list of models available to a specific user"""
    user_config = await get_user_config(user_email)
    if not user_config:
        raise HTTPException(status_code=404, detail="User not found")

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


@app.post("/admin/reload-config")
async def reload_config():
    """Reload configuration from database (clears any caches)."""
    # Currently no caching, but this endpoint can be used for future cache invalidation
    return {"status": "success", "message": "Configuration reloaded"}


# ===== Chat Endpoints =====

@app.post("/chat")
async def chat_completion(request: Request):
    """
    Chat completion endpoint for web chat interface.
    Similar to /v1/chat/completions but simplified for dashboard use.
    """
    user_email = request.headers.get("X-User-Email")
    if not user_email:
        raise HTTPException(status_code=401, detail="Missing X-User-Email header")

    user_config = await get_user_config(user_email)
    if not user_config:
        raise HTTPException(status_code=401, detail="Unauthorized user")

    body = await request.json()
    model = body.get("model")
    messages = body.get("messages", [])

    # Check if model is allowed for this user
    allowed_models = user_config.get("allowed_models", ["*"])
    if "*" not in allowed_models and model not in allowed_models:
        raise HTTPException(
            status_code=403,
            detail=f"Model '{model}' is not allowed for your account."
        )

    # Forward to LiteLLM with user's key
    headers = {
        "Authorization": f"Bearer {user_config['litellm_key']}",
        "Content-Type": "application/json"
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{LITELLM_URL}/chat/completions",
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False
                },
                headers=headers,
                timeout=120.0
            )

            if response.status_code == 429:
                raise HTTPException(
                    status_code=429,
                    detail="Monthly budget exceeded. Please contact admin."
                )

            response.raise_for_status()
            return response.json()

    except httpx.HTTPStatusError as e:
        error_detail = str(e)
        try:
            error_body = e.response.json()
            error_detail = error_body.get("detail", str(e))
        except:
            pass
        raise HTTPException(status_code=e.response.status_code, detail=error_detail)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat/stream")
async def chat_completion_stream(request: Request):
    """
    Streaming chat completion endpoint for web chat interface.
    Returns Server-Sent Events.
    """
    user_email = request.headers.get("X-User-Email")
    if not user_email:
        raise HTTPException(status_code=401, detail="Missing X-User-Email header")

    user_config = await get_user_config(user_email)
    if not user_config:
        raise HTTPException(status_code=401, detail="Unauthorized user")

    body = await request.json()
    model = body.get("model")
    messages = body.get("messages", [])

    # Check if model is allowed
    allowed_models = user_config.get("allowed_models", ["*"])
    if "*" not in allowed_models and model not in allowed_models:
        raise HTTPException(
            status_code=403,
            detail=f"Model '{model}' is not allowed for your account."
        )

    headers = {
        "Authorization": f"Bearer {user_config['litellm_key']}",
        "Content-Type": "application/json"
    }

    async def event_generator():
        try:
            async with httpx.AsyncClient() as client:
                async with client.stream(
                    "POST",
                    f"{LITELLM_URL}/chat/completions",
                    json={
                        "model": model,
                        "messages": messages,
                        "stream": True
                    },
                    headers=headers,
                    timeout=120.0
                ) as response:
                    async for line in response.aiter_lines():
                        if line:
                            yield f"{line}\n"

        except Exception as e:
            error_data = json.dumps({"error": str(e)})
            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


# ===== RAG Endpoints =====

@app.post("/rag/ingest")
async def rag_ingest_document(request: Request):
    """
    Ingest a document into the RAG system.
    Parses, chunks, embeds, and stores the document.
    """
    if not HAS_RAG:
        raise HTTPException(status_code=503, detail="RAG service not available")

    user_email = request.headers.get("X-User-Email")
    if not user_email:
        raise HTTPException(status_code=401, detail="Missing X-User-Email header")

    body = await request.json()
    document_id = body.get("document_id")
    file_path = body.get("file_path")
    file_type = body.get("file_type")
    original_name = body.get("original_name")

    if not all([document_id, file_path, file_type, original_name]):
        raise HTTPException(status_code=400, detail="Missing required fields")

    # Verify file exists
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")

    result = await ingest_document(document_id, file_path, file_type, original_name)

    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Ingestion failed"))

    return result


@app.post("/rag/query")
async def rag_query_documents(request: Request):
    """
    Query the user's document knowledge base.
    Returns the most relevant chunks.
    """
    if not HAS_RAG:
        raise HTTPException(status_code=503, detail="RAG service not available")

    user_email = request.headers.get("X-User-Email")
    if not user_email:
        raise HTTPException(status_code=401, detail="Missing X-User-Email header")

    body = await request.json()
    query = body.get("query")
    top_k = body.get("top_k", 5)

    if not query:
        raise HTTPException(status_code=400, detail="Missing query")

    chunks = await query_documents(user_email, query, top_k)

    return {"chunks": chunks, "count": len(chunks)}


@app.get("/rag/stats")
async def rag_document_stats(request: Request):
    """Get document statistics for a user."""
    if not HAS_RAG:
        raise HTTPException(status_code=503, detail="RAG service not available")

    user_email = request.headers.get("X-User-Email")
    if not user_email:
        raise HTTPException(status_code=401, detail="Missing X-User-Email header")

    stats = await get_document_stats(user_email)
    return stats


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
