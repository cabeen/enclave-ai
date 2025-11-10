# Enclave AI - Implementation Guide

Complete step-by-step guide to deploying your Signal-based AI assistant.

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start (30 Minutes)](#quick-start-30-minutes)
3. [Detailed Setup](#detailed-setup)
4. [Configuration](#configuration)
5. [Testing](#testing)
6. [Operations](#operations)
7. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Required

**1. Server/Computer for Hosting**
- Linux server, Mac, or Windows with WSL2
- Minimum: 2 CPU cores, 8GB RAM, 50GB storage
- Recommended: 8 CPU cores, 64GB RAM, 200GB SSD
- Optional: NVIDIA GPU or Apple Silicon for faster inference

**2. Docker & Docker Compose**
```bash
# Check if installed
docker --version  # Should be 20.10+
docker-compose --version  # Should be 1.29+ or 2.0+

# Install if needed (Ubuntu/Debian)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER  # Add yourself to docker group
newgrp docker  # Activate group without logout

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose
```

**3. Signal Account**
- Dedicated phone number for the bot
  - Can be VoIP number (Twilio, Google Voice, etc.)
  - Or spare SIM card
  - Cost: $0-10/month
- Signal app installed (to verify setup)

**4. Git**
```bash
git --version  # Check if installed
sudo apt install git  # Install if needed (Ubuntu/Debian)
```

### Optional (For Cloud Models)

**5. Cloud Provider Accounts**
- AWS account (for Bedrock)
- Azure account (for OpenAI)
- OpenAI API key (for direct API)
- Anthropic API key (for Claude direct API)

**6. Domain Name (For HTTPS)**
- If exposing Signal webhook publicly
- Not required if using long-polling mode

---

## Quick Start (30 Minutes)

Get a working system with local models in under 30 minutes.

### Step 1: Clone Repository

```bash
cd ~
git clone https://github.com/yourusername/enclave-ai.git
cd enclave-ai
```

### Step 2: Configure Environment

```bash
# Copy example environment file
cp .env.example .env

# Generate secrets
export JWT_SECRET=$(openssl rand -hex 32)
export LITELLM_MASTER_KEY=$(openssl rand -hex 32)
export SIGNAL_BOT_NUMBER="+1234567890"  # Your bot's phone number

# Update .env file
cat > .env << EOF
# Core Configuration
SIGNAL_PHONE_NUMBER=${SIGNAL_BOT_NUMBER}
LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}

# Database
POSTGRES_USER=enclave
POSTGRES_PASSWORD=$(openssl rand -hex 16)
POSTGRES_DB=enclave

# Redis (no password for local-only setup)
REDIS_HOST=redis
REDIS_PORT=6379

# Langfuse
LANGFUSE_PUBLIC_KEY=pk-lf-$(openssl rand -hex 8)
LANGFUSE_SECRET_KEY=sk-lf-$(openssl rand -hex 16)
NEXTAUTH_SECRET=$(openssl rand -hex 32)
SALT=$(openssl rand -hex 16)

# Ollama (local models)
OLLAMA_HOST=http://host.docker.internal:11434

# Optional: Cloud providers (leave empty for local-only)
OPENAI_API_KEY=
ANTHROPIC_API_KEY=
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_REGION=us-east-1
EOF

echo "Configuration created in .env"
```

### Step 3: Install Ollama (Local Models)

**On the same machine as Docker:**

```bash
# Mac
brew install ollama

# Linux
curl -fsSL https://ollama.com/install.sh | sh

# Start Ollama
ollama serve  # Run in background or separate terminal

# Download a model (8B = faster, 70B = better quality)
ollama pull llama3.1:8b  # 4.7GB download
# OR for better quality (requires 48GB+ RAM):
# ollama pull llama3.1:70b  # 40GB download

# Verify it works
ollama run llama3.1:8b "Say hello"
```

### Step 4: Configure Users

Edit `docker/services/admin-control/organization_config.py`:

```python
ORGANIZATION_CONFIG = {
    "your.email@example.com": {
        "role": "admin",
        "litellm_key": "sk-user-001",  # Unique per user
        "allowed_models": [
            "ollama/llama3.1:8b",
            "ollama/llama3.1:70b",
            # Add cloud models if you have API keys
        ],
        "monthly_budget": 100.00,
        "privacy_mode": "balanced",  # strict, balanced, flexible
        "cloud_allowed": True,
        "signal_enabled": True,
        "signal_phone_numbers": [
            "+19876543210"  # YOUR phone number
        ],
        "signal_rate_limits": {
            "messages_per_hour": 20,
            "messages_per_day": 200
        }
    }
}
```

### Step 5: Start the System

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# Should see all services "Up":
# - postgres
# - redis
# - langfuse-server
# - litellm
# - admin-service
# - signal-cli-rest-api
# - signal-adapter

# View logs
docker-compose logs -f
```

### Step 6: Register Signal Bot

```bash
# Register your Signal bot number
docker exec -it signal-cli-rest-api sh

# Inside container:
signal-cli -u +1234567890 register  # Use your bot number
# You'll receive SMS with verification code

signal-cli -u +1234567890 verify VERIFICATION_CODE
# Replace VERIFICATION_CODE with code from SMS

# Exit container
exit
```

### Step 7: Test It!

1. Open Signal on your phone
2. Start new message to your bot number (+1234567890)
3. Send: "Hello"
4. Wait 3-5 seconds
5. You should receive a response from your AI!

**If it works:** Congratulations! You have a working AI assistant.

**If it doesn't work:** See [Troubleshooting](#troubleshooting) section.

---

## Detailed Setup

### Network Architecture Options

#### Option 1: Local Network Only (Recommended for Home)

```
Your Phone (Signal)
    → Signal Servers
    → signal-cli (polling mode, no webhook)
    → Your server (192.168.1.x)
```

**Pros:**
- No public IP or domain needed
- Most secure (services not exposed to internet)
- Simple setup

**Cons:**
- Slight delay (polling every 5 seconds)
- Can't use webhook mode

**Setup:**
```yaml
# docker-compose.yml
signal-cli-rest-api:
  environment:
    - MODE=normal  # Uses polling instead of webhook
```

#### Option 2: Public Webhook (Best Performance)

```
Your Phone (Signal)
    → Signal Servers
    → webhook to https://your-domain.com
    → Your server (public IP)
```

**Pros:**
- Instant message delivery (< 1 second)
- Lower resource usage

**Cons:**
- Requires public IP and domain
- Requires HTTPS (SSL certificate)
- More attack surface

**Setup:**
```bash
# 1. Get domain and point to your server
# 2. Get SSL certificate (Let's Encrypt)
sudo apt install certbot
sudo certbot certonly --standalone -d your-domain.com

# 3. Configure webhook
docker exec -it signal-cli-rest-api sh
signal-cli -u +1234567890 updateConfiguration \
  --webhook https://your-domain.com/api/v1/receive

# 4. Update docker-compose.yml
signal-cli-rest-api:
  ports:
    - "443:8080"
  volumes:
    - /etc/letsencrypt:/etc/letsencrypt:ro
  environment:
    - MODE=json-rpc
```

### Cloud Model Setup

#### AWS Bedrock

**1. Create AWS Account & Enable Bedrock**
```bash
# Install AWS CLI
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

# Configure
aws configure
# Enter: Access Key ID, Secret Access Key, Region (us-east-1)
```

**2. Enable Models in Bedrock Console**
- Go to AWS Console → Bedrock → Model access
- Request access to: Claude 3.5 Sonnet, Llama 3.1
- Wait for approval (~5 minutes)

**3. Update .env**
```bash
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_REGION=us-east-1
```

**4. Update organization_config.py**
```python
"allowed_models": [
    "ollama/llama3.1:8b",
    "bedrock/claude-3-5-sonnet",  # Add this
]
```

#### OpenAI API

**1. Get API Key**
- Go to https://platform.openai.com
- Create account
- API Keys → Create new secret key
- Copy key (starts with sk-...)

**2. Update .env**
```bash
OPENAI_API_KEY=sk-...your-key-here
```

**3. Update organization_config.py**
```python
"allowed_models": [
    "ollama/llama3.1:8b",
    "gpt-4",  # Add this
    "gpt-3.5-turbo",
]
```

#### Anthropic Claude API

**1. Get API Key**
- Go to https://console.anthropic.com
- Create account
- API Keys → Create key
- Copy key (starts with sk-ant-)

**2. Update .env**
```bash
ANTHROPIC_API_KEY=sk-ant-...your-key-here
```

**3. Update organization_config.py**
```python
"allowed_models": [
    "ollama/llama3.1:8b",
    "claude-3-sonnet-20240229",  # Add this
    "claude-3-opus-20240229",
]
```

### Multi-User Setup

**Add Additional Users:**

Edit `organization_config.py`:

```python
ORGANIZATION_CONFIG = {
    # Admin user (you)
    "admin@example.com": {
        "role": "admin",
        "litellm_key": "sk-admin-001",
        "allowed_models": ["*"],  # All models
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "signal_phone_numbers": ["+19876543210"],
        "signal_rate_limits": {
            "messages_per_hour": 50,
            "messages_per_day": 500
        }
    },

    # Family member (standard access)
    "family@example.com": {
        "role": "standard",
        "litellm_key": "sk-family-002",
        "allowed_models": [
            "ollama/llama3.1:8b",  # Local only
        ],
        "monthly_budget": 50.00,
        "privacy_mode": "balanced",
        "signal_phone_numbers": ["+15551234567"],
        "signal_rate_limits": {
            "messages_per_hour": 20,
            "messages_per_day": 200
        }
    },

    # Child (restricted access)
    "child@example.com": {
        "role": "restricted",
        "litellm_key": "sk-child-003",
        "allowed_models": [
            "ollama/llama3.1:8b",  # Local only
        ],
        "monthly_budget": 0.00,  # Free only
        "privacy_mode": "strict",  # Must stay local
        "cloud_allowed": False,
        "signal_phone_numbers": ["+15559876543"],
        "signal_rate_limits": {
            "messages_per_hour": 10,
            "messages_per_day": 50
        }
    }
}
```

**Restart Services:**
```bash
docker-compose restart admin-service
```

---

## Configuration

### Environment Variables (.env)

```bash
# ===== Core Configuration =====
SIGNAL_PHONE_NUMBER=+1234567890  # Bot's phone number
LITELLM_MASTER_KEY=sk-...        # Master key for LiteLLM admin

# ===== Database Configuration =====
POSTGRES_USER=enclave
POSTGRES_PASSWORD=your-secure-password
POSTGRES_DB=enclave
MONGO_URI=postgresql://user:pass@postgres:5432/enclave

# ===== Redis Configuration =====
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=  # Leave empty for no password (local only)

# ===== Langfuse Configuration =====
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
NEXTAUTH_SECRET=...              # For Langfuse web UI auth
NEXTAUTH_URL=http://localhost:3001
SALT=...                          # For Langfuse password hashing

# ===== Local Models (Ollama) =====
OLLAMA_HOST=http://host.docker.internal:11434

# ===== Cloud Provider APIs (Optional) =====
# OpenAI
OPENAI_API_KEY=sk-...

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# AWS Bedrock
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1

# Azure OpenAI
AZURE_API_KEY=...
AZURE_API_BASE=https://your-resource.openai.azure.com

# Google AI
GEMINI_API_KEY=...

# ===== Admin Control Service =====
ADMIN_SERVICE_URL=http://admin-service:8000
PARENT_ALERT_WEBHOOK=  # Optional: Webhook for alerts
ADMIN_ALERT_WEBHOOK=   # Optional: Webhook for admin alerts

# ===== Signal Bridge =====
SIGNAL_CLI_REST_API_URL=http://signal-cli-rest-api:8080
SIGNAL_BRIDGE_PORT=7000
```

### Organization Configuration

**Location:** `docker/services/admin-control/organization_config.py`

**Full Configuration Options:**
```python
"user@example.com": {
    # ===== Identity =====
    "role": "admin",  # admin, standard, restricted
    "litellm_key": "sk-user-unique-key",  # Must be unique per user

    # ===== Model Access =====
    "allowed_models": [
        # Local models (self-hosted)
        "ollama/llama3.1:70b",
        "ollama/llama3.1:8b",
        "ollama/mistral:7b",
        "ollama/phi3:mini",

        # Cloud models (second-party, privacy-enhanced)
        "bedrock/claude-3-5-sonnet",
        "azure/gpt-4",

        # Cloud models (third-party, direct APIs)
        "gpt-4",
        "gpt-3.5-turbo",
        "claude-3-sonnet-20240229",

        # Or use "*" to allow all models (admin only)
    ],

    # ===== Budget & Cost Control =====
    "monthly_budget": 100.00,  # USD per month, enforced by LiteLLM

    # ===== Privacy & Content Filtering =====
    "privacy_mode": "balanced",  # strict, balanced, flexible
    # - strict: Only local models, cloud completely blocked
    # - balanced: Sensitive content stays local, routine can use cloud
    # - flexible: User chooses (subject to allowed_models)

    "cloud_allowed": True,  # Master switch for cloud access
    "content_filter": False,  # Enable content filtering (future feature)

    # ===== Signal-Specific =====
    "signal_enabled": True,  # Enable Signal access for this user
    "signal_phone_numbers": [
        "+19876543210",  # Can have multiple phone numbers
        "+15551234567",
    ],
    "signal_rate_limits": {
        "messages_per_hour": 20,
        "messages_per_day": 200,
        "max_context_messages": 10,  # How many messages to keep in context
    },

    # ===== Future Features =====
    "approval_required": False,  # Require admin approval for sensitive requests
    "can_review_all_users": False,  # Can view other users' conversations (admin only)
}
```

### LiteLLM Configuration

**Location:** `docker/litellm-config.yaml`

**Example Configuration:**
```yaml
model_list:
  # ===== Local Models (Ollama) =====
  - model_name: ollama/llama3.1:70b
    litellm_params:
      model: ollama/llama3.1:70b
      api_base: ${OLLAMA_HOST}

  - model_name: ollama/llama3.1:8b
    litellm_params:
      model: ollama/llama3.1:8b
      api_base: ${OLLAMA_HOST}

  - model_name: ollama/mistral:7b
    litellm_params:
      model: ollama/mistral:7b
      api_base: ${OLLAMA_HOST}

  # ===== AWS Bedrock (Second-Party) =====
  - model_name: bedrock/claude-3-5-sonnet
    litellm_params:
      model: bedrock/anthropic.claude-3-5-sonnet-20240620-v1:0
      aws_region_name: ${AWS_REGION}
      # Uses AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY from environment

  # ===== OpenAI (Third-Party) =====
  - model_name: gpt-4
    litellm_params:
      model: gpt-4
      api_key: ${OPENAI_API_KEY}

  - model_name: gpt-3.5-turbo
    litellm_params:
      model: gpt-3.5-turbo
      api_key: ${OPENAI_API_KEY}

  # ===== Anthropic (Third-Party) =====
  - model_name: claude-3-sonnet-20240229
    litellm_params:
      model: claude-3-sonnet-20240229
      api_key: ${ANTHROPIC_API_KEY}

# ===== Router Settings =====
router_settings:
  redis_host: ${REDIS_HOST}
  redis_port: ${REDIS_PORT}
  enable_caching: true
  cache_ttl: 3600  # 1 hour

# ===== Budget Settings =====
litellm_settings:
  max_budget: 10000  # Global maximum (safety limit)
  budget_duration: 30d
  success_callback: ["langfuse"]
  failure_callback: ["langfuse"]
```

### Docker Compose Configuration

**Full docker-compose.yml:**
```yaml
version: '3.8'

services:
  # ===== Database Services =====
  postgres:
    image: postgres:15
    container_name: postgres
    environment:
      - POSTGRES_USER=${POSTGRES_USER}
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
      - POSTGRES_DB=${POSTGRES_DB}
    volumes:
      - postgres-data:/var/lib/postgresql/data
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    container_name: redis
    ports:
      - "6379:6379"
    command: redis-server --requirepass ${REDIS_PASSWORD:-}
    volumes:
      - redis-data:/data
    restart: unless-stopped

  # ===== Observability =====
  langfuse-server:
    image: langfuse/langfuse:2
    container_name: langfuse
    ports:
      - "3001:3000"
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      - DATABASE_URL=postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/langfuse
      - NEXTAUTH_SECRET=${NEXTAUTH_SECRET}
      - NEXTAUTH_URL=${NEXTAUTH_URL}
      - SALT=${SALT}
      - TELEMETRY_ENABLED=false
    restart: unless-stopped

  # ===== Core Services =====
  litellm:
    image: ghcr.io/berriai/litellm:v1.79.1-stable
    container_name: litellm
    ports:
      - "4000:4000"
    depends_on:
      - redis
    environment:
      - REDIS_HOST=${REDIS_HOST}
      - REDIS_PORT=${REDIS_PORT}
      - REDIS_PASSWORD=${REDIS_PASSWORD:-}
      - OPENAI_API_KEY=${OPENAI_API_KEY:-}
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY:-}
      - AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID:-}
      - AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY:-}
      - AWS_REGION_NAME=${AWS_REGION}
      - LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}
      - LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
      - LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
      - OLLAMA_HOST=${OLLAMA_HOST}
    volumes:
      - ./docker/litellm-config.yaml:/app/config.yaml:ro
    command: --config /app/config.yaml --port 4000 --detailed_debug
    restart: unless-stopped

  admin-service:
    build: ./docker/services/admin-control
    container_name: admin-service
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
      - PARENT_ALERT_WEBHOOK=${PARENT_ALERT_WEBHOOK:-}
      - ADMIN_ALERT_WEBHOOK=${ADMIN_ALERT_WEBHOOK:-}
    volumes:
      - ./docker/services/admin-control:/app:ro
    restart: unless-stopped

  # ===== Signal Services =====
  signal-cli-rest-api:
    image: bbernhard/signal-cli-rest-api:latest
    container_name: signal-cli-rest-api
    ports:
      - "8080:8080"
    environment:
      - MODE=json-rpc  # or 'normal' for polling mode
    volumes:
      - signal-data:/home/.local/share/signal-cli
    restart: unless-stopped

  signal-adapter:
    build: ./docker/services/signal-adapter
    container_name: signal-adapter
    ports:
      - "7000:7000"
    depends_on:
      - signal-cli-rest-api
      - admin-service
      - redis
    environment:
      - SIGNAL_CLI_REST_API_URL=http://signal-cli-rest-api:8080
      - SIGNAL_PHONE_NUMBER=${SIGNAL_PHONE_NUMBER}
      - REDIS_HOST=${REDIS_HOST}
      - REDIS_PORT=${REDIS_PORT}
      - REDIS_PASSWORD=${REDIS_PASSWORD:-}
      - ADMIN_SERVICE_URL=http://admin-service:8000
    volumes:
      - ./docker/services/signal-adapter:/app:ro
    restart: unless-stopped

volumes:
  postgres-data:
  redis-data:
  signal-data:
```

---

## Testing

### Functional Tests

**1. Basic Message Test**
```
Send to bot: "Hello"
Expected: Greeting response within 5 seconds
```

**2. Model Selection Test**
```
Send: "/models"
Expected: List of available models

Send: "/model ollama/llama3.1:8b"
Expected: Confirmation of model switch

Send: "Test message"
Expected: Response from llama3.1:8b
```

**3. Context Test**
```
Send: "My favorite color is blue"
Expected: Response acknowledging

Send: "What's my favorite color?"
Expected: "Your favorite color is blue" (uses context)

Send: "/clear"
Expected: Context cleared confirmation

Send: "What's my favorite color?"
Expected: "I don't know" (context forgotten)
```

**4. Rate Limit Test**
```
Send 21 messages rapidly (if limit is 20/hour)
Expected: 21st message returns error "Hourly limit exceeded"
```

**5. Usage Stats Test**
```
Send: "/usage"
Expected: Display of current usage (messages, cost, privacy score)
```

### Performance Tests

**1. Response Latency**
```bash
# Send message and measure time
time echo "What is 2+2?" | signal-cli -u +1234567890 send +9876543210

# Expected:
# - Local model: 2-5 seconds
# - Cloud model: 3-8 seconds
```

**2. Concurrent Users**
```bash
# Simulate 10 concurrent users
for i in {1..10}; do
  (echo "Hello $i" | signal-cli send ... &)
done

# Expected: All messages processed without errors
```

**3. Long Message Handling**
```
Send: Very long text (> 1000 characters)
Expected: Response chunked into multiple Signal messages
```

### Integration Tests

**1. Admin Service Integration**
```bash
# Test admin service directly
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "X-User-Email: your@email.com" \
  -d '{
    "model": "ollama/llama3.1:8b",
    "messages": [{"role": "user", "content": "Hello"}]
  }'

