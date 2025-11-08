# Enclave AI - Quick Start Guide

This guide will help you deploy Enclave AI in about 30 minutes.

## Prerequisites

- AWS account with credentials configured
- SSH key pair created in AWS (or create one: `aws ec2 create-key-pair --key-name enclave-ai`)
- Terraform installed locally (`brew install terraform` on Mac)
- Your public IP address (for security group): `curl ifconfig.me`

## Step 1: Initialize Infrastructure

```bash
# Clone the repository (or cd into it)
cd enclave-ai

# Initialize Terraform
./main.sh init

# This will create terraform/aws/terraform.tfvars from the template
# Edit it with your settings:
vi terraform/aws/terraform.tfvars
```

**Required changes in `terraform.tfvars`:**
- `ssh_key_name`: Your AWS SSH key name
- `allowed_ssh_cidr`: Your IP address (e.g., `["1.2.3.4/32"]`)

## Step 2: Provision AWS Infrastructure

```bash
# Review the plan
./main.sh plan

# Apply (creates VPC, EC2, security groups, etc.)
./main.sh apply

# Save the outputs - you'll need the IP address
./main.sh output
```

**This creates:**
- VPC with public subnet
- EC2 instance (t3.large by default)
- 100GB root volume + 50GB data volume
- Security groups for HTTPS/SSH access
- Elastic IP (static IP address)

## Step 3: Install Docker on EC2

```bash
# This SSHs into the instance and installs Docker + Docker Compose
./main.sh install

# Wait ~5 minutes for installation
```

## Step 4: Configure Environment

```bash
# Generate .env file from template
./main.sh configure

# Edit docker/.env with your API keys (use 1Password)
vi docker/.env
```

**Required values:**
- `LITELLM_MASTER_KEY`: Generate with `openssl rand -hex 32`
- `INTERNAL_API_KEY`: Generate with `openssl rand -hex 32`
- `NEXTAUTH_SECRET`: Generate with `openssl rand -hex 32`
- `SALT`: Generate with `openssl rand -hex 16`
- `LANGFUSE_PUBLIC_KEY`: Generate with `openssl rand -hex 16`
- `LANGFUSE_SECRET_KEY`: Generate with `openssl rand -hex 16`
- `POSTGRES_PASSWORD`: Generate with `openssl rand -hex 16`

**Optional (for cloud models):**
- `OPENAI_API_KEY`: Your OpenAI API key
- `ANTHROPIC_API_KEY`: Your Anthropic API key
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`: For Bedrock

**For Mac Studio (Ollama):**
- `OLLAMA_HOST`: Tailscale IP of your Mac Studio (e.g., `http://100.64.1.2:11434`)

## Step 5: Start Services

```bash
# Start all services
./main.sh start

# Check health
./main.sh health

# View logs
./main.sh logs
```

## Step 6: Access Enclave AI

Get your instance IP:
```bash
./main.sh output
```

Then access:
- **LibreChat**: `http://<IP>:3000`
- **Langfuse Dashboard**: `http://<IP>:3001`
- **LiteLLM Proxy**: `http://<IP>:4000`

## Common Commands

```bash
# Check system status
./main.sh status

# View logs for specific service
./main.sh logs librechat

# SSH into instance
./main.sh ssh

# Restart all services
./main.sh restart

# Run backup
./main.sh backup

# Stop everything
./main.sh stop

# Destroy infrastructure (DANGEROUS!)
./main.sh destroy
```

## Troubleshooting

### Services won't start
```bash
./main.sh ssh
cd /opt/enclave-ai/docker
docker-compose logs
```

### Can't connect to instance
- Check security group allows your IP
- Verify SSH key is correct
- Instance may still be booting (wait 2-3 minutes)

### Out of disk space
```bash
./main.sh ssh
df -h
# Clean up old Docker images
docker system prune -a
```

### Need to change configuration
```bash
# Edit .env locally
vi docker/.env

# Restart to apply changes
./main.sh restart
```

## Next Steps

1. **Create user accounts** in LibreChat
2. **Configure LiteLLM** budgets in `docker/litellm-config.yaml`
3. **Set up Tailscale** for Mac Studio connection
4. **Configure backups** to S3 (TODO)
5. **Set up HTTPS** with Let's Encrypt (optional)

## Getting Help

- Read [IMPLEMENTATION_GUIDE.md](docs/IMPLEMENTATION_GUIDE.md) for details
- Check [README.md](README.md) for architecture overview
- File issues on GitHub
