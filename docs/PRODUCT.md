# Enclave AI - Product Document

## Vision

A private AI system for high-net-worth individuals and family offices who demand complete control over their data. ChatGPT-level capabilities, running on hardware they own, accessible from anywhere.

## Target Market

**Primary: High-Net-Worth Individuals & Family Offices**
- Privacy-conscious executives, entrepreneurs, investors
- Family offices managing sensitive information
- Individuals who already use Signal, VPNs, and encrypted services
- Willingness to pay: $500-2,000/month for managed service

**Use Cases:**
- Business strategy and ideation (without IP exposure)
- Legal document review and drafting
- Financial analysis and planning
- Personal matters they don't want in cloud provider logs
- Family coordination with varying access levels

## Product Overview

### The Pitch

> "Your private AI runs on a Mac Studio in your home. Your family and team each get their own accounts with private conversation history. Access via web from any device, or via Signal when mobile. Same powerful models as ChatGPT, but your data never leaves your property."

### Three-Layer Security Model

```
┌─────────────────────────────────────────────────────┐
│  OUTER: Network Layer (Tailscale)                   │
│  Only invited devices can reach the system          │
│                                                     │
│  ┌─────────────────────────────────────────────┐   │
│  │  MIDDLE: User Layer (Authentication)        │   │
│  │  Individual accounts, separate histories    │   │
│  │                                             │   │
│  │  ┌─────────────────────────────────────┐   │   │
│  │  │  INNER: Hardware Layer              │   │   │
│  │  │  Physical device in client's home   │   │   │
│  │  │  Encrypted disk, client controls    │   │   │
│  │  └─────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

| Layer | Protection |
|-------|------------|
| **Network** | Zero public internet exposure. Only invited devices on private tailnet. |
| **User** | Individual accounts with isolated conversation history. Role-based access. |
| **Hardware** | Data at rest on client-owned, encrypted hardware. Physical "kill switch." |

## Architecture

### Hardware

**Recommended: Mac Studio M2 Ultra (192GB RAM)**
- Runs Llama 3.1 70B locally with room to spare
- Silent operation (suitable for home office)
- macOS security features (FileVault, Secure Enclave)
- Price: ~$8,000

### Software Stack

```
Mac Studio
├── Ollama (local LLM inference)
│   └── Llama 3.1 70B, vision models, etc.
├── Docker Stack
│   ├── LibreChat (web interface, multi-user)
│   ├── LiteLLM (model routing, fallback to cloud)
│   ├── PostgreSQL (LibreChat users, conversations)
│   ├── MongoDB (LibreChat conversation storage)
│   ├── Redis (Signal sessions, ephemeral context)
│   ├── Signal Adapter (mobile interface)
│   └── Langfuse (unified observability)
└── Tailscale (secure network access)
```

### Web UI: LibreChat (Design Decision)

**Why LibreChat over Open WebUI:**

| Factor | LibreChat | Open WebUI |
|--------|-----------|------------|
| License | MIT (fully open) | Custom (branding restrictions) |
| White-label | ✅ Rebrand freely | ❌ Requires enterprise license |
| User limit | Unlimited | 50 users without license |
| LiteLLM integration | Native support | Native support |

Open WebUI changed licensing in April 2025 to require keeping their branding unless under 50 users or paying for enterprise. For a premium HNW service, this is unacceptable - clients expect custom branding, not third-party logos.

LibreChat is MIT-licensed with no plans to change, allowing full customization and white-labeling.

### Two-Channel Strategy

The system provides two distinct interfaces with intentionally different persistence models:

| Channel | Purpose | Persistence | Storage |
|---------|---------|-------------|---------|
| **Web (LibreChat)** | Research, documents, deep work | Permanent | MongoDB |
| **Signal** | Quick queries, sensitive topics, mobile | Ephemeral (24h) | Redis |

**Why separate persistence?**

1. **Privacy feature, not limitation** - Some queries shouldn't live forever. "Find divorce lawyers" or "what are symptoms of X" are better ephemeral.

2. **Matches mental models** - Signal already has disappearing messages. Users expect chat apps to be transient. Web apps feel more like documents.

3. **Architectural simplicity** - No complex sync between Redis ↔ MongoDB. Each platform manages its own state.

4. **Clear user expectations** - "Use Signal for quick private queries, web for work you want to keep."

**The pitch to clients:**
> "Signal is your private hotline to AI - quick questions that disappear after 24 hours. For research and documents you want to reference later, use the web interface."

**Configurability:** Signal TTL can be adjusted per-client (1 hour to 7 days) based on preference.

### Unified Observability

Despite separate conversation stores, all usage is tracked in Langfuse by user email:

```
Signal → LiteLLM → Langfuse (user: email)
Web    → LiteLLM → Langfuse (user: email)
```

This provides:
- Unified usage analytics across platforms
- Cost tracking per user
- Model usage patterns
- No conversation content leakage (Langfuse sees metadata, not full messages if configured)

### Access Methods

| Method | Use Case | Persistence | How |
|--------|----------|-------------|-----|
| **Web UI** | Research, documents, deep work | Permanent | Via Tailscale, any browser |
| **Signal** | Quick queries, sensitive topics | 24h ephemeral | Encrypted messaging app |
| **API** | Power users, integrations | N/A | Tailscale + API key |

## Features

### Core (MVP)
- [x] Multi-model chat (local + cloud fallback)
- [x] Image/vision support
- [x] Signal mobile interface (ephemeral)
- [x] Conversation history (per-model context)
- [x] Langfuse observability
- [ ] Web UI (LibreChat integration)
- [ ] Multi-user authentication (LibreChat)
- [ ] Tailscale networking
- [ ] Per-user conversation isolation

### Future
- [ ] Document processing (PDF, Word, Excel)
- [ ] Voice input/output
- [ ] Calendar/email integration
- [ ] Custom knowledge bases (RAG)
- [ ] Usage analytics dashboard
- [ ] Automated backups

## Service Tiers

### Tier 1: Enclave Home ($1,500/month)
- Mac Studio hardware (client purchases, ~$8K)
- Full software stack installation
- Up to 5 user accounts
- Signal + Web access
- Remote monitoring & support
- Monthly check-in call

### Tier 2: Enclave Family Office ($2,500/month)
- Everything in Tier 1
- Up to 20 user accounts
- Role-based permissions
- Priority support (4-hour response)
- Quarterly security review
- Custom model fine-tuning available

### Tier 3: Setup Only ($10,000 one-time)
- Hardware + software installation
- Training session
- 90 days of support
- Self-managed after

## Competitive Positioning

| | ChatGPT/Claude | Enclave AI |
|---|----------------|------------|
| **Data Privacy** | Provider sees all | Client-only |
| **Data Location** | Provider's cloud | Client's hardware |
| **Subpoena Risk** | Provider can comply | Nothing to subpoena |
| **Uptime Dependency** | Provider outages | Client controls |
| **Cost** | $20-200/month | $1,500+/month |
| **Target** | Mass market | Privacy-premium |

## Go-to-Market

### Phase 1: Validate (Month 1-2)
- 3-5 beta clients from personal network
- Refine installation process
- Gather testimonials
- Price sensitivity testing

### Phase 2: Launch (Month 3-4)
- Landing page with clear positioning
- Case study from beta client
- Referral program (HNW networks are tight)
- Target: 10 paying clients

### Phase 3: Scale (Month 5+)
- Partnership with family office consultants
- Wealth manager referral network
- Consider additional hardware options (Linux server, cloud-hybrid)
- Target: 30-50 clients

## Economics

| Clients | Monthly Revenue | Annual | Margin (est.) |
|---------|-----------------|--------|---------------|
| 10 | $17,500 | $210K | ~80% |
| 30 | $52,500 | $630K | ~85% |
| 50 | $87,500 | $1.05M | ~85% |

**Cost Structure:**
- Your time (primary cost)
- Tailscale business ($5/user/month)
- Cloud API fallback (pass-through)
- No office, no employees initially

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Hardware failure | Remote monitoring, spare parts, AppleCare |
| Support burden | Clear SLA, async-first, scheduled calls |
| Model quality vs cloud | Cloud fallback option, regular Ollama updates |
| Tailscale dependency | Standard WireGuard as backup |
| Client technical issues | White-glove onboarding, documentation |

## IP & Source Code Considerations

**Reality:** Software running on client hardware means clients have potential access to source code. A technical person could inspect Docker configurations and container contents.

**Why this isn't a significant risk:**

1. **The technology is commodity** - Core components (LibreChat, LiteLLM, Ollama) are already open source. Our integration adds value, not proprietary technology.

2. **Service is the moat, not code** - Clients pay for setup, support, updates, and expertise. They're paying to *not* deal with the technical complexity.

3. **HNW clients don't want to DIY** - Target market explicitly values white-glove service. If they wanted to self-host, they'd hire their own engineer.

4. **Trust is the real barrier** - Clients need someone they trust to maintain their private AI. That relationship isn't replicable by copying code.

**Analogy:** A personal chef could share their recipes. You're still paying for them to show up and cook.

**Future option if needed:** Pre-built Docker images from a private registry would hide source while still running on client hardware. Adds operational complexity but provides additional IP protection.

## Success Metrics

- **Client retention** > 90% annually
- **NPS** > 50
- **Support tickets** < 2/client/month
- **Referral rate** > 30% of new clients

---

## Next Steps

1. Integrate LibreChat into docker-compose stack
2. Configure LibreChat → LiteLLM connection
3. Set up LibreChat multi-user authentication
4. Configure unified user identity (email) for Langfuse tracking
5. Document Tailscale setup process
6. Test full stack on Mac Studio hardware
7. Create landing page
8. Identify 3 beta clients
