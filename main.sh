#!/bin/bash
set -e

# Enclave AI - Main CLI Interface
# Primary interface for infrastructure and service management

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TERRAFORM_DIR="$SCRIPT_DIR/terraform/aws"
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

# Get Terraform outputs
get_instance_ip() {
    cd "$TERRAFORM_DIR"
    terraform output -raw public_ip 2>/dev/null || echo ""
}

get_ssh_command() {
    cd "$TERRAFORM_DIR"
    terraform output -raw ssh_command 2>/dev/null || echo ""
}

get_ssh_key() {
    cd "$TERRAFORM_DIR"
    terraform output -raw ssh_key_name 2>/dev/null | xargs -I{} echo ~/.ssh/{}.pem
}

# Check if Terraform is initialized
check_terraform_init() {
    if [ ! -d "$TERRAFORM_DIR/.terraform" ]; then
        error "Terraform not initialized. Run './main.sh init' first"
    fi
}

# Check if infrastructure is provisioned
check_infrastructure() {
    cd "$TERRAFORM_DIR"
    if ! terraform output public_ip &>/dev/null; then
        error "Infrastructure not provisioned. Run './main.sh apply' first"
    fi
}

#################################
# Setup & Prerequisites
#################################

cmd_setup() {
    info "Running AWS setup verification..."
    bash "$SCRIPTS_DIR/setup-aws.sh"
}

#################################
# Infrastructure Management
#################################

cmd_init() {
    info "Initializing Terraform..."

    cd "$TERRAFORM_DIR"

    # Check if terraform.tfvars exists
    if [ ! -f "terraform.tfvars" ]; then
        warn "terraform.tfvars not found"
        info "Creating from example template..."
        cp terraform.tfvars.example terraform.tfvars
        warn "Please edit terraform/aws/terraform.tfvars with your configuration"
        warn "Especially: ssh_key_name and allowed_ssh_cidr"
        exit 0
    fi

    terraform init
    success "Terraform initialized"
}

cmd_plan() {
    info "Planning infrastructure changes..."
    check_terraform_init

    cd "$TERRAFORM_DIR"
    terraform plan
}

cmd_apply() {
    info "Provisioning AWS infrastructure..."
    check_terraform_init

    cd "$TERRAFORM_DIR"
    terraform apply

    if [ $? -eq 0 ]; then
        success "Infrastructure provisioned successfully"
        echo ""
        info "Instance details:"
        terraform output
        echo ""
        info "Next steps:"
        echo "  1. ./main.sh install    # Install Docker and dependencies"
        echo "  2. ./main.sh configure  # Generate configuration files"
        echo "  3. ./main.sh start      # Start all services"
    fi
}

cmd_destroy() {
    warn "This will destroy all AWS infrastructure!"
    read -p "Are you sure? (type 'yes' to confirm): " confirm

    if [ "$confirm" != "yes" ]; then
        info "Cancelled"
        exit 0
    fi

    check_terraform_init
    cd "$TERRAFORM_DIR"
    terraform destroy
}

cmd_output() {
    info "Infrastructure outputs:"
    check_terraform_init
    check_infrastructure

    cd "$TERRAFORM_DIR"
    terraform output
}

#################################
# Application Management
#################################

cmd_install() {
    info "Installing Docker and dependencies on EC2 instance..."
    check_infrastructure

    INSTANCE_IP=$(get_instance_ip)
    SSH_KEY=$(get_ssh_key)

    if [ -z "$INSTANCE_IP" ] || [ -z "$SSH_KEY" ]; then
        error "Could not determine instance IP or SSH key"
    fi

    info "Copying installation script to instance..."
    scp -i "$SSH_KEY" -o StrictHostKeyChecking=no "$SCRIPTS_DIR/install-docker.sh" "ubuntu@$INSTANCE_IP:/tmp/"

    info "Running installation script..."
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "bash /tmp/install-docker.sh"

    success "Installation complete"
    info "Next step: ./main.sh configure"
}

