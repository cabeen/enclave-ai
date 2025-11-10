# Enclave AI - Quick Start Guide (Signal Edition)

Get your Signal AI bot running in 30 minutes.

## Prerequisites

- Linux server, Mac, or Windows with WSL2
- Docker & Docker Compose installed
- Signal phone number for the bot (can be VoIP)
- Optional: Ollama installed for local models

## Quick Setup (Local)

### Step 1: Clone and Configure

```bash
# Clone repository
git clone https://github.com/yourusername/enclave-ai.git
cd enclave-ai

# Copy environment template
cp .env.example .env
```

### Step 2: Generate Secrets

```bash
# Generate secure random values
export POSTGRES_PASSWORD=$(openssl rand -hex 16)
export LITELLM_MASTER_KEY=$(openssl rand -hex 32)
export NEXTAUTH_SECRET=$(openssl rand -hex 32)
export SALT=$(openssl rand -hex 16)
export LANGFUSE_PUBLIC_KEY=pk-lf-$(openssl rand -hex 8)
export LANGFUSE_SECRET_KEY=sk-lf-$(openssl rand -hex 16)

# Update .env file
cat >> .env << EOF
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}
NEXTAUTH_SECRET=${NEXTAUTH_SECRET}
SALT=${SALT}
LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
EOF

# Set your Signal bot number
echo "SIGNAL_PHONE_NUMBER=+1234567890" >> .env
```

### Step 3: Start Services

```bash
# Start all services
cd docker
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

### Step 4: Install Ollama (Local Models)

**On Mac:**
```bash
brew install ollama
ollama serve  # Run in separate terminal or background

# Download a model
ollama pull llama3.1:8b
```

**On Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
systemctl start ollama

# Download a model
ollama pull llama3.1:8b
```

### Step 5: Register Signal Bot

```bash
# Register your Signal bot number
./scripts/register-signal.sh +1234567890

# Follow prompts to enter verification code from SMS
```

### Step 6: Add Your User

```bash
# Add yourself as a user
./scripts/add-user.sh your@email.com +19876543210 admin

# This creates entry in organization_config.py
```

### Step 7: Test It!

1. Open Signal on your phone
2. Send message to bot number: `Hello`
3. Wait 3-5 seconds
4. Receive AI response!

## AWS Deployment (Production)

For deploying to AWS with Terraform:

### Step 1: Configure Terraform

```bash
# Initialize Terraform
./main.sh init

# Edit terraform variables
vi terraform/aws/terraform.tfvars
```

**Required settings:**
- `ssh_key_name`: Your AWS SSH key name
- `allowed_ssh_cidr`: Your IP address (e.g., `["1.2.3.4/32"]`)

### Step 2: Deploy Infrastructure

```bash
# Preview changes
./main.sh plan

# Create infrastructure
./main.sh apply

# Note the public IP
./main.sh output
```

### Step 3: Install Services

```bash
# Install Docker on EC2 instance
./main.sh install

# Configure environment
./main.sh configure

# Start services
./main.sh start
```

### Step 4: Register Signal

```bash
# SSH to instance
./main.sh ssh

# Register Signal bot
cd /opt/enclave-ai
./scripts/register-signal.sh +1234567890
```

## Accessing Services

Get your instance IP:
```bash
./main.sh output  # For AWS deployment
# OR
docker-compose ps  # For local, services on localhost
```

**Service URLs:**
- **Langfuse Dashboard**: `http://<IP>:3001` - Analytics and logs
- **LiteLLM API**: `http://<IP>:4000` - Model proxy (internal)
- **Admin Service**: `http://<IP>:8000` - Control service (internal)
- **Signal CLI**: `http://<IP>:8080` - Signal interface (internal)

## Common Commands

### Local Deployment

```bash
# Check service health
docker-compose ps
./scripts/health-check.sh

# View logs
docker-compose logs -f
docker-compose logs -f signal-adapter

# Restart services
docker-compose restart
docker-compose restart admin-service

# Stop everything
docker-compose down

# Add more users
./scripts/add-user.sh alice@example.com +15551234567 standard
```

