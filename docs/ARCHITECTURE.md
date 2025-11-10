# Enclave AI - Architecture Documentation

## System Overview

Enclave AI is a Signal-based AI assistant system with a privacy-first, modular architecture. The system routes AI requests through multiple layers of control, ensuring user privacy, cost management, and observability while providing seamless access to both local and cloud AI models.

---

## Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────┐
│                        USER DEVICE (Mobile)                        │
│                                                                    │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  Signal Messenger App                                         │ │
│  │  - End-to-end encrypted messaging                             │ │
│  │  - Send messages to bot number                                │ │
│  │  - Receive AI responses                                       │ │
│  └───────────────────────────────────────────────────────────────┘ │
└──────────────────────────────┬─────────────────────────────────────┘
                               │
                               │ HTTPS (Signal Protocol)
                               │ End-to-End Encrypted
                               │
┌──────────────────────────────▼──────────────────────────────────────┐
│                   EXTERNAL: Signal Servers                          │
│                   (Signal Infrastructure)                           │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ WebSocket Connection
                               │
┌──────────────────────────────▼────────────────────────────────────┐
│                    LAYER 1: Signal Bridge Service                 │
│                    (Docker containers on your server)             │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │  signal-cli-rest-api Container                              │  │
│  │  - Receives messages via webhook from Signal                │  │
│  │  - Sends messages via REST API                              │  │
│  │  - Maintains Signal protocol session                        │  │
│  │  - Port: 8080 (internal)                                    │  │
│  └────────────────────┬────────────────────────────────────────┘  │
│                       │                                           │
│                       │ HTTP                                      │
│                       │                                           │
│  ┌────────────────────▼────────────────────────────────────────┐  │
│  │  Signal Adapter Service (FastAPI)                           │  │
│  │  - Password-based UUID registration                         │  │
│  │  - WebSocket message reception                              │  │
│  │  - Command parsing (/help, /models, /clear, /usage, etc.)   │  │
│  │  - Session & context management (Redis)                     │  │
│  │  - Rate limiting & quota enforcement                        │  │
│  │  - Message queuing & async handling                         │  │
│  │  - Port: 7100 (host) → 7000 (container)                     │  │
│  └────────────────────┬────────────────────────────────────────┘  │
└───────────────────────┼───────────────────────────────────────────┘
                        │
                        │ HTTP POST /v1/chat/completions
                        │ Header: X-User-Email
                        │