# Expected: JSON response with AI completion
```

**2. LiteLLM Integration**
```bash
# Test LiteLLM directly
curl -X POST http://localhost:4000/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer ${LITELLM_MASTER_KEY}" \
  -d '{
    "model": "ollama/llama3.1:8b",
    "messages": [{"role": "user", "content": "Hello"}]
  }'

# Expected: OpenAI-compatible response
```

**3. Langfuse Logging**
```
1. Send message via Signal
2. Open Langfuse UI: http://localhost:3001
3. Check for new trace with:
   - user_id: your@email.com
   - metadata.source: signal
   - model: ollama/llama3.1:8b
```

---

## Operations

### Daily Operations

**View Logs:**
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f signal-adapter
docker-compose logs -f admin-service

# Last 100 lines
docker-compose logs --tail=100 litellm
```

**Check Service Health:**
```bash
# All services status
docker-compose ps

# Health checks
curl http://localhost:8000/health  # Admin Service
curl http://localhost:4000/health  # LiteLLM
curl http://localhost:3001/api/public/health  # Langfuse
```

**Monitor Resource Usage:**
```bash
# Real-time resource usage
docker stats

# Disk usage
docker system df
docker volume ls
du -sh /var/lib/docker/volumes/*
```

### Maintenance

**Update Services:**
```bash
# Stop services
docker-compose down

# Pull latest images
docker-compose pull

# Rebuild custom services
docker-compose build

# Start with new versions
docker-compose up -d

# Verify everything works
docker-compose ps
docker-compose logs -f
```

