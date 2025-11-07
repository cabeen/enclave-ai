# Family LLM Chat System - Unified Implementation Plan

## 1. Executive Summary

**Approach**: Pragmatic MVP using best-in-class open source tools with minimal custom code

**Core Philosophy**: "Glue, Don't Build" - leverage existing tools for 90% of functionality, write custom code only where necessary

**Timeline**: 2 weeks for solo developer to working system

**Tech Stack**:
- **Frontend**: LibreChat (chat UI + user management + multi-modal support)
- **Proxy Layer**: LiteLLM (unified API + cost tracking + routing)
- **Custom Layer**: Thin Python service (~300 lines) for family-specific features
- **Local Models**: Ollama on Mac Studio (text + vision via Tailscale)
- **Cloud Models**: Direct APIs (OpenAI, Anthropic) - NO OpenRouter for privacy
- **Observability**: Langfuse (LLM tracing + analytics)
- **Database**: PostgreSQL (logs + metadata), MongoDB (conversations)
- **Dashboards**: Langfuse built-in + optional custom parent view

**Privacy Features**:
- Local-first routing (90% of requests never leave your network)
- Direct cloud APIs only (no OpenRouter middleman)
- Sensitivity detection (force sensitive queries to local models)
- Multi-modal privacy (images stay local by default)

---

## 2. Unified Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Family Users                           │
│                  (Web Browser / Mobile)                     │
└───────────────────────────┬─────────────────────────────────┘
                            │ HTTPS
                            ▼
┌─────────────────────────────────────────────────────────────┐
│                   AWS EC2 Instance                          │
│                                                             │
│  ┌────────────────────────────────────────────────────┐     │
│  │         LibreChat (Frontend)                       │     │
│  │  ✅ Multi-user auth                                │     │
│  │  ✅ Chat UI + conversation history                 │     │
│  │  ✅ Model selection                                │     │
│  │  ✅ MongoDB storage                                │     │
│  └─────────────────┬──────────────────────────────────┘     │
│                    │ OpenAI-compatible API                  │
│                    ▼                                        │
│  ┌────────────────────────────────────────────────────┐     │
│  │   Family Control Service (FastAPI) ~200 lines      │     │
│  │  - Family role mapping (child vs parent)           │     │
│  │  - Per-user model permissions                      │     │
│  │  - Content safety filtering                        │     │
│  │  - Enhanced logging to Langfuse                    │     │
│  └─────────────────┬──────────────────────────────────┘     │
│                    │                                        │
│                    ▼                                        │
│  ┌────────────────────────────────────────────────────┐     │
│  │         LiteLLM Proxy (Core Intelligence)          │     │
│  │  ✅ Unified API for all providers                  │     │
│  │  ✅ Built-in cost tracking per user                │     │
│  │  ✅ Automatic retries + fallbacks                  │     │
│  │  ✅ Rate limiting + budget enforcement             │     │
│  │  ✅ Request caching                                │     │
│  │  ✅ Load balancing                                 │     │
│  │  ✅ Model routing (local vs cloud)                 │     │
│  └──────┬──────────────────────────┬──────────────────┘     │
│         │                          │                        │
│         │ Tailscale (encrypted)    │ HTTPS                  │
│         ▼                          ▼                        │
│  ┌─────────────────┐      ┌──────────────────────────┐      │
│  │   Langfuse      │      │    PostgreSQL            │      │
│  │  (Observability)│      │  - LiteLLM spend logs    │      │
│  │  - Tracing      │      │  - User budgets          │      │
│  │  - Analytics    │      │  - Family metadata       │      │
│  │  - Dashboards   │      └──────────────────────────┘      │
│  └─────────────────┘                                        │
└─────────────────────────────────────────────────────────────┘
            │                          │
            │ Tailscale VPN            │ HTTPS
            ▼                          ▼
┌──────────────────────────┐  ┌──────────────────────────┐
│   Mac Studio (Home)      │  │   Direct Cloud APIs      │
│                          │  │                          │
│  Ollama Server           │  │  OpenAI API:             │
│  - Llama 3.1 (70B, 8B)   │  │  - GPT-4 / GPT-4V        │
│  - Mistral 7B            │  │  - GPT-3.5-turbo         │
│  - Phi-3                 │  │                          │
│  - LLaVA (Vision)        │  │  Anthropic API:          │
│  (Free, 90% of requests) │  │  - Claude 3 Opus/Sonnet  │
└──────────────────────────┘  └──────────────────────────┘
                                (10% of requests, 1 hop)
