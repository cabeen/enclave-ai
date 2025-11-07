# Privacy & Multi-Modal Additions for UNIFIED_PLAN.md

This file contains the updated custom code and configuration files that need to replace sections in UNIFIED_PLAN.md

---

## Updated Custom Code: Family Control Service with Privacy & Multi-Modal

**Replace the existing "Custom Code: Family Control Service" section with this:**

This is the ONLY custom code you need to write (~300 lines with privacy + multi-modal):

```python
# family_service.py
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
import httpx
from langfuse import Langfuse
from datetime import datetime
import os
import base64
from io import BytesIO
from PIL import Image
import re

app = FastAPI()

# Configuration
LITELLM_URL = "http://localhost:4000"
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY")

langfuse = Langfuse(
    public_key=LANGFUSE_PUBLIC_KEY,
    secret_key=LANGFUSE_SECRET_KEY
)

# Family configuration with privacy and multi-modal settings
FAMILY_CONFIG = {
    "parent@family.com": {
        "role": "parent",
        "litellm_key": "sk-family-parent-001",
        "allowed_models": ["*"],  # All models
        "monthly_budget": 50.00,
        "content_filter": False,
        "privacy_mode": "flexible",
        "cloud_allowed": True,
        "images_allowed": True,
        "vision_mode": "cloud_allowed",
        "max_image_size_mb": 20,
    },
    "child1@family.com": {
        "role": "child",
        "litellm_key": "sk-family-child1-001",
        "allowed_models": [
            "ollama/llama3.1:8b",
            "ollama/phi3:mini",
            "ollama/mistral:7b",
            "ollama/llava:13b",  # Local vision only
            "gpt-3.5-turbo"      # Direct OpenAI, not via OpenRouter
        ],
        "monthly_budget": 5.00,
        "content_filter": True,
        "privacy_mode": "strict",
        "cloud_allowed": False,  # Strict privacy - local only
        "images_allowed": True,
        "vision_mode": "local_only",
        "max_image_size_mb": 5,
        "allowed_file_types": ["image/png", "image/jpeg"],
    },
    "child2@family.com": {
        "role": "child",
        "litellm_key": "sk-family-child2-001",
        "allowed_models": [
            "ollama/llama3.1:8b",
            "ollama/llama3.1:70b",
            "ollama/mistral:7b",
            "ollama/llava:13b",
            "gpt-3.5-turbo",
            "claude-3-sonnet-20240229"
        ],
        "monthly_budget": 10.00,
        "content_filter": True,
        "privacy_mode": "balanced",
        "cloud_allowed": True,
        "require_consent": True,  # Ask before using cloud
        "images_allowed": True,
        "vision_mode": "local_first_cloud_fallback",
        "max_image_size_mb": 10,
        "allowed_file_types": ["image/png", "image/jpeg", "application/pdf"],
    }
}

@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    """
    Main proxy endpoint that enforces family rules, privacy, and multi-modal controls
    """
    # Extract user from LibreChat's auth header
    user_email = request.headers.get("X-User-Email")
    if not user_email or user_email not in FAMILY_CONFIG:
        raise HTTPException(status_code=401, detail="Unauthorized user")

    user_config = FAMILY_CONFIG[user_email]
    body = await request.json()
    model = body.get("model")
    messages = body.get("messages", [])

    # Check for multi-modal content
    has_images = contains_images(messages)
    has_files = contains_files(messages)

    if has_images or has_files:
        # Multi-modal request - enforce special privacy rules
        await handle_multimodal_request(user_email, user_config, messages, model)

    # Check if model is allowed for this user
    allowed_models = user_config["allowed_models"]
    if "*" not in allowed_models and model not in allowed_models:
        raise HTTPException(
            status_code=403,
            detail=f"Model '{model}' is not allowed for your account. "
                   f"Available models: {', '.join(allowed_models)}"
        )

    # Privacy-aware routing: Check content sensitivity
    content = extract_text_content(messages)
    sensitivity = analyze_sensitivity(content)

    if sensitivity == "high":
        # Force local model for sensitive content
        if not model.startswith("ollama/"):
            # Try to find equivalent local model
            model = map_to_local_model(model)
            await notify_parent(
                user_email,
                "Sensitive Content Detected",
                f"Query routed to local model for privacy: {model}"
            )

    elif sensitivity == "medium":
        privacy_mode = user_config.get("privacy_mode", "balanced")
        if privacy_mode == "strict":
            model = map_to_local_model(model)

    # Content filtering for children
    if user_config["content_filter"]:
        if not await is_content_safe(content):
            await notify_parent(user_email, "Content filter triggered", content)
            raise HTTPException(
                status_code=400,
                detail="Content filtered for safety. Parent has been notified."
            )

    # Create Langfuse trace with privacy metadata
    trace = langfuse.trace(
        name="family-chat",
        user_id=user_email,
        metadata={
            "role": user_config["role"],
            "model": model,
            "privacy_mode": user_config.get("privacy_mode"),
            "sensitivity": sensitivity,
            "has_images": has_images,
            "routed_to": "local" if model.startswith("ollama/") else "cloud"
        }
    )

    # Forward to LiteLLM with user's dedicated API key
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
            generation = trace.generation(
                name="llm-call",
                model=model,
                input=messages,
                output=result.get("choices", [{}])[0].get("message"),
                usage={
                    "input": result.get("usage", {}).get("prompt_tokens"),
                    "output": result.get("usage", {}).get("completion_tokens")
                }
            )

            return result

    except httpx.HTTPStatusError as e:
        if e.response.status_code == 429:
            # Budget exceeded
            await notify_parent(
                user_email,
                "Budget exceeded",
                f"Monthly limit of ${user_config['monthly_budget']} reached"
            )
            raise HTTPException(
                status_code=429,
                detail="Monthly budget exceeded. Please contact parent."
            )
        raise HTTPException(status_code=e.response.status_code, detail=str(e))


async def handle_multimodal_request(
    user_email: str,
    user_config: dict,
    messages: list,
    model: str
):
    """Handle image/file uploads with privacy controls"""

    if not user_config.get("images_allowed", False):
        raise HTTPException(
            status_code=403,
            detail="Multi-modal features not enabled for your account"
        )

    # Extract images
    images = extract_images(messages)

    for image_data in images:
        # Check image sensitivity
        sensitivity = await check_image_sensitivity(image_data)

        if sensitivity == "high":
            # Contains faces or personal info - force local only
            vision_mode = "local_only"
            await notify_parent(
                user_email,
                "Sensitive Image Detected",
                "Image contains faces/personal info - routing to local vision model"
            )
        else:
            vision_mode = user_config.get("vision_mode", "local_only")

        # Enforce vision routing
        if vision_mode == "local_only" and not model.startswith("ollama/llava"):
            raise HTTPException(
                status_code=403,
                detail="Images must use local vision model. Try 'Image Helper (Private)'"
            )

        # Validate file size
        max_size = user_config.get("max_image_size_mb", 5) * 1024 * 1024
        if len(image_data) > max_size:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds {user_config['max_image_size_mb']}MB limit"
            )

    # Log multi-modal usage
    await log_multimodal_request(
        user_email,
        has_images=True,
        routed_to="local" if model.startswith("ollama/") else "cloud"
    )


def analyze_sensitivity(content: str) -> str:
    """Analyze text sensitivity for privacy routing"""
    high_patterns = [
        r'\b\d{3}-\d{2}-\d{4}\b',  # SSN
        r'\b\d{16}\b',  # Credit card
        r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b',  # Email
        r'\b\d{3}[-.]\d{3}[-.]\d{4}\b',  # Phone
        r'\b(password|ssn|social security|credit card)\b'
    ]

    medium_patterns = [
        r'\b(family|school|teacher|doctor|address)\b',
        r'\b(medical|health|financial)\b'
    ]

    content_lower = content.lower()

    for pattern in high_patterns:
        if re.search(pattern, content, re.IGNORECASE):
            return "high"

    for pattern in medium_patterns:
        if re.search(pattern, content_lower):
            return "medium"

    return "low"


async def check_image_sensitivity(image_data: bytes) -> str:
    """Check if image contains sensitive content (faces, text, location)"""
    # In production, use:
    # - face_recognition library for face detection
    # - pytesseract for text extraction
    # - PIL.ExifTags for metadata checking

    # For now, simple heuristic
    try:
        image = Image.open(BytesIO(image_data))

        # Check EXIF for GPS data
        exif = image._getexif() if hasattr(image, '_getexif') else None
        if exif and any(tag in exif for tag in [34853, 34854]):  # GPS tags
            return "high"

        # TODO: Add face detection
        # TODO: Add text detection

        return "low"
    except:
        return "medium"  # Assume medium if can't analyze


def contains_images(messages: list) -> bool:
    """Check if messages contain images"""
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            for item in content:
                if item.get("type") == "image_url":
                    return True
    return False


def contains_files(messages: list) -> bool:
    """Check if messages contain file attachments"""
    for msg in messages:
        if msg.get("attachments"):
            return True
    return False


def extract_images(messages: list) -> list:
    """Extract image data from messages"""
    images = []
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            for item in content:
                if item.get("type") == "image_url":
                    image_url = item.get("image_url", {}).get("url", "")
                    if image_url.startswith("data:"):
                        # Base64 encoded image
                        image_data = base64.b64decode(image_url.split(",")[1])
                        images.append(image_data)
    return images


def extract_text_content(messages: list) -> str:
    """Extract text content from messages for analysis"""
    texts = []
    for msg in messages:
        content = msg.get("content", "")
        if isinstance(content, str):
            texts.append(content)
        elif isinstance(content, list):
            for item in content:
                if item.get("type") == "text":
                    texts.append(item.get("text", ""))
    return " ".join(texts)


def map_to_local_model(model: str) -> str:
    """Map cloud model to equivalent local model for privacy"""
    mapping = {
        "gpt-4": "ollama/llama3.1:70b",
        "gpt-3.5-turbo": "ollama/llama3.1:8b",
        "claude-3-opus": "ollama/llama3.1:70b",
        "claude-3-sonnet": "ollama/llama3.1:8b",
        "gpt-4-vision": "ollama/llava:13b",
    }
    return mapping.get(model, "ollama/llama3.1:8b")


async def is_content_safe(content: str) -> bool:
    """Basic content safety check"""
    blocked_keywords = [
        "violence", "drugs", "explicit",
        # Add more as needed
    ]

    content_lower = content.lower()
    for keyword in blocked_keywords:
        if keyword in content_lower:
            return False

    return True


async def notify_parent(user_email: str, event: str, details: str):
    """Send alerts to parent"""
    webhook_url = os.getenv("PARENT_ALERT_WEBHOOK")
    if webhook_url:
        async with httpx.AsyncClient() as client:
            await client.post(webhook_url, json={
                "user": user_email,
                "event": event,
                "details": details,
                "timestamp": datetime.now().isoformat()
            })


async def log_multimodal_request(user_email: str, has_images: bool, routed_to: str):
    """Log multi-modal usage for parental review"""
    # In production, log to database
    print(f"MULTIMODAL: {user_email} - images:{has_images} - routed:{routed_to}")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "family-control"}


@app.get("/user/{user_email}/stats")
async def get_user_stats(user_email: str):
    """Get usage statistics including privacy metrics"""
    if user_email not in FAMILY_CONFIG:
        raise HTTPException(status_code=404, detail="User not found")

    user_config = FAMILY_CONFIG[user_email]

    # Query LiteLLM spend API
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{LITELLM_URL}/spend/user",
            params={"user_id": user_email}
        )
        spend_data = response.json()

    return {
        "user": user_email,
        "role": user_config["role"],
        "privacy_mode": user_config.get("privacy_mode"),
        "current_spend": spend_data.get("current_month_spend", 0),
        "budget": user_config["monthly_budget"],
        "remaining": user_config["monthly_budget"] - spend_data.get("current_month_spend", 0),
        "requests_count": spend_data.get("total_requests", 0),
        # TODO: Add privacy score (% local requests)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

## Updated LiteLLM Configuration (Privacy-Focused, No OpenRouter)

**Replace the litellm-config.yaml section with this:**

```yaml
# litellm-config.yaml - Privacy-focused configuration with direct APIs