**Clean Up:**
```bash
# Remove old images
docker image prune -a

# Remove unused volumes (careful!)
docker volume prune

# Remove everything (DESTRUCTIVE)
docker system prune -a --volumes
```

**Backup Data:**
```bash
# Backup PostgreSQL
docker exec postgres pg_dump -U ${POSTGRES_USER} ${POSTGRES_DB} > backup-$(date +%Y%m%d).sql

# Backup Redis (if persistence enabled)
docker exec redis redis-cli SAVE
docker cp redis:/data/dump.rdb backup-redis-$(date +%Y%m%d).rdb

# Backup configuration
tar -czf backup-config-$(date +%Y%m%d).tar.gz .env docker-compose.yml docker/
```

**Restore Data:**
```bash
# Restore PostgreSQL
docker exec -i postgres psql -U ${POSTGRES_USER} ${POSTGRES_DB} < backup-20250109.sql

# Restore Redis
docker cp backup-redis-20250109.rdb redis:/data/dump.rdb
docker-compose restart redis
```

### User Management

**Add New User:**
1. Edit `organization_config.py`
2. Add new user entry
3. Restart admin service: `docker-compose restart admin-service`
4. Test with new user's phone number

**Remove User:**
1. Remove user from `organization_config.py`
2. Restart admin service
3. User's phone number will be rejected

