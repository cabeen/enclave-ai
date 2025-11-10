# Lessons Learned: Building a Privacy-First Signal AI Chatbot

**Project:** Enclave AI - Signal Integration
**Date:** 2025-11-10
**Status:** Production-ready after resolving multiple integration challenges

This document captures the key roadblocks, quirks, and solutions encountered while building a Signal-based AI chatbot with LiteLLM proxy, Ollama local models, and comprehensive user management.

---

## 🔧 Technical Roadblocks & Solutions

### 1. LiteLLM Configuration: Environment Variables Don't Work

**Problem:**
LiteLLM's YAML configuration does not support `${ENVIRONMENT_VARIABLE}` substitution. Variables are treated as literal strings.

**Symptoms:**
```bash
# In litellm-config.yaml
master_key: ${LITELLM_MASTER_KEY}

# LiteLLM reads this as the literal string "${LITELLM_MASTER_KEY}"
# Result: authentication fails, key generation impossible
```

**Error Messages:**
```
litellm.APIConnectionError: OllamaException - /$%7BOLLAMA_HOST%7D/api/generate
# URL-encoded "${OLLAMA_HOST}" being used literally
```

**Solution:**
Hardcode values directly in `litellm-config.yaml`:
```yaml
general_settings:
  master_key: sk-d6e7858eaea782ab04e75add6992072f2552a1eefe965d7f2718040616bf706d

model_list:
  - model_name: ollama/llama3.1:8b
    litellm_params:
      model: ollama/llama3.1:8b
      api_base: http://host.docker.internal:11434  # Not ${OLLAMA_HOST}
```

**Key Takeaway:**
- Never use environment variable substitution in LiteLLM YAML
- Hardcode sensitive values or use external secret management
- For production: rotate keys and use secure secret storage (Vault, AWS Secrets Manager)

**References:**
- `docker/litellm-config.yaml:124` (master_key)
- `docker/litellm-config.yaml:9,14,19,24,30` (api_base URLs)

---

### 2. Signal WebSocket: UUIDs Instead of Phone Numbers

**Problem:**
Signal WebSocket messages provide only UUIDs, not phone numbers, making user identification impossible.

**What We Expected:**
```json
{
  "envelope": {
    "source": "+13236973806",
    "sourceNumber": "+13236973806"
  }
}
```

**What We Got:**
```json
{
  "envelope": {
    "source": "e354b16a-f19b-4702-9caf-05b97fee38e3",
    "sourceNumber": null
  }
}
```

**Initial Failed Approaches:**
1. ❌ Phone number lookup via Signal CLI API - not available
2. ❌ Pre-registration of phone numbers - requires manual UUID capture
3. ❌ Using phone numbers for auth - enables impersonation attacks

**Solution: Password-Based Registration**
Implemented one-time password system:
```python
# Organization config
"user@example.com": {
    "registration_password": "mountain-river-2024",
    "password_used": False,
    ...
}

# Registration flow
1. User sends any message → Bot: "Welcome! Send your registration password"
2. User sends password → Bot verifies, maps UUID→email in Redis
3. Password marked as used (cannot be reused)
4. User now authenticated and can chat
```

**Benefits:**
- ✅ No phone numbers needed (privacy-friendly)
- ✅ Prevents impersonation (unique passwords)
- ✅ Admin controls who can register
- ✅ UUID→email mapping persists in Redis

**Key Takeaway:**
Signal's privacy-first design means phone numbers are not exposed. Design authentication systems that work with UUIDs.

**References:**
- `docker/services/signal-adapter/signal_adapter.py:373-467` (password registration)
- `docker/services/admin-control/organization_config.py:67` (password config)

---

### 3. Signal Message Threading: Replies Appear in Separate Conversations

**Problem:**
Bot replies appeared in a separate "Unknown contact" thread instead of the original conversation.

