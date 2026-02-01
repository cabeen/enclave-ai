# Enclave AI - Quick Start Guide (Signal Edition)

Get your Signal AI bot running in 30 minutes.

## Prerequisites

- Linux server, Mac, or Windows with WSL2
- Docker & Docker Compose installed
- Signal phone number for the bot (can be VoIP)
- Optional: Ollama installed for local models

## Quick Setup (Local)

### Step 1: Clone Repository

```bash
# Clone repository
git clone https://github.com/yourusername/enclave-ai.git
cd enclave-ai
```

### Step 2: Generate Environment Configuration

```bash
# Interactive script to generate .env with secure secrets
./scripts/generate-env.sh

# This will:
# - Generate secure random passwords and keys
# - Ask for your Signal bot phone number
# - Create .env file with all required configuration
```

### Step 3: Setup Environment Symlink

```bash
# Create symlink so docker-compose finds .env
cd docker
ln -sf ../.env .env
```

**Why**: Docker Compose looks for `.env` in the same directory as `docker-compose.yml`. This symlink points to the root `.env` file.

### Step 4: Start Services

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f
```

**What happens during startup:**
- PostgreSQL and Redis initialize
- LiteLLM starts and loads model configurations
- `litellm-init` service automatically creates user API keys (takes ~30-60 seconds)
- Other services start and connect

You can verify key creation completed:
```bash
docker-compose logs litellm-init

# Should see:
# ✅ LiteLLM API keys setup complete!
```

### Step 5: Install Ollama (Local Models)

**On Mac:**
```bash
brew install ollama
ollama serve  # Run in separate terminal or background

# Download models
ollama pull llama3.1:8b          # Chat model
ollama pull nomic-embed-text     # Required for document search (RAG)
```

**On Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
systemctl start ollama

# Download models
ollama pull llama3.1:8b          # Chat model
ollama pull nomic-embed-text     # Required for document search (RAG)
```

### Step 6: Register Signal Bot

Signal requires CAPTCHA for all new phone number registrations.

**1. Get CAPTCHA token:**
   - Open https://signalcaptchas.org/registration/generate.html
   - Complete the CAPTCHA challenge
   - Right-click "Open Signal" button → "Copy Link"
   - Extract the part **after** `signalcaptcha://` (starts with `signal-hcaptcha...`)

**2. Register your bot number:**

```bash
# Set your bot's phone number
BOT_PHONE_NUMBER=+12132451740  # Replace with your bot's number

# Register with CAPTCHA
curl -X POST -H "Content-Type: application/json" \
    -d '{"captcha": "signal-hcaptcha-...YOUR_TOKEN_HERE...", "use_voice": false}' \
    http://localhost:8080/v1/register/${BOT_PHONE_NUMBER}
```

**3. Verify with SMS code:**

Check your phone/Google Voice for the 6-digit verification code, then:

```bash
# Verify registration (replace 123456 with your code)
VERIFICATION_CODE=123456
curl -X POST http://localhost:8080/v1/register/${BOT_PHONE_NUMBER}/verify/${VERIFICATION_CODE}
```

**4. Confirm registration:**

```bash
# Check that bot is registered
curl http://localhost:8080/v1/accounts

# Should see your bot number in the list
```

**5. Set bot profile (name and avatar):**

This step sets the bot's display name and avatar in Signal.

```bash
# First, set the bot name via REST API
curl -X PUT http://localhost:8080/v1/profiles/${BOT_PHONE_NUMBER} \
  -H "Content-Type: application/json" \
  -d '{"name": "Enclave AI"}'

# Then, set the avatar using signal-cli directly
# (REST API avatar uploads are unreliable, so we use the CLI)

# Stop the REST API to release the database lock
docker-compose stop signal-cli-rest-api

# Run signal-cli to update profile with avatar
docker run --rm \
  --entrypoint signal-cli \
  --user 1000:1000 \
  -v docker_signal-data:/home/.local/share/signal-cli \
  -v "$(pwd)/docker/logo.png:/tmp/logo.png" \
  bbernhard/signal-cli-rest-api:latest \
  --config /home/.local/share/signal-cli \
  -a ${BOT_PHONE_NUMBER} updateProfile --name "Enclave AI" --avatar /tmp/logo.png

# Restart the REST API
docker-compose start signal-cli-rest-api
```

**Note:** The avatar should appear in Signal after sending a new message to the bot. You can use your own image by replacing `docker/logo.png` with your preferred avatar file.

