# Migration to Signal-Only Architecture

## Overview

This repository has been refactored from a LibreChat web-based system to a Signal-only messaging interface. This document summarizes all changes.

## What Changed

### Removed Components
- **LibreChat** - Web UI removed
- **MongoDB** - No longer needed (LibreChat dependency)
- **librechat.yaml** - Configuration file removed
- **Old documentation** - 8 legacy docs consolidated into 3 focused docs

### Added Components
- **Signal Bridge Service** - signal-cli-rest-api + signal-adapter
- **Signal-specific documentation** - Complete setup and architecture guides
- **Signal registration scripts** - Helper scripts for bot setup

### Kept Components (Unchanged)
- **LiteLLM** - Multi-provider LLM proxy
- **Admin Control Service** - Privacy enforcement and routing
- **Langfuse** - Observability and analytics
- **PostgreSQL** - Usage logs and metadata
- **Redis** - Caching and context storage (now also for Signal)
- **Ollama integration** - Local model support

## File Changes

### Documentation

**Removed:**
- `docs/ADVANCED_CONFIG.md`
- `docs/BUSINESS_MODEL_EVALUATION.md`
- `docs/DEMO_PLAN.md`
- `docs/IMPLEMENTATION_GUIDE.md`
- `docs/LIBRECHAT_INTEGRATION_STRATEGY.md`
- `docs/MULTI_HEADED_ARCHITECTURE.md`
- `docs/SIGNAL_CHAT.md`
- `docs/UNIFIED_CROSS_PLATFORM_EXPERIENCE.md`

**Added:**
- `docs/README.md` - Product overview and features (13KB)
- `docs/ARCHITECTURE.md` - Technical design (40KB)
- `docs/IMPLEMENTATION.md` - Setup guide (30KB)

**Updated:**
- `README.md` - Simplified, Signal-focused

### Docker Configuration

**Updated:**
- `docker/docker-compose.yml` - Removed LibreChat/MongoDB, added Signal services
- `docker/litellm-config.yaml` - Kept unchanged (already supports all models)

**Removed:**
- `docker/librechat.yaml` - LibreChat configuration

**Added:**
- `.env.example` - Environment template for Signal setup

### Scripts

**Removed:**
- `scripts/create-user.sh` - Replaced with add-user.sh

**Added:**
- `scripts/register-signal.sh` - Register Signal bot number
- `scripts/add-user.sh` - Add users with phone numbers

**Updated:**
- `scripts/health-check.sh` - Check Signal services instead of LibreChat
- `scripts/backup.sh` - (no changes needed, works with new architecture)
- `scripts/install-docker.sh` - (no changes needed)
- `scripts/setup-aws.sh` - (no changes needed)

### Terraform

**Status:** Minimal changes needed
- Infrastructure provisions EC2 instance
- Same requirements (Docker, networking)
- User data script needs update to deploy Signal services
- Note: Terraform updates left for production deployment phase

### Main CLI

**Status:** Needs update
- `main.sh` - Commands still work but reference old LibreChat URLs
- Can be updated when moving to production

## Architecture Comparison

### Before (LibreChat)
```
User Browser → LibreChat (React) → Admin Service → LiteLLM → Models
                    ↓
                 MongoDB
```

### After (Signal)
```
User Signal App → Signal Bridge → Admin Service → LiteLLM → Models
                       ↓
                    Redis
```

## Migration Path

If you have an existing LibreChat deployment:

### Option 1: Clean Slate (Recommended)
1. Backup data: `./scripts/backup.sh`
2. Shut down: `docker-compose down`
3. Pull new code: `git pull origin main`
4. Remove MongoDB volume: `docker volume rm enclave-ai_librechat-data`
5. Update `.env` with Signal configuration
6. Start services: `docker-compose up -d`
7. Register Signal bot: `./scripts/register-signal.sh +1234567890`
8. Add users: `./scripts/add-user.sh user@email.com +1234567890`

### Option 2: Run Both (Transition Period)
1. Check out librechat-interface branch for old system
2. Use main branch for new Signal system
3. Run on different servers or ports
4. Migrate users gradually

## New Setup Process

For fresh installations:

1. **Clone repository**
   ```bash
   git clone https://github.com/yourusername/enclave-ai.git
   cd enclave-ai
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your settings
   ```

3. **Start services**
   ```bash
   docker-compose up -d
   ```

4. **Register Signal bot**
   ```bash
   ./scripts/register-signal.sh +1234567890
   ```

5. **Add users**
   ```bash
   ./scripts/add-user.sh user@example.com +19876543210 standard
   ```

6. **Test**
   - Send message from your phone to bot number
   - Receive AI response

## Key Benefits

### Simpler Architecture
- Fewer services (no LibreChat, no MongoDB)
- Less resource usage (~300-500MB RAM savings)
- Easier to deploy and maintain

### Privacy-First
- End-to-end encryption via Signal
- No web session management
- No browser fingerprinting

### Mobile-First
- Native messaging experience
- Works on all platforms (iOS, Android, Desktop)
- No app to install (users already have Signal)

### Same Power
- All LLM models still available
- Same privacy controls
- Same cost management
- Same observability via Langfuse

## Documentation

See the consolidated documentation in `docs/`:

- **[docs/README.md](docs/README.md)** - Start here for overview
- **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** - Understand the design
- **[docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md)** - Deploy step-by-step

## Support

- Old LibreChat code preserved in `librechat-interface` branch
- New Signal-focused code in `main` branch
- Issues: https://github.com/yourusername/enclave-ai/issues

---

**Last Updated:** January 9, 2025
**Migration:** LibreChat → Signal-only
**Branch:** `main` (Signal), `librechat-interface` (legacy)
