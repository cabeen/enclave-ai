# Mac Deployment Notes

## Platform-Specific Adjustments

The following adjustments have been made to ensure smooth deployment on macOS:

### 1. ✅ Port Configuration

**Issue**: macOS Control Center uses port 7000 (AFS file server)

**Solution**: Signal Adapter now uses port 7100 instead

```yaml
# docker/docker-compose.yml
signal-adapter:
  ports:
    - "7100:7000"  # Host port 7100 maps to container port 7000
```

**Access**: http://localhost:7100

### 2. ✅ Docker Volumes vs Host Paths

**Issue**: `/mnt/data/postgres` doesn't exist on macOS

**Solution**: Use Docker-managed volumes instead of host paths

```yaml
# Before (Linux-specific)
volumes:
  - /mnt/data/postgres:/var/lib/postgresql/data

# After (Cross-platform)
volumes:
  - postgres-data:/var/lib/postgresql/data
```

**Benefits**:
- ✅ Works on Mac, Linux, Windows
- ✅ Managed by Docker automatically
- ✅ Data persists between restarts
- ✅ Easy backup with `docker volume` commands

### 3. ✅ Environment File Loading

**Issue**: Docker Compose looks for `.env` in the same directory as `docker-compose.yml`, not parent directory

**Solution**: Create a symlink in the `docker/` directory pointing to root `.env`

```bash
cd docker
ln -sf ../.env .env
```

**Why**:
- ✅ No need to use `--env-file` flag on every command
- ✅ Single source of truth (root `.env` file)
- ✅ Changes automatically reflected
- ✅ Avoids "variable not set" warnings
- ✅ Git ignores it (`.gitignore` has `*.env`)

