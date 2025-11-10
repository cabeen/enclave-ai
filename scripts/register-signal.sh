#!/bin/bash
set -e

# Script to register Signal bot number
# Usage: ./scripts/register-signal.sh [phone_number]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Colors
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Signal Bot Registration${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Get phone number
if [ -z "$1" ]; then
    echo -e "${YELLOW}ℹ${NC} No phone number provided"
    echo -e "${YELLOW}ℹ${NC} Usage: $0 +1234567890"
    echo ""
    read -p "Enter Signal bot phone number (with country code, e.g., +1234567890): " PHONE_NUMBER
else
    PHONE_NUMBER=$1
fi

# Strip whitespace and invisible characters
PHONE_NUMBER=$(echo "$PHONE_NUMBER" | tr -d '[:space:]' | tr -cd '+0-9')

# Validate phone number format
if [[ ! $PHONE_NUMBER =~ ^\+[0-9]{10,15}$ ]]; then
    echo -e "${RED}✗${NC} Invalid phone number format"
    echo -e "${YELLOW}ℹ${NC} Phone number must start with + and include country code"
    echo -e "${YELLOW}ℹ${NC} Example: +12125551234"
    echo -e "${YELLOW}ℹ${NC} You entered: '$PHONE_NUMBER' (length: ${#PHONE_NUMBER})"
    exit 1
fi

echo -e "${BLUE}ℹ${NC} Registering Signal number: ${PHONE_NUMBER}"
echo ""

# Check if signal-cli container is running
if ! docker ps | grep -q signal-cli-rest-api; then
    echo -e "${RED}✗${NC} signal-cli-rest-api container is not running"
    echo -e "${YELLOW}ℹ${NC} Start the services first: docker-compose up -d"
    exit 1
fi

# Register the number
echo -e "${BLUE}ℹ${NC} Step 1: Requesting verification code..."
echo -e "${YELLOW}ℹ${NC} You will receive an SMS with a verification code"
echo ""

docker exec signal-cli-rest-api signal-cli -u ${PHONE_NUMBER} register || {
    echo -e "${RED}✗${NC} Registration request failed"
    echo -e "${YELLOW}ℹ${NC} This might mean:"
    echo "  - The number is already registered"
    echo "  - The number cannot receive SMS"
    echo "  - Signal is rate-limiting registration attempts"
    echo ""
    echo -e "${BLUE}ℹ${NC} If the number is already registered, you can skip to verification"
    echo ""
}

echo ""
echo -e "${GREEN}✓${NC} Verification code SMS sent to ${PHONE_NUMBER}"
echo ""
echo -e "${BLUE}ℹ${NC} Step 2: Enter the verification code you received"
read -p "Enter 6-digit verification code: " VERIFICATION_CODE

# Verify the code
echo -e "${BLUE}ℹ${NC} Verifying code..."
docker exec signal-cli-rest-api signal-cli -u ${PHONE_NUMBER} verify ${VERIFICATION_CODE}

if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}══════════════════════════════════════════════${NC}"
    echo -e "${GREEN}✓ Signal bot successfully registered!${NC}"
    echo -e "${GREEN}══════════════════════════════════════════════${NC}"
    echo ""
    echo -e "${BLUE}ℹ${NC} Bot phone number: ${PHONE_NUMBER}"
    echo ""
    echo -e "${BLUE}Next steps:${NC}"
    echo "  1. Update .env file with SIGNAL_PHONE_NUMBER=${PHONE_NUMBER}"
    echo "  2. Add your phone number to docker/services/admin-control/organization_config.py"
    echo "  3. Restart services: docker-compose restart"
    echo "  4. Send a test message to ${PHONE_NUMBER} from your phone"
    echo ""
else
    echo -e "${RED}✗${NC} Verification failed"
    echo -e "${YELLOW}ℹ${NC} Please check the verification code and try again"
    exit 1
fi