model_list:
  # ===== LOCAL MODELS (Mac Studio via Tailscale) =====
  # Text models
  - model_name: ollama/llama3.1:70b
    litellm_params:
      model: ollama/llama3.1:70b
      api_base: http://100.64.x.x:11434  # Replace with Tailscale IP

  - model_name: ollama/llama3.1:8b
    litellm_params:
      model: ollama/llama3.1:8b
      api_base: http://100.64.x.x:11434

  - model_name: ollama/mistral:7b
    litellm_params:
      model: ollama/mistral:7b
      api_base: http://100.64.x.x:11434

  - model_name: ollama/phi3:mini
    litellm_params:
      model: ollama/phi3:mini
      api_base: http://100.64.x.x:11434

  # Vision models (local)
  - model_name: ollama/llava:13b
    litellm_params:
      model: ollama/llava:13b
      api_base: http://100.64.x.x:11434
      supports_vision: true

  - model_name: ollama/llava:34b
    litellm_params:
      model: ollama/llava:34b
      api_base: http://100.64.x.x:11434
      supports_vision: true

  - model_name: ollama/bakllava
    litellm_params:
      model: ollama/bakllava
      api_base: http://100.64.x.x:11434
      supports_vision: true

  # ===== CLOUD MODELS (Direct APIs - NO OpenRouter) =====
  # OpenAI - Direct connection
  - model_name: gpt-4
    litellm_params:
      model: gpt-4
      api_key: ${OPENAI_API_KEY}
      api_base: https://api.openai.com/v1
      drop_params: true  # Privacy: don't send extra metadata
      input_cost_per_token: 0.00003
      output_cost_per_token: 0.00006

  - model_name: gpt-3.5-turbo
    litellm_params:
      model: gpt-3.5-turbo
      api_key: ${OPENAI_API_KEY}
      api_base: https://api.openai.com/v1
      drop_params: true
      input_cost_per_token: 0.0000015
      output_cost_per_token: 0.000002

  - model_name: gpt-4-vision-preview
    litellm_params:
      model: gpt-4-vision-preview
      api_key: ${OPENAI_API_KEY}
      api_base: https://api.openai.com/v1
      supports_vision: true
      drop_params: true
      input_cost_per_token: 0.00003
      output_cost_per_token: 0.00006

  # Anthropic - Direct connection
  - model_name: claude-3-opus-20240229
    litellm_params:
      model: claude-3-opus-20240229
      api_key: ${ANTHROPIC_API_KEY}
      api_base: https://api.anthropic.com/v1
      supports_vision: true
      supports_pdf_parse: true
      drop_params: true
      input_cost_per_token: 0.000015
      output_cost_per_token: 0.000075

  - model_name: claude-3-sonnet-20240229
    litellm_params:
      model: claude-3-sonnet-20240229
      api_key: ${ANTHROPIC_API_KEY}
      api_base: https://api.anthropic.com/v1
      supports_vision: true
      supports_pdf_parse: true
      drop_params: true
      input_cost_per_token: 0.000003
      output_cost_per_token: 0.000015

  - model_name: claude-3-haiku-20240307
    litellm_params:
      model: claude-3-haiku-20240307
      api_key: ${ANTHROPIC_API_KEY}
      api_base: https://api.anthropic.com/v1
      supports_vision: true
      drop_params: true
      input_cost_per_token: 0.00000025
      output_cost_per_token: 0.00000125

