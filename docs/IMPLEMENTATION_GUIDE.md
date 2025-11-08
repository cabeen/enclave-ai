# Enclave AI - Implementation Guide

Complete step-by-step guide to deploying your privacy-first AI platform using Infrastructure as Code.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Prerequisites](#prerequisites)
3. [Quick Start (30 minutes)](#quick-start-30-minutes)
4. [Detailed Deployment Guide](#detailed-deployment-guide)
5. [Configuration](#configuration)
6. [Operations & Maintenance](#operations--maintenance)
7. [Troubleshooting](#troubleshooting)
8. [Data Ownership & Portability](#data-ownership--portability)

---

## Architecture Overview

### Infrastructure

```
AWS Cloud (Terraform-managed)
├── VPC (10.0.0.0/16)
│   ├── Public Subnet
│   ├── Internet Gateway
│   └── Security Groups
├── EC2 Instance (t3.large)
│   ├── Ubuntu 22.04
│   ├── 100GB root volume (encrypted)
│   └── 50GB data volume (encrypted)
├── Elastic IP (static)
└── IAM Roles
    ├── SSM (remote management)
    ├── CloudWatch (logging)
    └── Bedrock (optional)
```

### Application Stack

```
┌────────────────────────────────────────────┐
│         Users (Web Browser)                │
└───────────────┬────────────────────────────┘
                │ HTTPS
                ▼
┌────────────────────────────────────────────┐
│  EC2 Instance (Docker Compose)             │
│                                            │
│  ┌──────────────────────────────────────┐ │
│  │ LibreChat (port 3000)                │ │
│  │ - Chat UI + Auth                     │ │
│  │ - Multi-modal support                │ │
│  └──────────────┬───────────────────────┘ │
│                 ▼                          │
│  ┌──────────────────────────────────────┐ │
│  │ Admin Service (port 8000)            │ │
│  │ - Privacy routing                    │ │
│  │ - Role enforcement                   │ │
│  └──────────────┬───────────────────────┘ │
│                 ▼                          │
│  ┌──────────────────────────────────────┐ │
│  │ LiteLLM Proxy (port 4000)            │ │
│  │ - Model routing                      │ │
│  │ - Cost tracking                      │ │
│  │ - Budget enforcement                 │ │
│  └─┬───────────┬────────────┬───────────┘ │
│    │           │            │              │
│    ▼           ▼            ▼              │
│  Local      Your Cloud   Direct APIs      │
│  (Ollama)   (Bedrock)   (OpenAI/Claude)   │
│                                            │
│  Supporting Services:                      │
│  - MongoDB (conversations)                 │
│  - PostgreSQL (logs)                       │
│  - Redis (caching)                         │
│  - Langfuse (observability)               │
└────────────────────────────────────────────┘
```

---

## Prerequisites

### Required

1. **AWS Account**
   - Active AWS account with billing enabled
   - AWS CLI configured (`aws configure`)

2. **Terraform**
   - Terraform >= 1.0
   - Install: `brew install terraform` (Mac) or [terraform.io](https://terraform.io)

3. **SSH Key Pair**
   - Create in AWS: `aws ec2 create-key-pair --key-name enclave-ai --query 'KeyMaterial' --output text > ~/.ssh/enclave-ai.pem`
   - Set permissions: `chmod 400 ~/.ssh/enclave-ai.pem`

4. **Your Public IP**
   - Find it: `curl ifconfig.me`
   - Needed for security group configuration

### Optional (for enhanced privacy)

5. **Mac Studio / Local Server**
   - For running Ollama (first-party AI)
   - Tailscale account (free for personal use)

6. **Cloud Provider Accounts**
   - AWS Bedrock access (second-party AI)
   - Azure OpenAI subscription
   - Google Vertex AI project

7. **API Keys**
   - OpenAI API key (third-party AI)
   - Anthropic API key (third-party AI)

---

## Quick Start (30 minutes)

### Step 1: Clone and Initialize

```bash
# Clone repository
git clone https://github.com/yourusername/enclave-ai.git
cd enclave-ai

# Initialize Terraform
./main.sh init
```

This creates `terraform/aws/terraform.tfvars` from the template.

### Step 2: Configure Terraform

Edit `terraform/aws/terraform.tfvars`:

```hcl
# Required
ssh_key_name = "enclave-ai"                    # Your AWS key name
allowed_ssh_cidr = ["YOUR.IP.HERE/32"]         # Your IP for SSH
allowed_https_cidr = ["0.0.0.0/0"]             # Web access (or restrict)

# Optional customization
instance_type = "t3.large"                     # t3.medium for dev
volume_size = 100                              # Root volume GB
data_volume_size = 50                          # Data volume GB
enable_elastic_ip = true                       # Static IP
enable_bedrock = false                         # AWS Bedrock permissions
```

### Step 3: Provision Infrastructure

```bash
# Preview changes
./main.sh plan

# Create infrastructure (takes ~5 minutes)
./main.sh apply

# Save the output
./main.sh output > infrastructure-info.txt
```

### Step 4: Install Docker

```bash
# This SSHs in and installs Docker + Docker Compose
./main.sh install

# Wait ~5 minutes for completion
```

### Step 5: Configure Environment

```bash
# Generate .env template
./main.sh configure
```

Edit `docker/.env` with your secrets:

```bash
# Generate secrets
openssl rand -hex 32  # For LITELLM_MASTER_KEY, INTERNAL_API_KEY, NEXTAUTH_SECRET
openssl rand -hex 16  # For SALT, LANGFUSE keys, POSTGRES_PASSWORD
```

Required values:
- `LITELLM_MASTER_KEY`
- `INTERNAL_API_KEY`
- `NEXTAUTH_SECRET`
- `SALT`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `POSTGRES_PASSWORD`

Optional (for cloud models):
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`

For Mac Studio (Ollama):
- `OLLAMA_HOST=http://100.64.x.x:11434` (Tailscale IP)

### Step 6: Start Services

```bash
# Deploy all services
./main.sh start

# Check health
./main.sh health

# View logs
./main.sh logs
```

### Step 7: Access Your System

Get your IP:
```bash
./main.sh output | grep public_ip
```

Access:
- **LibreChat**: `http://<IP>:3000`
- **Langfuse**: `http://<IP>:3001`
- **LiteLLM**: `http://<IP>:4000`
- **Admin API**: `http://<IP>:8000/health`

---

## Detailed Deployment Guide

### Infrastructure Management

#### Initialize Terraform

```bash
./main.sh init
```

This:
- Initializes Terraform working directory
- Creates `terraform.tfvars` from template
- Downloads required providers

#### Plan Infrastructure

```bash
./main.sh plan
```

Shows:
- Resources to be created
- Estimated costs
- Any issues with configuration

#### Apply Infrastructure

```bash
./main.sh apply
```

Creates:
- VPC with /16 CIDR block
- Public subnet
- Internet gateway
- Security groups (SSH, HTTPS, custom ports)
- EC2 instance (Ubuntu 22.04)
- EBS volumes (root + data, both encrypted)
- Elastic IP (if enabled)
- IAM role with policies

#### View Outputs

```bash
./main.sh output
```

Shows:
- Instance ID
- Public IP address
- SSH command
- Service URLs
- VPC/subnet IDs

#### Destroy Infrastructure

```bash
./main.sh destroy
```

**WARNING**: Deletes everything! Data volumes are set to not delete automatically (see `delete_on_termination = false`).

### Application Deployment

#### Install Docker

```bash
./main.sh install
```

This script:
1. Updates system packages
2. Installs Docker CE
3. Installs Docker Compose plugin
4. Adds user to docker group
5. Starts Docker service

#### Configure Services

```bash
./main.sh configure
```

Generates `.env` from template. Edit with your values:

```bash
vi docker/.env
```

Store secrets in 1Password and fill them in manually.

#### Start Services

```bash
./main.sh start
```

This:
1. Copies docker-compose files to EC2
2. Starts all containers
3. Runs health check

Services started:
- **librechat**: Chat UI (port 3000)
- **admin-service**: Privacy routing (port 8000)
- **litellm**: Model proxy (port 4000)
- **langfuse-server**: Observability (port 3001)
- **mongodb**: Conversation storage
- **postgres**: Logs and metadata
- **redis**: Caching

#### Stop Services

```bash
./main.sh stop
```

Stops all containers (data persists).

#### Restart Services

```bash
./main.sh restart
```

Stop + Start (useful after config changes).

#### View Logs

```bash
# All services
./main.sh logs

# Specific service
./main.sh logs librechat
./main.sh logs admin-service
./main.sh logs litellm

# Follow logs in real-time
# (Logs command automatically follows)
```

### Operations

#### Check Status

```bash
./main.sh status
```

Shows:
- Terraform initialization status
- Infrastructure provisioning status
- Service health
- Running containers

#### Health Check

```bash
./main.sh health
```

Checks:
- Docker service running
- All containers running
- Service endpoints responding
- Disk usage
- Memory usage
- CPU load

#### Backup

```bash
./main.sh backup
```

Creates backup of:
- MongoDB (all conversations)
- PostgreSQL (logs and metadata)
- Configuration files (.env, configs)

Stored in: `/mnt/data/backups` on EC2

Retention: 7 days (automatic cleanup)

**TODO**: S3 off-site backup

#### SSH Access

```bash
./main.sh ssh
```

Opens SSH session to EC2 instance.

#### Validate Configuration

```bash
./main.sh validate
```

Validates:
- Terraform configuration
- Docker Compose syntax

---

## Configuration

### User Management

Edit `docker/services/admin-control/admin_service.py`:

```python
ORGANIZATION_CONFIG = {
    "admin@company.com": {
        "role": "admin",
        "litellm_key": "sk-org-admin-001",
        "allowed_models": ["*"],
        "monthly_budget": 1000.00,
        "privacy_mode": "flexible",
        "cloud_allowed": True,
    },
    "user@company.com": {
        "role": "standard",
        "litellm_key": "sk-org-user-001",
        "allowed_models": [
            "ollama/llama3.1:8b",
            "gpt-3.5-turbo",
            "claude-3-sonnet-20240229"
        ],
        "monthly_budget": 100.00,
        "privacy_mode": "balanced",
        "cloud_allowed": True,
    }
}
```

After changes:
```bash
./main.sh restart
```

### Model Configuration

Edit `docker/litellm-config.yaml`:

#### Add Local Models

```yaml
model_list:
  - model_name: ollama/llama3.1:70b
    litellm_params:
      model: ollama/llama3.1:70b
      api_base: ${OLLAMA_HOST}  # From .env
```

#### Add AWS Bedrock

```yaml
  - model_name: bedrock/claude-3-opus
    litellm_params:
      model: anthropic.claude-3-opus-20240229-v1:0
      aws_region_name: us-west-2
```

Set in `.env`:
```bash
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
```

Enable Bedrock IAM in Terraform:
```hcl
enable_bedrock = true
```

#### Add Azure OpenAI

```yaml
  - model_name: azure/gpt-4
    litellm_params:
      model: azure/gpt-4
      api_base: ${AZURE_API_BASE}
      api_key: ${AZURE_API_KEY}
```

#### Configure Budgets

```yaml
api_key_config:
  sk-org-user-001:
    user_id: "user@company.com"
    max_budget: 100.00
    budget_duration: "30d"
    models:
      - "ollama/llama3.1:8b"
      - "gpt-3.5-turbo"
```

### LibreChat Presets

Edit `docker/librechat.yaml`:

```yaml
modelPresets:
  - title: "Quick Chat (Private)"
    model: "ollama/phi3:mini"
    description: "Fast local model"
    endpoint: "EnclaveAI"

  - title: "GPT-4"
    model: "gpt-4"
    description: "Most capable cloud model"
    endpoint: "EnclaveAI"
```

---

## Operations & Maintenance

### Daily Operations

**Check System Health**:
```bash
./main.sh status
./main.sh health
```

**Monitor Logs**:
```bash
./main.sh logs
```

**Check Costs**:
- Access Langfuse: `http://<IP>:3001`
- View cost breakdowns by user
- Monitor budget alerts

### Weekly Maintenance

**Run Backups**:
```bash
./main.sh backup
```

**Review Logs**:
```bash
./main.sh ssh
cd /opt/enclave-ai/docker
docker-compose logs --since 7d > weekly-logs.txt
```

**Check Disk Usage**:
```bash
./main.sh ssh
df -h /mnt/data
```

**Update Docker Images**:
```bash
./main.sh ssh
cd /opt/enclave-ai/docker
docker-compose pull
docker-compose up -d
```

### Monthly Maintenance

**Review Costs**:
- AWS bill (infrastructure)
- API costs (Langfuse dashboard)
- User budgets

**Clean Up Old Backups**:
```bash
./main.sh ssh
ls -lh /mnt/data/backups/
# Auto-cleanup keeps 7 days
```

**Update System Packages**:
```bash
./main.sh ssh
sudo apt update && sudo apt upgrade -y
```

### Disaster Recovery

**Restore from Backup**:
```bash
./main.sh ssh
cd /mnt/data/backups
tar -xzf enclave-ai-backup-YYYYMMDD_HHMMSS.tar.gz

# Restore MongoDB
docker exec mongodb mongorestore /path/to/backup/mongodb

# Restore PostgreSQL
cat backup/postgres.sql | docker exec -i postgres psql -U postgres
```

**Rebuild Infrastructure**:
```bash
# Infrastructure is in code, just re-apply
./main.sh apply
./main.sh install
./main.sh configure  # Use your saved .env
./main.sh start

# Restore data
# (copy backup to instance and restore as above)
```

---

## Troubleshooting

### Infrastructure Issues

**Terraform Init Fails**:
```bash
# Clean and retry
cd terraform/aws
rm -rf .terraform .terraform.lock.hcl
terraform init
```

**Apply Fails - Key Pair Not Found**:
```bash
# Create key pair
aws ec2 create-key-pair --key-name enclave-ai \
  --query 'KeyMaterial' --output text > ~/.ssh/enclave-ai.pem
chmod 400 ~/.ssh/enclave-ai.pem

# Update terraform.tfvars
ssh_key_name = "enclave-ai"
```

**Apply Fails - Invalid CIDR**:
```bash
# Get your IP
curl ifconfig.me

# Update terraform.tfvars
allowed_ssh_cidr = ["YOUR.IP.HERE/32"]
```

**Can't SSH to Instance**:
```bash
# Check security group
./main.sh output | grep security_group_id

# Verify instance is running
aws ec2 describe-instances --instance-ids $(./main.sh output -raw instance_id)

# Try with -v for debugging
ssh -v -i ~/.ssh/enclave-ai.pem ubuntu@$(./main.sh output -raw public_ip)
```

### Application Issues

**Services Won't Start**:
```bash
./main.sh ssh
cd /opt/enclave-ai/docker

# Check logs
docker-compose logs

# Common issues:
# - Missing .env file
# - Invalid secrets in .env
# - Port conflicts

# Verify .env exists
ls -la .env

# Check for errors
docker-compose config
```

**MongoDB Connection Fails**:
```bash
./main.sh ssh
docker exec mongodb mongosh --eval "db.adminCommand('ping')"
```

**PostgreSQL Connection Fails**:
```bash
./main.sh ssh
docker exec postgres psql -U postgres -c "SELECT version();"
```

**LiteLLM Can't Reach Models**:
```bash
# Check Ollama (if using local)
curl $OLLAMA_HOST/api/tags

# Check API keys
./main.sh ssh
cd /opt/enclave-ai/docker
grep OPENAI_API_KEY .env
grep ANTHROPIC_API_KEY .env
```

**Out of Disk Space**:
```bash
./main.sh ssh

# Check usage
df -h

# Clean Docker
docker system prune -a

# Clean old logs
docker-compose logs --tail=0

# Increase volume size (requires downtime)
# Update terraform.tfvars:
data_volume_size = 100  # Increase from 50

# Apply
./main.sh apply
```

### Performance Issues

**High CPU Usage**:
```bash
./main.sh ssh
htop

# Check which container
docker stats

# Scale up instance type
# Update terraform.tfvars:
instance_type = "t3.xlarge"

# Apply (will recreate instance!)
./main.sh apply
```

**High Memory Usage**:
```bash
# Check memory
free -h

# Adjust Docker memory limits
# Edit docker-compose.yml:
services:
  litellm:
    mem_limit: 2g

./main.sh restart
```

**Slow Responses**:
- Check Langfuse for latency metrics
- Monitor which models are slow
- Consider upgrading instance type
- Add Redis caching (already configured)

---

## Data Ownership & Portability

See main IMPLEMENTATION_GUIDE sections for full export API documentation.

### Quick Export Commands

**Export Single Conversation**:
```bash
curl -X GET http://<IP>:8000/api/v1/export/conversation/{conversation_id} \
  -H "Authorization: Bearer {user_token}" \
  -H "Accept: application/json" \
  -o conversation.json
```

**Export All User Data**:
```bash
curl -X GET http://<IP>:8000/api/v1/export/user/{email}/all \
  -H "Authorization: Bearer {admin_token}" \
  -o user_data.zip
```

**Delete User (GDPR)**:
```bash
curl -X DELETE http://<IP>:8000/api/v1/user/{email} \
  -H "Authorization: Bearer {admin_token}"
```

---

## CLI Reference

```bash
# Infrastructure
./main.sh init              # Initialize Terraform
./main.sh plan              # Plan changes
./main.sh apply             # Apply changes
./main.sh destroy           # Destroy everything
./main.sh output            # Show outputs

# Application
./main.sh install           # Install Docker
./main.sh configure         # Generate .env
./main.sh start             # Start services
./main.sh stop              # Stop services
./main.sh restart           # Restart services
./main.sh logs [service]    # View logs

# Operations
./main.sh health            # Health check
./main.sh backup            # Backup databases
./main.sh ssh               # SSH to instance
./main.sh status            # System status
./main.sh validate          # Validate configs
```

---

## Cost Estimates

### Infrastructure (AWS)

Monthly costs:

| Item | Cost | Notes |
|------|------|-------|
| EC2 t3.large | ~$60 | On-demand pricing |
| EBS volumes (150GB) | ~$15 | gp3 storage |
| Elastic IP | $3.60 | If not attached |
| Data transfer | ~$5-20 | Varies by usage |
| **Total** | **~$83-98/month** | |

Cost savings:
- Use t3.medium for dev: ~$30/month
- Reserved instances (1 year): 40% savings
- Spot instances: 70% savings (less reliable)

### API Costs (Variable)

With 90% local routing:

| Scenario | Local | Cloud | Monthly Cost |
|----------|-------|-------|--------------|
| Dev/Test | 100% | 0% | $0 |
| Typical Org | 90% | 10% | $20-50 |
| Heavy Cloud | 50% | 50% | $200-500 |

---

## Next Steps

1. ✅ Deploy infrastructure
2. ✅ Configure services
3. ✅ Create user accounts
4. ⬜ Set up Tailscale + Mac Studio (optional)
5. ⬜ Configure HTTPS with Let's Encrypt
6. ⬜ Set up automated backups to S3
7. ⬜ Configure monitoring alerts
8. ⬜ Load test your deployment

---

## Getting Help

- Read [QUICKSTART.md](../QUICKSTART.md) for condensed guide
- Check [README.md](../README.md) for architecture overview
- Review [BUSINESS_MODEL_EVALUATION.md](BUSINESS_MODEL_EVALUATION.md) for use cases
- File issues on GitHub
