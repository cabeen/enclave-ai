#!/bin/bash

# Health check script for Enclave AI - Signal Edition

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

check_service() {
    local name=$1
    local port=$2
    local path=${3:-""}

    if curl -f -s "http://localhost:$port$path" > /dev/null 2>&1; then
        echo -e "${GREEN}✓${NC} $name (port $port): Healthy"
        return 0
    else
        echo -e "${RED}✗${NC} $name (port $port): Down"
        return 1
    fi
}

check_container() {
    local name=$1

    if docker ps --format '{{.Names}}' | grep -q "^${name}$"; then
        STATUS=$(docker ps --filter "name=${name}" --format '{{.Status}}')
        echo -e "${GREEN}✓${NC} Container $name: Running ($STATUS)"
        return 0
    else
        echo -e "${RED}✗${NC} Container $name: Not running"
        return 1
    fi
}

echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo -e "${BLUE}  Enclave AI - Health Check${NC}"
echo -e "${BLUE}═══════════════════════════════════════════════${NC}"
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}✗${NC} Docker service: Not running"
    exit 1
else
    echo -e "${GREEN}✓${NC} Docker service: Running"
fi

echo ""
echo -e "${BLUE}Core Services:${NC}"

# Check containers
check_container "postgres"
check_container "redis"
check_container "litellm"
check_container "admin-service"
check_container "langfuse"

echo ""
echo -e "${BLUE}Signal Services:${NC}"

check_container "signal-cli-rest-api"
check_container "signal-adapter"

echo ""
echo -e "${BLUE}Service Health Checks:${NC}"

# Check services
check_service "LiteLLM" 4000 "/health"
check_service "Admin Service" 8000 "/health"
check_service "Langfuse" 3001 "/api/public/health"
check_service "Signal CLI" 8080 "/v1/about"
check_service "Signal Adapter" 7100 "/health"

echo ""
echo "=== System Resources ==="

# Disk usage
DISK_USAGE=$(df -h /mnt/data 2>/dev/null | awk 'NR==2 {print $5}' | sed 's/%//')
if [ ! -z "$DISK_USAGE" ]; then
    if [ "$DISK_USAGE" -gt 80 ]; then
        echo -e "${YELLOW}⚠${NC} Data disk usage: ${DISK_USAGE}% (High)"
    else
        echo -e "${GREEN}✓${NC} Data disk usage: ${DISK_USAGE}%"
    fi
fi

# Memory usage
MEM_USAGE=$(free | grep Mem | awk '{printf "%.0f", $3/$2 * 100}')
if [ "$MEM_USAGE" -gt 90 ]; then
    echo -e "${YELLOW}⚠${NC} Memory usage: ${MEM_USAGE}% (High)"
else
    echo -e "${GREEN}✓${NC} Memory usage: ${MEM_USAGE}%"
fi

# CPU load
LOAD=$(uptime | awk -F'load average:' '{print $2}' | awk '{print $1}' | sed 's/,//')
echo -e "${GREEN}✓${NC} CPU load (1min): $LOAD"

echo ""
echo "=== Health Check Complete ==="