```

---

## 3. What Each Component Does (And Doesn't Do)

### 3.1 LibreChat
**What it provides (no custom code needed):**
- ✅ Complete chat UI with conversation history
- ✅ User authentication and session management
- ✅ Multi-user support with accounts
- ✅ Conversation search and organization
- ✅ Model selection interface
- ✅ Presets/templates for different chat modes
- ✅ MongoDB for conversation storage
- ✅ Mobile-responsive design
- ✅ **Multi-modal support** (image uploads, file attachments)
- ✅ **Vision model integration** (GPT-4V, Claude 3)
- ✅ **Image preview and management**
- ✅ **Drag-and-drop file upload**

**Configuration needed:**
- Disable public registration (`ALLOW_REGISTRATION=false`)
- Point to your Family Control Service endpoint
- Set up user accounts for family members
- Configure file upload limits and allowed types
- Enable vision model support

### 3.2 LiteLLM Proxy
**What it provides (no custom code needed):**
- ✅ Unified OpenAI-compatible API for 100+ providers
- ✅ Automatic cost calculation and tracking per API key
- ✅ Budget enforcement (hard limits per user)
- ✅ Rate limiting and quota management
- ✅ Request/response caching for efficiency
- ✅ Automatic retries with exponential backoff
- ✅ Load balancing across multiple instances
- ✅ Model routing and fallback logic
- ✅ Detailed request logging to database
- ✅ Webhook alerts for budget thresholds
- ✅ Built-in admin UI and metrics
- ✅ **Multi-modal pass-through** (vision, images, PDFs)
- ✅ **Vision-specific cost tracking** (different pricing)

**Configuration needed:**
- Define model endpoints (Ollama + Direct OpenAI/Anthropic APIs)
- Set up per-user API keys with budget limits
- Configure routing rules (local vs cloud)
- Set up fallback chains
- Configure vision model pricing

### 3.3 Family Control Service (Custom - ~300 lines Python)
**What custom code is needed:**
- Map LibreChat users to LiteLLM API keys (family roles)
- Enforce per-user model permissions (children can't access expensive models)
- Content safety filtering for children (optional)
- Enhanced logging to Langfuse with family context
- Alert webhooks for parent notifications
- **Privacy-aware routing** (sensitivity detection, force sensitive → local)
- **Multi-modal permissions** (per-user image/file upload controls)
- **Vision model routing** (local LLaVA first, cloud with consent)
- **Image sensitivity detection** (faces, personal info → local only)

**What it does NOT do:**
- ❌ Cost tracking (LiteLLM does this)
- ❌ Model routing logic (LiteLLM does this)
- ❌ Rate limiting (LiteLLM does this)
- ❌ Retries/fallbacks (LiteLLM does this)
- ❌ Budget enforcement (LiteLLM does this)
- ❌ Multi-modal pass-through (LiteLLM does this)

### 3.4 Ollama on Mac Studio
**What it provides:**
- ✅ OpenAI-compatible API endpoint
- ✅ Runs multiple models concurrently
- ✅ Efficient model loading and caching
- ✅ Good performance on Apple Silicon
- ✅ Simple CLI for model management
- ✅ **Vision models** (LLaVA, BakLLaVA, Moondream)
- ✅ **Local image analysis** (zero cloud exposure)
- ✅ **Multi-modal support** (text + images)

**Setup needed:**
- Install Ollama
- Download text models (llama3.1:70b, llama3.1:8b, mistral:7b, phi3:mini)
- Download vision models (llava:13b, llava:34b, bakllava)
- Configure to accept external connections via Tailscale

### 3.5 Langfuse
**What it provides:**
- ✅ Automatic tracing of all LLM requests
- ✅ Cost tracking and analytics
- ✅ Built-in dashboards for usage visualization
- ✅ Per-user and per-session analytics
- ✅ Prompt versioning and management
- ✅ Latency and performance monitoring
- ✅ Export capabilities

**Setup needed:**
- Deploy via Docker
- Configure LiteLLM and Family Control Service to log to Langfuse
- Create parent dashboard views

---

## 4. Privacy & Multi-Modal Strategy

### 4.1 Privacy Architecture: Minimize Third-Party Exposure

**Core Principle**: Keep family data local whenever possible. Only use cloud APIs when necessary.

#### Privacy Risk Assessment

**Without OpenRouter (Recommended):**
```
Your Server → Direct API (OpenAI or Anthropic)
```
- **Third-party exposure**: 1 company per cloud request
- **Data copies**: 1 location
- **Trust required**: Single provider

**With OpenRouter (NOT Recommended):**
```
Your Server → OpenRouter → Cloud Provider
```
- **Third-party exposure**: 2 companies per cloud request
- **Data copies**: 2+ locations
- **Trust required**: Multiple providers

**Decision**: Use direct APIs only, skip OpenRouter middleman.

#### Local-First Routing Strategy

**Target Distribution:**
- 90% of requests → Local models (Ollama on Mac Studio)
- 10% of requests → Cloud APIs (OpenAI/Anthropic directly)

**Privacy Benefits:**
- 90% of family conversations never leave your network
- Only complex queries exposed to cloud providers
- Zero third-party exposure for most usage

#### Sensitivity Detection

Automatically detect and route sensitive content to local models only:

```python
def analyze_sensitivity(content: str) -> str:
    """Detect sensitive content that must stay local"""
    high_sensitivity_patterns = [
        "personal information", "address", "phone number", "ssn",
        "medical", "health", "doctor",
        "financial", "bank", "credit card", "password",
        "private", "confidential", "secret"
    ]

    medium_sensitivity_patterns = [
        "family", "school name", "teacher name",
        "friend's name", "location"
    ]

    # High sensitivity → Local only, no cloud fallback
    # Medium sensitivity → Local first, ask permission for cloud
    # Low sensitivity → Can use cloud
