#!/bin/bash
set -e

# Script to generate .env file with secure random secrets
# Usage: ./scripts/generate-env.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../.env"

# Colors
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Generate Environment File${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Check if .env already exists
if [ -f "$ENV_FILE" ]; then
    echo -e "${YELLOW}⚠${NC} .env file already exists at: $ENV_FILE"
    read -p "Overwrite? (y/N): " CONFIRM
    if [[ ! $CONFIRM =~ ^[Yy]$ ]]; then
        echo "Cancelled"
        exit 0
    fi
    # Backup existing file
    cp "$ENV_FILE" "$ENV_FILE.backup.$(date +%Y%m%d_%H%M%S)"
    echo -e "${GREEN}✓${NC} Backed up existing .env file"
fi

echo -e "${BLUE}ℹ${NC} Generating secure random secrets..."
echo ""

# Generate secrets
POSTGRES_PASSWORD=$(openssl rand -hex 16)
REDIS_PASSWORD=$(openssl rand -hex 16)
LITELLM_MASTER_KEY=$(openssl rand -hex 32)
NEXTAUTH_SECRET=$(openssl rand -hex 32)
SALT=$(openssl rand -hex 16)
LANGFUSE_PUBLIC_KEY=pk-lf-$(openssl rand -hex 8)
LANGFUSE_SECRET_KEY=sk-lf-$(openssl rand -hex 16)

# Get Signal bot phone number
echo -e "${BLUE}ℹ${NC} Signal bot configuration"
echo ""
read -p "Enter Signal bot phone number (with +country code, e.g., +12125551234): " SIGNAL_PHONE_NUMBER

# Strip whitespace and invisible characters
SIGNAL_PHONE_NUMBER=$(echo "$SIGNAL_PHONE_NUMBER" | tr -d '[:space:]' | tr -cd '+0-9')

# Validate phone number format
if [[ ! $SIGNAL_PHONE_NUMBER =~ ^\+[0-9]{10,15}$ ]]; then
    echo -e "${RED}✗${NC} Invalid phone number format"
    echo -e "${YELLOW}ℹ${NC} Phone number must start with + and include country code"
    echo -e "${YELLOW}ℹ${NC} Example: +12125551234"
    echo -e "${YELLOW}ℹ${NC} You entered: '$SIGNAL_PHONE_NUMBER' (length: ${#SIGNAL_PHONE_NUMBER})"
    exit 1
fi

echo -e "${GREEN}✓${NC} Phone number validated: $SIGNAL_PHONE_NUMBER"

echo ""
echo -e "${BLUE}ℹ${NC} Creating .env file..."

# Create .env file
cat > "$ENV_FILE" << EOF
# Enclave AI - Signal Edition
# Environment Configuration
# Generated: $(date)

# ===== Signal Configuration =====
SIGNAL_PHONE_NUMBER=${SIGNAL_PHONE_NUMBER}
SIGNAL_MODE=json-rpc

# ===== Database Configuration =====
POSTGRES_USER=enclave
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
POSTGRES_DB=enclave

# ===== Redis Configuration =====
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=${REDIS_PASSWORD}

# ===== Langfuse Configuration =====
LANGFUSE_PUBLIC_KEY=${LANGFUSE_PUBLIC_KEY}
LANGFUSE_SECRET_KEY=${LANGFUSE_SECRET_KEY}
NEXTAUTH_SECRET=${NEXTAUTH_SECRET}
SALT=${SALT}
NEXTAUTH_URL=http://localhost:3001

# ===== LiteLLM Configuration =====
LITELLM_MASTER_KEY=${LITELLM_MASTER_KEY}

# ===== Ollama Configuration =====
# Local Ollama server (running on host)
OLLAMA_HOST=http://host.docker.internal:11434

# ===== Cloud API Keys (Optional) =====
# Uncomment and add your API keys to enable cloud models

# OpenAI
#OPENAI_API_KEY=sk-...

# Anthropic
#ANTHROPIC_API_KEY=sk-ant-...

# AWS Bedrock
#AWS_ACCESS_KEY_ID=AKIA...
#AWS_SECRET_ACCESS_KEY=...
#AWS_REGION=us-east-1

# Google AI
#GEMINI_API_KEY=...

# Azure OpenAI
#AZURE_API_KEY=...
#AZURE_API_BASE=https://your-resource.openai.azure.com

# ===== Logging =====
LOG_LEVEL=INFO
EOF

echo -e "${GREEN}✓${NC} .env file created successfully"
echo ""
echo -e "${BLUE}Generated Configuration:${NC}"
echo "  Signal Bot Number: ${SIGNAL_PHONE_NUMBER}"
echo "  PostgreSQL User: enclave"
echo "  PostgreSQL Password: ${POSTGRES_PASSWORD:0:8}..."
echo "  Redis Password: ${REDIS_PASSWORD:0:8}..."
echo "  LiteLLM Master Key: ${LITELLM_MASTER_KEY:0:8}..."
echo "  Langfuse Public Key: ${LANGFUSE_PUBLIC_KEY}"
echo ""
echo -e "${YELLOW}⚠${NC} IMPORTANT: Keep these credentials secure!"
echo -e "${YELLOW}⚠${NC} Never commit .env file to git (already in .gitignore)"
echo ""
echo -e "${BLUE}Next steps:${NC}"
echo "  1. Review .env file: cat .env"
echo "  2. Add cloud API keys if needed (edit .env)"
echo "  3. Start services: cd docker && docker-compose up -d"
echo "  4. Register Signal bot: ./scripts/register-signal.sh ${SIGNAL_PHONE_NUMBER}"
echo "  5. Add users: ./scripts/add-user.sh user@example.com +15551234567 standard"
echo ""