**Change User Limits:**
1. Edit user's `monthly_budget` or `signal_rate_limits`
2. Restart admin service
3. New limits take effect immediately

### Monitoring

**Langfuse Dashboard:**
```
1. Open http://localhost:3001
2. View real-time traces
3. Check costs by user
4. Analyze usage patterns
5. Track model performance
```

**Custom Alerts:**
```python
# Add to organization_config.py
"admin@example.com": {
    # ... existing config
    "webhook_alerts": {
        "budget_threshold": 80,  # Alert at 80% of budget
        "webhook_url": "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
    }
}
```

---

## Troubleshooting

### Signal Issues

**Problem: Bot doesn't receive messages**

**Solution:**
```bash
# Check signal-cli-rest-api logs
docker-compose logs signal-cli-rest-api

# Verify Signal registration
docker exec -it signal-cli-rest-api sh
signal-cli -u +1234567890 listAccounts
# Should show your bot number

# Test receive manually
signal-cli -u +1234567890 receive

# Check webhook (if using)
curl http://localhost:8080/v1/about
```

**Problem: Bot registered but can't send messages**

**Solution:**
```bash
# Check if number is verified
docker exec signal-cli-rest-api signal-cli -u +1234567890 getUserStatus +9876543210

# Re-verify if needed
signal-cli -u +1234567890 register
signal-cli -u +1234567890 verify CODE
```