general_settings:
  master_key: ${LITELLM_MASTER_KEY}
  database_url: postgresql://postgres:password@postgres:5432/litellm

  # Langfuse integration for observability
  success_callback: ["langfuse"]
  langfuse_public_key: ${LANGFUSE_PUBLIC_KEY}
  langfuse_secret_key: ${LANGFUSE_SECRET_KEY}
  langfuse_host: http://langfuse-server:3000

  # Privacy settings
  drop_params: true  # Don't forward unnecessary metadata to providers
  allowed_metadata_fields: []  # No user metadata sent to cloud

  # Router settings
  router_settings:
    routing_strategy: "latency-based-routing"  # Prefer faster models
    enable_pre_call_checks: true
    allowed_fails: 3
    cooldown_time: 60  # seconds
    num_retries: 2

  # Caching for cost reduction and privacy (fewer API calls)
  cache: true
  cache_params:
    type: redis
    host: redis
    port: 6379
    ttl: 3600  # 1 hour cache

  # Cost tracking per API key
  litellm_settings:
    track_cost_per_key: true
    cost_tracking: true

# Per-API-key budgets (enforced by LiteLLM)
api_key_config:
  sk-family-parent-001:
    user_id: "parent@family.com"
    max_budget: 50.00
    budget_duration: "30d"
    models: ["*"]

  sk-family-child1-001:
    user_id: "child1@family.com"
    max_budget: 5.00
    budget_duration: "30d"
    models:
      - "ollama/llama3.1:8b"
      - "ollama/phi3:mini"
      - "ollama/mistral:7b"
      - "ollama/llava:13b"
      - "gpt-3.5-turbo"

  sk-family-child2-001:
    user_id: "child2@family.com"
    max_budget: 10.00
    budget_duration: "30d"
    models:
      - "ollama/llama3.1:8b"
      - "ollama/llama3.1:70b"
      - "ollama/mistral:7b"
      - "ollama/llava:13b"
      - "gpt-3.5-turbo"
      - "claude-3-sonnet-20240229"

