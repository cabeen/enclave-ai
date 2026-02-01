#!/bin/bash
set -e

# Enclave AI - Main CLI Interface
# Local-first deployment management

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_DIR="$SCRIPT_DIR/docker"
SCRIPTS_DIR="$SCRIPT_DIR/scripts"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Helper functions
info() {
    echo -e "${BLUE}ℹ ${NC}$1"
}

success() {
    echo -e "${GREEN}✓${NC} $1"
}

warn() {
    echo -e "${YELLOW}⚠${NC} $1"
}

error() {
    echo -e "${RED}✗${NC} $1"
    exit 1
}

# Check Docker is available
check_docker() {
    if ! command -v docker &> /dev/null; then
        error "Docker not found. Please install Docker Desktop."
    fi
    if ! docker info &> /dev/null; then
        error "Docker daemon not running. Please start Docker Desktop."
    fi
}

#################################
# Configuration
#################################

cmd_configure() {
    info "Checking configuration..."

    if [ ! -f "$DOCKER_DIR/.env" ]; then
        if [ -f "$SCRIPT_DIR/.env.example" ]; then
            info "Creating .env from example template..."
            cp "$SCRIPT_DIR/.env.example" "$DOCKER_DIR/.env"
            warn "Please edit docker/.env with your configuration"
            warn "At minimum, set SIGNAL_PHONE_NUMBER"
            exit 0
        else
            error ".env.example not found"
        fi
    else
        success ".env already exists"
    fi
}

#################################
# Service Management
#################################

cmd_start() {
    info "Starting all services..."
    check_docker

    cd "$DOCKER_DIR"
    docker compose up -d

    success "Services started"
    echo ""
    cmd_status
}

cmd_stop() {
    info "Stopping all services..."
    check_docker

    cd "$DOCKER_DIR"
    docker compose down

    success "Services stopped"
}

cmd_restart() {
    info "Restarting all services..."
    cmd_stop
    sleep 2
    cmd_start
}

cmd_logs() {
    check_docker
    SERVICE=${1:-}

    cd "$DOCKER_DIR"
    if [ -z "$SERVICE" ]; then
        info "Tailing all service logs (Ctrl+C to exit)..."
        docker compose logs -f
    else
        info "Tailing logs for $SERVICE (Ctrl+C to exit)..."
        docker compose logs -f "$SERVICE"
    fi
}

#################################
# Operations
#################################

cmd_health() {
    info "Checking system health..."
    check_docker

    if [ -f "$SCRIPTS_DIR/health-check.sh" ]; then
        bash "$SCRIPTS_DIR/health-check.sh"
    else
        # Fallback inline health check
        cd "$DOCKER_DIR"
        echo ""
        docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}"
    fi
}

cmd_status() {
    info "System Status"
    echo ""
    check_docker

    # Check .env
    if [ -f "$DOCKER_DIR/.env" ]; then
        success "Configuration: .env exists"
    else
        warn "Configuration: .env missing (run ./main.sh configure)"
    fi

    # Check running containers
    cd "$DOCKER_DIR"
    RUNNING=$(docker compose ps --status running -q 2>/dev/null | wc -l | tr -d ' ')
    TOTAL=$(docker compose ps -q 2>/dev/null | wc -l | tr -d ' ')

    if [ "$RUNNING" -gt 0 ]; then
        success "Services: $RUNNING/$TOTAL containers running"
        echo ""
        docker compose ps --format "table {{.Name}}\t{{.Status}}"
    else
        warn "Services: No containers running (run ./main.sh start)"
    fi
}

cmd_validate() {
    info "Validating configuration..."
    check_docker

    # Validate Docker Compose
    if [ -f "$DOCKER_DIR/docker-compose.yml" ]; then
        cd "$DOCKER_DIR"
        docker compose config > /dev/null
        success "Docker Compose configuration valid"
    else
        error "docker-compose.yml not found"
    fi

    # Check .env
    if [ -f "$DOCKER_DIR/.env" ]; then
        success ".env file exists"
    else
        warn ".env file missing"
    fi
}

cmd_create_user() {
    info "Creating LibreChat user..."
    if [ -f "$SCRIPTS_DIR/create-user.sh" ]; then
        bash "$SCRIPTS_DIR/create-user.sh" "$@"
    else
        error "create-user.sh script not found"
    fi
}

#################################
# Help
#################################

cmd_help() {
    cat <<EOF
Enclave AI - Local Deployment CLI

USAGE:
    ./main.sh <command> [options]

CONFIGURATION:
    configure       Check/create configuration files

SERVICE MANAGEMENT:
    start           Start all services
    stop            Stop all services
    restart         Restart all services
    logs [service]  View logs (all services or specific service)

OPERATIONS:
    health          Check health of all services
    status          Show overall system status
    validate        Validate configuration files
    create-user     Enable registration to create a LibreChat user

EXAMPLES:
    # Initial setup
    ./main.sh configure    # Create .env from template
    # Edit docker/.env with your settings
    ./main.sh start        # Start all services

    # Daily operations
    ./main.sh status       # Check what's running
    ./main.sh logs         # View all logs
    ./main.sh logs signal-adapter  # View specific service

    # Troubleshooting
    ./main.sh health
    ./main.sh restart

EOF
}

#################################
# Main
#################################

COMMAND=${1:-}

case "$COMMAND" in
    # Configuration
    configure)  cmd_configure ;;

    # Service Management
    start)      cmd_start ;;
    stop)       cmd_stop ;;
    restart)    cmd_restart ;;
    logs)       cmd_logs "$2" ;;

    # Operations
    health)         cmd_health ;;
    status)         cmd_status ;;
    validate)       cmd_validate ;;
    create-user)    cmd_create_user "$2" ;;

    # Help
    help|--help|-h|"") cmd_help ;;

    *)
        error "Unknown command: $COMMAND (run './main.sh help' for usage)"
        ;;
esac