┌───────────────────────▼────────────────────────────────────────────┐
│                 LAYER 2: Admin Control Service                     │
│                 (FastAPI microservice)                             │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  User Authorization                                          │  │
│  │  - Lookup user from ORGANIZATION_CONFIG                      │  │
│  │  - Verify Signal UUID → user email mapping (Redis)           │  │
│  │  - Check role (admin/standard/restricted)                    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Privacy Enforcement                                         │  │
│  │  - Apply privacy mode (strict/balanced/flexible)             │  │
│  │  - Sensitivity detection (PII, secrets, etc.)                │  │
│  │  - Route to local vs. cloud based on content                 │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Model Whitelist & Routing                                   │  │
│  │  - Validate requested model against user's allowed_models    │  │
│  │  - Select appropriate model based on task/privacy            │  │
│  │  - Forward to LiteLLM with user's API key                    │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Langfuse Integration                                        │  │
│  │  - Create trace for each request                             │  │
│  │  - Log metadata (user, model, privacy_mode, source=signal)   │  │
│  │  - Track tokens, cost, latency                               │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  Port: 8000 (internal)                                             │
└───────────────────────┬────────────────────────────────────────────┘
                        │
                        │ HTTP POST /chat/completions
                        │ Header: Authorization (user's LiteLLM key)
                        │
┌───────────────────────▼────────────────────────────────────────────┐
│                   LAYER 3: LiteLLM Proxy                           │
│                   (Unified LLM gateway)                            │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Multi-Provider Routing                                      │  │
│  │  - Normalizes requests to OpenAI-compatible format           │  │
│  │  - Routes to appropriate provider (Ollama, Bedrock, etc.)    │  │
│  │  - Handles retries and failover                              │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Cost Tracking & Budget Enforcement                          │  │
│  │  - Per-user API keys track usage                             │  │
│  │  - Token counting for all models                             │  │
│  │  - Monthly budget limits (returns 429 if exceeded)           │  │
│  │  - Cost calculation per request                              │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Caching & Performance                                       │  │
│  │  - Redis-backed response caching                             │  │
│  │  - Reduces redundant API calls                               │  │
│  │  - Improves response latency                                 │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  Port: 4000 (internal)                                             │
└────────┬────────────────────────────┬──────────────────────────────┘
         │                            │
         │                            │
         ▼                            ▼
┌─────────────────────┐   ┌───────────────────────────────────────┐
│  LAYER 4A:          │   │  LAYER 4B:                            │
│  Local Models       │   │  Cloud Models                         │
│  (First-Party)      │   │  (Second/Third-Party)                 │
│                     │   │                                       │
│  ┌───────────────┐  │   │  ┌──────────────────────────────────┐ │
│  │ Ollama Server │  │   │  │ AWS Bedrock (Second-Party)       │ │
│  │ Port: 11434   │  │   │  │ - Claude 3.5 Sonnet              │ │
│  │               │  │   │  │ - Llama 3.1 (Bedrock edition)    │ │
│  │ Models:       │  │   │  │ - Data in YOUR AWS VPC           │ │
│  │ • llama3.1:70b│  │   │  └──────────────────────────────────┘ │
│  │ • llama3.1:8b │  │   │                                       │
│  │ • mistral:7b  │  │   │  ┌──────────────────────────────────┐ │
│  │ • phi3:mini   │  │   │  │ Azure OpenAI (Second-Party)      │ │
│  │ • llava:13b   │  │   │  │ - GPT-4, GPT-4 Turbo             │ │
│  └───────────────┘  │   │  │ - Data in YOUR Azure tenant      │ │
│                     │   │  └──────────────────────────────────┘ │
│  Privacy: ⭐⭐⭐    │   │                                       │
│  Cost: $            │   │  ┌──────────────────────────────────┐ │
│  Speed: Fast        │   │  │ Direct APIs (Third-Party)        │ │
│  90% of requests    │   │  │ - OpenAI API                     │ │
└─────────────────────┘   │  │ - Anthropic API (Claude)         │ │
                          │  │ - Google AI (Gemini)             │ │
                          │  │ - Data with provider             │ │
                          │  └──────────────────────────────────┘ │
                          │                                       │
                          │  Privacy: ⭐⭐ or ⭐                  │
                          │  Cost: $$-$$$                         │
                          │  Speed: Variable                      │
                          │  10% of requests                      │
                          └───────────────────────────────────────┘

┌───────────────────────────────────────────────────────────────────┐
│                   SUPPORTING SERVICES                             │
│                                                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐   │
│  │ PostgreSQL   │  │ Redis        │  │ Langfuse Server        │   │
│  │              │  │              │  │                        │   │
│  │ - User config│  │ - Context    │  │ - Traces/logs          │   │
│  │ - LiteLLM    │  │ - Rate limits│  │ - Analytics dashboard  │   │
│  │   logs       │  │ - Caching    │  │ - Cost tracking        │   │
│  │ Port: 5432   │  │ Port: 6379   │  │ Port: 3001             │   │
│  └──────────────┘  └──────────────┘  └────────────────────────┘   │
└───────────────────────────────────────────────────────────────────┘
```

---

## Component Details

### Layer 1: Signal Bridge Service

#### signal-cli-rest-api
**Purpose:** Handle Signal protocol communication

**Technology:** Docker container running bbernhard/signal-cli-rest-api

**Responsibilities:**
- Maintain connection to Signal servers
- Receive incoming messages via webhook
- Send outgoing messages via REST API
- Manage Signal account session and encryption keys

**Configuration:**
```yaml
signal-cli-rest-api:
  image: bbernhard/signal-cli-rest-api:latest
  environment:
    - MODE=json-rpc
  volumes:
    - signal-data:/home/.local/share/signal-cli
  ports:
    - "8080:8080"
```

**API Endpoints:**
- `POST /v1/send` - Send message
- `POST /v1/receive` - Receive messages (webhook)
- `GET /v1/about` - Account info

#### Signal Adapter Service
**Purpose:** Application logic for Signal bot

**Technology:** FastAPI (Python)

**Responsibilities:**
- **WebSocket Connection:** Real-time message reception from Signal CLI
- **User Registration:** Password-based UUID→email mapping (stored in Redis)
- **Authentication:** Validate Signal UUIDs against registered users
- **Message Threading:** Add quote parameters for proper conversation threading
- **Contact Management:** Auto-add users as contacts during registration
- **Command Parsing:** Interpret user commands (`/help`, `/models`, `/clear`, etc.)
- **Context Management:** Store and retrieve conversation history (Redis)
- **Rate Limiting:** Enforce per-user message limits
- **Request Formatting:** Convert Signal messages to LLM API format
- **Response Handling:** Format LLM responses for Signal (chunk if too long)
- **Error Handling:** User-friendly error messages

**Key Functions:**
```python
async def handle_signal_message(message: SignalMessage):
    # 1. Authenticate user (phone → email mapping)
    user = authenticate_phone_number(message.from_phone)

    # 2. Check rate limits
    check_rate_limit(user.id)

    # 3. Parse command or treat as prompt
    if message.text.startswith('/'):
        response = handle_command(message.text, user)
    else:
        # 4. Get conversation context
        context = get_conversation_context(user.id)

        # 5. Call Admin Service
        response = await call_admin_service(
            user_email=user.email,
            messages=context + [{"role": "user", "content": message.text}]
        )

        # 6. Update context
        save_conversation_context(user.id, response)

    # 7. Send response via Signal
    await send_signal_message(message.from_phone, response)
```

**Configuration:**
```python
# Environment variables
SIGNAL_CLI_REST_API_URL = "http://signal-cli-rest-api:8080"
SIGNAL_PHONE_NUMBER = "+1234567890"  # Bot's Signal number
REDIS_HOST = "redis"
ADMIN_SERVICE_URL = "http://admin-service:8000"

# User authentication (Password-based registration)
ORGANIZATION_CONFIG = {
    "alice@org.com": {
        "registration_password": "mountain-river-2024",
        "password_used": False,  # Marks if password has been used
        "role": "admin",
        # ... other config
    }
}
```

**Data Storage (Redis):**
```
# Conversation context
Key: signal:{user_id}:context
Value: {
    "model": "llama3.1:70b",
    "messages": [
        {"role": "user", "content": "...", "timestamp": "..."},
        {"role": "assistant", "content": "...", "timestamp": "..."}
    ]
}
TTL: 2 hours

# Rate limiting
Key: signal:{user_id}:ratelimit:hour
Value: 15  # Message count
TTL: 1 hour

Key: signal:{user_id}:ratelimit:day
Value: 145  # Message count
TTL: 24 hours
```

---

### Layer 2: Admin Control Service

**Purpose:** Business logic and policy enforcement

**Technology:** FastAPI (Python), ~300 lines of code

**Responsibilities:**
- User authorization and role checking
- Privacy mode enforcement
- Model whitelist validation
- Content sensitivity detection
- Logging and observability (Langfuse)
- Forwarding requests to LiteLLM

**Configuration (ORGANIZATION_CONFIG):**
```python
ORGANIZATION_CONFIG = {
    "alice@org.com": {
        "role": "admin",  # admin, standard, restricted
        "litellm_key": "sk-org-alice-001",  # Per-user LiteLLM API key
        "allowed_models": [
            "ollama/llama3.1:70b",
            "ollama/llama3.1:8b",
            "bedrock/claude-3-5-sonnet",
            "gpt-4"
        ],
        "monthly_budget": 100.00,  # USD
        "privacy_mode": "balanced",  # strict, balanced, flexible
        "cloud_allowed": True,
        "signal_enabled": True,
        "registration_password": "ocean-breeze-2024",
        "password_used": False,
        "signal_rate_limits": {
            "messages_per_hour": 20,
            "messages_per_day": 200
        }
    },

    "bob@org.com": {
        "role": "standard",
        "litellm_key": "sk-org-bob-002",
        "allowed_models": [
            "ollama/llama3.1:8b",  # Only local, only smaller model
        ],
        "monthly_budget": 0.00,  # Free only
        "privacy_mode": "strict",  # Must stay local
        "cloud_allowed": False,
        "signal_enabled": True,
        "registration_password": "forest-trail-2024",
        "password_used": False,
        "signal_rate_limits": {
            "messages_per_hour": 10,
            "messages_per_day": 100
        }
    }
}
```

**Privacy Modes:**
- **strict:** All requests must use local models, cloud APIs blocked
- **balanced:** Sensitive content stays local, routine queries can use cloud
- **flexible:** User can choose any allowed model (subject to whitelist)

**Request Flow:**
```python
@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    # 1. Extract user from header
    user_email = request.headers.get("X-User-Email")
    user_config = ORGANIZATION_CONFIG[user_email]

    # 2. Validate model
    requested_model = request.json()["model"]
    if requested_model not in user_config["allowed_models"]:
        raise HTTPException(403, "Model not allowed")

    # 3. Create Langfuse trace
    trace = langfuse.trace(
        user_id=user_email,
        metadata={
            "source": "signal",
            "model": requested_model,
            "privacy_mode": user_config["privacy_mode"]
        }
    )

    # 4. Forward to LiteLLM
    response = await forward_to_litellm(
        request.json(),
        api_key=user_config["litellm_key"]
    )

    # 5. Log to Langfuse
    trace.generation(
        model=requested_model,
        input=request.json()["messages"],
        output=response["choices"][0]["message"],
        usage=response["usage"]
    )

    return response
```

---

### Layer 3: LiteLLM Proxy

**Purpose:** Unified interface to 100+ LLM providers

**Technology:** LiteLLM (open-source proxy)

**Responsibilities:**
- Normalize requests to OpenAI-compatible format
- Route to appropriate provider based on model name
- Track token usage and calculate costs
- Enforce budget limits (per-user API keys)
- Cache responses (Redis)
- Handle provider-specific quirks and retries

**Configuration (litellm-config.yaml):**
```yaml
model_list:
  # Local models (Ollama)
  - model_name: ollama/llama3.1:70b
    litellm_params:
      model: ollama/llama3.1:70b
      api_base: http://host.docker.internal:11434

  - model_name: ollama/llama3.1:8b
    litellm_params:
      model: ollama/llama3.1:8b
      api_base: http://host.docker.internal:11434

  # AWS Bedrock (second-party)
  - model_name: bedrock/claude-3-5-sonnet
    litellm_params:
      model: bedrock/anthropic.claude-3-5-sonnet-20240620-v1:0
      aws_region_name: us-east-1

  # Direct APIs (third-party)
  - model_name: gpt-4
    litellm_params:
      model: gpt-4
      api_key: ${OPENAI_API_KEY}

  - model_name: claude-3-sonnet-20240229
    litellm_params:
      model: claude-3-sonnet-20240229
      api_key: ${ANTHROPIC_API_KEY}

# Budget enforcement
litellm_settings:
  max_budget: 10000  # Global max
  budget_duration: 30d

  # Per-key budgets (set via Admin Service user config)
  # Each user has their own API key with budget limit
```

**Cost Tracking:**
- Token counting for all models (input + output)
- Cost calculation based on provider pricing
- Per-user spend tracking in PostgreSQL
- Budget enforcement: returns 429 if user exceeds monthly limit

---

### Layer 4: LLM Providers

#### Layer 4A: Local Models (Ollama)

**Purpose:** Privacy-first, cost-free AI processing

**Technology:** Ollama server (runs on your hardware)

**Models Available:**
- **llama3.1:70b** - 70 billion parameters, best quality
- **llama3.1:8b** - 8 billion parameters, fast and capable
- **mistral:7b** - 7 billion parameters, efficient
- **phi3:mini** - Small model for simple queries
- **llava:13b** - Vision model (for future image support)

**Hardware Requirements:**
- **70B model:** 48GB+ RAM (Mac Studio, high-end workstation)
- **8B model:** 8GB+ RAM (most modern computers)
- **GPU:** Optional but recommended (NVIDIA, Apple Silicon)

**Privacy Level:** ⭐⭐⭐ (Perfect)
- Data never leaves your network
- No internet connection required for inference
- Complete control over model and data

**Cost:** FREE (just electricity)

#### Layer 4B: Cloud Models

**Second-Party (Privacy-Enhanced Cloud):**

**AWS Bedrock:**
- Models: Claude 3.5 Sonnet, Llama 3.1
- Data location: YOUR AWS VPC
- Privacy: Data never shared with Anthropic/Meta
- Cost: ~$0.003-0.015 per 1K tokens

**Azure OpenAI:**
- Models: GPT-4, GPT-4 Turbo
- Data location: YOUR Azure tenant
- Privacy: Data not used for training
- Cost: ~$0.03-0.06 per 1K tokens

**Third-Party (Direct APIs):**
- OpenAI API, Anthropic API, Google AI
- Data sent to provider (not used for training with Enterprise agreements)
- Latest models and features
- Cost: Variable by provider

---

### Supporting Services

#### PostgreSQL
**Purpose:** Persistent data storage

**Stores:**
- LiteLLM usage logs (tokens, cost, model)
- Langfuse traces and analytics
- Future: User configuration (migration from Python dict)

**Schema (relevant tables):**
```sql
-- LiteLLM spend tracking
CREATE TABLE litellm_spendlogs (
    request_id TEXT,
    api_key TEXT,
    model TEXT,
    prompt_tokens INT,
    completion_tokens INT,
    cost DECIMAL(10,6),
    created_at TIMESTAMP
);

-- Langfuse traces
CREATE TABLE traces (
    id UUID PRIMARY KEY,
    user_id TEXT,
    model TEXT,
    input JSONB,
    output JSONB,
    metadata JSONB,
    created_at TIMESTAMP
);
```

#### Redis
**Purpose:** Fast in-memory storage

**Used By:**
- Signal Adapter: Conversation context, rate limiting
- LiteLLM: Response caching

**Data:**
```
# Context (TTL: 2 hours)
signal:{user_id}:context → JSON (conversation history)

# Rate limits (TTL: 1 hour or 24 hours)
signal:{user_id}:ratelimit:hour → Integer (count)
signal:{user_id}:ratelimit:day → Integer (count)

# LiteLLM cache (TTL: variable)
litellm:cache:{hash} → JSON (cached response)
```

#### Langfuse
**Purpose:** LLM observability and analytics

**Features:**
- Request/response logging
- Cost tracking and attribution
- User analytics (usage patterns, model preferences)
- Privacy metrics (% local vs. cloud)
- Performance metrics (latency, errors)

**Traces:**
Each Signal message creates a trace:
```json
{
  "trace_id": "uuid",
  "user_id": "alice@org.com",
  "name": "signal-chat",
  "metadata": {
    "source": "signal",
    "phone_hash": "abc123",
    "privacy_mode": "balanced"
  },
  "generations": [
    {
      "model": "llama3.1:70b",
      "input": [{"role": "user", "content": "What is..."}],
      "output": {"role": "assistant", "content": "..."},
      "usage": {"input": 15, "output": 120},
      "cost": 0.00,
      "latency_ms": 2500
    }
  ]
}
```

---

## Data Flow Examples

### Example 1: Simple Query (Local Model)

```
1. User sends Signal message:
   "What's the capital of France?"

2. Signal servers → signal-cli-rest-api (webhook)

3. signal-cli-rest-api → Signal Adapter
   POST /webhook {from: "+19876543210", text: "What's..."}

4. Signal Adapter:
   - Authenticate: phone "+19876543210" → user "alice@org.com"
   - Check rate limit: 15/20 messages this hour ✓
   - Not a command, treat as prompt
   - Get context from Redis: [] (no prior messages)
   - Build request

5. Signal Adapter → Admin Service:
   POST /v1/chat/completions
   Header: X-User-Email: alice@org.com
   Body: {
     "model": "ollama/llama3.1:70b",
     "messages": [{"role": "user", "content": "What's..."}]
   }

6. Admin Service:
   - Lookup user config
   - Check model "ollama/llama3.1:70b" in allowed_models ✓
   - Privacy mode "balanced" allows local ✓
   - Create Langfuse trace
   - Forward to LiteLLM

7. Admin Service → LiteLLM:
   POST /chat/completions
   Header: Authorization: Bearer sk-org-alice-001
   Body: {same as above}

8. LiteLLM:
   - Route "ollama/llama3.1:70b" → Ollama server
   - Check budget: $2.50/$100.00 ✓
   - Forward request

9. LiteLLM → Ollama:
   POST http://host.docker.internal:11434/api/chat
   Body: {model: "llama3.1:70b", messages: [...]}

10. Ollama:
    - Load model into memory (if not already loaded)
    - Run inference on local hardware
    - Generate response: "The capital of France is Paris."

11. Ollama → LiteLLM → Admin Service → Signal Adapter
    Response: {
      "choices": [{
        "message": {"role": "assistant", "content": "The capital..."}
      }],
      "usage": {"prompt_tokens": 15, "completion_tokens": 10}
    }

12. Signal Adapter:
    - Save to context (Redis)
    - Log to Langfuse (via Admin Service)
    - Format response

13. Signal Adapter → signal-cli-rest-api:
    POST /v1/send {
      "recipient": "+19876543210",
      "message": "The capital of France is Paris."
    }

14. signal-cli-rest-api → Signal servers → User's phone
    Message appears in Signal app

Total time: ~3 seconds
Cost: $0.00 (local model)
Privacy: ⭐⭐⭐ (never left your network)
```

### Example 2: Complex Query Requiring Cloud

```
1. User: "Analyze this legal contract and identify potential risks"
   [Sends long text]

2-5. [Same authentication and routing as Example 1]

6. Admin Service:
   - Privacy mode "balanced"
   - Content analysis: No PII detected
   - Task complexity: High → Suggests cloud model
   - User allowed_models includes "bedrock/claude-3-5-sonnet" ✓
   - Route to AWS Bedrock

7. Admin Service → LiteLLM:
   Body: {"model": "bedrock/claude-3-5-sonnet", ...}

8. LiteLLM → AWS Bedrock (in user's AWS account):
   - Uses AWS credentials from environment
   - Sends request to Bedrock API in us-east-1 region
   - Data stays in user's AWS VPC

9. Bedrock Claude 3.5 Sonnet:
   - Processes request in YOUR AWS infrastructure
   - Anthropic cannot access your data
   - Generates detailed analysis

10-14. [Same response path as Example 1]

Total time: ~5-8 seconds
Cost: ~$0.30 (input: ~5K tokens, output: ~2K tokens)
Privacy: ⭐⭐ (in your cloud, but processed by AWS Bedrock)
```

### Example 3: Command Handling

```
1. User: "/usage"

2-3. [Same Signal message delivery]

4. Signal Adapter:
   - Authenticate user
   - Detect command: "/usage"
   - Route to command handler (doesn't call Admin Service)

5. Signal Adapter queries local data:
   - Redis: Rate limit counters → 145 messages today
   - Call Admin Service stats endpoint:
     GET /user/alice@org.com/stats

6. Admin Service:
   - Query LiteLLM spend API
   - Return: {current_spend: 2.34, budget: 100.00, requests: 145}

7. Signal Adapter formats response:
   "Your usage this month:
   • Messages: 145/200 (daily limit)
   • Cost: $2.34/$100.00
   • Local: 92% | Cloud: 8%
   • Privacy score: 🟢 96% private"

8-9. Send via Signal

Total time: ~1 second
Cost: $0.00 (no LLM call)
```

---

## Security Architecture

### Authentication & Authorization

**Password-Based UUID Registration**

Signal messages only provide UUIDs, not phone numbers, for privacy. We use one-time passwords for secure registration.

```python
# In ORGANIZATION_CONFIG
"alice@org.com": {
    "registration_password": "ocean-breeze-2024",
    "password_used": False  # Prevents password reuse
}

# Registration flow (first-time user)
uuid = message.source_uuid  # "e354b16a-f19b-4702-9caf-05b97fee38e3"

# Check if UUID is already registered
user_email = redis.get(f"signal:uuid_to_email:{uuid}")
if not user_email:
    # New user - request password
    await send_message(uuid, "Welcome! Please send your registration password.")
    return

# When user sends password
if message.text in [cfg["registration_password"] for cfg in ORGANIZATION_CONFIG.values()]:
    # Find matching user
    for email, config in ORGANIZATION_CONFIG.items():
        if config.get("registration_password") == message.text and not config.get("password_used"):
            # Register UUID → email mapping
            redis.set(f"signal:uuid_to_email:{uuid}", email)
            config["password_used"] = True

            # Add as Signal contact
            await add_signal_contact(uuid, email.split("@")[0])

            await send_message(uuid, f"✅ Successfully registered! Welcome, {email}!")
            break
```

**Phase 2: API Key Authentication**
```
User: /auth sk-abc123def456

Signal Adapter:
1. Hash key and lookup in database
2. If valid, associate phone with user account
3. Store session token in Redis (TTL: 7 days)
4. Future messages use session token
```

### Data Privacy

**Phone Number Handling:**
- Never log plain text phone numbers
- Always hash with salt before storage: `sha256(phone + SALT)`
- Logs contain hashed values only

**Message Content:**
- Local models: Content never leaves your network
- Cloud models: Sent only to YOUR cloud account (Bedrock/Azure) or with enterprise agreements (OpenAI/Anthropic)
- No training: Your data NEVER used to train models

**Conversation Storage:**
- Redis TTL: 2 hours (auto-deletion)
- Can configure shorter TTL or disable storage entirely (ephemeral mode)
- Export capabilities for user data ownership (GDPR)

### Rate Limiting

**Implementation:**
```python
async def check_rate_limit(user_id: str):
    hour_key = f"signal:{user_id}:ratelimit:hour"
    day_key = f"signal:{user_id}:ratelimit:day"

    hour_count = await redis.incr(hour_key)
    if hour_count == 1:
        await redis.expire(hour_key, 3600)  # 1 hour

    day_count = await redis.incr(day_key)
    if day_count == 1:
        await redis.expire(day_key, 86400)  # 24 hours

    user_config = get_user_config(user_id)
    limits = user_config["signal_rate_limits"]

    if hour_count > limits["messages_per_hour"]:
        raise HTTPException(429, "Hourly limit exceeded. Try again in 1 hour.")

    if day_count > limits["messages_per_day"]:
        raise HTTPException(429, "Daily limit exceeded. Try again tomorrow.")
```

**Default Limits:**
- Standard users: 20/hour, 200/day
- Admin users: 50/hour, 500/day
- Restricted users: 10/hour, 100/day

### Budget Enforcement

**Per-User API Keys:**
Each user has unique LiteLLM API key with budget limit:
```yaml
# LiteLLM configuration
litellm_params:
  api_key: sk-org-alice-001
  max_budget: 100.00  # Monthly limit
  budget_duration: 30d
```

**Enforcement:**
- LiteLLM tracks spend per API key
- Returns 429 error when budget exceeded
- Admin Service catches 429 and sends friendly message
- Resets automatically at start of month

---

## Scalability & Performance

### Horizontal Scaling

**Stateless Components (can scale horizontally):**
- Signal Adapter (multiple instances behind load balancer)
- Admin Service (multiple instances)
- LiteLLM Proxy (multiple instances)

**Stateful Components (single instance or managed scaling):**
- signal-cli-rest-api (one instance per Signal account)
- Redis (cluster mode for high availability)
- PostgreSQL (read replicas for analytics queries)

### Performance Optimization

**Caching:**
- LiteLLM caches identical requests (Redis)
- Reduces redundant API calls and costs
- Configurable TTL (default: 1 hour)

**Connection Pooling:**
- HTTP clients use connection pools
- Database connections pooled (asyncpg)
- Reduces latency and resource usage

**Async Architecture:**
- All services use async/await (FastAPI, asyncio)
- Non-blocking I/O for high concurrency
- Handles 100+ concurrent requests on modest hardware

### Resource Requirements

**Minimum (10 users):**
- CPU: 2 cores
- RAM: 8GB (4GB for Ollama 8B model, 4GB for services)
- Storage: 50GB SSD
- Network: 100 Mbps

**Recommended (50 users, 70B model):**
- CPU: 8 cores
- RAM: 64GB (48GB for Ollama 70B, 16GB for services)
- Storage: 200GB SSD
- Network: 1 Gbps
- GPU: Optional (NVIDIA RTX 4090 or Apple M2 Ultra)

---

## Monitoring & Observability

### Langfuse Dashboards

**User Analytics:**
- Messages per user per day/week/month
- Cost per user
- Model preferences
- Privacy score (% local vs. cloud)

**System Health:**
- Request latency (p50, p95, p99)
- Error rates by component
- Model availability and response times
- Budget utilization

**Privacy Metrics:**
- % requests staying local
- % using second-party cloud (user's cloud)
- % using third-party APIs
- Sensitive content detection rate

### Logging

**Structured Logging (JSON):**
```json
{
  "timestamp": "2025-01-09T10:30:45Z",
  "level": "INFO",
  "service": "signal-adapter",
  "event": "message_received",
  "user_id": "alice@org.com",
  "phone_hash": "abc123",
  "message_length": 45,
  "command": null
}
```

**Log Aggregation:**
- All services log to stdout
- Docker captures logs
- Optional: Forward to external service (Datadog, CloudWatch, etc.)

### Health Checks

**Endpoints:**
- Signal Adapter: `GET /health`
- Admin Service: `GET /health`
- LiteLLM: `GET /health`
- Langfuse: `GET /api/public/health`

**Monitoring:**
- Docker healthchecks every 30 seconds
- Restart unhealthy containers automatically
- Alert on repeated failures (webhook)

---

## Disaster Recovery

### Backup Strategy

**Critical Data:**
- PostgreSQL: Daily backups (pg_dump)
- Redis: Optional AOF persistence for conversation history
- User configuration: Version controlled (git)
- Signal account credentials: Encrypted backup

**Backup Script:**
```bash
#!/bin/bash
# backup.sh - Run daily via cron

DATE=$(date +%Y%m%d)

# Backup PostgreSQL
docker exec postgres pg_dump -U user enclave > /backup/postgres-$DATE.sql

# Backup Redis (if persistence enabled)
docker exec redis redis-cli BGSAVE
cp /var/lib/redis/dump.rdb /backup/redis-$DATE.rdb

# Backup configuration
tar -czf /backup/config-$DATE.tar.gz .env docker-compose.yml

# Upload to S3 (optional)
aws s3 cp /backup/ s3://my-bucket/enclave-backups/$DATE/ --recursive

# Cleanup old backups (keep 30 days)
find /backup -name "*.sql" -mtime +30 -delete
```

### Recovery Procedures

**Service Failure:**
1. Check logs: `docker logs [service-name]`
2. Restart service: `docker-compose restart [service-name]`
3. If persistent, check configuration and dependencies

**Data Loss:**
1. Stop all services: `docker-compose down`
2. Restore PostgreSQL: `docker exec -i postgres psql -U user enclave < backup.sql`
3. Restore Redis: `cp backup.rdb /var/lib/redis/dump.rdb`
4. Restart: `docker-compose up -d`

**Complete System Rebuild:**
1. Fresh server/VM
2. Install Docker
3. Clone repository
4. Restore .env from backup
5. Restore data from backups
6. `docker-compose up -d`
7. Re-register Signal account if needed

---

## Future Architecture Enhancements

### Phase 2 Features

**Database-Backed User Config:**
- Migrate ORGANIZATION_CONFIG from Python dict to PostgreSQL
- Enable dynamic user management (no code deployments)
- Admin API for user CRUD operations

**Conversation Persistence:**
- Optional: Store conversation history in PostgreSQL (not just Redis TTL)
- Enable conversation search and export
- Privacy controls: Per-user retention policies

### Phase 3 Features

**Multi-Platform Support:**
- Add Telegram adapter (similar architecture to Signal)
- Add WhatsApp adapter (if API available)
- Shared conversation storage across platforms

**Advanced Features:**
- Voice message support (speech-to-text)
- Image analysis (send photos via Signal)
- Document processing (PDF, Word files)
- Group messaging (multiple users in conversation)

### Scaling Considerations

**100+ Users:**
- Load balancer for Signal Adapter (NGINX)
- Redis cluster (multiple nodes)
- PostgreSQL read replicas
- Prometheus + Grafana for monitoring

**1000+ Users:**
- Kubernetes deployment
- Horizontal pod autoscaling
- Managed databases (AWS RDS, ElastiCache)
- CDN for static assets
- Multi-region deployment

---

## Conclusion

The Enclave AI architecture is designed for:
- **Privacy:** Local-first with controlled cloud integration
- **Simplicity:** Easy to deploy and operate (Docker Compose)
- **Modularity:** Each layer is independent and replaceable
- **Scalability:** Starts small, scales to thousands of users
- **Observability:** Complete visibility into usage and costs

The Signal-first design provides a familiar, encrypted interface while maintaining the power and flexibility of the underlying multi-model AI infrastructure.