### LLM Issues

**Problem: "Model not found" error**

**Solution:**
```bash
# Check Ollama is running
curl http://localhost:11434/api/tags

# Pull model if missing
ollama pull llama3.1:8b

# Verify LiteLLM config
docker exec litellm cat /app/config.yaml

# Check logs
docker-compose logs litellm
```

**Problem: Slow responses**

**Solution:**
```bash
# Check model is loaded
ollama ps

# Check system resources
docker stats ollama  # If running Ollama in Docker
top  # If running Ollama on host

# Use smaller model
# Switch from llama3.1:70b to llama3.1:8b
```

**Problem: "Budget exceeded" error**

**Solution:**
```python
# Increase budget in organization_config.py
"monthly_budget": 200.00  # Increase this

# OR reset spend (if new month)
# LiteLLM automatically resets monthly
# Or manually:
# docker exec postgres psql -U user -d enclave -c "DELETE FROM litellm_spendlogs WHERE api_key='sk-user-001'"
```

### Authentication Issues

**Problem: "Phone number not registered" error**

**Solution:**
```python
# Check organization_config.py
# Make sure phone number exactly matches (including +1 prefix)
"signal_phone_numbers": [
    "+19876543210"  # Must match exactly
]

# Restart admin service after changes
docker-compose restart admin-service
```