### Step 7: Add Your User

Edit `docker/services/admin-control/organization_config.py` and add yourself:

```python
ORGANIZATION_CONFIG = {
    "your-username": {
        "role": "admin",
        "litellm_key": "sk-user-unique-id",  # Make this unique
        "allowed_models": ["*"],  # All models, or list specific ones
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "cloud_allowed": True,
        "signal_enabled": True,
        "registration_password": "mountain-river-2024",  # Give this to user
        "password_used": False,  # Will be set to True after registration
        "signal_rate_limits": {
            "messages_per_hour": 50,
            "messages_per_day": 500
        }
    }
}
```

**Important:** The `litellm_key` must also be created in LiteLLM's database. You have two options:

**Option 1: Add to setup script (recommended for new deployments)**

Edit `docker/scripts/setup-litellm-keys.sh` and add your key:
```bash
create_key "sk-user-unique-id" "your-username" 1000.00 '["*"]'
```

Then restart to create the key:
```bash
cd docker
docker-compose restart litellm-init
```

**Option 2: Create manually via API**

```bash
curl -X POST 'http://localhost:4000/key/generate' \
  -H "Authorization: Bearer ${LITELLM_MASTER_KEY}" \
  -H 'Content-Type: application/json' \
  -d '{
    "key": "sk-user-unique-id",
    "user_id": "your-username",
    "max_budget": 1000.00,
    "budget_duration": "30d",
    "models": ["*"]
  }'
```

Finally, restart admin-service:

```bash
cd docker
docker-compose restart admin-service
```

### Step 8: Verify Deployment

```bash
# Run comprehensive deployment test
./scripts/test-deployment.sh

# This checks:
# - All containers running
# - Services healthy
# - Signal bot registered
# - Users configured
```

### Step 9: Test It!

**First Time Setup (Register with your password):**

1. Open Signal on your phone
2. Send **any message** to bot number: `Hello`
3. Bot replies: "👋 Welcome! Please send your registration password"
4. Send your password: `mountain-river-2024`
5. Bot replies: "✅ Successfully registered! You can now use the bot"

**Now you can chat!**

6. Send a message: `What is the capital of France?`
7. Receive AI response!

**Available Commands:**
- `/help` - Show all commands
- `/models` - List available AI models
- `/model ollama/llama3.1:8b` - Switch models
- `/usage` - Check your usage stats
- `/clear` - Clear conversation history

**Monitor logs:**
```bash
cd docker
docker-compose logs -f signal-adapter
```

**Note:** Once you're registered, you don't need the password again. The system remembers your Signal ID.

### Step 10: Setup Langfuse (Observability Dashboard)

Langfuse provides a dashboard to monitor all LLM requests, costs, and performance.