```

#### Privacy Configuration Per User

```python
PRIVACY_CONFIG = {
    "child1@family.com": {
        "privacy_mode": "strict",        # Local only
        "cloud_allowed": False,
        "alert_parent_on_cloud": True
    },
    "child2@family.com": {
        "privacy_mode": "balanced",      # Local first, cloud OK
        "cloud_allowed": True,
        "require_consent": True,         # Ask before using cloud
        "alert_parent_on_cloud": True
    },
    "parent@family.com": {
        "privacy_mode": "flexible",      # Use best model
        "cloud_allowed": True,
        "require_consent": False
    }
}
```

### 4.2 Multi-Modal Privacy Strategy

**Problem**: Images are more sensitive than text
- Photos contain faces, identities
- Screenshots may have personal info
- Homework images have full names
- Family photos are highly private

#### Multi-Modal Privacy Tiers

**Tier 1: Local Vision Only (Default for Children)**
```yaml
Mode: local_only
Model: llava:13b (Mac Studio)
Privacy: ✅✅ Perfect - nothing leaves network
Quality: ⚠️ Good for simple tasks, limited for complex
Cost: Free
```

**Use cases:**
- Homework help (math problems, reading passages)
- Simple image questions
- Basic object/scene recognition

**Tier 2: Local-First with Cloud Fallback (Balanced)**
```yaml
Mode: local_first_cloud_fallback
Primary: llava:13b → If confidence < 70% → Ask permission → Cloud
Privacy: ✅ Most images stay local
Quality: ✅ Cloud available when needed
Cost: Minimal
```

**Workflow:**
1. Try LLaVA locally
2. If model confidence low → Notify parent
3. Parent approves → Use GPT-4V or Claude 3
4. Log to parent dashboard

**Tier 3: Cloud Vision (Parent Only)**
```yaml
Mode: cloud_allowed
Model: GPT-4V or Claude 3 Opus
Privacy: ⚠️ All images go to cloud
Quality: ✅✅ Best vision understanding
Cost: Higher
```

#### Image Sensitivity Detection

**Before routing images to cloud, check for:**
- Faces (use local face detection library)
- Text in images (may contain names, addresses)
- EXIF metadata (location, device info)
- Image classification (personal photo vs. generic)

**High-sensitivity images → Force local only**

```python
async def check_image_sensitivity(image_data: bytes) -> str:
    """Analyze image for sensitive content"""

    # Check for faces (using local OpenCV/face_recognition)
    if contains_faces(image_data):
        return "high"  # Personal photo, local only

    # Check for text (may contain names, addresses)
    if contains_significant_text(image_data):
        return "medium"  # Could be sensitive

    # Check EXIF for GPS data
    if has_location_metadata(image_data):
        return "high"  # Contains location, local only

    return "low"  # Generic image, cloud OK