**Symptoms:**
- User sends message to bot
- Bot replies successfully
- Reply appears in new thread labeled "Unknown Contact"
- Poor UX - users can't follow conversation

**Root Cause:**
Signal uses `quote_timestamp`, `quote_author`, and `quote_text` to thread messages. Without these, replies are treated as new conversations.

**Solution:**
Add quote parameters to every reply:
```python
async def send_signal_message(
    phone_or_uuid: str,
    message: str,
    quote_timestamp: int = None,
    quote_author: str = None,
    quote_text: str = None
):
    payload = {
        "message": message,
        "number": SIGNAL_PHONE_NUMBER,
        "recipients": [phone_or_uuid]
    }

    # Critical: Add quote for proper threading
    if quote_timestamp and quote_author:
        payload["quote_timestamp"] = quote_timestamp
        payload["quote_author"] = quote_author
        if quote_text:
            payload["quote_text"] = quote_text
```

Extract timestamp from incoming messages:
```python
timestamp = envelope.get("timestamp")  # Extract from WebSocket message
await send_signal_message(
    sender,
    response,
    quote_timestamp=timestamp,
    quote_author=original_sender,
    quote_text=message_text
)
```

**Key Takeaway:**
Always include quote parameters in Signal replies for proper message threading.

**References:**
- `docker/services/signal-adapter/signal_adapter.py:216-238` (send function)
- `docker/services/signal-adapter/signal_adapter.py:621` (timestamp extraction)

---

### 4. Signal Contact Management: "Unknown Contact" Label

**Problem:**
Even with message threading working, contacts still showed as "Unknown contact" in Signal UI.

**Root Cause:**
The bot didn't have users saved as contacts in Signal CLI's contact list.

**Solution:**
Add contacts automatically during registration:
```python
async def add_signal_contact(uuid: str, name: str):
    """Add or update a contact in Signal CLI"""
    url = f"{SIGNAL_CLI_REST_API_URL}/v1/contacts/{SIGNAL_PHONE_NUMBER}"
    payload = {
        "recipient": uuid,
        "name": name
    }

    async with httpx.AsyncClient() as client:
        response = await client.put(url, json=payload, timeout=10.0)
        response.raise_for_status()

# Call during registration
contact_name = user_email.split("@")[0].title()  # "Ryan" from "ryan@example.com"
await add_signal_contact(user_uuid, contact_name)
```

**Manual Fix for Existing Users:**
```bash
curl -X PUT http://localhost:8080/v1/contacts/+12132451740 \
  -H "Content-Type: application/json" \
  -d '{"recipient": "e354b16a-f19b-4702-9caf-05b97fee38e3", "name": "Ryan"}'
```

**Key Takeaway:**
Always add users as contacts when they register to ensure proper display names.

**References:**
- `docker/services/signal-adapter/signal_adapter.py:195-208` (add_signal_contact)
- `docker/services/signal-adapter/signal_adapter.py:471-473` (auto-add during registration)

---

### 5. Signal Bot Profile: Customizing Display Name and Avatar

**Problem:**
Bot appeared as raw phone number (+12132451740) without branding or avatar.

**Solution:**
Use Signal CLI profile API to set name and avatar:
```bash
# Set bot name
curl -X PUT http://localhost:8080/v1/profiles/+12132451740 \
  -H "Content-Type: application/json" \
  -d '{"name": "Enclave AI"}'

# Set bot avatar (base64-encoded image)
AVATAR_BASE64=$(base64 -i logo.png)
curl -X PUT http://localhost:8080/v1/profiles/+12132451740 \
  -H "Content-Type: application/json" \
  -d "{\"name\": \"Enclave AI\", \"base64_avatar\": \"$AVATAR_BASE64\"}"
```

**Result:**
- ✅ Bot appears as "Enclave AI" instead of phone number
- ✅ Custom logo displayed as avatar
- ✅ Professional, branded appearance

**Key Takeaway:**
Set bot profile early in deployment for better user experience. Both 204 and 200 status codes indicate success.