cmd_configure() {
    info "Generating configuration files..."
    check_infrastructure

    if [ ! -f "$DOCKER_DIR/.env" ]; then
        if [ -f "$DOCKER_DIR/.env.template" ]; then
            info "Creating .env from template..."
            cp "$DOCKER_DIR/.env.template" "$DOCKER_DIR/.env"
            warn "Please edit docker/.env with your API keys and secrets"
            warn "Store sensitive values in 1Password and fill them in manually"
            exit 0
        else
            warn ".env.template not found, skipping .env generation"
        fi
    else
        info ".env already exists, skipping"
    fi

    success "Configuration generated"
    info "Next step: ./main.sh start"
}

cmd_start() {
    info "Starting all services..."
    check_infrastructure

    INSTANCE_IP=$(get_instance_ip)
    SSH_KEY=$(get_ssh_key)

    info "Copying docker-compose files to instance..."
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "mkdir -p /opt/enclave-ai/docker"

    # Copy all files including hidden files like .env
    scp -i "$SSH_KEY" -o StrictHostKeyChecking=no -r "$DOCKER_DIR/"* "ubuntu@$INSTANCE_IP:/opt/enclave-ai/docker/"
    scp -i "$SSH_KEY" -o StrictHostKeyChecking=no "$DOCKER_DIR/.env" "ubuntu@$INSTANCE_IP:/opt/enclave-ai/docker/" 2>/dev/null || warn ".env file not found, services may not work properly"

    info "Starting Docker Compose..."
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "cd /opt/enclave-ai/docker && docker compose up -d"

    success "Services started"
    cmd_health
}

cmd_stop() {
    info "Stopping all services..."
    check_infrastructure

    INSTANCE_IP=$(get_instance_ip)
    SSH_KEY=$(get_ssh_key)
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "cd /opt/enclave-ai/docker && docker compose down"

    success "Services stopped"
}

cmd_restart() {
    info "Restarting all services..."
    cmd_stop
    sleep 2
    cmd_start
}

cmd_logs() {
    check_infrastructure
    INSTANCE_IP=$(get_instance_ip)
    SSH_KEY=$(get_ssh_key)

    SERVICE=${1:-}

    if [ -z "$SERVICE" ]; then
        info "Tailing all service logs (Ctrl+C to exit)..."
        ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "cd /opt/enclave-ai/docker && docker compose logs -f"
    else
        info "Tailing logs for $SERVICE (Ctrl+C to exit)..."
        ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "cd /opt/enclave-ai/docker && docker compose logs -f $SERVICE"
    fi
}

#################################
# Operations
#################################

cmd_health() {
    info "Checking system health..."
    check_infrastructure

    INSTANCE_IP=$(get_instance_ip)
    SSH_KEY=$(get_ssh_key)

    # Copy health check script
    scp -i "$SSH_KEY" -o StrictHostKeyChecking=no "$SCRIPTS_DIR/health-check.sh" "ubuntu@$INSTANCE_IP:/tmp/"

    # Run health check
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "bash /tmp/health-check.sh"
}

cmd_backup() {
    info "Running backup..."
    check_infrastructure

    INSTANCE_IP=$(get_instance_ip)
    SSH_KEY=$(get_ssh_key)

    # Copy backup script
    scp -i "$SSH_KEY" -o StrictHostKeyChecking=no "$SCRIPTS_DIR/backup.sh" "ubuntu@$INSTANCE_IP:/tmp/"

    # Run backup
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "bash /tmp/backup.sh"

    success "Backup complete"
    info "Backups are stored in /mnt/data/backups on the instance"
    info "TODO: Implement S3 backup for off-site storage"
}

cmd_ssh() {
    check_infrastructure
    SSH_CMD=$(get_ssh_command)
    info "Connecting to instance..."
    eval "$SSH_CMD"
}

