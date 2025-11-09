# Signal Chat Interface for Enclave AI

## Executive Summary

This document proposes an extension to the Enclave AI project that provides a mobile messaging interface through Signal, enabling users to interact with their self-hosted LLM infrastructure via a familiar, secure messaging platform. The integration leverages Signal's end-to-end encryption and the existing Enclave AI privacy-focused architecture to provide a seamless mobile experience.

## Requirements

### Core Functional Requirements

1. **Signal Messaging Interface**
   - Users can send text messages to a Signal number/account associated with the Enclave AI service
   - Messages are routed to the user's personal cloud-hosted LLM (Ollama, Bedrock, or third-party APIs)
   - Responses are returned asynchronously via Signal messages
   - Support for multi-turn conversations with context preservation
   - Ability to clear conversation context via command (e.g., `/clear`)

2. **Model Selection & Management**
   - Users can query available models via command (e.g., `/models`)
   - Users can switch between models via command (e.g., `/model llama3.1:70b`)
   - Support for first-party models (Ollama), second-party (Bedrock), and third-party (OpenAI, Anthropic)
   - Model availability respects user's organization configuration and permissions
   - Display current active model in response metadata (optional, configurable)

3. **Authentication & Authorization**
   - **Option A: Phone Number Whitelist** (Recommended for Phase 1)
     - Maintain whitelist of authorized phone numbers in organization configuration
     - Reject messages from non-whitelisted numbers with friendly error message
     - Support for multiple phone numbers per organization/user

   - **Option B: Key-Based Authentication** (Enhanced security, Phase 2)
     - Generate unique API keys per user via admin interface
     - Users send key once via Signal (e.g., `/auth KEY123456`)
     - System associates Signal account with user profile for session duration
     - Optional: Periodic re-authentication (e.g., every 7 days)
     - Keys stored securely using existing Admin Service patterns

   - **Option C: Hybrid Approach** (Recommended for Production)
     - Initial whitelist check (phone number must be registered)
     - First-time users must authenticate with key sent via separate secure channel
     - Subsequent messages authenticated via phone number + session token
     - Support for key rotation and revocation

