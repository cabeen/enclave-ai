#!/bin/bash
set -e

# Script to enable user registration temporarily
# This allows you to create a new user in LibreChat

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TERRAFORM_DIR="$SCRIPT_DIR/../terraform/aws"

# Colors
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}ℹ${NC} LibreChat User Creation Helper"
echo ""

# Get instance IP
cd "$TERRAFORM_DIR"
INSTANCE_IP=$(terraform output -raw public_ip 2>/dev/null)
SSH_KEY=$(terraform output -raw ssh_key_name 2>/dev/null | xargs -I{} echo ~/.ssh/{}.pem)

if [ -z "$INSTANCE_IP" ]; then
    echo -e "${YELLOW}⚠${NC} Could not determine instance IP"
    echo "Make sure infrastructure is provisioned: ./main.sh apply"
    exit 1
fi

# Check if --disable flag is passed
if [ "$1" == "--disable" ]; then
    echo -e "${BLUE}ℹ${NC} Disabling user registration..."
    ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" << 'ENDSSH'
cd /opt/enclave-ai/docker

# Restore backups if they exist, otherwise disable manually
if [ -f .env.backup ]; then
    mv .env.backup .env
    mv librechat.yaml.backup librechat.yaml
else
    # Disable registration in .env
    sed -i 's/ALLOW_REGISTRATION=true/ALLOW_REGISTRATION=false/' .env
    # Disable registration in librechat.yaml (only the first occurrence in registration section)
    sed -i '0,/enabled: true/s//enabled: false/' librechat.yaml
fi

# Recreate LibreChat container to pick up new environment variables
docker compose up -d --force-recreate librechat
echo "Waiting for LibreChat to restart..."
sleep 20
ENDSSH
    echo ""
    echo -e "${GREEN}✓${NC} Registration is now disabled!"
    echo -e "${GREEN}✓${NC} Your LibreChat instance is secure again"
    exit 0
fi

echo -e "${BLUE}ℹ${NC} Enabling user registration temporarily..."
ssh -i "$SSH_KEY" -o StrictHostKeyChecking=no "ubuntu@$INSTANCE_IP" << 'ENDSSH'
cd /opt/enclave-ai/docker

# Backup current files
cp .env .env.backup
cp librechat.yaml librechat.yaml.backup

# Enable registration in .env
sed -i 's/ALLOW_REGISTRATION=false/ALLOW_REGISTRATION=true/' .env

# Enable registration in librechat.yaml
sed -i 's/enabled: false/enabled: true/' librechat.yaml

# Recreate LibreChat container to pick up new environment variables
docker compose up -d --force-recreate librechat

echo "Waiting for LibreChat to restart..."
sleep 20
ENDSSH

echo ""
echo -e "${GREEN}✓${NC} Registration is now enabled!"
echo ""
echo "Next steps:"
echo "  1. Open your browser and go to: http://$INSTANCE_IP:3000"
echo "  2. Click 'Sign Up' and create your account"
echo "  3. After creating your account, run this script again with --disable"
echo ""
echo "To disable registration after creating your account:"
echo "  $0 --disable"
echo ""
