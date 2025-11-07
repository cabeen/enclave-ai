# Enclave AI - Implementation Guide

Complete step-by-step guide to deploying your privacy-first LLM platform.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Privacy Tiers](#privacy-tiers)
3. [Prerequisites](#prerequisites)
4. [Week 1: Cloud-Based System](#week-1-cloud-based-system)
5. [Week 2: Add Local Models](#week-2-add-local-models)
6. [Configuration Examples](#configuration-examples)
7. [Admin Control Service](#admin-control-service)
8. [Monitoring & Compliance](#monitoring--compliance)

---

## Architecture Overview

### High-Level Architecture

```
┌───────────────────────────────────────────────────────────┐
│                      Team Members                          │
│                  (Web Browser / Mobile)                    │
└───────────────────────────┬───────────────────────────────┘
                            │ HTTPS
                            ▼
┌───────────────────────────────────────────────────────────┐
│                Cloud Instance (AWS/Azure/GCP)             │
│                                                           │
│  ┌──────────────────────────────────────────────────┐   │
│  │         LibreChat (Frontend)                     │   │
│  │  ✅ Multi-user auth                              │   │
│  │  ✅ Chat UI + conversation history               │   │
│  │  ✅ Multi-modal support (images, PDFs)           │   │
│  │  ✅ MongoDB storage                              │   │
│  └─────────────────┬────────────────────────────────┘   │
│                    │ OpenAI-compatible API                │
│                    ▼                                      │
│  ┌──────────────────────────────────────────────────┐   │
│  │   Admin Control Service (FastAPI) ~300 lines     │   │
│  │  - Role-based permissions                        │   │
│  │  - Privacy routing (sensitivity detection)       │   │
│  │  - Multi-modal controls                          │   │
│  │  - Enhanced logging to Langfuse                  │   │
│  └─────────────────┬────────────────────────────────┘   │
│                    │                                      │
│                    ▼                                      │
│  ┌──────────────────────────────────────────────────┐   │
│  │         LiteLLM Proxy (Core Intelligence)        │   │
│  │  ✅ Unified API for all providers                │   │
│  │  ✅ Built-in cost tracking per user              │   │
│  │  ✅ Automatic retries + fallbacks                │   │
│  │  ✅ Budget enforcement                           │   │
│  │  ✅ Request caching                              │   │
│  │  ✅ Multi-modal pass-through                     │   │
│  └──────┬──────────────┬───────────────┬────────────┘   │
│         │              │               │                 │
│         │ Tailscale    │ AWS           │ HTTPS           │
│         ▼              ▼               ▼                 │
│  ┌───────────┐  ┌────────────┐  ┌─────────────────┐   │
│  │ Langfuse  │  │ PostgreSQL │  │                 │   │
│  │(Monitor)  │  │ (Logs)     │  │                 │   │
│  └───────────┘  └────────────┘  │                 │   │
└───────────────────────────────────────────────────────────┘
         │                │               │
         │ Tailscale VPN  │ AWS SDK      │ HTTPS
         ▼                ▼               ▼
┌─────────────────┐  ┌────────────┐  ┌──────────────┐
│ Local Server    │  │ AWS Bedrock│  │ Direct APIs  │
│                 │  │ Azure      │  │              │
│  Ollama         │  │ OpenAI     │  │ OpenAI       │
│  - Llama 3.1    │  │ Vertex AI  │  │ Anthropic    │
│  - LLaVA        │  │            │  │              │
│  90% requests   │  │  5-8%      │  │  2-5%        │
│  FREE           │  │  $$        │  │  $$$         │
└─────────────────┘  └────────────┘  └──────────────┘
Privacy ⭐⭐⭐     Enhanced ⭐⭐    Standard ⭐
```

---

## Privacy Tiers

### Tier 1: Local Only (Maximum Privacy) ⭐⭐⭐

**Privacy Level**: Zero data leaves your network
**Cost**: Hardware + electricity only
**Quality**: Excellent for most tasks

**When to use**:
- PHI (Protected Health Information) - HIPAA compliance
- PII (Personally Identifiable Information)
- Intellectual property / trade secrets
- Attorney-client privileged communications
- Any data that MUST NOT leave your infrastructure

**Models**:
- **Text**: Llama 3.1 70B/8B, Mistral 7B, Phi-3, CodeLlama
- **Vision**: LLaVA 13B/34B, BakLLaVA
- **Cost**: Free after hardware purchase

**Configuration**:
```python
"provider@healthcare.com": {
    "privacy_mode": "strict",
    "cloud_allowed": False,
    "allowed_models": ["ollama/llama3.1:70b", "ollama/llava:13b"],
    "monthly_budget": 0.00
}
```

---

### Tier 2: Privacy-Enhanced Cloud ⭐⭐

**Privacy Level**: Data stays in YOUR cloud account, not shared with AI vendors
**Cost**: Moderate (cloud compute + model costs)
**Quality**: Best available models (GPT-4, Claude 3)

**When to use**:
- Complex tasks requiring best models
- Data can leave premise but must stay in your control
- Need enterprise SLAs and guarantees
- Regulatory requirements for data residency

#### Option A: AWS Bedrock

**Benefits**:
- Claude 3 models (Opus, Sonnet, Haiku)
- Llama models available
- Data stays in your AWS VPC
- Your encryption keys (KMS)
- Your audit logs (CloudTrail)
- Anthropic NEVER sees your data

**Setup**:
```python
# LiteLLM configuration
model_list:
  - model_name: bedrock/claude-3-opus
    litellm_params:
      model: anthropic.claude-3-opus-20240229-v1:0
      aws_access_key_id: ${AWS_ACCESS_KEY_ID}
      aws_secret_access_key: ${AWS_SECRET_ACCESS_KEY}
      aws_region_name: us-east-1
```

**Pricing**: ~$15/million input tokens, ~$75/million output tokens (Claude 3 Opus)

#### Option B: Azure OpenAI

**Benefits**:
- GPT-4, GPT-3.5 models
- Data stays in your Azure tenant
- Microsoft privacy commitments
- No training on your data
- Enterprise support

**Setup**:
```python
# LiteLLM configuration
model_list:
  - model_name: azure/gpt-4
    litellm_params:
      model: azure/gpt-4
      api_base: https://your-resource.openai.azure.com
      api_key: ${AZURE_OPENAI_API_KEY}
      api_version: "2024-02-15-preview"
```

**Pricing**: Similar to OpenAI direct, with enterprise discounts

#### Option C: Google Vertex AI

**Benefits**:
- Gemini, PaLM models
- Data stays in your GCP project
- Google Cloud security
- Integration with GCP services

**Setup**:
```python
# LiteLLM configuration
model_list:
  - model_name: vertex_ai/gemini-pro
    litellm_params:
      model: gemini-pro
      vertex_project: your-project-id
      vertex_location: us-central1
```

**Configuration Example**:
```python
"engineer@company.com": {
    "privacy_mode": "balanced",
    "cloud_allowed": True,
    "cloud_tier": "bedrock",  # or "azure" or "vertex_ai"
    "allowed_models": [
        "ollama/llama3.1:70b",      # Local first
        "bedrock/claude-3-sonnet"    # Cloud fallback
    ],
    "monthly_budget": 50.00
}
```

---

### Tier 3: Direct Cloud APIs ⭐

**Privacy Level**: Data goes to AI vendor
**Cost**: Standard API pricing
**Quality**: Latest models, fastest updates

**When to use**:
- Non-sensitive general queries
- Latest model features needed
- Acceptable to share data with vendor
- Cost-effective for low-volume use

**Providers**:
- OpenAI (GPT-4, GPT-3.5, DALL-E)
- Anthropic (Claude 3 direct)

**Configuration**:
```python
"user@organization.com": {
    "privacy_mode": "flexible",
    "cloud_allowed": True,
    "cloud_tier": "direct",
    "allowed_models": [
        "ollama/llama3.1:8b",       # Try local first
        "gpt-4",                     # Fallback to OpenAI
        "claude-3-opus-20240229"     # Or Anthropic
    ],
    "monthly_budget": 100.00
}
```

---

## Prerequisites

### Hardware Requirements

**Local Server** (choose one):
- Mac Studio with M1/M2 (64GB+ RAM recommended)
- Linux workstation with NVIDIA GPU (24GB+ VRAM)
- Used server with GPU (e.g., Dell PowerEdge with Tesla/A100)

**Cloud Instance**:
- AWS EC2 t3.large or t3.xlarge (4-8 GB RAM)
- Azure B2s/B2ms (similar specs)
- GCP n1-standard-2 or better
- Any VPS with 4GB+ RAM

### Software Requirements

- Docker and Docker Compose
- Git
- Tailscale account (free for up to 100 devices)

### Cloud Accounts (optional, choose based on privacy tier)

**For Privacy-Enhanced Cloud (Tier 2)**:
- AWS account (for Bedrock)
- OR Azure account (for Azure OpenAI)
- OR GCP account (for Vertex AI)

**For Direct APIs (Tier 3)**:
- OpenAI API key
- OR Anthropic API key

---

## Week 1: Cloud-Based System

### Day 1-2: Cloud Infrastructure Setup

#### Step 1: Provision Cloud Instance

**AWS EC2**:
```bash
# Launch t3.large instance with Ubuntu 22.04
aws ec2 run-instances \
  --image-id ami-0c7217cdde317cfec \
  --instance-type t3.large \
  --key-name your-key \
  --security-group-ids sg-xxxxx \
  --subnet-id subnet-xxxxx

# Allocate Elastic IP (optional)
aws ec2 allocate-address

# Associate with instance
aws ec2 associate-address \
  --instance-id i-xxxxx \
  --allocation-id eipalloc-xxxxx
```

**Azure VM**:
```bash
# Create resource group
az group create --name enclave-ai --location eastus

# Create VM
az vm create \
  --resource-group enclave-ai \
  --name enclave-ai-vm \
  --image Ubuntu2204 \
  --size Standard_B2ms \
  --admin-username azureuser \
  --generate-ssh-keys

# Open port 443
az vm open-port --port 443 \
  --resource-group enclave-ai \
  --name enclave-ai-vm
```

#### Step 2: Install Docker

```bash
# SSH into your cloud instance
ssh user@your-instance-ip

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Add user to docker group
sudo usermod -aG docker $USER
# Log out and back in for group change to take effect
```

#### Step 3: Deploy Infrastructure

Create `docker-compose.yml`:
```yaml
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
      - admin-service
    environment:
      - MONGO_URI=mongodb://mongodb:27017/LibreChat
      - ALLOW_REGISTRATION=false
    volumes:
      - ./librechat.yaml:/app/librechat.yaml
    restart: unless-stopped

  # MongoDB for LibreChat
  mongodb:
    image: mongo:6
    container_name: mongodb
    volumes:
      - mongodb-data:/data/db
    restart: unless-stopped

  # Admin Control Service (your custom code)
  admin-service:
    build: ./admin-service
    container_name: admin-service
    ports:
      - "8000:8000"
    depends_on:
      - litellm
      - langfuse-server
      - postgres
    environment:
      - LITELLM_URL=http://litellm:4000
      - LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
      - LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
      - LANGFUSE_HOST=http://langfuse-server:3000
      - ADMIN_ALERT_WEBHOOK=${ADMIN_ALERT_WEBHOOK}
      - DATABASE_URL=postgresql://postgres:password@postgres:5432/enclave_ai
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
      - LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}
      - LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
      - LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
      # Cloud provider keys (add as needed)
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
      - AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID}
      - AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY}
      - AZURE_API_KEY=${AZURE_API_KEY}
    volumes:
      - ./litellm-config.yaml:/app/config.yaml
    command: ["--config", "/app/config.yaml", "--detailed_debug"]
    restart: unless-stopped

  # PostgreSQL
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

  # Langfuse for observability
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

Create `.env` file:
```bash
# LiteLLM Master Key
LITELLM_MASTER_KEY=sk-your-random-secret-key

# Langfuse Keys
LANGFUSE_PUBLIC_KEY=pk-lf-your-public-key
LANGFUSE_SECRET_KEY=sk-lf-your-secret-key
NEXTAUTH_SECRET=your-nextauth-secret
SALT=your-salt

# Cloud Provider Keys (add as needed based on privacy tier)

# Tier 2: Privacy-Enhanced Cloud
AWS_ACCESS_KEY_ID=your-aws-key           # For AWS Bedrock
AWS_SECRET_ACCESS_KEY=your-aws-secret    # For AWS Bedrock
AZURE_API_KEY=your-azure-key             # For Azure OpenAI

# Tier 3: Direct APIs
OPENAI_API_KEY=sk-your-openai-key        # Optional
ANTHROPIC_API_KEY=sk-ant-your-key        # Optional

# Webhooks
ADMIN_ALERT_WEBHOOK=https://your-webhook-url
```

Deploy:
```bash
docker-compose up -d
```

### Day 3-4: Configuration

See full configuration examples in the [Configuration Examples](#configuration-examples) section below.

### Day 5-6: Testing

1. Access LibreChat at `http://your-server:3000`
2. Create admin account
3. Test chat with cloud models
4. Verify budget limits
5. Check Langfuse logs at `http://your-server:3001`

**Deliverable**: Working cloud-based system

---

## Week 2: Add Local Models

### Day 7-8: Local Server Setup

#### Step 1: Install Tailscale

**On cloud instance**:
```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
# Note the Tailscale IP (e.g., 100.64.1.1)
```

**On local server (Mac Studio / Linux)**:
```bash
# Mac
brew install tailscale
sudo tailscale up

# Linux
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up

# Note the Tailscale IP (e.g., 100.64.1.2)
```

#### Step 2: Install Ollama

**Mac Studio**:
```bash
curl -fsSL https://ollama.ai/install.sh | sh

# Configure to accept external connections
export OLLAMA_HOST=0.0.0.0:11434
ollama serve &
```

**Linux with GPU**:
```bash
curl -fsSL https://ollama.ai/install.sh | sh

# Configure systemd service
sudo systemctl edit ollama

# Add:
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"

sudo systemctl restart ollama
```

#### Step 3: Download Models

**Text models**:
```bash
ollama pull llama3.1:70b   # 40GB - Best quality
ollama pull llama3.1:8b    # 4.7GB - Fast, good quality
ollama pull mistral:7b     # 4.1GB - Efficient
ollama pull phi3:mini      # 2.3GB - Very fast
ollama pull codellama:34b  # 19GB - Code assistant
```

**Vision models**:
```bash
ollama pull llava:13b      # 8GB - Good vision, balanced
ollama pull llava:34b      # 20GB - Better vision quality
ollama pull bakllava       # 4.5GB - Alternative vision model
```

**Test connectivity from cloud**:
```bash
# From cloud instance, test Tailscale connection
curl http://100.64.1.2:11434/v1/models

# Should return list of models
```

#### Step 4: Update LiteLLM Config

Add local models to `litellm-config.yaml` (see full config in next section).

#### Step 5: Test Local Routing

1. Send query to local model
2. Verify it routes via Tailscale
3. Check Langfuse for routing metrics
4. Test fallback logic (disable local, verify cloud fallback)

**Deliverable**: Hybrid system with 90% local routing

---

## Configuration Examples

### LiteLLM Configuration with All Privacy Tiers

```yaml
# litellm-config.yaml
model_list:
  # ===== TIER 1: LOCAL MODELS (Maximum Privacy) =====
  # Text models
  - model_name: ollama/llama3.1:70b
    litellm_params:
      model: ollama/llama3.1:70b
      api_base: http://100.64.1.2:11434  # Tailscale IP

  - model_name: ollama/llama3.1:8b
    litellm_params:
      model: ollama/llama3.1:8b
      api_base: http://100.64.1.2:11434

  - model_name: ollama/codellama:34b
    litellm_params:
      model: ollama/codellama:34b
      api_base: http://100.64.1.2:11434

  # Vision models (local)
  - model_name: ollama/llava:13b
    litellm_params:
      model: ollama/llava:13b
      api_base: http://100.64.1.2:11434
      supports_vision: true

  # ===== TIER 2: PRIVACY-ENHANCED CLOUD =====
  # AWS Bedrock (data in YOUR AWS)
  - model_name: bedrock/claude-3-opus
    litellm_params:
      model: anthropic.claude-3-opus-20240229-v1:0
      aws_access_key_id: ${AWS_ACCESS_KEY_ID}
      aws_secret_access_key: ${AWS_SECRET_ACCESS_KEY}
      aws_region_name: us-east-1
      supports_vision: true
      drop_params: true

  - model_name: bedrock/claude-3-sonnet
    litellm_params:
      model: anthropic.claude-3-sonnet-20240229-v1:0
      aws_access_key_id: ${AWS_ACCESS_KEY_ID}
      aws_secret_access_key: ${AWS_SECRET_ACCESS_KEY}
      aws_region_name: us-east-1
      supports_vision: true
      drop_params: true

  # Azure OpenAI (data in YOUR Azure)
  - model_name: azure/gpt-4
    litellm_params:
      model: azure/gpt-4
      api_base: https://your-resource.openai.azure.com
      api_key: ${AZURE_API_KEY}
      api_version: "2024-02-15-preview"
      drop_params: true

  - model_name: azure/gpt-4-vision
    litellm_params:
      model: azure/gpt-4-vision-preview
      api_base: https://your-resource.openai.azure.com
      api_key: ${AZURE_API_KEY}
      api_version: "2024-02-15-preview"
      supports_vision: true
      drop_params: true

  # ===== TIER 3: DIRECT CLOUD APIs =====
  # OpenAI Direct
  - model_name: gpt-4
    litellm_params:
      model: gpt-4
      api_key: ${OPENAI_API_KEY}
      drop_params: true

  - model_name: gpt-4-vision-preview
    litellm_params:
      model: gpt-4-vision-preview
      api_key: ${OPENAI_API_KEY}
      supports_vision: true
      drop_params: true

  # Anthropic Direct
  - model_name: claude-3-opus-20240229
    litellm_params:
      model: claude-3-opus-20240229
      api_key: ${ANTHROPIC_API_KEY}
      supports_vision: true
      drop_params: true

general_settings:
  master_key: ${LITELLM_MASTER_KEY}
  database_url: postgresql://postgres:password@postgres:5432/litellm

  # Langfuse integration
  success_callback: ["langfuse"]
  langfuse_public_key: ${LANGFUSE_PUBLIC_KEY}
  langfuse_secret_key: ${LANGFUSE_SECRET_KEY}

  # Privacy settings
  drop_params: true
  allowed_metadata_fields: []

  # Caching
  cache: true
  cache_params:
    type: redis
    host: redis
    port: 6379
    ttl: 3600

  # Router settings
  router_settings:
    routing_strategy: "latency-based-routing"
    enable_pre_call_checks: true
    num_retries: 2

# Per-user budgets
api_key_config:
  sk-admin-001:
    user_id: "admin@organization.com"
    max_budget: 200.00
    budget_duration: "30d"
    models: ["*"]

  sk-member-001:
    user_id: "member@organization.com"
    max_budget: 50.00
    budget_duration: "30d"
    models:
      - "ollama/llama3.1:8b"
      - "ollama/llava:13b"
      - "bedrock/claude-3-sonnet"

# Fallback chains (privacy-aware)
router_general_settings:
  fallbacks:
    # Try local first, privacy-enhanced cloud second, direct last
    - primary: "ollama/llama3.1:70b"
      fallbacks: ["bedrock/claude-3-opus", "claude-3-opus-20240229"]

    - primary: "ollama/llava:13b"
      fallbacks: ["azure/gpt-4-vision", "gpt-4-vision-preview"]
```

### Organization-Specific Configurations

See README.md for complete examples for:
- Healthcare (HIPAA)
- Software companies (IP protection)
- Law firms (attorney-client privilege)
- Educational institutions (FERPA)
- Families (parental controls)

---

## Admin Control Service

Full implementation in [PRIVACY_MULTIMODAL_ADDITIONS.md](./docs/PRIVACY_MULTIMODAL_ADDITIONS.md).

Key features:
- Privacy-aware routing (sensitivity detection)
- Role-based permissions
- Multi-modal controls
- Budget enforcement
- Compliance logging

---

## Data Ownership & Portability

### Export Features

All conversation and usage data is fully exportable in standard formats with zero vendor lock-in.

#### 1. Conversation Export API

**Individual conversation export**:
```bash
# Export single conversation as JSON
curl -X GET http://your-server:8000/api/v1/export/conversation/{conversation_id} \
  -H "Authorization: Bearer {user_token}" \
  -H "Accept: application/json" \
  -o conversation.json

# Export as PDF
curl -X GET http://your-server:8000/api/v1/export/conversation/{conversation_id} \
  -H "Authorization: Bearer {user_token}" \
  -H "Accept: application/pdf" \
  -o conversation.pdf

# Export as CSV
curl -X GET http://your-server:8000/api/v1/export/conversation/{conversation_id} \
  -H "Authorization: Bearer {user_token}" \
  -H "Accept: text/csv" \
  -o conversation.csv
```

**Bulk export (all user data)**:
```bash
# Export all conversations for a user
curl -X GET http://your-server:8000/api/v1/export/user/{user_email}/all \
  -H "Authorization: Bearer {admin_token}" \
  -o user_data_export.zip

# Contents:
# - conversations/ (all conversations as JSON)
# - analytics.json (usage statistics)
# - costs.csv (detailed cost breakdown)
# - metadata.json (user settings, permissions)
```

#### 2. Export Formats

**JSON Format** (machine-readable):
```json
{
  "conversation_id": "conv_abc123",
  "user_email": "user@organization.com",
  "created_at": "2024-11-07T10:30:00Z",
  "updated_at": "2024-11-07T11:45:00Z",
  "messages": [
    {
      "role": "user",
      "content": "Analyze this quarterly report...",
      "timestamp": "2024-11-07T10:30:00Z",
      "attachments": ["report_q3.pdf"]
    },
    {
      "role": "assistant",
      "content": "Based on the Q3 report...",
      "timestamp": "2024-11-07T10:30:15Z",
      "model": "bedrock/claude-3-opus",
      "privacy_tier": "enhanced_cloud",
      "cost_usd": 0.0234
    }
  ],
  "metadata": {
    "total_messages": 12,
    "total_cost_usd": 0.156,
    "privacy_score": 0.83,
    "models_used": ["ollama/llama3.1:70b", "bedrock/claude-3-opus"]
  }
}
```

**CSV Format** (spreadsheet-compatible):
```csv
timestamp,role,content,model,privacy_tier,cost_usd
2024-11-07T10:30:00Z,user,"Analyze this quarterly report...",N/A,N/A,0
2024-11-07T10:30:15Z,assistant,"Based on the Q3 report...",bedrock/claude-3-opus,enhanced_cloud,0.0234
```

**PDF Format** (human-readable archive):
- Formatted conversation with timestamps
- Model and privacy tier annotations
- Cost summary
- Metadata footer

#### 3. Admin Dashboard Export

**One-click export from web UI**:
1. Navigate to Conversations page
2. Select conversations (or "Export All")
3. Choose format (JSON/CSV/PDF)
4. Click "Export" → Downloads ZIP file

**Scheduled exports**:
```python
# Configure automated exports (optional)
EXPORT_CONFIG = {
    "enabled": True,
    "schedule": "weekly",  # daily, weekly, monthly
    "formats": ["json", "csv"],
    "storage": "s3://your-bucket/exports/",
    "retention_days": 365
}
```

#### 4. GDPR Compliance - Data Subject Rights

**Right to Access**:
- Users can export all their data anytime
- No waiting period, instant download
- Complete conversation history included

**Right to Portability**:
- Standard JSON format (machine-readable)
- CSV for easy import to other systems
- No proprietary formats, no lock-in

**Right to Erasure** (Right to be Forgotten):
```bash
# Delete user and all associated data
curl -X DELETE http://your-server:8000/api/v1/user/{user_email} \
  -H "Authorization: Bearer {admin_token}"

# Confirmation response:
{
  "status": "deleted",
  "user_email": "user@organization.com",
  "deleted_items": {
    "conversations": 47,
    "messages": 1823,
    "usage_logs": 1823,
    "metadata": 1
  },
  "deleted_at": "2024-11-07T12:00:00Z"
}
```

#### 5. E-Discovery & Legal Compliance

**For law firms and legal departments**:

Export conversations with legal metadata:
```bash
# Export with chain-of-custody metadata
curl -X GET http://your-server:8000/api/v1/export/legal/{case_id} \
  -H "Authorization: Bearer {admin_token}" \
  -o case_export.zip

# Includes:
# - SHA-256 checksums for integrity
# - Export timestamp and admin signature
# - Unmodified original format
# - Audit trail of all accesses
```

**E-discovery ready format**:
- Searchable text format
- Metadata preservation
- Timestamped audit trail
- Tamper-evident checksums

#### 6. Backup & Archive

**Regular automated backups**:
```yaml
# docker-compose.yml addition
services:
  backup-service:
    image: enclave-ai/backup:latest
    environment:
      - BACKUP_SCHEDULE=0 2 * * *  # Daily at 2am
      - BACKUP_RETENTION_DAYS=90
      - BACKUP_LOCATION=s3://your-bucket/backups/
    volumes:
      - mongodb-data:/data/mongodb:ro
      - postgres-data:/data/postgres:ro
```

**Manual backup**:
```bash
# Export entire system (all users, all data)
docker exec admin-service python -m scripts.export_all \
  --output /backups/full_export_$(date +%Y%m%d).zip

# Restore from backup
docker exec admin-service python -m scripts.import_all \
  --input /backups/full_export_20241107.zip
```

---

## Monitoring & Compliance

### Langfuse Dashboard

Access at `http://your-server:3001`

**Key Metrics**:
- Privacy score (% local requests)
- Cost per user
- Model usage distribution
- Latency by model
- Error rates

### Compliance Features

**HIPAA**:
- All PHI routes to local only
- Complete audit trail
- Encrypted communication (Tailscale + HTTPS)
- Export for patient records

**SOC 2**:
- Access controls (RBAC)
- Audit logs
- Encryption at rest and in transit
- Data export capabilities

**GDPR**:
- Data residency controls
- Right to access (instant export)
- Right to portability (standard formats)
- Right to erasure (complete deletion)
- User consent tracking

---

## Cost Analysis

See README.md for detailed cost breakdown.

**Summary**:
- Infrastructure: $35-70/month
- Local hardware: $500-4,000 one-time
- API costs with local models: $10-100/month (vs $100-1,000 without)

---

## Next Steps

1. Review [README.md](./README.md) for overview
2. Choose your privacy tier (Local only, Privacy-enhanced cloud, or Direct APIs)
3. Follow Week 1 guide to deploy cloud infrastructure
4. Follow Week 2 guide to add local models
5. Configure for your use case
6. Monitor and optimize

**Questions?** Open an issue on GitHub.
