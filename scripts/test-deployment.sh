#!/bin/bash

# Test deployment script for Enclave AI - Signal Edition
# Verifies all services are running and properly configured

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

PASSED=0
FAILED=0

test_service() {
    local name=$1
    local url=$2
    local expected_code=${3:-200}

    echo -n "Testing $name... "

    response=$(curl -s -o /dev/null -w "%{http_code}" "$url" 2>/dev/null)

    if [ "$response" = "$expected_code" ]; then
        echo -e "${GREEN}✓${NC} ($response)"
        ((PASSED++))
        return 0
    else
        echo -e "${RED}✗${NC} (got $response, expected $expected_code)"
        ((FAILED++))
        return 1
    fi
}

test_container() {
    local name=$1

    echo -n "Testing container $name... "

    if docker ps --format '{{.Names}}' | grep -q "^${name}$"; then
        STATUS=$(docker ps --filter "name=${name}" --format '{{.Status}}')
        if [[ $STATUS == *"Up"* ]]; then
            echo -e "${GREEN}✓${NC} Running"
            ((PASSED++))
            return 0
        else
            echo -e "${RED}✗${NC} Not healthy: $STATUS"
            ((FAILED++))
            return 1
        fi
    else
        echo -e "${RED}✗${NC} Not running"
        ((FAILED++))
        return 1
    fi
}

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Deployment Test${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Check .env file
echo "=== Configuration ==="
if [ -f ".env" ]; then
    echo -e "${GREEN}✓${NC} .env file exists"
    ((PASSED++))

    # Check for required variables
    source .env
    if [ -z "$SIGNAL_PHONE_NUMBER" ]; then
        echo -e "${RED}✗${NC} SIGNAL_PHONE_NUMBER not set in .env"
        ((FAILED++))
    else
        echo -e "${GREEN}✓${NC} SIGNAL_PHONE_NUMBER configured: $SIGNAL_PHONE_NUMBER"
        ((PASSED++))
    fi
else
    echo -e "${RED}✗${NC} .env file not found"
    echo -e "${YELLOW}ℹ${NC} Run: ./scripts/generate-env.sh"
    ((FAILED++))
fi

echo ""
echo "=== Docker Containers ==="
test_container "postgres"
test_container "redis"
test_container "litellm"
test_container "admin-service"
test_container "langfuse"
test_container "signal-cli-rest-api"
test_container "signal-adapter"

echo ""
echo "=== Service Health Checks ==="
test_service "LiteLLM" "http://localhost:4000/health"
test_service "Admin Service" "http://localhost:8000/health"
test_service "Langfuse" "http://localhost:3001/api/public/health"
test_service "Signal CLI" "http://localhost:8080/v1/about"
test_service "Signal Adapter" "http://localhost:7100/health"

echo ""
echo "=== Signal Configuration ==="
if [ ! -z "$SIGNAL_PHONE_NUMBER" ]; then
    # Check if Signal bot is registered
    echo -n "Checking Signal registration... "
    ACCOUNTS=$(docker exec signal-cli-rest-api signal-cli -u "$SIGNAL_PHONE_NUMBER" listAccounts 2>/dev/null || echo "")

    if [[ $ACCOUNTS == *"$SIGNAL_PHONE_NUMBER"* ]]; then
        echo -e "${GREEN}✓${NC} Bot registered: $SIGNAL_PHONE_NUMBER"
        ((PASSED++))
    else
        echo -e "${YELLOW}⚠${NC} Bot not registered"
        echo -e "${YELLOW}ℹ${NC} Run: ./scripts/register-signal.sh $SIGNAL_PHONE_NUMBER"
        ((FAILED++))
    fi
fi

echo ""
echo "=== Organization Config ==="
if [ -f "docker/services/admin-control/organization_config.py" ]; then
    echo -e "${GREEN}✓${NC} organization_config.py exists"
    ((PASSED++))

    # Count users
    USER_COUNT=$(grep -c '".*@.*":' docker/services/admin-control/organization_config.py || echo "0")
    echo -e "${BLUE}ℹ${NC} Configured users: $USER_COUNT"

    if [ "$USER_COUNT" -gt 0 ]; then
        ((PASSED++))
    else
        echo -e "${YELLOW}⚠${NC} No users configured"
        echo -e "${YELLOW}ℹ${NC} Run: ./scripts/add-user.sh user@example.com +15551234567 standard"
        ((FAILED++))
    fi
else
    echo -e "${RED}✗${NC} organization_config.py not found"
    ((FAILED++))
fi

echo ""
echo "=== Ollama (Optional) ==="
echo -n "Checking Ollama... "
if curl -s http://localhost:11434/api/tags >/dev/null 2>&1; then
    echo -e "${GREEN}✓${NC} Ollama running"
    ((PASSED++))

    # List models
    MODELS=$(curl -s http://localhost:11434/api/tags | grep -o '"name":"[^"]*"' | cut -d'"' -f4 || echo "")
    if [ ! -z "$MODELS" ]; then
        echo -e "${BLUE}ℹ${NC} Available models:"
        echo "$MODELS" | while read model; do
            echo "    • $model"
        done
    fi
else
    echo -e "${YELLOW}⚠${NC} Ollama not running (optional for local models)"
    echo -e "${YELLOW}ℹ${NC} Install: brew install ollama (Mac) or visit ollama.com"
fi

echo ""
echo "=== Summary ==="
echo -e "${GREEN}Passed:${NC} $PASSED"
if [ $FAILED -gt 0 ]; then
    echo -e "${RED}Failed:${NC} $FAILED"
fi

echo ""
if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
    echo -e "${GREEN}  ✓ All tests passed!${NC}"
    echo -e "${GREEN}═══════════════════════════════════════════════${NC}"
    echo ""
    echo -e "${BLUE}Next steps:${NC}"
    echo "  1. Send a test message to your Signal bot"
    echo "  2. Check logs: docker-compose logs -f signal-adapter"
    echo "  3. Monitor analytics: http://localhost:3001"
    exit 0
else
    echo -e "${RED}═══════════════════════════════════════════════${NC}"
    echo -e "${RED}  ✗ Some tests failed${NC}"
    echo -e "${RED}═══════════════════════════════════════════════${NC}"
    echo ""
    echo -e "${BLUE}Troubleshooting:${NC}"
    echo "  • Check logs: docker-compose logs"
    echo "  • Verify .env file: cat .env"
    echo "  • Restart services: docker-compose restart"
    echo "  • Full guide: docs/IMPLEMENTATION.md"
    exit 1
fi