### AWS Deployment (via main.sh)

```bash
# Check system status
./main.sh status

# View logs
./main.sh logs
./main.sh logs signal-adapter

# SSH into instance
./main.sh ssh

# Restart services
./main.sh restart

# Run backup
./main.sh backup

# Destroy infrastructure (DANGEROUS!)
./main.sh destroy
```

## Configuration

### Add Cloud API Keys

Edit `.env` file:

```bash
# OpenAI
OPENAI_API_KEY=sk-...

# Anthropic
ANTHROPIC_API_KEY=sk-ant-...

# AWS Bedrock
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1

# Google AI
GEMINI_API_KEY=...
```

Then restart:
```bash
docker-compose restart litellm admin-service
```

### Configure User Permissions

Edit `docker/services/admin-control/organization_config.py`:

```python
ORGANIZATION_CONFIG = {
    "admin@example.com": {
        "role": "admin",
        "litellm_key": "sk-admin-001",
        "allowed_models": ["*"],  # All models
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "signal_phone_numbers": ["+12125551234"],
        "signal_rate_limits": {
            "messages_per_hour": 50,
            "messages_per_day": 500
        }
    }
}
```

Then restart admin-service:
```bash
docker-compose restart admin-service
```

## Troubleshooting

### Signal bot not receiving messages

```bash
# Check signal-cli logs
docker-compose logs signal-cli-rest-api

# Verify registration
docker exec signal-cli-rest-api signal-cli -u +1234567890 listAccounts

# Test send
docker exec signal-cli-rest-api signal-cli -u +1234567890 send +9876543210 -m "Test"
```

### LLM not responding

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Pull model if missing
ollama pull llama3.1:8b

# Check litellm logs
docker-compose logs litellm
```

### Services won't start

```bash
# Check all logs
docker-compose logs

# Check specific service
docker-compose logs admin-service

# Restart everything
docker-compose down
docker-compose up -d
```

### Out of disk space

```bash
# Check disk usage
df -h

# Clean up Docker
docker system prune -a
docker volume prune

# Check data volumes
du -sh /mnt/data/*
```

### Phone number not authorized

```bash
# Check organization_config.py
cat docker/services/admin-control/organization_config.py

# Verify phone number format (must match exactly with +)
# Re-add user with correct format
./scripts/add-user.sh user@email.com +19876543210 standard

# Restart admin-service
docker-compose restart admin-service
```

## Signal Commands

Once your bot is running, try these commands:

```
/help          - Show available commands
/models        - List available AI models
/model <name>  - Switch to specific model
/usage         - Show your usage stats
/status        - Current model and settings
/clear         - Clear conversation context
/new           - Start new conversation
```

## Next Steps

1. **Add more users** with `./scripts/add-user.sh`
2. **Configure cloud models** by adding API keys to `.env`
3. **Set up monitoring** via Langfuse dashboard (port 3001)
4. **Configure backups** with `./scripts/backup.sh` in cron
5. **Review architecture** in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Cost Optimization

**Free tier (local only):**
- Set `cloud_allowed: False` in organization_config.py
- Only use Ollama models
- Zero cost except electricity

**Hybrid (recommended):**
- 90% local (free)
- 10% cloud ($$) for complex tasks
- Typical cost: $5-20/user/month

**Cloud-only:**
- No local hardware needed
- All requests to cloud APIs
- Cost: $20-50/user/month

## Getting Help

- **Documentation**: See [docs/](docs/) folder
  - [README.md](docs/README.md) - Overview
  - [ARCHITECTURE.md](docs/ARCHITECTURE.md) - Technical design
  - [IMPLEMENTATION.md](docs/IMPLEMENTATION.md) - Detailed setup
- **Migration Guide**: See [MIGRATION_SUMMARY.md](MIGRATION_SUMMARY.md)
- **Issues**: https://github.com/yourusername/enclave-ai/issues

---

**Time to first message:** ~30 minutes
**Architecture:** Signal → Signal Bridge → Admin Service → LiteLLM → Models
**Status:** Production-ready for Signal interface