**Alternative** (if symlink doesn't work):
```bash
# Use --env-file flag on every command
docker-compose --env-file ../.env up -d
docker-compose --env-file ../.env ps
```

### 4. ✅ Phone Number Validation

**Issue**: Copy-pasting phone numbers from Google Voice/web can include invisible Unicode characters

**Solution**: Scripts automatically strip whitespace and invisible characters

```bash
# All scripts now clean phone numbers:
PHONE_NUMBER=$(echo "$PHONE_NUMBER" | tr -d '[:space:]' | tr -cd '+0-9')
```

**Affected Scripts**:
- `scripts/generate-env.sh`
- `scripts/register-signal.sh`
- `scripts/add-user.sh`

## Quick Start for Mac

```bash
# 1. Generate environment configuration
./scripts/generate-env.sh
# Enter your Signal bot number (e.g., +13105551234 from Google Voice)

# 2. Create environment symlink
cd docker
ln -sf ../.env .env

# 3. Start all services
docker-compose up -d

# 4. Install Ollama for local models (optional)
cd ..
brew install ollama
ollama serve  # In separate terminal
ollama pull llama3.1:8b

# 5. Register Signal bot
./scripts/register-signal.sh +13105551234
# Enter SMS verification code

# 6. Add yourself as authorized user
./scripts/add-user.sh you@example.com +19175551234 admin

# 7. Verify deployment
./scripts/test-deployment.sh

# 8. Send test message from Signal
# Message your bot at +13105551234
# Monitor: docker-compose logs -f signal-adapter
```

## Service Ports (Mac)

| Service | Port | URL |
|---------|------|-----|
| Langfuse Dashboard | 3001 | http://localhost:3001 |
| LiteLLM | 4000 | http://localhost:4000 |
| Signal Adapter | **7100** | http://localhost:7100 |
| Signal CLI | 8080 | http://localhost:8080 |
| Admin Service | 8000 | http://localhost:8000 |
| PostgreSQL | 5432 | localhost:5432 |
| Redis | 6379 | localhost:6379 |

**Note**: Port 7100 is used instead of 7000 due to macOS Control Center.

## Troubleshooting Mac Issues

### Docker Desktop Not Starting
```bash
# Restart Docker Desktop
killall Docker && open /Applications/Docker.app

# Or increase Docker resources:
# Docker Desktop → Preferences → Resources
# Recommended: 4 GB RAM, 2 CPUs
```

### Port Conflicts
```bash
# Check what's using a port
lsof -i :7100
lsof -i :8080

# Common macOS services on reserved ports:
# - Port 7000: Control Center (AFS)
# - Port 5000: AirPlay Receiver
# - Port 3000: Various dev servers
```

### Volume Permissions
```bash
# Docker Desktop handles permissions automatically
# No chmod/chown needed on Mac

# View volumes
docker volume ls

# Inspect volume location
docker volume inspect docker_postgres-data
```

### Environment Variables Not Loading
```bash
# Check .env file exists
ls -la .env

# Verify contents
cat .env | grep SIGNAL_PHONE_NUMBER

# Test explicit loading
cd docker
docker-compose --env-file ../.env config | grep SIGNAL_PHONE_NUMBER
```

### Ollama Connection Issues
```bash
# Verify Ollama is running
curl http://localhost:11434/api/tags

# Check Docker can reach host
# In docker-compose.yml we use: host.docker.internal:11434
docker exec litellm curl http://host.docker.internal:11434/api/tags

# Restart Ollama if needed
killall ollama
ollama serve
```

## Data Persistence

Your data is stored in Docker volumes:

```bash
# List all volumes
docker volume ls | grep docker_

# Volumes created:
# - docker_postgres-data   (Langfuse DB)
# - docker_redis-data      (Context & rate limits)
# - docker_signal-data     (Signal registration)

# Backup a volume
docker run --rm -v docker_postgres-data:/data -v $(pwd):/backup \
  alpine tar czf /backup/postgres-backup.tar.gz /data

# Restore a volume
docker run --rm -v docker_postgres-data:/data -v $(pwd):/backup \
  alpine tar xzf /backup/postgres-backup.tar.gz -C /
```

## Common Mac Commands

```bash
# View Docker resource usage
docker stats

# Clean up unused resources
docker system prune -a
docker volume prune

# Reset everything (DESTRUCTIVE!)
docker-compose down -v  # Removes volumes too
rm -rf ~/.docker/volumes/docker_*

# Check Docker Desktop status
docker info
docker version
```

## Performance Tips for Mac

1. **Allocate enough resources**
   - Docker Desktop → Preferences → Resources
   - Recommended: 4-6 GB RAM, 2-4 CPUs

2. **Use local models (Ollama) when possible**
   - Faster than cloud APIs
   - No network latency
   - Free

3. **Mount only necessary directories**
   - Avoid mounting large directories as volumes
   - Use named volumes instead of bind mounts when possible

4. **Enable VirtioFS**
   - Docker Desktop → Preferences → General
   - Check "Use VirtioFS for file sharing"
   - Significantly improves file I/O performance

## Updated Files

All documentation has been updated for Mac compatibility:

- ✅ `docker/docker-compose.yml` - Port 7100, Docker volumes
- ✅ `QUICKSTART.md` - Mac troubleshooting, --env-file usage
- ✅ `docs/DEPLOYMENT_STATUS.md` - Port updates, deployment steps
- ✅ `scripts/generate-env.sh` - Phone number sanitization
- ✅ `scripts/register-signal.sh` - Phone number sanitization
- ✅ `scripts/add-user.sh` - Phone number sanitization
- ✅ `scripts/health-check.sh` - Port 7100
- ✅ `scripts/test-deployment.sh` - Port 7100

## What Hasn't Changed

These still work the same on Mac as on Linux:

- ✅ Signal bot registration process
- ✅ User management
- ✅ LiteLLM configuration
- ✅ Langfuse analytics
- ✅ Message processing logic
- ✅ All scripts and commands

---

**Last Updated**: November 9, 2024
**Tested On**: macOS Sonoma 14.x
**Docker Desktop**: 4.x+
