#!/bin/bash
set -e

# Script to setup Signal webhook for message reception
# Usage: ./scripts/setup-signal-webhook.sh [phone_number]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colors
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Setup Signal Webhook${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Get phone number
if [ -z "$1" ]; then
    # Try to read from .env
    if [ -f ".env" ]; then
        source .env
        PHONE_NUMBER=$SIGNAL_PHONE_NUMBER
    fi

    if [ -z "$PHONE_NUMBER" ]; then
        echo -e "${YELLOW}ℹ${NC} Usage: $0 +1234567890"
        echo ""
        read -p "Enter Signal bot phone number (with country code, e.g., +1234567890): " PHONE_NUMBER
    fi
else
    PHONE_NUMBER=$1
fi

# Validate phone number format
if [[ ! $PHONE_NUMBER =~ ^\+[0-9]{10,15}$ ]]; then
    echo -e "${RED}✗${NC} Invalid phone number format"
    echo -e "${YELLOW}ℹ${NC} Phone number must start with + and include country code"
    echo -e "${YELLOW}ℹ${NC} Example: +12125551234"
    exit 1
fi

echo -e "${BLUE}ℹ${NC} Configuring webhook for: ${PHONE_NUMBER}"
echo ""

# Check if signal-cli container is running
if ! docker ps | grep -q signal-cli-rest-api; then
    echo -e "${RED}✗${NC} signal-cli-rest-api container is not running"
    echo -e "${YELLOW}ℹ${NC} Start the services first: cd docker && docker-compose up -d"
    exit 1
fi

# Check if signal-adapter is running
if ! docker ps | grep -q signal-adapter; then
    echo -e "${RED}✗${NC} signal-adapter container is not running"
    echo -e "${YELLOW}ℹ${NC} Start the services first: cd docker && docker-compose up -d"
    exit 1
fi

# Get signal-adapter URL (internal Docker network)
WEBHOOK_URL="http://signal-adapter:7000/webhook"

echo -e "${BLUE}ℹ${NC} Setting up webhook..."
echo "  Target: $WEBHOOK_URL"
echo ""

# Register webhook with signal-cli-rest-api
curl -X POST "http://localhost:8080/v1/register/${PHONE_NUMBER}" \
  -H "Content-Type: application/json" \
  -d "{
    \"use_voice\": false
  }"

# Subscribe to receive messages
curl -X POST "http://localhost:8080/v1/receive/${PHONE_NUMBER}" \
  -H "Content-Type: application/json"

echo ""
echo -e "${GREEN}══════════════════════════════════════════════${NC}"
echo -e "${GREEN}✓ Signal webhook configured!${NC}"
echo -e "${GREEN}══════════════════════════════════════════════${NC}"
echo ""
echo -e "${BLUE}ℹ${NC} Signal bot is now ready to receive messages"
echo -e "${BLUE}ℹ${NC} Messages to ${PHONE_NUMBER} will be forwarded to signal-adapter"
echo ""
echo -e "${BLUE}Test it:${NC}"
echo "  1. Send a message from your phone to: ${PHONE_NUMBER}"
echo "  2. Watch logs: docker-compose logs -f signal-adapter"
echo ""