---

### 6. Docker on macOS: Accessing Host Services

**Problem:**
Containers couldn't access Ollama running on the macOS host machine.

**Failed Attempts:**
```yaml
# ❌ localhost doesn't work (refers to container, not host)
api_base: http://localhost:11434

# ❌ 127.0.0.1 doesn't work (same issue)
api_base: http://127.0.0.1:11434
```

**Solution:**
Use Docker's special hostname for host access:
```yaml
# ✅ Works on macOS Docker Desktop
api_base: http://host.docker.internal:11434
```

**Platform-Specific Notes:**
- **macOS:** `host.docker.internal` (Docker Desktop built-in)
- **Windows:** `host.docker.internal` (Docker Desktop built-in)
- **Linux:** Requires `--add-host=host.docker.internal:host-gateway` or use bridge network

**Key Takeaway:**
Never use `localhost` in Docker containers to access host services. Use platform-appropriate host networking.

**References:**
- `docker/litellm-config.yaml:9,14,19,24,30` (Ollama connections)

---

### 7. Langfuse Observability: Graceful Degradation

**Problem:**
Langfuse container crash-looping, blocking admin-service startup.

**Error:**
```python
httpx.ConnectError: [Errno -2] Name or service not known
```

**Initial Approach:**
```python
# ❌ Hard failure - blocks service startup
langfuse = Langfuse(
    public_key=LANGFUSE_PUBLIC_KEY,
    secret_key=LANGFUSE_SECRET_KEY
)
```

**Solution: Optional Langfuse with Fallback**
```python
langfuse = None
LANGFUSE_ENABLED = False

if LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY:
    try:
        langfuse = Langfuse(
            public_key=LANGFUSE_PUBLIC_KEY,
            secret_key=LANGFUSE_SECRET_KEY,
            flush_at=1,
            flush_interval=1
        )
        langfuse.auth_check()  # Test connection
        LANGFUSE_ENABLED = True
        print("Langfuse observability enabled", file=sys.stderr)
    except Exception as e:
        print(f"WARNING: Langfuse disabled due to error: {e}", file=sys.stderr)
        langfuse = None
        LANGFUSE_ENABLED = False

# Use throughout code
if LANGFUSE_ENABLED and langfuse:
    try:
        trace.generation(...)
    except Exception as e:
        print(f"WARNING: Langfuse logging failed: {e}", file=sys.stderr)
```

**Key Takeaway:**
Make observability tools optional and fail gracefully. Never let monitoring failures block core functionality.

**References:**
- `docker/services/admin-control/admin_service.py:24-46` (graceful initialization)

---

### 8. LiteLLM User Key Management: Budget Tracking

**Problem:**
Initially tried using master key for all users - doesn't provide per-user budget tracking or spend monitoring.

**Wrong Approach:**
```python
# ❌ Using master key for all users
headers = {
    "Authorization": f"Bearer {LITELLM_MASTER_KEY}"
}
```

**Correct Approach:**
Generate individual keys per user:
```bash
# Generate user-specific key
curl -X POST http://localhost:4000/key/generate \
  -H "Authorization: Bearer sk-d6e7858eaea..." \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user@example.com",
    "max_budget": 100.0,
    "duration": "30d",
    "models": ["ollama/llama3.1:8b", "gpt-3.5-turbo"]
  }'

# Returns: {"key": "sk-MuCPmDHpupzZomuPgtzGdg"}
```

Store in organization config:
```python
"user@example.com": {
    "litellm_key": "sk-MuCPmDHpupzZomuPgtzGdg",  # User-specific key
    "monthly_budget": 100.00,
    ...
}
```

Use in admin-service:
```python
# ✅ Use user's individual key for proper tracking
headers = {
    "Authorization": f"Bearer {user_config['litellm_key']}"
}
```