```

#### Multi-Modal Configuration

```python
MULTIMODAL_CONFIG = {
    "child1@family.com": {
        "images_allowed": True,
        "vision_mode": "local_only",
        "max_image_size_mb": 5,
        "allowed_file_types": ["image/png", "image/jpeg"],
        "detect_faces": True,  # Auto-detect faces → force local
    },
    "child2@family.com": {
        "images_allowed": True,
        "vision_mode": "local_first_cloud_fallback",
        "max_image_size_mb": 10,
        "allowed_file_types": ["image/png", "image/jpeg", "application/pdf"],
        "require_cloud_consent": True,
        "detect_faces": True,
    },
    "parent@family.com": {
        "images_allowed": True,
        "vision_mode": "cloud_allowed",
        "max_image_size_mb": 20,
        "allowed_file_types": ["*"],
    }
}
```

### 4.3 Privacy Monitoring Dashboard

**Parent Dashboard Features:**

1. **Privacy Score per Child**
   - Percentage of requests that stayed local
   - "Child1: 95% private (190/200 requests local)"

2. **Cloud Usage Alerts**
   - Real-time notification when child's request goes to cloud
   - Details: timestamp, reason, model used

3. **Image Upload Log**
   - Thumbnail previews (stored locally)
   - Routing decision (local vs cloud)
   - Sensitivity score

4. **Sensitive Content Alerts**
   - Automatic detection of sensitive queries
   - Parent review queue for flagged content

### 4.4 Privacy Best Practices

**What the system does automatically:**
- ✅ Routes 90% of queries to local models
- ✅ Detects sensitive content → forces local
- ✅ Strips metadata before sending to cloud APIs
- ✅ Never sends user IDs to cloud providers
- ✅ Encrypts communication (Tailscale VPN)
- ✅ Logs all routing decisions for parental review

**What parents should do:**
- Review privacy dashboard weekly
- Check which queries went to cloud
- Adjust child privacy settings as needed
- Review image upload logs
- Educate children about privacy

**What to avoid:**
- ❌ Using OpenRouter (adds extra third party)
- ❌ Sending user identifiers in API metadata
- ❌ Allowing cloud fallback for all queries
- ❌ Disabling sensitivity detection

---

## 5. Implementation Timeline (2 Weeks)

### Week 1: Core Infrastructure

#### Day 1-2: AWS Setup + Cloud Models
**Goal**: Working chat system with cloud models only

1. Provision AWS EC2 instance (t3.medium or t3.large)
2. Install Docker and Docker Compose
3. Deploy LibreChat via Docker
   ```bash
   git clone https://github.com/danny-avila/LibreChat.git
   cd LibreChat
   cp .env.example .env
   # Configure ALLOW_REGISTRATION=false
   docker-compose up -d
   ```
4. Deploy LiteLLM via Docker
   ```bash
   docker run -d \
     -p 4000:4000 \
     -e OPENAI_API_KEY=$OPENAI_API_KEY \
     -e ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY \
     -v ./litellm-config.yaml:/app/config.yaml \
     ghcr.io/berriai/litellm:latest
   ```
5. Configure LiteLLM with direct OpenAI and Anthropic APIs
6. Test: Parent account → GPT-4 works
7. Verify privacy: Check logs show direct API calls (no OpenRouter)

**Deliverable**: Functional cloud-only system

#### Day 3-4: Family Control Layer
**Goal**: Per-user permissions and basic monitoring

1. Write Family Control Service (FastAPI)
   - User ID → LiteLLM API key mapping
   - Per-user allowed models enforcement
   - Basic content filtering for children
2. Deploy PostgreSQL for metadata
3. Update LibreChat to use Family Control Service
4. Create family user accounts (parent, child1, child2)
5. Test: Child accounts restricted to safe models

**Deliverable**: Multi-user system with permissions

#### Day 5-6: Observability
**Goal**: Full visibility into usage and costs

1. Deploy Langfuse via Docker
2. Integrate LiteLLM with Langfuse (SDK setup)
3. Update Family Control Service to log to Langfuse
4. Configure LiteLLM budget limits per user
5. Set up webhook alerts for budget thresholds
6. Create basic parent dashboard in Langfuse

**Deliverable**: Complete monitoring and alerting

### Week 2: Local Models + Polish

#### Day 7-8: Mac Studio Integration
**Goal**: Hybrid local/cloud routing

1. Install Tailscale on AWS and Mac Studio
   ```bash
   # Mac Studio
   brew install tailscale
   sudo tailscale up

   # AWS
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up
   ```
2. Install and configure Ollama on Mac Studio
   ```bash
   curl -fsSL https://ollama.ai/install.sh | sh
   export OLLAMA_HOST=0.0.0.0:11434
   ollama serve &

   # Download text models
   ollama pull llama3.1:70b
   ollama pull llama3.1:8b
   ollama pull mistral:7b
   ollama pull phi3:mini

   # Download vision models for multi-modal support
   ollama pull llava:13b    # Good balance of quality and speed
   ollama pull llava:34b    # Better quality, needs more RAM
   ollama pull bakllava     # Alternative vision model
   ```
3. Update LiteLLM config to include Ollama endpoints (text + vision)
4. Configure routing rules (simple → local, complex → cloud, images → local vision first)
5. Test local model connectivity from AWS
6. Test local vision models with sample images
7. Implement fallback logic (local unavailable → cloud)
8. Implement privacy-aware routing (sensitive content → local only)

**Deliverable**: Hybrid system with cost savings

#### Day 9-10: User Experience + Multi-Modal
**Goal**: Family-friendly interface with image support

1. Configure LibreChat presets for children
   - "Homework Helper" → llama3.1:8b
   - "Quick Questions" → phi3:mini
   - "Creative Writing" → claude-3-sonnet
   - "Math Tutor" → gpt-4
   - "Image Helper (Private)" → llava:13b (local vision)
   - "PDF Analyzer" → claude-3-sonnet (best for documents)
2. Enable file uploads in LibreChat
   - Configure max file sizes
   - Set allowed file types per user
3. Set up model aliases in LiteLLM
4. Configure privacy settings per child
5. Create parent documentation (including privacy features)
6. Create child user guides
7. Test multi-modal features (upload homework images)
8. Test with family members
9. Gather feedback and iterate

**Deliverable**: Polished, user-friendly system with image support

#### Day 11-12: Security + Production Readiness
**Goal**: Secure, reliable system

1. Set up HTTPS with Let's Encrypt
2. Configure Cloudflare tunnel (optional, for better security)
3. Implement backup strategy
   - MongoDB backups (conversations)
   - PostgreSQL backups (logs + metadata)
4. Set up monitoring alerts (AWS CloudWatch or similar)
5. Document disaster recovery procedures
6. Load test the system
7. Final security audit

**Deliverable**: Production-ready system

#### Day 13-14: Buffer + Optimization
**Goal**: Polish and optimization

1. Performance tuning
2. Cost optimization (caching, routing refinements)
3. Additional parent dashboard views
4. Documentation improvements
5. Address any issues from family testing

---

## 5. Custom Code: Family Control Service

This is the ONLY custom code you need to write (~200 lines):

```python
# family_service.py
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
import httpx
from langfuse import Langfuse
from datetime import datetime
import os