### Database Issues

**Problem: PostgreSQL connection errors**

**Solution:**
```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check PostgreSQL logs
docker-compose logs postgres

# Test connection
docker exec -it postgres psql -U ${POSTGRES_USER} -d ${POSTGRES_DB}

# Recreate database (DESTRUCTIVE)
docker-compose down
docker volume rm enclave-ai_postgres-data
docker-compose up -d
```

**Problem: Redis connection errors**

**Solution:**
```bash
# Check Redis is running
docker-compose ps redis

# Test connection
docker exec -it redis redis-cli ping
# Should return: PONG

# Check password (if set)
docker exec -it redis redis-cli -a ${REDIS_PASSWORD} ping

# Restart Redis
docker-compose restart redis
```

### Performance Issues

**Problem: High memory usage**

**Solution:**
```bash
# Check memory usage
docker stats

# Reduce Ollama model size (use 8B instead of 70B)
ollama pull llama3.1:8b

# Limit Docker memory
# Edit /etc/docker/daemon.json:
{
  "default-runtime": "runc",
  "storage-opts": ["overlay2.size=50G"],
  "default-ulimits": {
    "memlock": {
      "Name": "memlock",
      "Hard": -1,
      "Soft": -1
    }
  }
}
```

**Problem: High CPU usage**