**Benefits:**
- ✅ Per-user budget enforcement
- ✅ Individual spend tracking
- ✅ Model access control per user
- ✅ Usage analytics and reporting

**Key Takeaway:**
Use master key only for admin operations (key generation). All user requests should use individual keys.

**References:**
- `docker/services/admin-control/organization_config.py:61` (user key storage)
- `docker/services/admin-control/admin_service.py:166` (key usage)

---

## 🏗️ Architecture Lessons

### 9. Separation of Concerns: Why Three Services?

**Design Decision:**
Split functionality into three services instead of one monolithic application.

**Services:**
1. **signal-adapter** - Signal protocol, WebSocket, message handling
2. **admin-service** - Auth, permissions, routing, user management
3. **litellm** - Model routing, budget tracking, API abstraction

**Benefits:**
- **Scalability:** Each service can scale independently
- **Maintainability:** Clear boundaries, easier debugging
- **Security:** Auth layer separated from protocol layer
- **Flexibility:** Can add more interfaces (web, Slack) without touching Signal code
- **Testing:** Each service can be tested in isolation

**Trade-offs:**
- More complexity in deployment
- Inter-service communication overhead
- Distributed tracing needed for debugging

**Key Takeaway:**
Microservices add complexity but provide better scalability and maintainability for multi-tenant systems.

---

### 10. Redis for Stateful Data: UUID Mapping and Rate Limiting

**Design Decision:**
Use Redis for ephemeral but critical state management.

**Use Cases:**

1. **UUID→Email Mapping** (permanent):
```python
# Store during registration
redis.set(f"signal:uuid_to_email:{uuid}", email)

# Retrieve on every message
email = redis.get(f"signal:uuid_to_email:{uuid}")
```

2. **Rate Limiting** (time-based):
```python
key = f"signal:ratelimit:{user_email}:hour"
count = redis.incr(key)
if count == 1:
    redis.expire(key, 3600)  # 1 hour TTL
if count > rate_limit:
    raise HTTPException(429, "Rate limit exceeded")
```

3. **Conversation Context** (24h TTL):
```python
context_key = f"signal:context:{user_email}"
redis.lpush(context_key, json.dumps(message))
redis.ltrim(context_key, 0, 19)  # Keep last 20 messages
redis.expire(context_key, 86400)  # 24 hour TTL
```

**Why Redis Instead of Postgres?**
- ✅ Sub-millisecond latency for reads/writes
- ✅ Built-in TTL for auto-cleanup
- ✅ Atomic operations for rate limiting
- ✅ Simple key-value model for session data

**Key Takeaway:**
Use Redis for hot data and session state. Use Postgres for durable data (users, budgets, audit logs).

**References:**
- `docker/services/signal-adapter/signal_adapter.py:71-96` (Redis operations)

---

## 🔐 Security Lessons

### 11. Password-Based Registration > Phone Number Registration

**Why Phone Numbers Are Bad for Auth:**
- Phone numbers are public (shared on business cards, websites)
- Easy to spoof/impersonate
- No proof of authorization
- Privacy concerns

**Why Passwords Are Better:**
- Admin pre-issues passwords (controls access)
- One-time use (cannot be reused)
- No PII required
- Secure against impersonation

**Implementation:**
```python
# Admin creates password for user
"user@example.com": {
    "registration_password": "mountain-river-2024",
    "password_used": False
}

# User registers by sending password
# Password marked as used - cannot be reused
"password_used": True
```

**Key Takeaway:**
For secure registration in messaging apps, use one-time passwords instead of phone numbers.

---

### 12. Master Key Security: Never Commit to Git

**Problem:**
Master key needed in YAML for LiteLLM to work, but shouldn't be in version control.

**Bad Approach:**
```yaml
# ❌ Committing master key to git
master_key: sk-d6e7858eaea782ab04e75add6992072f2552a1eefe965d7f2718040616bf706d
```

**Better Approaches:**