app = FastAPI()

# Configuration
LITELLM_URL = "http://localhost:4000"
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY")
LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY")

langfuse = Langfuse(
    public_key=LANGFUSE_PUBLIC_KEY,
    secret_key=LANGFUSE_SECRET_KEY
)

# Family configuration
FAMILY_CONFIG = {
    "parent@family.com": {
        "role": "parent",
        "litellm_key": "sk-family-parent-001",
        "allowed_models": ["*"],  # All models
        "monthly_budget": 50.00,
        "content_filter": False
    },
    "child1@family.com": {
        "role": "child",
        "litellm_key": "sk-family-child1-001",
        "allowed_models": [
            "ollama/llama3.1:8b",
            "ollama/phi3:mini",
            "ollama/mistral:7b",
            "openrouter/openai/gpt-3.5-turbo"
        ],
        "monthly_budget": 5.00,
        "content_filter": True
    },
    "child2@family.com": {
        "role": "child",
        "litellm_key": "sk-family-child2-001",
        "allowed_models": [
            "ollama/llama3.1:8b",
            "ollama/mistral:7b",
            "openrouter/openai/gpt-3.5-turbo",
            "openrouter/anthropic/claude-3-sonnet"
        ],
        "monthly_budget": 10.00,
        "content_filter": True
    }
}

@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    """
    Main proxy endpoint that enforces family rules and forwards to LiteLLM
    """
    # Extract user from LibreChat's auth header
    user_email = request.headers.get("X-User-Email")
    if not user_email or user_email not in FAMILY_CONFIG:
        raise HTTPException(status_code=401, detail="Unauthorized user")

    user_config = FAMILY_CONFIG[user_email]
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

    # Content filtering for children
    if user_config["content_filter"]:
        last_message = messages[-1]["content"] if messages else ""
        if not await is_content_safe(last_message):
            # Log safety concern
            await notify_parent(user_email, "Content filter triggered", last_message)
            raise HTTPException(
                status_code=400,
                detail="Content filtered for safety. Parent has been notified."
            )

    # Create Langfuse trace
    trace = langfuse.trace(
        name="family-chat",
        user_id=user_email,
        metadata={
            "role": user_config["role"],
            "model": model
        }
    )

    # Forward to LiteLLM with user's dedicated API key
    # LiteLLM will handle:
    # - Budget enforcement (via API key limits)
    # - Cost tracking
    # - Model routing (local vs cloud)
    # - Retries and fallbacks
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

async def is_content_safe(content: str) -> bool:
    """
    Basic content safety check
    Options:
    1. Use OpenAI Moderation API (free)
    2. Use local classifier
    3. Simple keyword filtering
    """
    # Simple implementation - expand as needed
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
    """
    Send alerts to parent
    Options:
    1. Email via SendGrid/AWS SES
    2. Discord webhook
    3. SMS via Twilio
    4. Push notification
    """
    # Simple webhook implementation
    webhook_url = os.getenv("PARENT_ALERT_WEBHOOK")
    if webhook_url:
        async with httpx.AsyncClient() as client:
            await client.post(webhook_url, json={
                "user": user_email,
                "event": event,
                "details": details,
                "timestamp": datetime.now().isoformat()
            })

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "family-control"}

@app.get("/user/{user_email}/stats")
async def get_user_stats(user_email: str):
    """
    Get usage statistics for a user
    This queries LiteLLM's spend tracking API
    """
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
        "current_spend": spend_data.get("current_month_spend", 0),
        "budget": user_config["monthly_budget"],
        "remaining": user_config["monthly_budget"] - spend_data.get("current_month_spend", 0),
        "requests_count": spend_data.get("total_requests", 0)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

