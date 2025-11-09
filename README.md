<p align="center">
  <img src="media/logo-black.png" alt="Enclave AI Logo" width="300"/>
</p>

# Enclave AI

**The AI chat platform built for those who value control over privacy, data ownership, and observability**

A self-hosted system that gives organizations powerful AI capabilities while maintaining complete control over how their data is shared with providers, how you can use your context data, how your organization is utilizing AI, and what impact it is making on your work.

## 🎯 What is This?

Enclave AI is a complete platform for organizations that want to:

- 🔒 **Maximize privacy** by running models locally or in your own cloud
- 🛡️ **Protect sensitive data** - PII, IP, attorney-client privilege, financial data stays on-premise
- 📦 **Own your data** - full access, export anytime, zero vendor lock-in
- 🚚 **Data portability** - import and export all conversations, analytics, and usage in standard formats
- 👥 **Manage teams** with role-based permissions and budgets within your organization
- 📊 **Track everything** - usage, costs, content, and privacy metrics
- 💰 **Control costs** through smart routing between free local models, second and third party cloud APIs

## 🏢 Who Is This For?

### High-Profile Individuals & Family Offices 💎
- **Entrepreneurs & Founders** - Protect deal flow, investment strategies, and business ideas
- **Public Figures and Celebrities** - Reduce your public risk profile and protect sensitive matters
- **Executive Assistance** - AI-powered productivity without exposing sensitive schedules and communications
- **Family Offices** - Manage wealth, investments, and family matters with complete privacy

### Creative Professionals & Studios 🎬
- **Writers & Screenwriters** - Develop scripts and stories without IP leakage
- **Production Companies** - Brainstorm concepts, analyze treatments, protect creative IP
- **Artists & Creators** - Creative assistance while maintaining ownership of ideas

### Companies & Startups 🏢
- **Engineering Teams** - Code assistance without IP leakage
- **Product Teams** - Strategy discussions and competitive analysis stay private
- **Research & Development** - Proprietary data and innovations stay on-premise

### Legal & Professional Services ⚖️
- **Law Firms** - Attorney-client privilege maintained, case data stays local
- **Consultants** - Client work and strategies protected from third-party exposure
- **Financial Advisors** - Investment analysis and client data remains confidential

### Education 🎓
- **Private Schools** - Student data protection with administrative oversight
- **Tutors & Educators** - Personalized learning without data collection
- **Families** - Safe AI access for children with parental controls

## ✨ Key Features

### Privacy-First Architecture
- **90% of requests stay local** on your hardware via Ollama
- **Privacy-enhanced cloud options** - AWS Bedrock, Azure OpenAI (data stays in your cloud)
- **Direct APIs** when needed (OpenAI, Anthropic) - no third-party middlemen
- **Automatic sensitivity detection** - personal/confidential data stays local
- **Image privacy** - faces detected → local vision models only
- **Zero API keys exposed** to users - all managed server-side

### Multi-Modal Support
- 📷 **Image uploads** - analyze screenshots, photos, diagrams
- 🖼️ **Local vision models** (LLaVA) for private image analysis
- 📄 **PDF analysis** - read and discuss documents locally or in cloud
- 🔄 **Smart routing** - simple content stays local, complex → cloud with rules

### Administrative Controls & Observability
- ✅ Per-user role-based permissions (admin, standard, restricted)
- ✅ Monthly budget limits with automatic enforcement
- ✅ Content filtering and safety rules
- ✅ Complete conversation logging and audit trails
- ✅ Privacy dashboard (see which queries went to cloud vs. local)
- ✅ Real-time alerts for budget/compliance concerns

### Data Ownership & Portability
- ✅ **Full conversation export** - JSON, CSV, or PDF format
- ✅ **Bulk data export** - download all user data anytime
- ✅ **API access** - programmatic access to your conversations
- ✅ **No vendor lock-in** - standard formats, take data anywhere
- ✅ **Archive & compliance** - export for legal/audit requirements
- ✅ **GDPR ready** - right to access, export, and deletion