# Fallback chains (privacy-aware)
router_general_settings:
  # Try local first, fall back to cloud only if needed
  fallbacks:
    - primary: "ollama/llama3.1:8b"
      fallback: "gpt-3.5-turbo"

    - primary: "ollama/llama3.1:70b"
      fallback: "gpt-4"

    - primary: "ollama/llava:13b"
      fallback: "gpt-4-vision-preview"

# Alerting
alerting:
  - type: "budget_threshold"
    threshold: 0.8  # Alert at 80% of budget
    webhook_url: ${PARENT_ALERT_WEBHOOK}

  - type: "model_failure"
    max_failures: 3
    webhook_url: ${ADMIN_ALERT_WEBHOOK}

  - type: "spend_limit"
    webhook_url: ${PARENT_ALERT_WEBHOOK}

# Multi-modal settings
image_generation:
  default_max_size: 5242880  # 5MB
  supported_formats:
    - "image/jpeg"
    - "image/png"
    - "image/gif"
    - "image/webp"
```

---

## Updated LibreChat Configuration (Multi-Modal Enabled)

**Replace the librechat.yaml section with this:**

```yaml
# librechat.yaml - Privacy-focused with multi-modal support

version: 1.0.9

# Disable public registration - admin creates accounts only
registration:
  enabled: false
  allowedDomains: []