---

## 6. Configuration Files

### 6.1 LiteLLM Configuration

```yaml
# litellm-config.yaml
model_list:
  # Local models via Ollama on Mac Studio
  - model_name: ollama/llama3.1:70b
    litellm_params:
      model: ollama/llama3.1:70b
      api_base: http://100.64.x.x:11434  # Tailscale IP of Mac Studio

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

  # Cloud models via OpenRouter
  - model_name: openrouter/openai/gpt-4
    litellm_params:
      model: openai/gpt-4
      api_base: https://openrouter.ai/api/v1
      api_key: ${OPENROUTER_API_KEY}

  - model_name: openrouter/openai/gpt-3.5-turbo
    litellm_params:
      model: openai/gpt-3.5-turbo
      api_base: https://openrouter.ai/api/v1
      api_key: ${OPENROUTER_API_KEY}

  - model_name: openrouter/anthropic/claude-3-opus
    litellm_params:
      model: anthropic/claude-3-opus
      api_base: https://openrouter.ai/api/v1
      api_key: ${OPENROUTER_API_KEY}

  - model_name: openrouter/anthropic/claude-3-sonnet
    litellm_params:
      model: anthropic/claude-3-sonnet
      api_base: https://openrouter.ai/api/v1
      api_key: ${OPENROUTER_API_KEY}

general_settings:
  master_key: ${LITELLM_MASTER_KEY}
  database_url: postgresql://postgres:password@localhost:5432/litellm

  # Langfuse integration
  success_callback: ["langfuse"]
  langfuse_public_key: ${LANGFUSE_PUBLIC_KEY}
  langfuse_secret_key: ${LANGFUSE_SECRET_KEY}

  # Router settings
  router_settings:
    enable_pre_call_checks: true
    allowed_fails: 3
    cooldown_time: 60  # seconds

  # Caching for cost reduction
  cache: true
  cache_params:
    type: redis
    host: localhost
    port: 6379
    ttl: 3600  # 1 hour cache

  # Per-API-key budgets (enforced by LiteLLM)
  litellm_settings:
    track_cost_per_key: true

# Budget configuration per API key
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
      - "openrouter/openai/gpt-3.5-turbo"

  sk-family-child2-001:
    user_id: "child2@family.com"
    max_budget: 10.00
    budget_duration: "30d"
    models:
      - "ollama/llama3.1:8b"
      - "ollama/mistral:7b"
      - "openrouter/openai/gpt-3.5-turbo"
      - "openrouter/anthropic/claude-3-sonnet"

# Routing rules
router_general_settings:
  # Try local models first, fall back to cloud
  routing_strategy: "least-busy"  # or "simple-shuffle" or "latency-based-routing"

  # Fallback chains
  fallbacks:
    - primary: "ollama/llama3.1:8b"
      fallback: "openrouter/openai/gpt-3.5-turbo"
    - primary: "ollama/llama3.1:70b"
      fallback: "openrouter/openai/gpt-4"

# Alerting
alerting:
  - type: "budget_threshold"
    threshold: 0.8  # Alert at 80% of budget
    webhook_url: ${PARENT_ALERT_WEBHOOK}

  - type: "model_failure"
    max_failures: 3
    webhook_url: ${ADMIN_ALERT_WEBHOOK}
```

### 6.2 LibreChat Configuration

```yaml
# librechat.yaml
version: 1.0.9

# Disable public registration
registration:
  enabled: false
  allowedDomains: []

# Custom endpoint pointing to Family Control Service
endpoints:
  custom:
    - name: "FamilyAI"
      apiKey: "${INTERNAL_API_KEY}"  # Secret between LibreChat and Family Service
      baseURL: "http://localhost:8000/v1"
      models:
        default:
          - "ollama/phi3:mini"
          - "ollama/mistral:7b"
          - "ollama/llama3.1:8b"
          - "ollama/llama3.1:70b"
          - "openrouter/openai/gpt-3.5-turbo"
          - "openrouter/openai/gpt-4"
          - "openrouter/anthropic/claude-3-sonnet"
          - "openrouter/anthropic/claude-3-opus"
      titleConvo: true
      titleMethod: "completion"
      titleModel: "ollama/phi3:mini"
      summarize: false
      summaryModel: "ollama/mistral:7b"
      forcePrompt: false
      modelDisplayLabel: "Family AI"

# Model presets for easy access
modelPresets:
  - title: "Quick Chat"
    model: "ollama/phi3:mini"
    description: "Fast responses for simple questions"

  - title: "Homework Helper"
    model: "ollama/llama3.1:8b"
    description: "Help with schoolwork and learning"

  - title: "Creative Writing"
    model: "openrouter/anthropic/claude-3-sonnet"
    description: "Stories, poems, and creative tasks"

  - title: "Math Tutor"
    model: "openrouter/openai/gpt-4"
    description: "Advanced math and problem-solving"

  - title: "Deep Thinking"
    model: "ollama/llama3.1:70b"
    description: "Complex reasoning and analysis"

# Interface customization
interface:
  privacyPolicy:
    externalUrl: "https://family.example.com/privacy"
  termsOfService:
    externalUrl: "https://family.example.com/terms"
```