### Cost Optimization
- 🆓 **Free local models** handle 90% of requests (Llama 3.1, Mistral, Phi-3)
- 💵 **Cloud APIs** only for complex queries ($20-100/month typical org)
- 📉 **Request caching** reduces redundant API calls
- 🎯 **Smart fallbacks** - try local first, cloud if needed

## 🏗️ Architecture

```
┌─────────────────┐
│   Team Users    │ (Web browser)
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
│ Admin Control   │ (~300 lines Python)
│   Service       │ • Privacy routing
│                 │ • Multi-modal control
│                 │ • Role enforcement
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│    LiteLLM      │ (Proxy + routing)
│     Proxy       │ • Budget enforcement
│                 │ • Cost tracking
└────┬────────────┴───┬─────────────────┐
     │                │                 │
     ▼                ▼                 ▼
┌──────────────┐ ┌───────────────┐ ┌────────────────┐
│ First-party  │ │ Second-party  │ │ Third-party    │ 
│ (On-premise) │ │ (Provisioned) │ │ (AI Providers) │ 
│              │ │               │ │                │ 
│ 90%          │ │ 5%            │ │ 2%             │ 
│ FREE         │ │ $$            │ │ $$             │ 
└──────────────┘ └───────────────┘ └────────────────┘ 
 Premium          Enhanced          Standard
  ⭐⭐⭐           ⭐⭐                ⭐
```

## 🔒 Data Sharing Model

### First-Party AI (On Your Hardware) ⭐⭐⭐
**Zero data sharing** - Everything stays on your infrastructure

- **Route**: Ollama on your hardware
- **Who sees your data**: Only you
- **Privacy**: Perfect - ZERO data leaves your network
- **Use for**: PII, IP, attorney-client privilege, trade secrets, financial data
- **Cost**: Free (hardware + electricity)
- **Quality**: Excellent for most tasks, great for sensitive work

**How it works:**
- Models run on your Mac Studio, workstation, or server
- 100% local processing - no internet connection required for inference
- Complete control over model selection and updates
- Perfect for GDPR, attorney-client privilege, financial data

### Second-Party AI (In Your Cloud Account) ⭐⭐
**Controlled sharing** - Runs in your cloud, AI vendor can't access your data

- **Route**: AWS Bedrock, Azure OpenAI, Google Vertex AI
- **Who sees your data**: Only you (not the AI vendor)
- **Privacy**: Data stays in YOUR cloud account, not shared with AI companies
- **Use for**: Complex tasks needing best models, with data residency control
- **Cost**: Moderate (your cloud costs + model fees)
- **Quality**: Best available models (GPT-4, Claude 3)

**How it works:**

**AWS Bedrock:**
- Claude models from Anthropic run in your AWS VPC
- Data never goes to Anthropic, stays in your AWS account
- Your VPC, your encryption keys, your audit logs
- Anthropic cannot access your conversations or data

**Azure OpenAI:**
- GPT-4, GPT-3.5 run in your Azure tenant
- Data stays in your Azure subscription
- Microsoft privacy commitments, no training on your data
- OpenAI cannot access your data

**Google Vertex AI:**
- PaLM, Gemini models in your Google Cloud project
- Data stays in your GCP environment
- Enterprise privacy guarantees
- Google AI doesn't train on your data

### Third-Party AI (Direct to Providers) ⭐
**Standard sharing** - AI vendor processes your requests

- **Route**: Direct to OpenAI, Anthropic APIs
- **Who sees your data**: The AI vendor (e.g., OpenAI, Anthropic)
- **Privacy**: Data goes to provider (but NOT used for training with Enterprise APIs)
- **Use for**: Non-sensitive tasks, latest features
- **Cost**: Standard API pricing
- **Quality**: Latest models, fastest updates

**How it works:**
- Your data is sent to AI provider's infrastructure
- Processed by their models in their data centers
- Enterprise API agreements: data not used for model training
- Suitable for non-sensitive workloads where you trust the provider