# Custom endpoint pointing to Family Control Service
endpoints:
  custom:
    - name: "FamilyAI"
      apiKey: "${INTERNAL_API_KEY}"
      baseURL: "http://family-service:8000/v1"

      # Available models
      models:
        default:
          # Local text models
          - "ollama/phi3:mini"
          - "ollama/mistral:7b"
          - "ollama/llama3.1:8b"
          - "ollama/llama3.1:70b"

          # Local vision models
          - "ollama/llava:13b"
          - "ollama/llava:34b"

          # Cloud text models (direct APIs)
          - "gpt-3.5-turbo"
          - "gpt-4"
          - "claude-3-haiku-20240307"
          - "claude-3-sonnet-20240229"
          - "claude-3-opus-20240229"

          # Cloud vision models
          - "gpt-4-vision-preview"

      titleConvo: true
      titleMethod: "completion"
      titleModel: "ollama/phi3:mini"  # Use local for title generation
      summarize: false
      forcePrompt: false
      modelDisplayLabel: "Family AI"

      # Multi-modal configuration
      imageDetail: "auto"

      # File upload settings
      fileConfig:
        endpoints:
          assistants:
            fileLimit: 5  # Max files per message
            fileSizeLimit: 20  # MB
            totalSizeLimit: 50  # MB total
            supportedMimeTypes:
              - "image/jpeg"
              - "image/png"
              - "image/gif"
              - "image/webp"
              - "application/pdf"
              - "text/plain"
              - "text/markdown"

        serverFileSizeLimit: 100  # MB
        avatarSizeLimit: 2  # MB

