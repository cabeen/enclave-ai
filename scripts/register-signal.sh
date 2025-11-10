#!/bin/bash
set -e

# Script to register Signal bot number using REST API
# Usage: ./scripts/register-signal.sh [phone_number]
#
# Signal now requires captcha for all registrations.
# This script will guide you through the process.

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
    # Try to read from .env
    if [ -f "$SCRIPT_DIR/../.env" ]; then
        source "$SCRIPT_DIR/../.env"
        PHONE_NUMBER=$SIGNAL_PHONE_NUMBER
    fi

    if [ -z "$PHONE_NUMBER" ]; then
        echo -e "${YELLOW}ℹ${NC} Usage: $0 +1234567890"
        echo ""
        read -p "Enter Signal bot phone number (with country code, e.g., +1234567890): " PHONE_NUMBER
    else
        echo -e "${BLUE}ℹ${NC} Using phone number from .env: ${PHONE_NUMBER}"
    fi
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

echo ""
echo -e "${BLUE}ℹ${NC} Registering Signal number: ${PHONE_NUMBER}"
echo ""

# Check if signal-cli container is running
if ! docker ps | grep -q signal-cli-rest-api; then
    echo -e "${RED}✗${NC} signal-cli-rest-api container is not running"
    echo -e "${YELLOW}ℹ${NC} Start the services first: cd docker && docker-compose up -d"
    exit 1
fi

# Check if already registered
ACCOUNTS=$(curl -s http://localhost:8080/v1/accounts)
if echo "$ACCOUNTS" | grep -q "$PHONE_NUMBER"; then
    echo -e "${GREEN}✓${NC} Number ${PHONE_NUMBER} is already registered!"
    echo ""
    exit 0
fi

# Step 1: Get captcha
echo -e "${BLUE}Step 1: Get Captcha Token${NC}"
echo ""
echo "1. Open this URL in your browser:"
echo "   ${YELLOW}https://signalcaptchas.org/registration/generate.html${NC}"
echo ""
echo "2. Complete the captcha (check the box)"
echo ""
echo "3. Right-click on the 'Open Signal' button and select 'Copy Link'"
echo ""
echo "4. Paste the part AFTER 'signalcaptcha://' below"
echo "   (It should start with 'signal-hcaptcha...')"
echo ""
read -p "Captcha token: " CAPTCHA_TOKEN

if [ -z "$CAPTCHA_TOKEN" ]; then
    echo -e "${RED}✗${NC} No captcha token provided"
    exit 1
fi

# Strip whitespace
CAPTCHA_TOKEN=$(echo "$CAPTCHA_TOKEN" | tr -d '[:space:]')

# Step 2: Register with captcha
echo ""
echo -e "${BLUE}Step 2: Registering with Signal...${NC}"
echo ""

REGISTER_RESULT=$(curl -s -X POST -H "Content-Type: application/json" \
  -d "{\"captcha\": \"$CAPTCHA_TOKEN\", \"use_voice\": false}" \
  http://localhost:8080/v1/register/${PHONE_NUMBER})

if echo "$REGISTER_RESULT" | grep -q "error"; then
    echo -e "${RED}✗${NC} Registration failed:"
    echo "$REGISTER_RESULT" | grep -o '"error":"[^"]*"'
    echo ""
    echo -e "${YELLOW}ℹ${NC} Try getting a fresh captcha token and run the script again"
    exit 1
fi

echo -e "${GREEN}✓${NC} Registration request sent successfully!"
echo -e "${YELLOW}ℹ${NC} Check your phone/Google Voice for an SMS verification code"
echo ""

# Step 3: Verify
echo -e "${BLUE}Step 3: Enter Verification Code${NC}"
echo ""
read -p "Enter the 6-digit code from SMS: " VERIFY_CODE

# Strip non-digits
VERIFY_CODE=$(echo "$VERIFY_CODE" | tr -d -c '0-9')

if [ ${#VERIFY_CODE} -ne 6 ]; then
    echo -e "${RED}✗${NC} Invalid code format. Must be 6 digits."
    exit 1
fi

echo ""
echo -e "${BLUE}ℹ${NC} Verifying code..."

VERIFY_RESULT=$(curl -s -X POST \
  http://localhost:8080/v1/register/${PHONE_NUMBER}/verify/${VERIFY_CODE})

if echo "$VERIFY_RESULT" | grep -q "error"; then
    echo -e "${RED}✗${NC} Verification failed:"
    echo "$VERIFY_RESULT" | grep -o '"error":"[^"]*"'
    echo ""
    echo -e "${YELLOW}ℹ${NC} The code may have expired. Try running the script again."
    exit 1
fi

echo ""
echo -e "${GREEN}══════════════════════════════════════════════${NC}"
echo -e "${GREEN}✓ Signal bot successfully registered!${NC}"
echo -e "${GREEN}══════════════════════════════════════════════${NC}"
echo ""
echo -e "${BLUE}ℹ${NC} Bot phone number: ${PHONE_NUMBER}"
echo ""

# Verify it's in the accounts list
ACCOUNTS=$(curl -s http://localhost:8080/v1/accounts)
if echo "$ACCOUNTS" | grep -q "$PHONE_NUMBER"; then
    echo -e "${GREEN}✓${NC} Confirmed: Number is registered and ready to use"
    echo ""
else
    echo -e "${YELLOW}⚠${NC} Warning: Number not found in accounts list"
    echo -e "${YELLOW}ℹ${NC} You may need to restart signal-cli-rest-api"
    echo ""
fi

echo -e "${BLUE}Next steps:${NC}"
echo "  1. Add your phone number as authorized user:"
echo "     ./scripts/add-user.sh your@email.com +15551234567 admin"
echo ""
echo "  2. Send a test message from your phone to: ${PHONE_NUMBER}"
echo ""
echo "  3. Monitor logs to see it working:"
echo "     cd docker && docker-compose logs -f signal-adapter"
echo ""