## 🚀 Quick Start

### Prerequisites

- **Local server** (Mac Studio, Linux workstation, or GPU server) for local models
- **Cloud hosting** (AWS, Azure, GCP, or any VPS) for platform
- **Docker** and Docker Compose
- **Tailscale** account (free for small teams)
- **Optional**: Cloud AI API keys (Bedrock, Azure OpenAI, or direct APIs)

### Installation Overview

**Detailed instructions in [IMPLEMENTATION_GUIDE.md](./docs/IMPLEMENTATION_GUIDE.md)**

1. **Week 1: Cloud-Only System**
   - Set up cloud instance (AWS EC2, Azure VM, etc.)
   - Deploy LibreChat (chat UI)
   - Deploy LiteLLM (proxy)
   - Deploy Admin Control Service (custom Python)
   - Deploy Langfuse (monitoring)
   - Configure user accounts and roles
   - **Result**: Working chat with cloud models

2. **Week 2: Add Local Models**
   - Install Tailscale (cloud ↔ local server)
   - Install Ollama on local server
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

# Create admin account
./scripts/create-user.sh admin@org.com admin

# Create team members
./scripts/create-user.sh member@org.com standard
```

## 📖 Documentation

- **[IMPLEMENTATION_GUIDE.md](./docs/IMPLEMENTATION_GUIDE.md)** - Complete technical implementation guide
- **[BUSINESS_MODEL_EVALUATION.md](./docs/BUSINESS_MODEL_EVALUATION.md)** - Market analysis and business strategy
- **[PRIVACY_MULTIMODAL_ADDITIONS.md](./docs/PRIVACY_MULTIMODAL_ADDITIONS.md)** - Code examples for privacy, multi-modal, and data export

## 💡 Tech Stack

### Frontend
- **LibreChat** - Production-ready chat UI with multi-user support

### Backend
- **LiteLLM** - Unified proxy for 100+ LLM providers
- **Admin Control Service** - Custom FastAPI service (~300 lines)
- **PostgreSQL** - Usage logs and metadata
- **MongoDB** - Conversation storage

### Local Models (Your Hardware)
- **Ollama** - Local model server
- **Llama 3.1** (70B, 8B) - Text generation
- **Mistral 7B** - Efficient text model
- **Phi-3** - Fast, lightweight
- **LLaVA** - Vision model for images

### Cloud Models

**Privacy-Enhanced (Data in YOUR cloud):**
- **AWS Bedrock** - Claude, Llama (data in your AWS VPC)
- **Azure OpenAI** - GPT-4, GPT-3.5 (data in your Azure tenant)
- **Google Vertex AI** - Gemini, PaLM (data in your GCP project)

**Direct APIs (Data with vendor):**
- **OpenAI** - GPT-4, GPT-3.5, GPT-4V
- **Anthropic** - Claude 3 (Opus, Sonnet, Haiku)

### Observability
- **Langfuse** - LLM tracing and analytics
- **Tailscale** - Secure networking (cloud ↔ local)

## 🎯 Example Configurations

### Investment Firm (Financial Privacy)

```python
ORGANIZATION_CONFIG = {
    "partner@investmentfirm.com": {
        "role": "admin",
        "privacy_mode": "strict",        # All deal flow local only
        "cloud_allowed": False,          # Financial data stays private
        "vision_mode": "local_only",
        "can_review_all_users": True,
        "monthly_budget": 0.00           # Local only = free
    },
    "analyst@investmentfirm.com": {
        "role": "standard",
        "privacy_mode": "strict",
        "cloud_allowed": False,
        "vision_mode": "local_only",
        "allowed_models": ["ollama/llama3.1:70b", "ollama/llava:13b"],
        "monthly_budget": 0.00
    }
}
```

### Software Company (IP Protection)

```python
ORGANIZATION_CONFIG = {
    "cto@company.com": {
        "role": "admin",
        "privacy_mode": "balanced",
        "cloud_allowed": True,
        "cloud_tier": "bedrock",         # Use AWS Bedrock for privacy
        "monthly_budget": 200.00
    },
    "engineer@company.com": {
        "role": "standard",
        "privacy_mode": "strict",        # Code stays local
        "cloud_allowed": False,          # No IP leakage
        "allowed_models": ["ollama/llama3.1:70b"],  # Good for code
        "monthly_budget": 0.00
    },
    "support@company.com": {
        "role": "standard",
        "privacy_mode": "balanced",
        "cloud_allowed": True,
        "cloud_tier": "bedrock",         # Customer data in our AWS
        "monthly_budget": 50.00
    }
}
```

### Law Firm (Attorney-Client Privilege)

```python
ORGANIZATION_CONFIG = {
    "partner@lawfirm.com": {
        "role": "admin",
        "privacy_mode": "strict",
        "cloud_allowed": False,          # Privilege requires local
        "can_review_all_users": True,
        "monthly_budget": 0.00
    },
    "associate@lawfirm.com": {
        "role": "standard",
        "privacy_mode": "strict",
        "cloud_allowed": False,
        "allowed_models": ["ollama/llama3.1:70b"],
        "content_review_required": True, # Partner reviews usage
        "monthly_budget": 0.00
    }
}
```

### Family (Parental Controls)

```python
ORGANIZATION_CONFIG = {
    "parent@family.com": {
        "role": "admin",
        "privacy_mode": "flexible",
        "cloud_allowed": True,
        "can_review_all_users": True,
        "monthly_budget": 50.00
    },
    "child@family.com": {
        "role": "restricted",
        "privacy_mode": "strict",        # Child data stays local
        "cloud_allowed": False,
        "content_filter": True,
        "monthly_budget": 5.00
    }
}
```

## 💰 Cost Breakdown

### Infrastructure (Monthly)
- Cloud instance (AWS t3.medium, Azure B2s): ~$30-60
- Local server electricity: ~$5-10
- Tailscale: $0 (free for up to 100 devices)
- **Total**: ~$35-70/month

### Local Hardware (One-Time)
- **Mac Studio**: $2,000-$4,000
- **Linux workstation with GPU**: $1,500-$3,000
- **Used server**: $500-$1,500
- **ROI**: 12-24 months depending on cloud usage avoided

### API Costs (Variable)

**Small team (5 people, 10,000 requests/month):**

Without local models (100% cloud):
- Direct APIs: $50-100/month
- Privacy-enhanced (Bedrock/Azure): $60-120/month

With local models (90% local, 10% cloud):
- Direct APIs: $5-15/month
- Privacy-enhanced: $10-20/month
- **Savings**: ~$500-1,000/year

**Enterprise team (50 people, 100,000 requests/month):**

Without local models:
- $500-1,000/month

With local models (90% local):
- $50-150/month
- **Savings**: ~$5,000-10,000/year

## 📊 Admin Dashboard

Real-time visibility into:

- 📈 **Privacy Score** - "Engineering: 97% private (9,700/10,000 requests local)"
- 💵 **Budget Tracking** - By user, department, or organization
- 🚨 **Cloud Alerts** - When sensitive data routes to cloud
- 🖼️ **Multi-Modal Logs** - Which images/files were analyzed where
- 🔍 **Conversation Review** - Full audit trail with search
- ⚠️ **Compliance Alerts** - Sensitive data detection, policy violations
- 📉 **Cost Analytics** - Trend analysis, budget forecasting
- 👥 **User Analytics** - Usage patterns, model preferences
- 📦 **Data Export** - One-click export of all conversations, logs, analytics

## 🛡️ Compliance & Security

### Data Privacy & Ownership
- ✅ **SOC 2** - Access controls, encryption, monitoring
- ✅ **GDPR** - Data residency, right to access/export/deletion
- ✅ **FERPA** - Student data protection (education)
- ✅ **Your data, your control** - Export everything, no lock-in

### Security Features
- ✅ **No API keys exposed** to end users
- ✅ **Encrypted communication** (Tailscale VPN, HTTPS)
- ✅ **Network isolation** (local server not exposed to internet)
- ✅ **Budget hard limits** (prevents runaway costs)
- ✅ **Content filtering** for policy enforcement
- ✅ **Session management** and MFA support
- ✅ **Complete audit logs** for compliance review
- ✅ **Role-based access control** (RBAC)

### Privacy Safeguards
- ✅ **Automatic sensitivity detection** (PII, financial data, secrets → local)
- ✅ **No metadata sent to cloud** providers
- ✅ **Image face detection** (personal photos → local only)
- ✅ **Configurable data residency** (which cloud, which region)
- ✅ **Request inspection** before routing to cloud

## 🎛️ Model Presets

Users see friendly names instead of technical model names:

**Local (Private):**
- 🏃 **Quick Chat** → `ollama/phi3:mini`
- 📚 **General Assistant** → `ollama/llama3.1:8b`
- 🧠 **Advanced Reasoning** → `ollama/llama3.1:70b`
- 🖼️ **Image Analysis** → `ollama/llava:13b`
- 💻 **Code Assistant** → `ollama/codellama:34b`

**Privacy-Enhanced Cloud:**
- ✍️ **Creative Writing** → `bedrock/claude-3-sonnet`
- 🧮 **Complex Analysis** → `azure/gpt-4`
- 📄 **Document Review** → `bedrock/claude-3-opus`

**Standard Cloud:**
- 🚀 **Latest GPT-4** → `openai/gpt-4`
- 🎨 **Image Generation** → `openai/dall-e-3`

## 🔄 Data Flow Examples

### Scenario 1: Sensitive Data (Financial)
```
Analyst discusses investment strategy
    ↓