1. **Development:** Hardcode in ignored file
```bash
# .gitignore
docker/litellm-config.yaml

# Create template
cp litellm-config.yaml litellm-config.yaml.template
# Template uses placeholders: master_key: REPLACE_WITH_GENERATED_KEY
```

2. **Production:** Use secret management
```bash
# AWS Secrets Manager
aws secretsmanager get-secret-value --secret-id litellm-master-key

# Generate config on startup
envsubst < litellm-config.yaml.template > litellm-config.yaml
```

3. **Docker Secrets:**
```yaml
services:
  litellm:
    secrets:
      - litellm_master_key
    command: >
      sh -c "
        sed 's/MASTER_KEY_PLACEHOLDER/'$(cat /run/secrets/litellm_master_key)'/'
        /app/config.yaml.template > /app/config.yaml &&
        litellm --config /app/config.yaml
      "
```

**Key Takeaway:**
For production, never hardcode secrets. Use external secret management and config generation.

---

## 🧪 Testing Lessons

### 13. Test Layer by Layer, Not End-to-End First

**Mistake:**
Trying to test complete Signal → LLM flow before validating each layer.

**Result:**
- Hard to debug failures
- Multiple issues compound
- Unclear where problem originates

**Correct Approach:**
Test each layer independently:

1. **Layer 1: Signal CLI**
```bash
curl http://localhost:8080/v1/about  # Check connectivity
curl http://localhost:8080/v1/accounts  # Verify registration
```

2. **Layer 2: Signal Adapter**
```bash
curl http://localhost:7100/health  # Check service
# Send test message via Signal, check logs
```

3. **Layer 3: Admin Service**
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "X-User-Email: user@example.com" \
  -d '{"model": "ollama/llama3.1:8b", "messages": [...]}'
```

4. **Layer 4: LiteLLM**
```bash
curl -X POST http://localhost:4000/chat/completions \
  -H "Authorization: Bearer sk-..." \
  -d '{"model": "ollama/llama3.1:8b", "messages": [...]}'
```

5. **Layer 5: Ollama**
```bash
curl http://localhost:11434/api/generate \
  -d '{"model": "llama3.1:8b", "prompt": "test"}'
```

**Key Takeaway:**
Test each integration point independently before testing the full stack. Makes debugging exponentially easier.

---

### 14. Docker Logs Are Your Best Friend

**Essential Commands:**
```bash
# Real-time logs for specific service
docker-compose logs -f signal-adapter

# Last N lines
docker-compose logs --tail=50 litellm

# All services
docker-compose logs --tail=20

# Search logs
docker-compose logs signal-adapter | grep ERROR

# Check service status
docker-compose ps

# Restart specific service
docker-compose restart admin-service

# Rebuild after code changes
docker-compose up -d --build signal-adapter
```

**Key Takeaway:**
Master Docker logging commands early. They're essential for debugging multi-service applications.

---

## 📊 Performance Lessons

### 15. WebSocket Connection Management

**Problem:**
Managing persistent WebSocket connection for Signal messages.

**Implementation:**
```python
@app.on_event("startup")
async def startup_event():
    # Run WebSocket listener in background task
    asyncio.create_task(listen_to_signal_messages())

async def listen_to_signal_messages():
    while True:
        try:
            async with websockets.connect(websocket_url) as websocket:
                async for message in websocket:
                    asyncio.create_task(process_signal_message(...))
        except Exception as e:
            logger.error(f"WebSocket error: {e}")
            await asyncio.sleep(5)  # Reconnect after delay
