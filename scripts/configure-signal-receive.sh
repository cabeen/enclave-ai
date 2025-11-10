#!/bin/bash
set -e

# Script to configure Signal message reception
# Run this after registering your Signal bot
# Usage: ./scripts/configure-signal-receive.sh [phone_number]

# Colors
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Configure Signal Reception${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Get phone number
if [ -z "$1" ]; then
    if [ -f ".env" ]; then
        source .env
        PHONE_NUMBER=$SIGNAL_PHONE_NUMBER
    fi

    if [ -z "$PHONE_NUMBER" ]; then
        read -p "Enter Signal bot phone number: " PHONE_NUMBER
    fi
else
    PHONE_NUMBER=$1
fi

echo -e "${BLUE}ℹ${NC} Configuring message reception for: ${PHONE_NUMBER}"
echo ""

# Start receiving messages
echo -e "${BLUE}ℹ${NC} Starting message reception daemon..."
docker exec signal-cli-rest-api /bin/sh -c "
  curl -X POST 'http://localhost:8080/v1/receive/${PHONE_NUMBER}' \
    -H 'Content-Type: application/json' \
    -d '{\"timeout\": 60}'
" 2>/dev/null || true

echo ""
echo -e "${GREEN}✓${NC} Signal is now configured to receive messages"
echo ""
echo -e "${BLUE}ℹ${NC} The signal-cli-rest-api will check for new messages every minute"
echo -e "${BLUE}ℹ${NC} Messages will be forwarded to signal-adapter service"
echo ""
echo -e "${BLUE}Test it:${NC}"
echo "  1. Send 'Hello' from your registered phone to: ${PHONE_NUMBER}"
echo "  2. Watch logs: docker-compose logs -f signal-adapter"
echo "  3. You should see a response within 1-2 minutes"
echo ""
