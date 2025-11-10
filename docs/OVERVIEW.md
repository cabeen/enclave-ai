# Enclave AI - Signal Edition

**Privacy-first AI assistant accessible through Signal messaging**

Enclave AI Signal Edition is a self-hosted AI system that lets you interact with powerful language models through Signal, the encrypted messaging app. Your conversations stay private, your data stays yours, and you control exactly which AI models process your requests.

---

## What Is This?

A Signal bot that gives you access to AI language models while maintaining complete privacy and control:

- 📱 **Chat via Signal** - Use the messaging app you already trust
- 🔒 **Privacy-first** - 90% of requests stay on your hardware, zero data mining
- 🎛️ **Full control** - Choose between local models (free, 100% private) or cloud APIs (powerful, still controlled by you)
- 📊 **Complete visibility** - Track all usage, costs, and what data goes where
- 👥 **Multi-user** - Share with family, team, or organization with role-based controls
- 💰 **Cost-effective** - Free local models for most tasks, cloud only when needed

---

## Who Is This For?

### Privacy-Conscious Individuals
- **Entrepreneurs** - Discuss business ideas without data leakage
- **Writers & Creatives** - Develop IP without sharing with big tech
- **Professionals** - Handle confidential client information safely
- **Families** - Give kids AI access with parental oversight

### Organizations
- **Law Firms** - Maintain attorney-client privilege
- **Financial Advisors** - Analyze sensitive financial data
- **Healthcare** - Discuss patient information (HIPAA considerations)
- **Engineering Teams** - Code assistance without IP exposure

### Use Cases
- ✅ Quick questions on-the-go via Signal
- ✅ Brainstorming without your ideas being used for AI training
- ✅ Document analysis where files stay on your infrastructure
- ✅ Code help without exposing proprietary algorithms
- ✅ Research assistance with complete data ownership

---

## How It Works

```
You send Signal message
    ↓
Your self-hosted Enclave AI instance
    ↓
AI model processes request (local or cloud, your choice)
    ↓
Response sent back via Signal
```

### Privacy Tiers

**🏠 First-Party (On Your Hardware) - 90% of requests**
- Models run on your Mac, server, or workstation
- ZERO data leaves your network
- Completely free (just electricity)
- Perfect for: PII, IP, confidential information

**☁️ Second-Party (In Your Cloud Account) - 5% of requests**
- AWS Bedrock, Azure OpenAI in YOUR cloud tenant
- Data never shared with AI vendor
- You control encryption, logs, residency
- Perfect for: Complex tasks needing best models with data control

**🌐 Third-Party (Direct to AI Providers) - 5% of requests**
- OpenAI, Anthropic, Google direct APIs
- Most powerful, latest models
- Enterprise agreements: not used for training
- Perfect for: Non-sensitive tasks, cutting-edge features

---

## Key Features

### Signal Interface
- Send messages to your Signal bot number
- Multi-turn conversations with context
- Switch models via commands (`/model llama3.1:70b`)
- Check usage and status (`/usage`, `/status`)
- Clear context when needed (`/clear`)

### Privacy & Control
- Phone number whitelist (only approved users can access)
- Per-user privacy modes (strict/balanced/flexible)
- Automatic sensitivity detection (PII stays local)
- Complete audit trail of all interactions
- Rate limiting to prevent abuse

### AI Model Options

**Local Models (Free, 100% Private):**
- Llama 3.1 70B - Best open-source model, excellent for most tasks
- Llama 3.1 8B - Fast, good quality, low resource usage
- Mistral 7B - Efficient, great for quick questions
- Phi-3 Mini - Ultra-fast for simple queries

**Cloud Models (Paid, Privacy-Enhanced):**
- AWS Bedrock Claude 3.5 Sonnet - Best reasoning, in your AWS VPC
- Azure OpenAI GPT-4 - Latest OpenAI tech, in your Azure tenant
- Direct APIs - OpenAI, Anthropic when you need absolute latest

### Administrative Controls
- Role-based access (admin/standard/restricted)
- Monthly budget limits per user
- Model whitelists (control which models each user can access)
- Content filtering and safety rules
- Real-time usage tracking via Langfuse
- Webhook alerts for budget/compliance issues