**1. Create a Langfuse account:**
- Go to http://localhost:3001
- Click **Sign Up** and create an account (local, doesn't need real email)

**2. Create a project:**
- Click **"+ New Project"**
- Name it "Enclave AI" (or any name you prefer)

**3. Generate API keys:**
- Go to **Settings** (gear icon) → **API Keys**
- Click **"+ Create new API keys"**
- Copy the **Public Key** and **Secret Key**

**4. Update your `.env` file:**
```bash
# Edit .env file (in repository root)
LANGFUSE_PUBLIC_KEY=pk-lf-xxxxx   # Your generated public key
LANGFUSE_SECRET_KEY=sk-lf-xxxxx   # Your generated secret key
```

**5. Restart services to apply:**
```bash
cd docker
docker-compose up -d --force-recreate litellm
```

**6. Verify it's working:**
- Send a message to the bot
- Check http://localhost:3001 → **Traces** section
- You should see your conversation logged!

**Note:** If traces don't appear, make sure you don't have old `LANGFUSE_*` environment variables exported in your shell (run `unset LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY` if needed).

### Step 11: Setup Web Dashboard (Optional)

The Admin Dashboard provides a web-based interface for chat, document management, and system administration as an alternative to Signal.

**1. Create a dashboard admin user:**

```bash
# Connect to PostgreSQL
docker exec -it postgres psql -U enclave -d enclave

# Create admin user (change email and password as needed)
INSERT INTO users (email, password_hash, role, created_at)
VALUES (
    'admin@example.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.VTtYr0HZvUvKHi',  -- password: admin123
    'admin',
    NOW()
);

\q
```

**Note:** The default password above is `admin123`. For production, generate a proper bcrypt hash:
```python
import bcrypt
bcrypt.hashpw(b'your-secure-password', bcrypt.gensalt()).decode()
```

**2. Access the dashboard:**

- Go to `http://localhost:8001`
- Login with your admin credentials
- You'll see the dashboard with Chat, Documents, and Admin sections

**3. Using the Web Chat:**

- Click **Chat** in the sidebar
- Select a model from the dropdown (local models show a green shield icon)
- Start chatting! Conversations are saved automatically
- Use `/docs <query>` to search your uploaded documents

**4. Managing Documents:**

- Click **Documents** in the sidebar
- Upload PDF, DOCX, TXT, or Markdown files
- Documents are processed and indexed for RAG (Retrieval-Augmented Generation)
- Query your documents in chat using `/docs <query>`

**Admin Features:**
- **Dashboard**: System overview and health status
- **Users**: Manage user accounts and permissions
- **Status**: View service health and model availability
- **Activity**: Monitor recent system activity
- **Logs**: View system logs

## Accessing Services

**Service URLs (localhost):**
- **Admin Dashboard**: `http://localhost:8001` - Web UI for chat, documents, admin
- **Langfuse Dashboard**: `http://localhost:3001` - Analytics and logs
- **LiteLLM API**: `http://localhost:4000` - Model proxy (internal)
- **Admin Service**: `http://localhost:8000` - Control service (internal)
- **Signal CLI**: `http://localhost:8080` - Signal interface (internal)
- **Signal Adapter**: `http://localhost:7100` - Message processor (internal)

## Common Commands

All commands assume you're in the `docker/` directory (with symlinked `.env`).

```bash
cd docker

# Check service health
docker-compose ps
../scripts/health-check.sh

# View logs
docker-compose logs -f
docker-compose logs -f signal-adapter

# Restart services
docker-compose restart
docker-compose restart admin-service

# Stop everything
docker-compose down

# Start services
docker-compose up -d

# Add more users (from repo root)
cd ..
./scripts/add-user.sh alice@example.com +15551234567 standard
```

**Or use the CLI wrapper:**

```bash
./main.sh status    # Check system status
./main.sh logs      # View all logs
./main.sh restart   # Restart services
./main.sh health    # Run health check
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
        "registration_password": "mountain-river-2024",  # Give this to user
        "password_used": False,  # Will be set to True after registration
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

### Shell Environment Variables Override .env

Docker Compose uses both the `.env` file AND any exported environment variables from your shell. Shell variables take precedence, which can cause confusing issues.

**Symptoms:**
- Services use old/wrong API keys
- Langfuse shows "Invalid credentials" even with correct keys in `.env`
- Changes to `.env` don't seem to take effect

**Check for exported variables:**
```bash
# See if any service-related vars are exported
env | grep -E "LANGFUSE|ANTHROPIC|OPENAI|GEMINI|LITELLM"
```

**Fix:**
```bash
# Unset the conflicting variables
unset LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY
# Or for all service variables:
unset LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY ANTHROPIC_API_KEY OPENAI_API_KEY GEMINI_API_KEY

# Then recreate the containers
cd docker
docker-compose up -d --force-recreate
```

**Prevention:** Avoid running `export` with API keys in your terminal. If you need to test API keys, use a subshell or set them inline:
```bash
# Good: inline variable (doesn't persist)
ANTHROPIC_API_KEY=sk-xxx curl ...

# Bad: exported variable (persists and overrides .env)
export ANTHROPIC_API_KEY=sk-xxx
```

### Mac-Specific Issues

**Port 7000 already in use (macOS Control Center)**
- Signal Adapter uses port 7100 instead of 7000
- macOS Control Center uses port 7000 by default
- If you see "address already in use" errors, ensure you're using the latest docker-compose.yml

**Environment variables not loading**
```bash
# Always use --env-file when starting services
cd docker
docker-compose --env-file ../.env up -d
```

**Data directory not shared (/mnt/data)**
- Fixed in latest docker-compose.yml
- Uses Docker volumes instead of host paths
- Compatible with Mac, Linux, and Windows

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

### Registration password not working

```bash
# Check organization_config.py
cat docker/services/admin-control/organization_config.py

# Verify registration_password is set and password_used is False
# "registration_password": "mountain-river-2024",
# "password_used": False,

# If password_used is True, either:
# 1. Create a new user config with a new password
# 2. Or clear the UUID mapping in Redis:
#    docker exec -it redis redis-cli
#    DEL signal:uuid_to_username:<your-uuid>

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