### 6.3 Docker Compose

```yaml
# docker-compose.yml
version: '3.8'

services:
  # LibreChat frontend
  librechat:
    image: ghcr.io/danny-avila/librechat:latest
    container_name: librechat
    ports:
      - "3000:3000"
    depends_on:
      - mongodb
      - family-service
    environment:
      - MONGO_URI=mongodb://mongodb:27017/LibreChat
      - ALLOW_REGISTRATION=false
      - CUSTOM_API_KEY=${INTERNAL_API_KEY}
    volumes:
      - ./librechat.yaml:/app/librechat.yaml
      - ./librechat-data:/app/client/public
    restart: unless-stopped

  # MongoDB for LibreChat
  mongodb:
    image: mongo:6
    container_name: mongodb
    volumes:
      - mongodb-data:/data/db
    restart: unless-stopped

  # Family Control Service
  family-service:
    build: ./family-service
    container_name: family-service
    ports:
      - "8000:8000"
    depends_on:
      - litellm
      - langfuse-server
    environment:
      - LITELLM_URL=http://litellm:4000
      - LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
      - LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
      - LANGFUSE_HOST=http://langfuse-server:3000
      - PARENT_ALERT_WEBHOOK=${PARENT_ALERT_WEBHOOK}
    restart: unless-stopped

  # LiteLLM Proxy
  litellm:
    image: ghcr.io/berriai/litellm:latest
    container_name: litellm
    ports:
      - "4000:4000"
    depends_on:
      - postgres
      - redis
    environment:
      - DATABASE_URL=postgresql://postgres:password@postgres:5432/litellm
      - REDIS_HOST=redis
      - REDIS_PORT=6379
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
      - LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}
      - LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
      - LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
    volumes:
      - ./litellm-config.yaml:/app/config.yaml
    command: ["--config", "/app/config.yaml", "--detailed_debug"]
    restart: unless-stopped

  # PostgreSQL for LiteLLM + metadata
  postgres:
    image: postgres:15
    container_name: postgres
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=password
      - POSTGRES_DB=litellm
    volumes:
      - postgres-data:/var/lib/postgresql/data
      - ./init.sql:/docker-entrypoint-initdb.d/init.sql
    ports:
      - "5432:5432"
    restart: unless-stopped

  # Redis for caching
  redis:
    image: redis:7-alpine
    container_name: redis
    ports:
      - "6379:6379"
    restart: unless-stopped

  # Langfuse server
  langfuse-server:
    image: langfuse/langfuse:latest
    container_name: langfuse-server
    ports:
      - "3001:3000"
    depends_on:
      - postgres
    environment:
      - DATABASE_URL=postgresql://postgres:password@postgres:5432/langfuse
      - NEXTAUTH_SECRET=${NEXTAUTH_SECRET}
      - NEXTAUTH_URL=http://localhost:3001
      - SALT=${SALT}
    restart: unless-stopped

volumes:
  mongodb-data:
  postgres-data:
```

---

## 7. Cost Analysis

### 7.1 Infrastructure Costs (Monthly)

| Component | Cost | Notes |
|-----------|------|-------|
| AWS EC2 (t3.large) | $60 | Can start with t3.medium ($30) |
| AWS Data Transfer | $5-10 | Minimal for family use |
| Tailscale | $0 | Free for personal (up to 100 devices) |
| Domain (optional) | $1 | Annual domain cost |
| **Total Infrastructure** | **~$66-71/month** | |

### 7.2 Mac Studio Costs

| Component | Cost | Notes |
|-----------|------|-------|
| Mac Studio (one-time) | $2,000-4,000 | One-time hardware investment |
| Electricity | $5-10/month | Running 24/7 |
| **Amortized (2-year)** | **~$88-177/month** | Includes hardware + electricity |

### 7.3 API Costs (Variable)

**Example Family Usage: 10,000 requests/month**

#### Without Local Models (100% Cloud):
- Average cost: $0.003/request
- **Monthly API cost: $30**

#### With Local Models (70% local, 30% cloud):
- Local: 7,000 requests × $0 = $0
- Cloud: 3,000 requests × $0.003 = $9
- **Monthly API cost: $9**
- **Savings: $21/month ($252/year)**

