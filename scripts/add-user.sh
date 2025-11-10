#!/bin/bash
set -e

# Script to add a new user to Enclave AI (Signal edition)
# Usage: ./scripts/add-user.sh user@example.com +1234567890 [role]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ADMIN_SERVICE_DIR="$SCRIPT_DIR/../docker/services/admin-control"

# Colors
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Add User${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Get parameters
if [ -z "$1" ] || [ -z "$2" ]; then
    echo -e "${YELLOW}ℹ${NC} Usage: $0 <email> <phone_number> [role]"
    echo ""
    echo "Examples:"
    echo "  $0 alice@example.com +12125551234 admin"
    echo "  $0 bob@example.com +15551234567 standard"
    echo "  $0 child@example.com +15559876543 restricted"
    echo ""
    echo "Roles: admin, standard, restricted"
    exit 1
fi

EMAIL=$1
PHONE=$2
ROLE=${3:-standard}

# Validate email
if [[ ! $EMAIL =~ ^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$ ]]; then
    echo -e "${RED}✗${NC} Invalid email format"
    exit 1
fi

# Strip whitespace and invisible characters from phone
PHONE=$(echo "$PHONE" | tr -d '[:space:]' | tr -cd '+0-9')

# Validate phone
if [[ ! $PHONE =~ ^\+[0-9]{10,15}$ ]]; then
    echo -e "${RED}✗${NC} Invalid phone number format (must include + and country code)"
    echo -e "${YELLOW}ℹ${NC} You entered: '$PHONE' (length: ${#PHONE})"
    exit 1
fi

# Validate role
if [[ ! $ROLE =~ ^(admin|standard|restricted)$ ]]; then
    echo -e "${RED}✗${NC} Invalid role. Must be: admin, standard, or restricted"
    exit 1
fi

echo -e "${BLUE}ℹ${NC} Adding user:"
echo "  Email: $EMAIL"
echo "  Phone: $PHONE"
echo "  Role: $ROLE"
echo ""

# Generate unique litellm_key
UNIQUE_SUFFIX=$(openssl rand -hex 4)
LITELLM_KEY="sk-user-${UNIQUE_SUFFIX}"

# Check if organization_config.py exists
if [ ! -f "$ADMIN_SERVICE_DIR/organization_config.py" ]; then
    echo -e "${YELLOW}⚠${NC} organization_config.py not found"
    echo -e "${BLUE}ℹ${NC} Creating from template..."

    cat > "$ADMIN_SERVICE_DIR/organization_config.py" << 'EOF'
# Organization Configuration for Enclave AI
# This file defines user permissions, budgets, and allowed models

ORGANIZATION_CONFIG = {
    # Example admin user
    "admin@example.com": {
        "role": "admin",
        "litellm_key": "sk-admin-001",
        "allowed_models": ["*"],  # All models
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "cloud_allowed": True,
        "signal_enabled": True,
        "signal_phone_numbers": ["+12125551234"],
        "signal_rate_limits": {
            "messages_per_hour": 50,
            "messages_per_day": 500
        }
    }
}
EOF
fi

# Determine config based on role
case $ROLE in
    admin)
        ALLOWED_MODELS='["*"]'
        BUDGET=1000.00
        PRIVACY_MODE="flexible"
        CLOUD_ALLOWED=True
        RATE_HOUR=50
        RATE_DAY=500
        ;;
    standard)
        ALLOWED_MODELS='["ollama/llama3.1:70b", "ollama/llama3.1:8b", "ollama/mistral:7b", "gpt-3.5-turbo", "claude-3-sonnet-20240229"]'
        BUDGET=100.00
        PRIVACY_MODE="balanced"
        CLOUD_ALLOWED=True
        RATE_HOUR=20
        RATE_DAY=200
        ;;
    restricted)
        ALLOWED_MODELS='["ollama/llama3.1:8b", "ollama/mistral:7b"]'
        BUDGET=0.00
        PRIVACY_MODE="strict"
        CLOUD_ALLOWED=False
        RATE_HOUR=10
        RATE_DAY=50
        ;;
esac

# Check if user already exists
if grep -q "\"$EMAIL\":" "$ADMIN_SERVICE_DIR/organization_config.py"; then
    echo -e "${YELLOW}⚠${NC} User $EMAIL already exists in configuration"
    read -p "Overwrite? (y/N): " CONFIRM
    if [[ ! $CONFIRM =~ ^[Yy]$ ]]; then
        echo "Cancelled"
        exit 0
    fi

    echo -e "${YELLOW}⚠${NC} User already exists. Please manually edit:"
    echo "  $ADMIN_SERVICE_DIR/organization_config.py"
    exit 1
fi

# Backup the file
cp "$ADMIN_SERVICE_DIR/organization_config.py" "$ADMIN_SERVICE_DIR/organization_config.py.backup"

# Create user entry
USER_ENTRY="    \"$EMAIL\": {
        \"role\": \"$ROLE\",
        \"litellm_key\": \"$LITELLM_KEY\",
        \"allowed_models\": $ALLOWED_MODELS,
        \"monthly_budget\": $BUDGET,
        \"privacy_mode\": \"$PRIVACY_MODE\",
        \"cloud_allowed\": $CLOUD_ALLOWED,
        \"signal_enabled\": True,
        \"signal_phone_numbers\": [\"$PHONE\"],
        \"signal_rate_limits\": {
            \"messages_per_hour\": $RATE_HOUR,
            \"messages_per_day\": $RATE_DAY
        }
    },"

# Use Python to properly insert the entry
python3 << PYTHON_SCRIPT
import re

# Read the file
with open("$ADMIN_SERVICE_DIR/organization_config.py", "r") as f:
    content = f.read()

# Find the last entry and add comma if needed, then insert new entry before closing brace
user_entry = """$USER_ENTRY"""

# Insert before the final }
content = content.rstrip()
if content.endswith("}"):
    # Find the last } and insert before it
    content = content[:-1].rstrip() + "\n" + user_entry + "\n}"

# Write back
with open("$ADMIN_SERVICE_DIR/organization_config.py", "w") as f:
    f.write(content)

print("User added successfully")
PYTHON_SCRIPT

echo ""
echo -e "${GREEN}✓${NC} User configuration added to organization_config.py"
echo ""
echo -e "${BLUE}Next steps:${NC}"
echo "  1. Review the configuration in: docker/services/admin-control/organization_config.py"
echo "  2. Restart admin-service: docker-compose restart admin-service"
echo "  3. User can now send messages from $PHONE to the Signal bot"
echo ""
echo -e "${BLUE}User Details:${NC}"
echo "  Email: $EMAIL"
echo "  Phone: $PHONE"
echo "  Role: $ROLE"
echo "  LiteLLM Key: $LITELLM_KEY"
echo "  Monthly Budget: \$$BUDGET"
echo "  Rate Limit: $RATE_HOUR/hour, $RATE_DAY/day"
echo ""

# Restart admin-service if running
if docker ps | grep -q admin-service; then
    echo -e "${BLUE}ℹ${NC} Restarting admin-service to apply changes..."

    # Find docker-compose.yml and restart from that directory
    COMPOSE_DIR="$SCRIPT_DIR/../docker"
    if [ -f "$COMPOSE_DIR/docker-compose.yml" ]; then
        (cd "$COMPOSE_DIR" && docker-compose restart admin-service)
        echo -e "${GREEN}✓${NC} Admin service restarted"
    else
        echo -e "${YELLOW}⚠${NC} Could not find docker-compose.yml"
        echo -e "${YELLOW}ℹ${NC} Manually restart: cd docker && docker-compose restart admin-service"
    fi
fi
