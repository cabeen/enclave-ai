#!/bin/bash

# Health check script for Enclave AI services

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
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

echo "=== Enclave AI Health Check ==="
echo ""

# Check if Docker is running
if ! systemctl is-active --quiet docker; then
    echo -e "${RED}✗${NC} Docker service: Not running"
    exit 1
else
    echo -e "${GREEN}✓${NC} Docker service: Running"
fi

echo ""
echo "=== Container Status ==="

# Check containers
check_container "librechat"
check_container "litellm"
check_container "admin-service" || check_container "enclave-admin-service"
check_container "langfuse-server"
check_container "mongodb"
check_container "postgres"

echo ""
echo "=== Service Health Checks ==="

# Check services
check_service "LibreChat" 3000
check_service "LiteLLM" 4000 "/health/liveliness"
check_service "Admin Service" 8000 "/health"
check_service "Langfuse" 3001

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