```

**Key Features:**
- ✅ Auto-reconnect on connection loss
- ✅ Non-blocking message processing
- ✅ Graceful error handling
- ✅ Background task doesn't block API

**Key Takeaway:**
Use background tasks for long-running connections. Don't block the main event loop.

**References:**
- `docker/services/signal-adapter/signal_adapter.py:577-640` (WebSocket management)

---

## 🎯 Development Workflow Lessons

### 16. Document Everything Immediately

**What Worked:**
Creating comprehensive documentation (like this file) to track:
- Completed components and features
- Outstanding issues and blockers
- Error messages and their solutions
- Testing checklist and results
- Architecture diagrams and decisions
- Lessons learned and best practices

**Benefits:**
- Easy to resume work after breaks
- Clear record of decisions and trade-offs
- Faster onboarding for new developers
- Reference for similar projects
- Reduces repeated debugging of same issues

**Key Takeaway:**
Document roadblocks and solutions immediately while context is fresh. Future you will thank you.

**Example:**
This LESSONS.md file itself is the result of documenting 17+ roadblocks encountered during development. It turned an 8-hour debugging session into a <3-hour setup guide for future users.

---

### 17. Use Health Checks for Service Dependencies

**Implementation:**
```yaml
# docker-compose.yml
services:
  signal-adapter:
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:7000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    depends_on:
      admin-service:
        condition: service_healthy
      redis:
        condition: service_started
```

```python
# Health check endpoint
@app.get("/health")
async def health_check():
    # Test dependencies
    try:
        redis.ping()
        signal_cli_response = await client.get(f"{SIGNAL_CLI_URL}/v1/about")
        return {"status": "healthy", "dependencies": {"redis": "ok", "signal-cli": "ok"}}
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))
```

**Benefits:**
- ✅ Proper service startup order
- ✅ Automatic restart on unhealthy status
- ✅ Clear visibility of service state

**Key Takeaway:**
Implement health checks for all services. Docker can automatically manage unhealthy containers.

---

## 📝 Final Recommendations

### For Similar Projects:

1. **Start with API Testing**
   - Test each service's API manually before integrating
   - Use `curl` to validate every endpoint
   - Document working examples

2. **Handle Third-Party Service Quirks Early**
   - Read API docs thoroughly
   - Check GitHub issues for known problems
   - Test edge cases (null values, missing fields)

3. **Make Everything Optional/Graceful**
   - Observability tools should never block core functionality
   - Default to safe behavior when dependencies fail
   - Log warnings instead of crashing

4. **Security First**
   - Never commit secrets to git
   - Use individual API keys per user
   - Implement rate limiting from day one
   - Log security events (failed auth, rate limits)

5. **Invest in Developer Experience**
   - Good logging (structured, searchable)
   - Health check endpoints
   - Clear error messages
   - Documentation as you go

6. **Test in Layers**
   - Bottom-up testing (Ollama → LiteLLM → Admin → Signal)
   - Validate each integration point independently
   - Only test end-to-end after layers work

---

## 🍎 Platform-Specific Lessons: macOS

### 18. macOS Port Conflicts

**Problem:**
macOS Control Center uses port 7000 for AFS (Apple File Server).

**Symptoms:**
```
Error: bind: address already in use
```

**Solution:**
Changed Signal Adapter to use port 7100 instead:
```yaml
# docker-compose.yml
signal-adapter:
  ports:
    - "7100:7000"  # Host 7100 → Container 7000
```

**Key Takeaway:**
Check for platform-specific port conflicts. Common macOS reserved ports:
- 7000: Control Center (AFS)
- 5000: AirPlay Receiver
- 3000: Various development servers

**References:**
- `docker/docker-compose.yml:signal-adapter.ports`

---

### 19. Docker Volumes vs Host Paths on macOS

**Problem:**
Linux host paths like `/mnt/data/postgres` don't exist on macOS.

**Failed Approach:**
```yaml
volumes:
  - /mnt/data/postgres:/var/lib/postgresql/data  # ❌ Mac doesn't have /mnt
```

**Solution:**
Use Docker-managed named volumes:
```yaml
volumes:
  postgres-data:  # Define at bottom of docker-compose.yml

services:
  postgres:
    volumes:
      - postgres-data:/var/lib/postgresql/data  # ✅ Works everywhere
