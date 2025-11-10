<p align="center">
  <img src="media/logo-alpha.png" alt="Enclave AI Logo" width="300"/>
</p>

# Enclave AI

**The AI chat platform built for those who value control over privacy, data ownership, and observability**

A self-hosted system that gives organizations powerful AI capabilities while maintaining complete control over how their data is shared with providers, how you can use your context data, how your organization is utilizing AI, and what impact it is making on your work.

---

## What Is This?

A self-hosted AI system that lets you interact with language models (like Llama, GPT-4, Claude) through Signal, the encrypted messaging app you already use and trust.

**Key Features:**
- 📱 Chat via Signal - no new apps to learn
- 🔒 90% of requests stay on your hardware (100% private)
- 🎛️ You choose which models to use (local free models or cloud APIs)
- 📊 Complete visibility into usage and costs
- 👥 Multi-user support with per-user permissions
- 💰 Cost-effective (free local models for most tasks)

---

## Quick Links

- **[📘 Full Documentation](./docs/README.md)** - Overview, features, use cases
- **[🏗️ Architecture](./docs/ARCHITECTURE.md)** - Technical design and data flows
- **[⚙️ Implementation Guide](./docs/IMPLEMENTATION.md)** - Step-by-step setup instructions

---

## Quick Start

```bash
# 1. Clone repository
git clone https://github.com/yourusername/enclave-ai.git
cd enclave-ai

# 2. Copy and configure environment
cp .env.example .env
# Edit .env with your settings

# 3. Start services
docker-compose up -d

# 4. Register Signal bot (interactive)
./scripts/register-signal.sh +1234567890

# 5. Send a message via Signal
# Message your bot number and get a response!
```

**Full setup takes ~30 minutes.** See [Implementation Guide](./docs/IMPLEMENTATION.md) for details.

---

## How It Works

```
You send Signal message: "What's the capital of France?"
    ↓
Your self-hosted Enclave AI server
    ↓
AI model (running on your hardware or in your cloud)
    ↓
Response via Signal: "The capital of France is Paris."
```

**Privacy levels:**
- 🏠 **Local models (90% of requests):** Data never leaves your network - FREE
- ☁️ **Your cloud (5%):** AWS Bedrock or Azure OpenAI in YOUR account - $$
- 🌐 **Direct APIs (5%):** OpenAI/Anthropic for latest features - $$$

---

## Who Is This For?

**Privacy-Conscious Individuals:**
- Entrepreneurs protecting business ideas
- Writers developing IP without data mining
- Professionals handling confidential information
- Families wanting AI with parental oversight

**Organizations:**
- Law firms (attorney-client privilege)
- Financial advisors (sensitive data)
- Engineering teams (code without IP leakage)
- Healthcare (HIPAA considerations)

---

## Example Usage

```
You: What's a good recipe for chocolate chip cookies?
Bot: [Response using local Llama model - free, private]

You: /models
Bot: Available models:
     • llama3.1:70b (local, free) ✓ current
     • llama3.1:8b (local, free, faster)
     • claude-3-sonnet (cloud, $$)

You: /usage
Bot: Your usage this month:
     • Messages: 145/200
     • Cost: $2.34/$50.00
     • Privacy: 🟢 96% local
```

---

## Architecture Overview

```
Signal App → Signal Servers → Your Server:
                              ├─ Signal Bridge (receives messages)
                              ├─ Admin Control (privacy enforcement)
                              ├─ LiteLLM (model routing)
                              └─ Models (Ollama/Bedrock/OpenAI)
```

See [Architecture docs](./docs/ARCHITECTURE.md) for detailed design.

---

## Requirements

**Hosting:**
- Linux server, Mac, or Windows with WSL2
- Minimum: 2 CPU cores, 8GB RAM, 50GB storage
- Recommended: 8 cores, 64GB RAM for 70B model

**Software:**
- Docker & Docker Compose
- Ollama (for local models)
- Signal phone number for bot

**Optional:**
- AWS/Azure account (for cloud models)
- GPU (for faster local inference)

---

## Documentation

📁 **[docs/](./docs/)**
- **[README.md](./docs/README.md)** - Comprehensive overview and features
- **[ARCHITECTURE.md](./docs/ARCHITECTURE.md)** - System design and components
- **[IMPLEMENTATION.md](./docs/IMPLEMENTATION.md)** - Setup and deployment guide

---

## Support

- **Issues:** [GitHub Issues](https://github.com/yourusername/enclave-ai/issues)
- **Discussions:** [GitHub Discussions](https://github.com/yourusername/enclave-ai/discussions)
- **Email:** support@enclave.ai

---

## License

MIT License - see [LICENSE](./LICENSE)

---

## Acknowledgments

Built with excellent open-source tools:
- [signal-cli](https://github.com/AsamK/signal-cli) - Signal protocol
- [LiteLLM](https://github.com/BerriAI/litellm) - LLM proxy
- [Ollama](https://github.com/ollama/ollama) - Local models
- [Langfuse](https://github.com/langfuse/langfuse) - Observability
- [FastAPI](https://github.com/tiangolo/fastapi) - Web framework

---

**Ready to get started?** → [Implementation Guide](./docs/IMPLEMENTATION.md)