Sensitivity detection: "portfolio", "deal flow" detected
    ↓
Automatically routes to: Ollama (local)
    ✅ NEVER leaves network
    ✅ Financial data protected
    ✅ Admin notified: "Sensitive data kept local"
```

### Scenario 2: Code Review (Company)
```
Engineer: "Review this proprietary code..."
    ↓
Sensitivity detection: "proprietary" detected
    ↓
Routes to: Ollama/CodeLlama (local)
    ✅ IP protected
    ✅ Free
    ✅ Privacy score maintained
```

### Scenario 3: Complex Analysis (Balanced)
```
User: "Analyze this quarterly report..."
    ↓
Sensitivity check: No PII/financial data detected
    ↓
Routes to: AWS Bedrock (Claude 3)
    ✅ Stays in your AWS VPC
    ✅ Best model quality
    ⚠️ Admin dashboard updated
```

### Scenario 4: Image with Face (Privacy)
```
User uploads photo
    ↓
Face detection: Human faces detected
    ↓
Automatically routes to: LLaVA (local vision)
    ✅ Personal photos stay private
    ✅ Admin notified
    ❌ Cloud vision blocked
```

## 🤝 Contributing

We welcome contributions from the community!

- 🐛 **Report bugs** via GitHub Issues
- 💡 **Suggest features** via GitHub Discussions
- 📖 **Improve docs** via Pull Requests
- 🔧 **Submit PRs** for bug fixes and features

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This system provides tools for managing AI access within organizations. Administrators are responsible for:

- Setting appropriate privacy and security policies
- Monitoring usage and reviewing logs regularly
- Ensuring compliance with applicable laws and regulations
- Training users on proper AI usage and limitations
- Verifying important AI-generated information from authoritative sources

AI models can make mistakes and should not be solely relied upon for critical decisions.

## 🙏 Acknowledgments

Built with amazing open-source tools:

- [LibreChat](https://github.com/danny-avila/LibreChat) - Chat UI
- [LiteLLM](https://github.com/BerriAI/litellm) - LLM proxy
- [Ollama](https://github.com/ollama/ollama) - Local model server
- [Langfuse](https://github.com/langfuse/langfuse) - LLM observability
- [Tailscale](https://tailscale.com) - Secure networking

## 📧 Contact

Questions? Email ryan@saturnatech.com

---