**Solution:**
```bash
# Limit concurrent requests
# Edit docker-compose.yml for litellm:
environment:
  - MAX_PARALLEL_REQUESTS=5

# Use smaller model
# Switch from 70B to 8B in organization_config.py
```

### Networking Issues

**Problem: Services can't reach each other**

**Solution:**
```bash
# Check Docker network
docker network ls
docker network inspect enclave-ai_default

# Restart networking
docker-compose down
docker-compose up -d

# Check firewall (if applicable)
sudo ufw status
sudo ufw allow 4000  # LiteLLM
sudo ufw allow 8000  # Admin Service
```

---

## Production Deployment

### Security Hardening

**1. Use HTTPS for all public endpoints**
```bash
# Get SSL certificate
sudo certbot certonly --standalone -d your-domain.com

# Update docker-compose.yml for webhook
signal-cli-rest-api:
  volumes:
    - /etc/letsencrypt:/etc/letsencrypt:ro
```

**2. Set strong passwords**
```bash
# Generate strong secrets
POSTGRES_PASSWORD=$(openssl rand -base64 32)
REDIS_PASSWORD=$(openssl rand -base64 32)
LITELLM_MASTER_KEY=$(openssl rand -hex 32)

# Update .env
```

**3. Firewall configuration**
```bash
# Ubuntu/Debian
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 443  # HTTPS only
sudo ufw enable
```