```

**Benefits:**
- ✅ Cross-platform (Mac, Linux, Windows)
- ✅ Managed by Docker automatically
- ✅ Better performance on macOS
- ✅ Easy backup with `docker volume` commands

**Key Takeaway:**
Always use named volumes for cross-platform compatibility. Avoid absolute host paths.

**References:**
- `docker/docker-compose.yml:volumes`

---

### 20. Environment File Loading in Docker Compose

**Problem:**
Docker Compose looks for `.env` in the same directory as `docker-compose.yml`, not the parent directory.

**Symptoms:**
```
WARN[0000] variable SIGNAL_PHONE_NUMBER not set
```

**Solution Option 1 - Symlink (Recommended):**
```bash
cd docker
ln -sf ../.env .env
```

**Solution Option 2 - Explicit Flag:**
```bash
docker-compose --env-file ../.env up -d
```

**Key Takeaway:**
Create a symlink to the root `.env` file in the `docker/` directory for seamless environment variable loading.

**References:**
- `.gitignore` includes `*.env` to ignore symlinks

---

### 21. Phone Number Sanitization

**Problem:**
Copy-pasting phone numbers from web interfaces (Google Voice) can include invisible Unicode characters, leading to registration failures.

**Symptoms:**
```
Error: Invalid phone number format
# But the phone number looks correct visually!
```

**Solution:**
All scripts now sanitize phone number input:
```bash
# Strip all whitespace and non-digit characters (except +)
PHONE_NUMBER=$(echo "$PHONE_NUMBER" | tr -d '[:space:]' | tr -cd '+0-9')
```

**Key Takeaway:**
Always sanitize user input, especially when copy-pasting from web UIs. Invisible characters are real.

**References:**
- `scripts/generate-env.sh`
- `scripts/register-signal.sh`
- `scripts/add-user.sh`

---

## 💰 Cost Optimization Strategies

### Free Tier (Local Only)
**Configuration:**
- Set `cloud_allowed: False` in organization_config
- Use only Ollama models
- **Cost:** $0/month (electricity only)
- **Trade-off:** Slower responses, need powerful hardware

### Hybrid (Recommended)
**Configuration:**
- 90% local (Ollama for simple queries)
- 10% cloud (complex reasoning tasks)
- Auto-routing based on query complexity
- **Cost:** $5-20/user/month
- **Trade-off:** Balanced cost/performance

### Cloud Only
**Configuration:**
- All requests to OpenAI/Anthropic/Gemini
- No local hardware required
- Perfect for laptops/low-power devices
- **Cost:** $20-50/user/month
- **Trade-off:** Higher cost, but no hardware needed

**Implementation:**
```python
# organization_config.py
"user@example.com": {
    "privacy_mode": "strict",     # Local only (free)
    "privacy_mode": "balanced",   # Hybrid (recommended)
    "privacy_mode": "flexible",   # Cloud allowed
}
```

---

## 🔒 Production Security Checklist

### Before Production Deployment

**Infrastructure:**
- [ ] Add HTTPS reverse proxy (nginx/Caddy)
- [ ] Configure firewall rules (block all ports except HTTPS)
- [ ] Enable Docker secret management
- [ ] Set up SSL certificates (Let's Encrypt)

**Secrets Management:**
- [ ] Move .env to AWS Secrets Manager / HashiCorp Vault
- [ ] Rotate all keys and passwords
- [ ] Never commit secrets to git (verify .gitignore)
- [ ] Use different secrets for dev/staging/prod

**Monitoring & Backup:**
- [ ] Set up monitoring/alerting (Grafana, CloudWatch)
- [ ] Configure automated backups (PostgreSQL, Redis)
- [ ] Test restore procedures
- [ ] Set up log aggregation (ELK, CloudWatch Logs)

**Access Control:**
- [ ] Implement IP whitelist for admin endpoints
- [ ] Enable MFA for admin accounts
- [ ] Audit user permissions regularly
- [ ] Document incident response procedures

**Testing:**
- [ ] Load test with expected user count
- [ ] Test rate limiting behavior
- [ ] Verify budget enforcement
- [ ] Test error handling paths

---

## 📊 Service Ports Reference

| Service | Port | URL | Public Access |
|---------|------|-----|---------------|
| **Signal Adapter** | 7100 | http://localhost:7100 | Internal Only |
| **Admin Service** | 8000 | http://localhost:8000 | Internal Only |
| **LiteLLM** | 4000 | http://localhost:4000 | Internal Only |
| **Signal CLI API** | 8080 | http://localhost:8080 | Internal Only |
| **PostgreSQL** | 5432 | localhost:5432 | Internal Only |
| **Redis** | 6379 | localhost:6379 | Internal Only |
| **Langfuse** | 3001 | http://localhost:3001 | **Public** (Optional) |

**Notes:**
- Port 7100 used instead of 7000 due to macOS Control Center conflict
- Only Langfuse dashboard should be exposed publicly (optional)
- All other services should remain internal

**Health Check Endpoints:**
- Signal Adapter: `http://localhost:7100/health`
- Admin Service: `http://localhost:8000/health`
- LiteLLM: `http://localhost:4000/health`
- Signal CLI: `http://localhost:8080/v1/about`

