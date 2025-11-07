# Enclave AI - Family LLM Chat System

A privacy-focused, self-hosted AI chat system designed for families. Give your children safe access to AI while maintaining complete parental oversight and control.

## 🎯 What is This?

Enclave AI is a complete solution for families who want to:

- 🛡️ **Provide safe AI access to children** with parental monitoring of all conversations
- 🔒 **Maximize privacy** by running models locally (90% of queries never leave your network)
- 💰 **Control costs** through smart routing between free local models and paid cloud APIs
- 👨‍👩‍👧‍👦 **Manage family members** with different permission levels and budgets
- 📊 **Track everything** - token usage, costs, conversation content, and privacy metrics

## ✨ Key Features

### Privacy-First Architecture
- **90% of requests stay local** on your Mac Studio via Ollama
- **Direct cloud APIs only** (OpenAI, Anthropic) - no third-party middlemen
- **Automatic sensitivity detection** - personal info stays local
- **Image privacy** - faces detected → local vision models only
- **Zero API keys exposed** to children - all managed server-side

### Multi-Modal Support
- 📷 **Image uploads** - homework photos, screenshots
- 🖼️ **Local vision models** (LLaVA) for private image analysis
- 📄 **PDF analysis** - read and discuss documents
- 🔄 **Smart routing** - simple images stay local, complex → cloud with consent