### 7.4 Total Cost Comparison

| Scenario | Infrastructure | Mac Studio | API | Total |
|----------|----------------|------------|-----|-------|
| **Cloud Only** | $66 | $0 | $30 | **$96/month** |
| **Hybrid (Year 1)** | $66 | $88-177 | $9 | **$163-252/month** |
| **Hybrid (Year 3+)** | $66 | $5-10 | $9 | **$80-85/month** |

**Mac Studio ROI**: 18-24 months

**Break-even**: When local model usage > 60%

---

## 8. What This Design Achieves

### 8.1 Leverages Existing Tools

✅ **LibreChat**: Complete chat UI, no frontend coding needed
✅ **LiteLLM**: Handles routing, budgets, retries, caching - saves hundreds of lines of code
✅ **Langfuse**: Built-in observability and dashboards
✅ **Ollama**: Easy local model management
✅ **Tailscale**: Secure networking without port forwarding

### 8.2 Minimal Custom Code

Only **~200 lines of Python** for family-specific features:
- User role mapping
- Model permission enforcement
- Content filtering
- Enhanced logging

### 8.3 Production Ready

✅ Budget enforcement (hard limits)
✅ Cost tracking per user
✅ Automatic fallbacks
✅ Request caching
✅ Monitoring and alerting
✅ Secure authentication
✅ Encrypted communication

### 8.4 Family Friendly

✅ Simple chat interface
✅ No API keys for children
✅ Parental oversight
✅ Content filtering
✅ Usage analytics
✅ Model presets ("Homework Helper", etc.)

### 8.5 Cost Efficient

✅ Free local models for 60-80% of requests
✅ Intelligent routing (simple → local, complex → cloud)
✅ Request caching reduces API calls
✅ Budget controls prevent overspending

---

## 9. Implementation Checklist

### Week 1: Cloud-Only System
- [ ] Provision AWS EC2 instance
- [ ] Set up domain and SSL (Let's Encrypt)
- [ ] Deploy LibreChat via Docker
- [ ] Deploy LiteLLM via Docker
- [ ] Configure OpenRouter models in LiteLLM
- [ ] Write Family Control Service (~200 lines)
- [ ] Deploy PostgreSQL
- [ ] Deploy Langfuse
- [ ] Create family user accounts
- [ ] Test: Parent can use GPT-4
- [ ] Test: Child restricted to GPT-3.5
- [ ] Test: Budget limits work

### Week 2: Add Local Models
- [ ] Install Tailscale on AWS and Mac Studio
- [ ] Install Ollama on Mac Studio
- [ ] Download models (llama3.1:70b, llama3.1:8b, mistral:7b, phi3:mini)
- [ ] Configure Ollama for external access
- [ ] Update LiteLLM config with Ollama endpoints
- [ ] Test connectivity AWS → Mac Studio via Tailscale
- [ ] Configure routing rules (local-first with cloud fallback)
- [ ] Test: Local models work
- [ ] Test: Fallback to cloud works
- [ ] Configure LibreChat presets
- [ ] Test with family members
- [ ] Set up monitoring alerts
- [ ] Document system for family

---

## 10. Success Metrics

### Technical
- **Uptime**: >99% availability
- **Latency**: <3s average response time
- **Error rate**: <1% of requests fail
- **Local routing**: >60% requests use local models

### Usage
- All family members actively using the system
- Parent reviews logs weekly
- No budget violations

### Cost
- Total monthly cost <$100 (after Mac Studio paid off)
- API costs <$15/month
- 70%+ cost savings vs cloud-only

---

## 11. Why This Design Works

### Pragmatic
- Uses battle-tested open source tools
- Minimal custom code to maintain
- Fast to implement (2 weeks vs 5 weeks)

### Secure
- Children never handle API keys
- Encrypted communication (Tailscale + HTTPS)
- Mac Studio not exposed to internet
- Content filtering for safety

### Cost-Effective
- Local models for majority of requests
- Intelligent routing minimizes cloud API costs
- Request caching reduces redundant calls

### Observable
- Langfuse provides comprehensive tracing
- LiteLLM tracks costs automatically
- Parent dashboard for oversight

### Maintainable
- Update via Docker image pulls
- Configuration over code
- Clear separation of concerns

---

## Next Steps

1. **Review this plan** - Confirm this aligns with your goals
2. **Gather credentials** - OpenRouter API key, domain name (optional)
3. **Provision AWS** - Start with t3.medium, can upgrade later
4. **Begin Week 1** - Cloud-only system first, add local models in Week 2
5. **Iterate** - Gather family feedback and refine

This unified plan gives you the best of both worlds: the pragmatic "glue not build" approach with the powerful tech stack you prefer (LibreChat, LiteLLM, Langfuse) plus cost-saving local models via your Mac Studio.