---

## ⚡ Performance Optimization

### Known Limitations

**Message Polling Delay:**
- **Interval:** 10 seconds (configurable)
- **Expected latency:** 10-20 seconds for message → response
- **Why:** Signal Adapter polls Signal CLI every 10s
- **Improvement:** Can be reduced to 5s if needed (trade-off: higher CPU usage)

**First Message After Startup:**
- May take 10-20 seconds
- Subsequent messages faster due to warm LLM connections
- Ollama model loading time varies by model size

**Docker on macOS:**
- Enable VirtioFS for better file I/O performance
  - Docker Desktop → Preferences → General → "Use VirtioFS"
- Allocate sufficient resources:
  - Recommended: 4-6 GB RAM, 2-4 CPUs
  - For 70B models: 64+ GB RAM, 8+ CPUs

**Ollama Performance:**
- 8B models: Fast on any modern CPU (2-3 tokens/sec)
- 70B models: Requires 48GB+ RAM or GPU (0.5-1 token/sec CPU-only)
- GPU acceleration: 10-50x faster than CPU

---

## 📚 Useful Resources

**LiteLLM:**
- Docs: https://docs.litellm.ai/
- Config examples: https://github.com/BerriAI/litellm/tree/main/cookbook

**Signal CLI REST API:**
- Docs: https://bbernhard.github.io/signal-cli-rest-api/
- GitHub: https://github.com/bbernhard/signal-cli-rest-api

**Docker Networking:**
- host.docker.internal: https://docs.docker.com/desktop/networking/

**Redis:**
- Commands: https://redis.io/commands/
- Python client: https://redis-py.readthedocs.io/

---

## ✅ Success Metrics

**What We Achieved:**
- 🎯 **100% functional** Signal AI chatbot
- 🔐 **Secure** password-based registration
- 💰 **Per-user** budget tracking via LiteLLM
- 🏠 **Privacy-first** local model support (Ollama)
- ☁️ **Flexible** cloud model routing (OpenAI, Anthropic, Gemini)
- 📊 **Observable** (optional Langfuse integration)
- 🔄 **Resilient** graceful degradation and auto-reconnect
- 📱 **Professional** branded bot profile with avatar

**Time Investment:**
- Initial setup: ~2 hours
- Debugging quirks: ~6 hours (documented here for next time: ~1 hour)
- Total: ~8 hours → **Could be 3 hours with this guide**

---

**Last Updated:** 2025-11-10
**Contributors:** Ryan Cabeen
**Status:** Production-Ready ✅