### Parental Controls
- ✅ Per-user model permissions (children can't access expensive models)
- ✅ Monthly budget limits with automatic enforcement
- ✅ Content filtering for children
- ✅ Complete conversation logging
- ✅ Privacy dashboard (see which queries went to cloud)
- ✅ Real-time alerts for budget/safety concerns

### Cost Optimization
- 🆓 **Free local models** handle 90% of requests (Llama 3.1, Mistral, Phi-3)
- 💵 **Cloud APIs** only for complex queries ($5-15/month typical family usage)
- 📉 **Request caching** reduces redundant API calls
- 🎯 **Smart fallbacks** - try local first, cloud if needed

## 🏗️ Architecture

```
┌─────────────────┐
│  Family Users   │ (Web browser)
└────────┬────────┘
         │ HTTPS
         ▼
┌─────────────────┐
│   LibreChat     │ (Chat UI + Auth)
│   Frontend      │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Family Control  │ (~300 lines Python)
│   Service       │ • Privacy routing
│                 │ • Multi-modal control
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    LiteLLM      │ (Proxy + routing)
│     Proxy       │ • Budget enforcement
│                 │ • Cost tracking
└────┬────────┬───┘
     │        │
     ▼        ▼
┌─────────┐ ┌──────────┐
│ Ollama  │ │ OpenAI   │
│ (Local) │ │ Anthropic│
│ 90%     │ │ (Cloud)  │
│ FREE    │ │ 10%      │
└─────────┘ └──────────┘
```

## 🚀 Quick Start

### Prerequisites

- **Mac Studio** (or Mac with Apple Silicon) for local models
- **AWS EC2 instance** (t3.medium or larger) for hosting
- **Docker** and Docker Compose
- **Tailscale** account (free for personal use)
- **OpenAI API key** (optional, for cloud models)
- **Anthropic API key** (optional, for Claude)

### Installation Overview

**Detailed instructions in [UNIFIED_PLAN.md](./UNIFIED_PLAN.md)**

1. **Week 1: Cloud-Only System**
   - Set up AWS EC2 instance
   - Deploy LibreChat (chat UI)
   - Deploy LiteLLM (proxy)
   - Deploy Family Control Service (custom Python)
   - Deploy Langfuse (monitoring)
   - Configure user accounts
   - **Result**: Working chat with cloud models

2. **Week 2: Add Local Models**
   - Install Tailscale (AWS ↔ Mac Studio)
   - Install Ollama on Mac Studio
   - Download models (Llama 3.1, Mistral, LLaVA)
   - Configure privacy-aware routing
   - Test multi-modal features
   - **Result**: Hybrid system with 90% local routing

### One-Command Setup (Coming Soon)

```bash
# Clone repository
git clone https://github.com/yourusername/enclave-ai.git
cd enclave-ai

# Configure environment
cp .env.example .env
# Edit .env with your API keys and settings

# Deploy everything
docker-compose up -d

# Create family accounts
./scripts/create-user.sh parent@family.com parent
./scripts/create-user.sh child1@family.com child
```

## 📖 Documentation

- **[UNIFIED_PLAN.md](./UNIFIED_PLAN.md)** - Complete implementation guide
- **[DESIGN_DOC.md](./DESIGN_DOC.md)** - Detailed architecture documentation
- **[BUILD_PLAN.md](./BUILD_PLAN.md)** - Original build strategy
- **[PRIVACY_MULTIMODAL_ADDITIONS.md](./PRIVACY_MULTIMODAL_ADDITIONS.md)** - Code examples

## 💡 Tech Stack

### Frontend
- **LibreChat** - Production-ready chat UI with multi-user support

### Backend
- **LiteLLM** - Unified proxy for 100+ LLM providers
- **Family Control Service** - Custom FastAPI service (~300 lines)
- **PostgreSQL** - Usage logs and metadata
- **MongoDB** - Conversation storage

### Local Models (Mac Studio)
- **Ollama** - Local model server
- **Llama 3.1** (70B, 8B) - Text generation
- **Mistral 7B** - Efficient text model
- **Phi-3** - Fast, lightweight
- **LLaVA** - Vision model for images

### Cloud Models (Direct APIs)
- **OpenAI** - GPT-4, GPT-3.5, GPT-4V
- **Anthropic** - Claude 3 (Opus, Sonnet, Haiku)

### Observability
- **Langfuse** - LLM tracing and analytics
- **Tailscale** - Secure networking (AWS ↔ Mac Studio)

## 🔒 Privacy Model

### Data Flow: Text Queries

**Sensitive content (personal info, health, financial):**
```
User → LibreChat → Family Service → Ollama (Mac Studio)
                                   ✅ NEVER leaves your network
```

**Simple questions (homework, creative writing):**
```
User → LibreChat → Family Service → Ollama (Mac Studio)
                                   ✅ Local, free, private
```

**Complex reasoning (advanced math, specialized knowledge):**
```
User → LibreChat → Family Service → LiteLLM → OpenAI/Anthropic
                                              ⚠️ Cloud (1 third party)
```

### Data Flow: Images

**Images with faces or personal info:**
```
User uploads image → Auto-detected → LLaVA (Mac Studio)
                                    ✅ NEVER leaves your network
                                    ✅ Parent notified
```

**Generic images (homework problems):**
```
User uploads image → LLaVA first → If unclear → Ask parent → GPT-4V (cloud)
                                                             ⚠️ With consent
```

## 💰 Cost Breakdown

### Infrastructure (Monthly)
- AWS EC2 (t3.medium): ~$30
- Tailscale: $0 (free tier)
- **Total**: ~$30/month

### Mac Studio (One-Time)
- Hardware: $2,000-$4,000
- Electricity: ~$5-10/month
- **ROI**: 18-24 months

### API Costs (Variable)
**Typical family (4 people, 10,000 requests/month):**

Without local models (100% cloud):
- $30-50/month

With local models (90% local, 10% cloud):
- $5-15/month
- **Savings**: ~$300-400/year

## 👨‍👩‍👧‍👦 Example Family Configuration

```python
FAMILY_CONFIG = {
    "parent@family.com": {
        "privacy_mode": "flexible",      # Use best model
        "cloud_allowed": True,
        "vision_mode": "cloud_allowed",
        "monthly_budget": 50.00
    },
    "teenager@family.com": {
        "privacy_mode": "balanced",      # Local first, cloud OK
        "cloud_allowed": True,
        "require_consent": True,         # Ask before cloud
        "vision_mode": "local_first_cloud_fallback",
        "monthly_budget": 10.00
    },
    "child@family.com": {
        "privacy_mode": "strict",        # Local only
        "cloud_allowed": False,
        "vision_mode": "local_only",
        "monthly_budget": 5.00
    }
}
```

## 🎛️ Model Presets for Children

Kids see friendly names instead of technical model names:

- 🏃 **Quick Chat (Private)** → `ollama/phi3:mini` (local)
- 📚 **Homework Helper (Private)** → `ollama/llama3.1:8b` (local)
- 🧠 **Deep Thinking (Private)** → `ollama/llama3.1:70b` (local)
- 🖼️ **Image Helper (Private)** → `ollama/llava:13b` (local vision)
- ✍️ **Creative Writing** → `claude-3-sonnet` (cloud)
- 🧮 **Math Tutor** → `gpt-4` (cloud)
- 📄 **PDF Analyzer** → `claude-3-sonnet` (cloud)

## 📊 Parent Dashboard

Real-time visibility into:

- 📈 **Privacy Score** - "Child1: 95% private (190/200 requests local)"
- 💵 **Budget Tracking** - "$3.50 / $5.00 used this month"
- 🚨 **Cloud Alerts** - Notified when child's data goes to cloud
- 🖼️ **Image Logs** - Which images were analyzed, where (local/cloud)
- 🔍 **Conversation Review** - Read all child conversations
- ⚠️ **Safety Alerts** - Content filter triggers, sensitive data detected

## 🛡️ Security Features

- ✅ **No API keys exposed** to children
- ✅ **Encrypted communication** (Tailscale VPN, HTTPS)
- ✅ **No port forwarding** required (Mac Studio stays private)
- ✅ **Budget hard limits** (prevents overspending)
- ✅ **Content filtering** for age-appropriate responses
- ✅ **Session management** and authentication
- ✅ **Complete audit logs** for compliance/review

## 🤝 Contributing

This is currently a personal family project, but feedback and suggestions are welcome!

- 🐛 **Report bugs** via GitHub Issues
- 💡 **Suggest features** via GitHub Discussions
- 📖 **Improve docs** via Pull Requests

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This system is designed for family use with appropriate parental oversight. Parents are responsible for:

- Monitoring children's AI usage
- Reviewing conversation logs regularly
- Setting appropriate content filters
- Educating children about AI limitations
- Ensuring compliance with applicable laws (COPPA, GDPR, etc.)

AI models can make mistakes. Always verify important information from authoritative sources.

## 🙏 Acknowledgments

Built with amazing open-source tools:

- [LibreChat](https://github.com/danny-avila/LibreChat) - Chat UI
- [LiteLLM](https://github.com/BerriAI/litellm) - LLM proxy
- [Ollama](https://github.com/ollama/ollama) - Local model server
- [Langfuse](https://github.com/langfuse/langfuse) - LLM observability
- [Tailscale](https://tailscale.com) - Secure networking