**4. Run as non-root**
```yaml
# In docker-compose.yml for each service:
user: "1000:1000"  # Your user ID
```

### Monitoring & Alerts

**Set up email alerts:**
```python
# In organization_config.py
ADMIN_ALERT_WEBHOOK = "https://your-webhook-service.com/alert"
```

**Monitor disk space:**
```bash
# Create cron job
echo "0 */6 * * * df -h | grep '/var/lib/docker' | awk '{if(\$5>\"+80%\") print \"Docker disk usage > 80%\"}' | mail -s 'Disk Alert' admin@example.com" | crontab -
```

### Backup Automation

**Create backup script: `/usr/local/bin/enclave-backup.sh`**
```bash
#!/bin/bash
DATE=$(date +%Y%m%d-%H%M)
BACKUP_DIR="/backup/enclave"
mkdir -p $BACKUP_DIR

# Backup PostgreSQL
docker exec postgres pg_dump -U enclave enclave > $BACKUP_DIR/postgres-$DATE.sql

# Backup Redis
docker exec redis redis-cli SAVE
docker cp redis:/data/dump.rdb $BACKUP_DIR/redis-$DATE.rdb

# Backup config
tar -czf $BACKUP_DIR/config-$DATE.tar.gz /opt/enclave-ai/.env /opt/enclave-ai/docker-compose.yml

# Upload to S3 (optional)
aws s3 sync $BACKUP_DIR s3://my-bucket/enclave-backups/

# Cleanup old backups (keep 30 days)
find $BACKUP_DIR -name "*.sql" -mtime +30 -delete
find $BACKUP_DIR -name "*.rdb" -mtime +30 -delete
find $BACKUP_DIR -name "*.tar.gz" -mtime +30 -delete

echo "Backup completed: $DATE"
```

**Add to crontab:**
```bash
chmod +x /usr/local/bin/enclave-backup.sh
echo "0 2 * * * /usr/local/bin/enclave-backup.sh >> /var/log/enclave-backup.log 2>&1" | crontab -
```

---

## Getting Help

- **Documentation:** Read the [ARCHITECTURE.md](./ARCHITECTURE.md) for technical details
- **GitHub Issues:** https://github.com/yourusername/enclave-ai/issues
- **Discussions:** https://github.com/yourusername/enclave-ai/discussions
- **Email:** support@enclave.ai

---

**Congratulations!** You now have a fully functional privacy-first AI assistant running through Signal. Enjoy your conversations!