cmd_status() {
    info "System Status"
    echo ""

    # Terraform status
    if [ -d "$TERRAFORM_DIR/.terraform" ]; then
        success "Terraform: Initialized"
    else
        warn "Terraform: Not initialized (run ./main.sh init)"
    fi

    # Infrastructure status
    if get_instance_ip &>/dev/null; then
        success "Infrastructure: Provisioned"
        INSTANCE_IP=$(get_instance_ip)
        SSH_KEY=$(get_ssh_key)
        info "  Instance IP: $INSTANCE_IP"
    else
        warn "Infrastructure: Not provisioned (run ./main.sh apply)"
        return
    fi

    # Check if services are running
    if ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no -o ConnectTimeout=5 "ubuntu@$INSTANCE_IP" "docker ps" &>/dev/null; then
        success "SSH: Accessible"

        # Check running containers
        RUNNING=$(ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" "docker ps --format '{{.Names}}'" 2>/dev/null | wc -l)
        if [ "$RUNNING" -gt 0 ]; then
            success "Services: $RUNNING containers running"
        else
            warn "Services: No containers running (run ./main.sh start)"
        fi
    else
        warn "SSH: Not accessible or Docker not installed"
    fi
}

#################################
# Development
#################################

cmd_validate() {
    info "Validating configuration..."

    # Validate Terraform
    cd "$TERRAFORM_DIR"
    terraform validate
    success "Terraform configuration valid"

    # Validate Docker Compose
    if [ -f "$DOCKER_DIR/docker-compose.yml" ]; then
        cd "$DOCKER_DIR"
        docker compose config > /dev/null
        success "Docker Compose configuration valid"
    fi
}

cmd_create_user() {
    info "Creating LibreChat user..."
    bash "$SCRIPTS_DIR/create-user.sh" "$@"
}

#################################
# Help
#################################

cmd_help() {
    cat <<EOF
Enclave AI - Main CLI Interface

USAGE:
    ./main.sh <command> [options]

SETUP & PREREQUISITES:
    setup           Verify AWS credentials and create initial config

INFRASTRUCTURE MANAGEMENT:
    init            Initialize Terraform
    plan            Plan infrastructure changes
    apply           Provision AWS infrastructure
    destroy         Destroy all infrastructure
    output          Show infrastructure outputs (IPs, URLs)

APPLICATION MANAGEMENT:
    install         Install Docker and dependencies on EC2
    configure       Generate configuration files
    start           Start all services
    stop            Stop all services
    restart         Restart all services
    logs [service]  View logs (all services or specific service)

OPERATIONS:
    health          Check health of all services
    backup          Backup databases (local only, TODO: S3)
    ssh             SSH into EC2 instance
    status          Show overall system status
    create-user     Enable registration to create a LibreChat user

DEVELOPMENT:
    validate        Validate all configuration files

EXAMPLES:
    # Initial setup
    ./main.sh setup  # Verify AWS, create config
    ./main.sh init
    ./main.sh plan
    ./main.sh apply
    ./main.sh install
    ./main.sh configure
    ./main.sh start

    # Operations
    ./main.sh status
    ./main.sh health
    ./main.sh logs librechat
    ./main.sh backup

    # Troubleshooting
    ./main.sh ssh
    ./main.sh restart

EOF
}

#################################
# Main
#################################

COMMAND=${1:-}

case "$COMMAND" in
    # Setup
    setup)      cmd_setup ;;

    # Infrastructure
    init)       cmd_init ;;
    plan)       cmd_plan ;;
    apply)      cmd_apply ;;
    destroy)    cmd_destroy ;;
    output)     cmd_output ;;

    # Application
    install)    cmd_install ;;
    configure)  cmd_configure ;;
    start)      cmd_start ;;
    stop)       cmd_stop ;;
    restart)    cmd_restart ;;
    logs)       cmd_logs "$2" ;;

    # Operations
    health)         cmd_health ;;
    backup)         cmd_backup ;;
    ssh)            cmd_ssh ;;
    status)         cmd_status ;;
    create-user)    cmd_create_user "$2" ;;

    # Development
    validate)       cmd_validate ;;

    # Help
    help|--help|-h|"") cmd_help ;;

    *)
        error "Unknown command: $COMMAND (run './main.sh help' for usage)"
        ;;
esac