---

## Quick Start

### Prerequisites
- Linux server or Mac with Docker (for hosting)
- Signal account (for the bot)
- Optional: AWS/Azure account for cloud models
- Optional: GPU for faster local models (not required)

### 5-Minute Setup

1. **Clone and configure**
   ```bash
   git clone https://github.com/yourusername/enclave-ai.git
   cd enclave-ai
   cp .env.example .env
   # Edit .env with your settings
   ```

2. **Start the system**
   ```bash
   docker-compose up -d
   ```

3. **Register Signal bot**
   ```bash
   ./scripts/register-signal.sh +1234567890
   ```

4. **Add your phone to whitelist**
   ```bash
   ./scripts/add-user.sh "your@email.com" "+1987654321"
   ```

5. **Send a message**
   - Open Signal on your phone
   - Message the bot number: "Hello"
   - Get a response from your AI!

See [IMPLEMENTATION.md](./IMPLEMENTATION.md) for detailed setup instructions.

---

## Architecture

### System Components

```
┌─────────────────────────────────────────────────┐
│  Signal App (Your Phone)                        │
│  - Send/receive messages                        │
│  - Encrypted end-to-end                         │
└─────────────────┬───────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────┐
│  Signal Bridge Service                          │
│  - signal-cli-rest-api (Signal protocol)        │
│  - Signal Adapter (command parsing, auth)       │
│  - Context Manager (conversation history)       │
└─────────────────┬───────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────┐
│  Admin Control Service                          │
│  - User authorization & privacy enforcement     │
│  - Model routing decisions                      │
│  - Content filtering                            │
└─────────────────┬───────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────┐
│  LiteLLM Proxy                                  │
│  - Unified interface to 100+ AI providers       │
│  - Cost tracking & budget enforcement           │
│  - Request/response normalization               │
└─────────┬───────────────────────┬───────────────┘
          │                       │
          ▼                       ▼
┌──────────────────┐   ┌──────────────────────────┐
│  Local Models    │   │  Cloud Models            │
│  (Ollama)        │   │  (Bedrock, OpenAI, etc.) │
│  - Llama 3.1     │   │  - Claude 3.5 Sonnet     │
│  - Mistral       │   │  - GPT-4                 │
│  - Phi-3         │   │  - And more...           │
└──────────────────┘   └──────────────────────────┘
```

### Key Design Principles
- **Separation of concerns** - Signal, admin, and LLM layers are independent
- **Privacy by default** - Local models preferred, cloud is opt-in per request
- **User control** - Every user configures their own privacy/model preferences
- **Observability** - All requests logged for audit and cost tracking
- **Modularity** - Easy to add new models, providers, or interfaces

See [ARCHITECTURE.md](./ARCHITECTURE.md) for detailed technical design.

---

## Usage Examples

### Basic Conversation
```
You: What's the capital of France?
Bot: The capital of France is Paris.

You: What's the population?
Bot: [Uses context] Paris has approximately 2.1 million residents...
```

### Switching Models
```
You: /models
Bot: Available models:
     • llama3.1:70b (local, free)
     • llama3.1:8b (local, free, fast)
     • claude-3-sonnet (cloud, $$)
     • gpt-4 (cloud, $$$)

You: /model llama3.1:70b
Bot: Switched to llama3.1:70b. This model runs locally on your hardware.

You: Explain quantum computing
Bot: [Detailed response using Llama 3.1 70B]
```

### Checking Usage
```
You: /usage
Bot: Your usage this month:
     • Messages: 145/200 (daily limit)
     • Cost: $2.34/$50.00 (monthly budget)
     • Local: 92% | Cloud: 8%
     • Privacy score: 🟢 96% private
```

### Commands Reference
- `/help` - Show available commands
- `/models` - List available models
- `/model <name>` - Switch to specific model
- `/usage` - Show your usage statistics
- `/status` - Current model and session info
- `/clear` - Clear conversation context
- `/new` - Start new conversation

---

## Cost Breakdown