4. **Privacy & Content Filtering**
   - Respect existing organization privacy settings (strict/balanced/flexible modes)
   - Apply content filtering based on user's role (admin/standard/restricted)
   - Signal-specific privacy considerations:
     - Never log phone numbers in plain text (hash with salt)
     - Support for disappearing messages (respect Signal's ephemeral settings)
     - Option to disable message storage entirely (privacy mode)
   - Sensitive content alerts via existing webhook system

5. **Rate Limiting & Usage Controls**
   - Per-user rate limits (e.g., 20 messages/hour, 200/day)
   - Per-organization quotas aligned with existing budget controls
   - Graceful degradation with clear error messages
   - Integration with Langfuse for usage tracking and analytics

6. **Administrative Features**
   - Admin commands for system status (e.g., `/status`, `/usage`)
   - Approval workflows for sensitive requests (leverage existing admin service patterns)
   - Emergency shutdown command (e.g., `/emergency-stop`)
   - Audit trail for all Signal interactions (stored in Langfuse)

### Non-Functional Requirements

1. **Security**
   - End-to-end encryption via Signal protocol
   - Secure storage of authentication credentials
   - Protection against injection attacks and prompt manipulation
   - Compliance with existing Enclave AI security posture

2. **Reliability**
   - 99.5% uptime target for Signal bridge service
   - Graceful handling of Signal API rate limits
   - Automatic retry logic with exponential backoff
   - Health checks and monitoring integration

3. **Performance**
   - Message receipt acknowledgment < 2 seconds
   - LLM response initiation < 5 seconds (dependent on model availability)
   - Support for streaming responses (chunked messages if response > 1000 chars)

4. **Scalability**
   - Support for 10-50 concurrent users (Phase 1)
   - Architecture supports horizontal scaling to 100+ users (Phase 2+)
   - Efficient context management (limit to last 10 messages or 4K tokens)

5. **Maintainability**
   - Follow existing FastAPI/Python patterns from Admin Service
   - Comprehensive logging aligned with current Langfuse integration
   - Docker containerization for easy deployment
   - Clear separation of concerns (Signal bridge as independent microservice)

## Feasibility Assessment

### Technical Feasibility: ✅ HIGH

**Strengths:**
- **Signal CLI Tooling**: Mature libraries available (signal-cli, signal-cli-rest-api)
- **Existing Architecture**: Webhook system and FastAPI patterns provide excellent foundation
- **Authentication Integration**: Can leverage existing Admin Service auth mechanisms
- **Model Routing**: LiteLLM proxy already handles multi-provider routing
- **Privacy Patterns**: Existing privacy modes and content filtering easily extended

**Considerations:**
- **Signal Registration**: Requires dedicated phone number or Signal account for service
- **Signal API Limitations**: Rate limits (~1000 messages/day per account initially)
- **Message Format**: Signal messages are plain text; rich formatting limited
- **Async Nature**: Signal requires webhook-based async communication pattern

**Risk Mitigation:**
- Use signal-cli-rest-api for stable, well-documented Signal integration
- Implement robust rate limiting and queueing to handle Signal API constraints
- Design for graceful degradation when Signal service is unavailable
- Consider multiple Signal accounts for horizontal scaling if needed

### Operational Feasibility: ✅ MEDIUM-HIGH

**Strengths:**
- Aligns with existing Docker Compose deployment model
- Leverages current monitoring and logging infrastructure (Langfuse)
- Configuration management patterns already established

**Considerations:**
- Requires phone number registration with Signal (one-time setup)
- Additional monitoring needed for Signal bridge service health
- User onboarding process for phone number whitelisting/key distribution

**Risk Mitigation:**
- Document clear setup procedures for Signal account registration
- Create automated health checks and alerting for Signal service
- Provide admin interface for user management (phone numbers, keys, permissions)

### Business/User Feasibility: ✅ HIGH

**Strengths:**
- Signal widely adopted, familiar interface for users
- Strong privacy reputation aligns with Enclave AI values
- Mobile-first experience without custom app development
- Cross-platform (iOS, Android, Desktop)

**Considerations:**
- User education needed for command syntax and available features
- May not appeal to users unfamiliar with Signal
- Limited UI compared to LibreChat web interface

**Risk Mitigation:**
- Provide clear in-app help via `/help` command
- Create user guide with examples and screenshots
- Position as complementary to web interface, not replacement

### Overall Feasibility: ✅ HIGH - Recommended to Proceed

## Preliminary Architecture Design

### System Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         User's Mobile Device                        │
│                        (Signal Messenger App)                       │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ HTTPS (Signal Protocol)
                                 │ End-to-End Encrypted
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Signal Infrastructure                        │
│                     (Signal Servers - External)                     │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ Webhook / Long-Polling
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    Signal Bridge Service (NEW)                      │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  signal-cli-rest-api Container                              │   │
│  │  - Receives messages via webhook                            │   │
│  │  - Sends messages via REST API                              │   │
│  │  - Maintains Signal protocol session                        │   │
│  └────────────────────┬────────────────────────────────────────┘   │
│                       │                                             │
│  ┌────────────────────▼────────────────────────────────────────┐   │
│  │  Signal Adapter Service (FastAPI)                           │   │
│  │  - Authentication (phone whitelist / key validation)        │   │
│  │  - Command parsing (/help, /models, /clear, etc.)           │   │
│  │  - Session & context management                             │   │
│  │  - Rate limiting & quota enforcement                         │   │
│  │  - Message queueing & async handling                         │   │
│  └────────────────────┬────────────────────────────────────────┘   │
│                       │                                             │
│                       │ Port 7000 (internal)                        │
└───────────────────────┼─────────────────────────────────────────────┘
                        │
                        │ HTTP REST API
                        ▼
┌─────────────────────────────────────────────────────────────────────┐
│              Existing Enclave AI Infrastructure                     │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Admin Control Service (Port 8000)                           │  │
│  │  - User/org authorization                                    │  │
│  │  - Privacy mode enforcement                                  │  │
│  │  - Content filtering                                         │  │
│  │  - Approval workflow (if required)                           │  │
│  └────────────────────┬─────────────────────────────────────────┘  │
│                       │                                             │
│                       ▼                                             │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  LiteLLM Proxy (Port 4000)                                   │  │
│  │  - Model routing                                             │  │
│  │  - Provider abstraction                                      │  │
│  │  - Token counting                                            │  │
│  └────────────────────┬─────────────────────────────────────────┘  │
│                       │                                             │
│                       ▼                                             │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  LLM Providers                                               │  │
│  │  - Ollama (Port 11434)                                       │  │
│  │  - AWS Bedrock (API)                                         │  │
│  │  - OpenAI, Anthropic, etc. (APIs)                            │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Langfuse (Port 3001)                                        │  │
│  │  - Logging & observability                                   │  │
│  │  - Usage analytics                                           │  │
│  │  - Audit trail                                               │  │
│  └──────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### Component Design

#### 1. Signal Bridge Service (New)

**A. signal-cli-rest-api Container**
- Docker container running signal-cli-rest-api (mature open-source project)
- Handles Signal protocol communication
- Exposes REST API for sending messages
- Receives messages via webhook callbacks
- Maintains registered Signal account session

**B. Signal Adapter Service (New FastAPI Service)**
- **Authentication Module**
  - Phone number whitelist validation
  - API key management (Phase 2)
  - Session token generation and validation
  - Integration with existing Admin Service user database

- **Command Parser**
  - Routes commands to appropriate handlers:
    - `/help` - Display available commands and usage
    - `/models` - List available models for user
    - `/model <name>` - Switch active model
    - `/clear` - Clear conversation context
    - `/status` - Show current model and session info
    - `/usage` - Display usage statistics
    - `/auth <key>` - Authenticate (Phase 2)
  - Handles plain text as LLM prompt

- **Context Manager**
  - Maintains conversation history per Signal user
  - Stores in Redis for fast access (new dependency)
  - Format: `signal:{phone_hash}:context` key
  - TTL: 2 hours since last message
  - Structure:
    ```json
    {
      "user_id": "hashed_phone",
      "model": "llama3.1:70b",
      "messages": [
        {"role": "user", "content": "...", "timestamp": "..."},
        {"role": "assistant", "content": "...", "timestamp": "..."}
      ]
    }
    ```

- **Request Handler**
  - Validates user authorization via Admin Service
  - Constructs LLM request payload
  - Submits to Admin Service → LiteLLM → Provider
  - Handles streaming responses (chunks into Signal messages if needed)
  - Logs all interactions to Langfuse

- **Rate Limiter**
  - Redis-backed rate limiting
  - Per-user limits: 20 messages/hour, 200/day (configurable)
  - Per-organization limits: Based on existing budget controls
  - Returns friendly error messages when limits exceeded

- **Message Queue**
  - Async processing of incoming messages
  - Handles Signal API rate limits gracefully
  - Priority queue (admin commands > user prompts)
  - Retry logic with exponential backoff

#### 2. Configuration Extensions

**Organization Config Updates** (`admin-service/organization_config.py`):
```python
ORGANIZATION_CONFIG = {
    "default": {
        # Existing fields...
        "privacy_mode": "balanced",
        "role": "standard",
        "model_whitelist": [...],

        # New Signal-specific fields
        "signal_enabled": True,
        "signal_phone_numbers": [
            "+1234567890",  # Hashed in production
        ],
        "signal_api_keys": [
            {"key": "hashed_key", "created": "2025-01-01", "expires": "2025-12-31"}
        ],
        "signal_rate_limits": {
            "messages_per_hour": 20,
            "messages_per_day": 200,
            "max_context_messages": 10
        },
        "signal_approval_required": False,  # For sensitive actions
        "signal_features": {
            "model_switching": True,
            "usage_stats": True,
            "admin_commands": True
        }
    }
}
```

**Environment Variables** (`.env`):
```bash
# Signal Bridge Service
SIGNAL_BRIDGE_PORT=7000
SIGNAL_CLI_REST_API_URL=http://signal-cli-rest-api:8080
SIGNAL_PHONE_NUMBER=+1234567890  # Service's registered Signal number
SIGNAL_ACCOUNT_DATA_DIR=/data/signal-cli

# Redis (for context and rate limiting)
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=your-secure-password

# Integration
ADMIN_SERVICE_URL=http://admin-service:8000
ADMIN_SERVICE_API_KEY=your-api-key
```

#### 3. Data Storage

**Redis (New Dependency)**
- Context storage: `signal:{phone_hash}:context`
- Rate limiting: `signal:{phone_hash}:ratelimit:hour` and `:day`
- Session tokens: `signal:{phone_hash}:session`

**Langfuse (Existing)**
- All Signal interactions logged as separate trace type
- Metadata includes:
  - `source: "signal"`
  - `user_phone_hash: "hash"`
  - `model: "llama3.1:70b"`
  - `command: "/models"` (if applicable)

**Organization Config (Existing → Future DB Migration)**
- Phase 1: Continue using Python dictionary
- Phase 3: Migrate to PostgreSQL for dynamic management

### Security Considerations

1. **Phone Number Handling**
   - Never log phone numbers in plain text
   - Hash with salt: `hash = sha256(phone + secret_salt)`
   - Store only hashed values in logs and databases

2. **API Key Management** (Phase 2)
   - Generate cryptographically secure random keys (32+ bytes)
   - Store hashed (bcrypt or argon2)
   - Support key rotation and revocation
   - Keys transmitted once via secure out-of-band channel

3. **Message Content**
   - All messages encrypted in transit via Signal protocol
   - Apply existing privacy filters before logging
   - Support for ephemeral mode (no storage)

4. **Injection Prevention**
   - Sanitize all user inputs before LLM submission
   - Validate command syntax strictly
   - Use parameterized queries for database operations
   - Apply existing prompt injection protections from Admin Service

5. **Rate Limiting**
   - Prevent abuse via strict per-user and per-org limits
   - Implement CAPTCHA-like challenges if abuse detected
   - Emergency shutdown capability for compromised accounts

### Integration Points

1. **With Admin Service**
   - Signal Adapter calls Admin Service for authorization
   - Passes `X-User-Email` header with user identifier (hashed phone)
   - Receives privacy mode, role, and model whitelist
   - Admin Service enforces existing policies unchanged

2. **With LiteLLM Proxy**
   - Indirect integration via Admin Service (existing pattern)
   - Model selection respects LiteLLM routing configuration
   - Token counting and budgets enforced as normal

3. **With Langfuse**
   - Signal Adapter logs all interactions
   - Uses existing Langfuse client patterns
   - Enables analytics: Signal usage trends, popular models, etc.

4. **With Webhook System**
   - Sensitive content triggers existing webhook alerts
   - Admin approval workflow uses Signal for notifications
   - System status alerts sent to admin Signal numbers

## High-Level Implementation Plan

### Phase 1: Foundation & Proof of Concept (2-3 weeks)

**Goals:**
- Establish Signal messaging capability
- Basic authentication via phone whitelist
- Simple LLM query routing

**Tasks:**

**Week 1: Signal Infrastructure Setup**
1. Register dedicated Signal account for service
2. Deploy signal-cli-rest-api container
   - Configure Docker Compose service
   - Link Signal account
   - Test send/receive functionality
3. Set up Redis container for context storage
4. Create basic Signal Adapter service skeleton (FastAPI)
5. Implement webhook receiver for incoming messages

**Week 2: Core Integration**
1. Implement phone number whitelist authentication
2. Build command parser (initial support: `/help`, `/models`, `/clear`)
3. Create integration layer with Admin Service
   - User lookup by hashed phone
   - Authorization check
   - Request forwarding
4. Implement basic context management (Redis)
5. Build message sending logic with response chunking

**Week 3: Testing & Refinement**
1. End-to-end testing with real Signal messages
2. Implement error handling and user-friendly messages
3. Add basic rate limiting (simple counter)
4. Create initial documentation and user guide
5. Security review and hardening

**Deliverables:**
- Working Signal integration for whitelisted users
- Basic command support and LLM querying
- Documentation for setup and usage
- Docker Compose configuration updates

**Success Criteria:**
- Users can send messages to Signal number and receive LLM responses
- Average response time < 10 seconds
- No critical security vulnerabilities
- 95%+ message delivery success rate

---

### Phase 2: Enhanced Authentication & Features (2-3 weeks)

**Goals:**
- Implement API key-based authentication
- Add advanced commands and model switching
- Improve context management and user experience

**Tasks:**

**Week 1: Authentication Enhancement**
1. Design API key generation and storage system
2. Implement `/auth <key>` command flow
3. Create admin interface for key management
   - Generation
   - Revocation
   - Rotation
4. Add session token management (Redis)
5. Update organization config with key fields

**Week 2: Feature Expansion**
1. Implement model switching (`/model` command)
   - Query available models from LiteLLM
   - Validate against user's whitelist
   - Update context with new model
2. Add `/status` command (current model, usage stats)
3. Add `/usage` command (detailed analytics)
4. Improve context management
   - Token counting
   - Automatic context pruning
   - Context export/import
5. Implement streaming response handling

**Week 3: User Experience**
1. Enhanced help system with examples
2. Interactive onboarding flow for new users
3. Error message improvements
4. Performance optimization (caching, connection pooling)
5. Comprehensive testing (unit, integration, load)

**Deliverables:**
- API key authentication system
- Full command suite operational
- Model switching capability
- Enhanced documentation and user guide

**Success Criteria:**
- Secure authentication with key-based system
- Users can switch models seamlessly
- Average response time < 7 seconds
- Support for 20+ concurrent users

---

### Phase 3: Scale & Observability (2-3 weeks)

**Goals:**
- Migrate configuration to database for dynamic management
- Add comprehensive monitoring and alerting
- Optimize for higher concurrent usage

**Tasks:**

**Week 1: Configuration Migration**
1. Design PostgreSQL schema for user/org configuration
2. Create migration scripts from Python dict to DB
3. Update Admin Service to read from DB
4. Update Signal Adapter to query DB for user config
5. Create admin UI for user management (add/remove/edit)

**Week 2: Monitoring & Observability**
1. Add Prometheus metrics for Signal Adapter
   - Message throughput
   - Response latency
   - Error rates
   - Active sessions
2. Create Grafana dashboards
   - Real-time Signal activity
   - Usage trends
   - Model selection patterns
   - Rate limit violations
3. Implement health check endpoints
4. Add structured logging (JSON format)
5. Integrate with existing Langfuse analytics

**Week 3: Performance & Scaling**
1. Load testing (simulate 50+ concurrent users)
2. Optimize context retrieval (caching, indexing)
3. Implement connection pooling (Redis, HTTP)
4. Add horizontal scaling support
   - Stateless Signal Adapter design
   - Load balancer configuration (if needed)
5. Document scaling procedures

**Deliverables:**
- Database-backed configuration management
- Comprehensive monitoring and alerting
- Performance-optimized system
- Scaling documentation and runbooks

**Success Criteria:**
- Support for 50+ concurrent users
- Average response time < 5 seconds (p95)
- 99.5% uptime (excluding planned maintenance)
- Complete observability of system health

---

### Phase 4: Advanced Features & Production Hardening (3-4 weeks)

**Goals:**
- Add approval workflows and admin features
- Implement advanced privacy controls
- Production-ready deployment and documentation

**Tasks:**

**Week 1: Approval Workflows**
1. Design approval system for sensitive requests
2. Implement admin notification via Signal
3. Create approval command flow (`/approve <id>`, `/reject <id>`)
4. Add approval status tracking (DB or Redis)
5. Integrate with existing webhook system

**Week 2: Advanced Features**
1. Group messaging support
   - Multiple admins notified
   - Collaborative approval decisions
2. Multi-model queries
   - Run same prompt on multiple models
   - Compare responses
3. Scheduled messages / reminders
4. Message templates for common queries
5. Rich message formatting (code blocks, lists)

**Week 3: Privacy & Compliance**
1. Implement disappearing message support (ephemeral mode)
2. Add data retention policies
3. Create audit report generation
4. GDPR compliance features (data export, deletion)
5. Security penetration testing

**Week 4: Production Readiness**
1. Comprehensive disaster recovery plan
2. Backup and restore procedures
3. Blue-green deployment configuration
4. Production deployment guide
5. User training materials and video tutorials
6. Final security audit

**Deliverables:**
- Full-featured production system
- Comprehensive documentation (user, admin, developer)
- Disaster recovery and deployment procedures
- Training materials

**Success Criteria:**
- All planned features operational
- Security audit passed with no critical issues
- Complete documentation suite
- System ready for production deployment

---

## Deployment Considerations

### Infrastructure Requirements

**New Services:**
- Signal Bridge Service (signal-cli-rest-api + Signal Adapter)
- Redis (context storage and rate limiting)

**Resource Estimates (Per Service):**
- signal-cli-rest-api: 256MB RAM, 0.1 CPU cores
- Signal Adapter: 512MB RAM, 0.5 CPU cores (scales with concurrent users)
- Redis: 128MB RAM, 0.1 CPU cores

**Networking:**
- Inbound: HTTPS for webhook from Signal (public)
- Outbound: HTTPS to Signal servers (public)
- Internal: HTTP to Admin Service, Redis (private network)

### Docker Compose Updates

Add to `docker-compose.yml`:
```yaml
services:
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis-data:/data
    environment:
      - REDIS_PASSWORD=${REDIS_PASSWORD}
    command: redis-server --requirepass ${REDIS_PASSWORD}

  signal-cli-rest-api:
    image: bbernhard/signal-cli-rest-api:latest
    ports:
      - "8080:8080"
    volumes:
      - signal-data:/home/.local/share/signal-cli
    environment:
      - MODE=json-rpc
    depends_on:
      - redis

  signal-adapter:
    build: ./signal-adapter
    ports:
      - "7000:7000"
    environment:
      - SIGNAL_CLI_REST_API_URL=http://signal-cli-rest-api:8080
      - SIGNAL_PHONE_NUMBER=${SIGNAL_PHONE_NUMBER}
      - REDIS_HOST=redis
      - REDIS_PORT=6379
      - REDIS_PASSWORD=${REDIS_PASSWORD}
      - ADMIN_SERVICE_URL=http://admin-service:8000
      - ADMIN_SERVICE_API_KEY=${ADMIN_SERVICE_API_KEY}
    depends_on:
      - redis
      - signal-cli-rest-api
      - admin-service

volumes:
  redis-data:
  signal-data:
```

### Initial Setup Procedure

1. Register Signal account (one-time):
   ```bash
   # Start signal-cli-rest-api container
   docker-compose up -d signal-cli-rest-api

   # Register phone number
   curl -X POST "http://localhost:8080/v1/register/${SIGNAL_PHONE_NUMBER}"

   # Verify with code received via SMS
   curl -X POST "http://localhost:8080/v1/register/${SIGNAL_PHONE_NUMBER}/verify" \
     -d '{"code": "SMS_CODE"}'
   ```

2. Configure environment variables in `.env`
3. Update `organization_config.py` with whitelisted phone numbers
4. Start all services: `docker-compose up -d`
5. Test with whitelisted phone number

## Success Metrics

### Phase 1 (PoC)
- ✅ 10+ test users successfully onboarded
- ✅ 95%+ message delivery rate
- ✅ < 10 second average response time
- ✅ Zero critical security issues

### Phase 2 (Enhanced)
- ✅ 20+ concurrent users supported
- ✅ < 7 second average response time
- ✅ All commands functional and tested
- ✅ API key authentication operational

### Phase 3 (Scale)
- ✅ 50+ concurrent users supported
- ✅ < 5 second average response time (p95)
- ✅ 99.5% uptime over 30-day period
- ✅ Complete monitoring dashboards operational

### Phase 4 (Production)
- ✅ All planned features delivered
- ✅ Security audit passed
- ✅ Documentation complete (user, admin, developer)
- ✅ Training materials available
- ✅ Disaster recovery tested

## Future Enhancements (Beyond Phase 4)

1. **Multi-Language Support**
   - Localized help and error messages
   - Support for non-English LLM prompts

2. **Voice Message Support**
   - Transcribe voice messages to text
   - Send LLM responses as voice (TTS)

3. **Image/Document Processing**
   - Support for image attachments (vision models)
   - PDF document analysis

4. **Integration with Other Messaging Platforms**
   - WhatsApp (similar architecture)
   - Telegram
   - SMS fallback

5. **Advanced Analytics**
   - User engagement metrics
   - Model performance comparisons
   - Cost optimization recommendations

6. **Custom Model Fine-Tuning**
   - Per-user personalization
   - Context learning from conversation history

## Conclusion

The Signal Chat Interface extension is highly feasible and aligns well with Enclave AI's privacy-focused architecture. By leveraging Signal's end-to-end encryption and the existing microservices foundation, we can deliver a secure, user-friendly mobile experience with minimal architectural disruption.

The phased implementation plan allows for incremental delivery of value while managing technical risk. Phase 1 delivers a working proof of concept in 2-3 weeks, with each subsequent phase adding production-ready features and scalability.

The estimated total implementation time is 9-13 weeks for a fully-featured, production-ready system. However, Phase 1 alone provides significant value and can serve as a foundation for iterative enhancement based on user feedback.

## Appendix

### A. Signal CLI Resources
- [signal-cli GitHub](https://github.com/AsamK/signal-cli)
- [signal-cli-rest-api GitHub](https://github.com/bbernhard/signal-cli-rest-api)
- [Signal API Documentation](https://signal.org/docs/)

### B. Security Best Practices
- OWASP Mobile Security Guidelines
- Signal Protocol Documentation
- FastAPI Security Best Practices

### C. Estimated Costs
- Infrastructure: ~$10-20/month (Redis, additional compute)
- Signal Phone Number: ~$5-10/month (VoIP provider)
- Development Time: 9-13 weeks (can be accelerated with multiple developers)

### D. Open Questions
1. Should we support group conversations or limit to 1-on-1?
2. What is the preferred authentication model (whitelist, key-based, or hybrid)?
3. Are there specific compliance requirements (HIPAA, GDPR, etc.)?
4. What is the expected user base size (10s, 100s, 1000s)?
5. Should the Signal number be shared across all users or dedicated per organization?

---

**Document Version:** 1.0
**Last Updated:** 2025-01-09
**Authors:** Enclave AI Team
**Status:** Proposal - Pending Approval