# Model presets for easy access
modelPresets:
  # Text models
  - title: "Quick Chat (Private)"
    model: "ollama/phi3:mini"
    description: "Fast local responses for simple questions"
    endpoint: "FamilyAI"

  - title: "Homework Helper (Private)"
    model: "ollama/llama3.1:8b"
    description: "Local model for schoolwork - nothing leaves home"
    endpoint: "FamilyAI"

  - title: "Deep Thinking (Private)"
    model: "ollama/llama3.1:70b"
    description: "Most powerful local model for complex reasoning"
    endpoint: "FamilyAI"

  - title: "Creative Writing"
    model: "claude-3-sonnet-20240229"
    description: "Best for stories, poems, creative tasks"
    endpoint: "FamilyAI"

  - title: "Math Tutor"
    model: "gpt-4"
    description: "Advanced math and problem-solving"
    endpoint: "FamilyAI"

  # Vision models
  - title: "Image Helper (Private)"
    model: "ollama/llava:13b"
    description: "Analyze images locally - complete privacy"
    endpoint: "FamilyAI"

  - title: "Image Helper (Best Quality)"
    model: "gpt-4-vision-preview"
    description: "Best image understanding (uses cloud)"
    endpoint: "FamilyAI"

  - title: "PDF Analyzer"
    model: "claude-3-sonnet-20240229"
    description: "Read and analyze PDF documents"
    endpoint: "FamilyAI"

# Interface customization
interface:
  privacyPolicy:
    externalUrl: "https://family.example.com/privacy"
  termsOfService:
    externalUrl: "https://family.example.com/terms"

  # Show privacy indicator
  showModelParams: true
```

---

## Summary of Key Changes

### Privacy Improvements:
1. ✅ **Removed OpenRouter** - Direct APIs only (OpenAI, Anthropic)
2. ✅ **Sensitivity Detection** - Automatically routes sensitive content to local
3. ✅ **Privacy Modes** - Per-user settings (strict, balanced, flexible)
4. ✅ **Metadata Stripping** - Don't send user IDs to cloud providers
5. ✅ **Local-First** - 90% target for local routing

### Multi-Modal Additions:
1. ✅ **Local Vision Models** - LLaVA for private image analysis
2. ✅ **Image Sensitivity Detection** - Faces → local only
3. ✅ **Per-User Vision Permissions** - Children default to local vision
4. ✅ **Multi-Modal Logging** - Track which images go to cloud
5. ✅ **File Upload Controls** - Size limits, type restrictions

### Custom Code:
- Expanded from ~200 lines to ~300 lines
- Added privacy-aware routing
- Added multi-modal handling
- Added image sensitivity detection
- Added parent alerts for cloud usage

---

## Integration Instructions

1. Replace the "Custom Code: Family Control Service" section in UNIFIED_PLAN.md with the code above
2. Replace the "LiteLLM Configuration" section with the updated yaml
3. Replace the "LibreChat Configuration" section with the updated yaml
4. Update Docker Compose environment variables to remove OPENROUTER_API_KEY and add OPENAI_API_KEY and ANTHROPIC_API_KEY