### Infrastructure (Monthly)
- **Local server** - $0 (use existing hardware) or $30-60 (VPS)
- **Signal number** - $0 (use personal) or $5-10 (VoIP number)
- **Total base cost:** $0-70/month

### Local Hardware (One-Time)
- **Mac Studio** - $2,000-4,000 (recommended for families/small teams)
- **Linux workstation with GPU** - $1,500-3,000 (good performance)
- **Used server** - $500-1,500 (budget option)
- **ROI:** 12-24 months vs. cloud-only AI costs

### AI Model Costs (Variable)

**With local models (90% local, 10% cloud):**
- 1 person: $5-15/month
- Small team (5 people): $20-50/month
- **Savings vs. ChatGPT Plus:** ~$15/user/month

**Cloud-only (no local models):**
- 1 person: $20-50/month
- Small team (5 people): $100-250/month

### Example: Family of 4
- **Hardware:** Mac Studio ($2,500 one-time)
- **Hosting:** $0 (run on home network)
- **Cloud AI usage:** $10-20/month (10% cloud spillover)
- **Total first year:** ~$2,700 ($225/month)
- **Year 2+:** $10-20/month
- **vs. ChatGPT Plus for family:** $80/month ($960/year)
- **Break-even:** ~3 years, then massive savings

---

## Security & Privacy

### Data Handling
- **Phone numbers:** Hashed with salt, never stored in plain text
- **Messages:** Local models = never leaves your network
- **Cloud models:** Sent to provider in your cloud account only
- **Logs:** Stored locally, encrypted, you control retention
- **No training:** Your data NEVER used to train AI models

### Authentication
- **Phase 1:** Phone number whitelist (simple, secure enough for most)
- **Phase 2:** API key-based (higher security, key rotation)
- **Phase 3:** Hybrid (whitelist + keys for maximum security)

### Compliance Ready
- **GDPR:** Full data export, deletion, and portability
- **HIPAA:** Local models for PHI, cloud only in your BAA-covered accounts
- **Attorney-Client Privilege:** 100% local processing option
- **SOC 2:** Access controls, encryption, audit logs

---

## Roadmap

### Phase 1: MVP (Weeks 1-4) ✅
- [x] Signal bot basic functionality
- [x] Phone whitelist authentication
- [x] Integration with local Ollama models
- [x] Basic commands (/help, /models, /clear)
- [x] Admin control service integration
- [x] Langfuse logging

### Phase 2: Production Features (Weeks 5-8)
- [ ] API key authentication
- [ ] Advanced commands (/usage, /status)
- [ ] Model switching via Signal
- [ ] Rate limiting and quotas
- [ ] Improved context management
- [ ] Multi-user testing

### Phase 3: Scale & Polish (Weeks 9-12)
- [ ] PostgreSQL-backed user config
- [ ] Admin dashboard for user management
- [ ] Prometheus/Grafana monitoring
- [ ] Approval workflows
- [ ] Group messaging support
- [ ] Documentation and training materials

### Future Enhancements
- [ ] Voice message support (speech-to-text)
- [ ] Image analysis (send photos, get analysis)
- [ ] Document processing (PDF, Word)
- [ ] Multi-language support
- [ ] Custom model fine-tuning per user
- [ ] Integration with other messaging platforms (Telegram, WhatsApp)

---

## Support & Community

- **Documentation:** [docs/](./docs/)
- **Issues:** [GitHub Issues](https://github.com/yourusername/enclave-ai/issues)
- **Discussions:** [GitHub Discussions](https://github.com/yourusername/enclave-ai/discussions)
- **Email:** support@enclave.ai

---

## License

MIT License - see [LICENSE](../LICENSE) for details.

---

## Acknowledgments

Built with excellent open-source tools:
- [signal-cli](https://github.com/AsamK/signal-cli) - Signal protocol implementation
- [LiteLLM](https://github.com/BerriAI/litellm) - Unified LLM API proxy
- [Ollama](https://github.com/ollama/ollama) - Local model server
- [Langfuse](https://github.com/langfuse/langfuse) - LLM observability
- [FastAPI](https://github.com/tiangolo/fastapi) - Python web framework
