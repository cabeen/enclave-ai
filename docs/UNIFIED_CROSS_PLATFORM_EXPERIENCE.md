# Unified Cross-Platform Experience: LibreChat + Signal

## Executive Summary

This document addresses three critical questions for creating a seamless user experience across LibreChat (web) and Signal (mobile):

1. **Should Signal associate users the same way as LibreChat?** → **YES** - Use unified user identity
2. **Can Signal conversations be visible in LibreChat?** → **YES** - With conversation sync architecture
3. **Can LibreChat conversations be available as context in Signal?** → **YES** - With shared conversation storage

**Recommendation:** Implement a **unified conversation storage layer** where both LibreChat and Signal read/write to the same conversation database, enabling true cross-platform continuity.

---

## Current State Analysis

### LibreChat's User & Conversation Model

**User Identity:**
```javascript
// LibreChat MongoDB schema (inferred)
{
  users: {
    _id: ObjectId,
    email: "user@organization.com",
    password: "hashed_bcrypt",
    name: "User Name",
    createdAt: ISODate,
    // JWT tokens generated from this
  }
}
```

**Conversation Storage:**
```javascript
// LibreChat MongoDB schema (inferred)
{
  conversations: {
    _id: ObjectId,
    user: ObjectId,  // Reference to users._id
    title: "Conversation Title",
    model: "gpt-4",
    createdAt: ISODate,
    updatedAt: ISODate
  },

  messages: {
    _id: ObjectId,
    conversationId: ObjectId,  // Reference to conversations._id
    user: ObjectId,
    role: "user" | "assistant",
    content: "Message text",
    model: "gpt-4",
    createdAt: ISODate,
    metadata: {
      tokens: 150,
      cost: 0.0045
    }
  }
}
```

**Authentication Flow:**
```
User logs in → LibreChat validates password → Generates JWT token
User makes request → LibreChat validates JWT → Extracts user email
LibreChat → Admin Service: Header X-User-Email: user@organization.com
```

### Proposed Signal Model (from SIGNAL_CHAT.md)

**User Identity (Phase 1 - Whitelist):**
```python
# ORGANIZATION_CONFIG
{
    "user@organization.com": {
        "signal_phone_numbers": ["+12125551234"]
    }
}
```

**Authentication Flow:**
```
User sends Signal message → Signal Adapter receives phone number
Adapter looks up phone → email mapping → Validates whitelist
Adapter → Admin Service: Header X-User-Email: user@organization.com
```

**Conversation Storage (Phase 1 - Redis):**
```json
// Redis key: signal:{phone_hash}:context
{
  "user_id": "hashed_phone",
  "model": "llama3.1:70b",
  "messages": [
    {"role": "user", "content": "...", "timestamp": "..."},
    {"role": "assistant", "content": "...", "timestamp": "..."}
  ]
}
```

### Problem: Fragmentation

**Current architecture leads to:**
- Two separate user identity systems (JWT vs phone whitelist)
- Two separate conversation stores (MongoDB vs Redis)
- No cross-platform visibility
- Duplicate conversation history
- Inconsistent context availability

**This answers your questions:**
1. Signal does NOT currently associate users the same way (phone vs email/password)
2. Signal conversations are NOT visible in LibreChat (Redis vs MongoDB)
3. LibreChat conversations are NOT available in Signal (separate storage)

---

## Proposed Solution: Unified Identity & Conversation Layer

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                      PRESENTATION LAYER                             │
│  (Different auth mechanisms, same user identity)                    │
│                                                                     │
│  ┌──────────────────────┐         ┌──────────────────────┐         │
│  │   LibreChat Web      │         │   Signal Mobile      │         │
│  │                      │         │                      │         │
│  │  Auth: Email/Pass    │         │  Auth: Phone Number  │         │
│  │  JWT Token           │         │  Whitelist/API Key   │         │
│  └──────────┬───────────┘         └──────────┬───────────┘         │
│             │                                │                     │
│             └────────────┬───────────────────┘                     │
│                          ▼                                         │
└─────────────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   UNIFIED USER IDENTITY LAYER                       │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  User Service (NEW FastAPI microservice)                      │ │
│  │  - Resolves phone → user_id                                   │ │
│  │  - Resolves JWT → user_id                                     │ │
│  │  - Returns: canonical user_id                                 │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  Users Database (PostgreSQL)                                  │ │
│  │                                                                │ │
│  │  CREATE TABLE users (                                         │ │
│  │    id UUID PRIMARY KEY,                                       │ │
│  │    email VARCHAR UNIQUE NOT NULL,                             │ │
│  │    password_hash VARCHAR,  -- NULL if phone-only              │ │
│  │    name VARCHAR,                                              │ │
│  │    created_at TIMESTAMP                                       │ │
│  │  );                                                            │ │
│  │                                                                │ │
│  │  CREATE TABLE user_auth_methods (                             │ │
│  │    id UUID PRIMARY KEY,                                       │ │
│  │    user_id UUID REFERENCES users(id),                         │ │
│  │    auth_type VARCHAR,  -- 'email_password', 'signal_phone'    │ │
│  │    identifier VARCHAR, -- Email or hashed phone               │ │
│  │    credential VARCHAR, -- Password hash or NULL               │ │
│  │    verified BOOLEAN,                                          │ │
│  │    created_at TIMESTAMP                                       │ │
│  │  );                                                            │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│               UNIFIED CONVERSATION STORAGE LAYER                    │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  Conversation Service (NEW FastAPI microservice)              │ │
│  │  - CRUD operations for conversations                          │ │
│  │  - Cross-platform message sync                                │ │
│  │  - Context retrieval for any interface                        │ │
│  │  - Real-time updates (WebSocket for LibreChat)                │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  Conversations Database (PostgreSQL)                          │ │
│  │                                                                │ │
│  │  CREATE TABLE conversations (                                 │ │
│  │    id UUID PRIMARY KEY,                                       │ │
│  │    user_id UUID REFERENCES users(id),                         │ │
│  │    title VARCHAR,                                             │ │
│  │    model VARCHAR,                                             │ │
│  │    interface VARCHAR,  -- 'web', 'signal', 'both'             │ │
│  │    created_at TIMESTAMP,                                      │ │
│  │    updated_at TIMESTAMP,                                      │ │
│  │    archived BOOLEAN DEFAULT FALSE                             │ │
│  │  );                                                            │ │
│  │                                                                │ │
│  │  CREATE TABLE messages (                                      │ │
│  │    id UUID PRIMARY KEY,                                       │ │
│  │    conversation_id UUID REFERENCES conversations(id),         │ │
│  │    role VARCHAR,  -- 'user', 'assistant', 'system'            │ │
│  │    content TEXT,                                              │ │
│  │    model VARCHAR,                                             │ │
│  │    source_interface VARCHAR,  -- 'web' or 'signal'            │ │
│  │    created_at TIMESTAMP,                                      │ │
│  │    metadata JSONB  -- tokens, cost, etc.                      │ │
│  │  );                                                            │ │
│  │                                                                │ │
│  │  CREATE INDEX idx_messages_conversation                       │ │
│  │    ON messages(conversation_id, created_at);                  │ │
│  │                                                                │ │
│  │  CREATE INDEX idx_conversations_user                          │ │
│  │    ON conversations(user_id, updated_at DESC);                │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    BUSINESS LOGIC LAYER                             │
│  (Unchanged - already platform-agnostic)                            │
│                                                                     │
│  Admin Service → LiteLLM → Providers                                │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Question 1: Should Signal Associate Users the Same Way?

### Answer: YES - Unified User Identity

**Implementation Approach:**

### Phase 1: Phone → Email Mapping (Minimal Changes)

**Current ORGANIZATION_CONFIG:**
```python
ORGANIZATION_CONFIG = {
    "user@organization.com": {
        "role": "admin",
        "litellm_key": "sk-org-admin-001",
        # ... existing fields
    }
}
```

**Enhanced with Signal:**
```python
ORGANIZATION_CONFIG = {
    "user@organization.com": {
        "role": "admin",
        "litellm_key": "sk-org-admin-001",
        # ... existing fields

        # NEW: Signal linking
        "signal_phone_numbers": [
            "+12125551234"  # Primary phone
        ]
    }
}
```

**Signal Adapter Logic:**
```python
# signal_adapter.py

def get_user_email_from_phone(phone_number: str) -> str:
    """Resolve phone number to user email"""
    phone_hash = hash_phone_number(phone_number)

    # Search ORGANIZATION_CONFIG for matching phone
    for email, config in ORGANIZATION_CONFIG.items():
        if "signal_phone_numbers" in config:
            for registered_phone in config["signal_phone_numbers"]:
                if hash_phone_number(registered_phone) == phone_hash:
                    return email

    raise HTTPException(401, "Phone number not registered")

@app.post("/webhook/signal")
async def handle_signal_message(message: SignalMessage):
    # Resolve phone to email (same identity as LibreChat)
    user_email = get_user_email_from_phone(message.from_phone)

    # Forward to Admin Service with SAME header as LibreChat
    headers = {"X-User-Email": user_email}
    response = await admin_service.chat_completions(
        body={"model": model, "messages": messages},
        headers=headers
    )
```

**Result:** Both LibreChat and Signal identify the user as "user@organization.com" → Same user identity ✅

### Phase 2: Database-Backed User Identity (Recommended for Production)

**Schema:**
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255),
    role VARCHAR(50) DEFAULT 'standard',
    litellm_key VARCHAR(255),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE user_auth_methods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    auth_type VARCHAR(50) NOT NULL,  -- 'email_password', 'signal_phone', 'api_key'
    identifier VARCHAR(255) NOT NULL,  -- Email, hashed phone, or key
    credential VARCHAR(255),  -- Password hash or NULL
    verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(auth_type, identifier)
);

-- Example data
INSERT INTO users (id, email, name, role, litellm_key) VALUES
  ('550e8400-e29b-41d4-a716-446655440000', 'user@organization.com', 'Alice Smith', 'standard', 'sk-org-user-001');

INSERT INTO user_auth_methods (user_id, auth_type, identifier, credential, verified) VALUES
  ('550e8400-e29b-41d4-a716-446655440000', 'email_password', 'user@organization.com', '$2b$12$hashed_password', TRUE),
  ('550e8400-e29b-41d4-a716-446655440000', 'signal_phone', 'hashed_+12125551234', NULL, TRUE);
```

**User Service API:**
```python
# user_service.py (NEW microservice)

@app.post("/resolve-identity")
async def resolve_identity(auth_request: AuthRequest):
    """
    Resolve any authentication method to canonical user_id and email

    Accepts:
    - {"type": "jwt", "token": "eyJ..."}
    - {"type": "signal_phone", "phone": "+12125551234"}
    - {"type": "api_key", "key": "sk-123..."}

    Returns:
    - {"user_id": "uuid", "email": "user@org.com"}
    """
    if auth_request.type == "jwt":
        # Decode JWT, extract email
        payload = jwt.decode(auth_request.token, JWT_SECRET)
        user = db.query("SELECT * FROM users WHERE email = ?", payload["email"])

    elif auth_request.type == "signal_phone":
        # Hash phone, lookup
        phone_hash = hash_phone_number(auth_request.phone)
        auth_method = db.query(
            "SELECT user_id FROM user_auth_methods WHERE auth_type = 'signal_phone' AND identifier = ?",
            phone_hash
        )
        user = db.query("SELECT * FROM users WHERE id = ?", auth_method.user_id)

    elif auth_request.type == "api_key":
        # Lookup API key
        auth_method = db.query(
            "SELECT user_id FROM user_auth_methods WHERE auth_type = 'api_key' AND identifier = ?",
            auth_request.key
        )
        user = db.query("SELECT * FROM users WHERE id = ?", auth_method.user_id)

    return {
        "user_id": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role
    }
```

**Integration:**
```python
# LibreChat adapter (NEW)
@app.post("/v1/chat/completions")
async def librechat_proxy(request: Request):
    jwt_token = request.headers.get("Authorization").replace("Bearer ", "")

    # Resolve JWT to user identity
    user = await user_service.resolve_identity(type="jwt", token=jwt_token)

    # Forward to Admin Service with canonical email
    headers = {"X-User-Email": user.email}
    return await admin_service.chat_completions(request.json(), headers)

# Signal adapter
@app.post("/webhook/signal")
async def handle_signal_message(message: SignalMessage):
    # Resolve phone to user identity
    user = await user_service.resolve_identity(type="signal_phone", phone=message.from_phone)

    # Forward to Admin Service with canonical email
    headers = {"X-User-Email": user.email}
    return await admin_service.chat_completions(request.json(), headers)
```

**Result:** Both interfaces resolve to the same canonical user identity ✅

---

## Question 2: Can Signal Conversations Be Visible in LibreChat?

### Answer: YES - With Conversation Synchronization

**Implementation Approach:**

### Option A: Write-Through to Shared Storage (Recommended)

**Architecture:**
```
Signal receives message
    ↓
Signal Adapter creates/updates conversation in PostgreSQL
    ↓
Admin Service processes LLM request
    ↓
Signal Adapter writes LLM response to PostgreSQL
    ↓
LibreChat queries PostgreSQL for user's conversations
    ↓
LibreChat displays conversation (with badge: "Via Signal 📱")
```

**Conversation Service API:**
```python
# conversation_service.py (NEW microservice)

@app.post("/conversations")
async def create_conversation(conv: ConversationCreate):
    """Create new conversation (from any interface)"""
    conversation_id = uuid4()
    await db.execute("""
        INSERT INTO conversations (id, user_id, title, model, interface, created_at)
        VALUES (?, ?, ?, ?, ?, NOW())
    """, conversation_id, conv.user_id, conv.title, conv.model, conv.interface)

    return {"conversation_id": conversation_id}

@app.post("/conversations/{conversation_id}/messages")
async def add_message(conversation_id: UUID, message: MessageCreate):
    """Add message to conversation (from any interface)"""
    message_id = uuid4()
    await db.execute("""
        INSERT INTO messages (id, conversation_id, role, content, model, source_interface, created_at, metadata)
        VALUES (?, ?, ?, ?, ?, ?, NOW(), ?)
    """, message_id, conversation_id, message.role, message.content,
       message.model, message.source_interface, message.metadata)

    # Update conversation timestamp
    await db.execute("""
        UPDATE conversations SET updated_at = NOW() WHERE id = ?
    """, conversation_id)

    # Trigger real-time update for LibreChat (WebSocket)
    await websocket_broadcast(conversation_id, message)

    return {"message_id": message_id}

@app.get("/users/{user_id}/conversations")
async def get_user_conversations(user_id: UUID, interface: str = None):
    """Get all conversations for user (optionally filtered by interface)"""
    query = """
        SELECT c.*,
               COUNT(m.id) as message_count,
               MAX(m.created_at) as last_message_at
        FROM conversations c
        LEFT JOIN messages m ON m.conversation_id = c.id
        WHERE c.user_id = ?
    """
    params = [user_id]

    if interface:
        query += " AND (c.interface = ? OR c.interface = 'both')"
        params.append(interface)

    query += " GROUP BY c.id ORDER BY c.updated_at DESC"

    conversations = await db.query(query, *params)
    return conversations

@app.get("/conversations/{conversation_id}/messages")
async def get_conversation_messages(conversation_id: UUID, limit: int = 100, offset: int = 0):
    """Get messages for a conversation"""
    messages = await db.query("""
        SELECT * FROM messages
        WHERE conversation_id = ?
        ORDER BY created_at ASC
        LIMIT ? OFFSET ?
    """, conversation_id, limit, offset)

    return messages
```

**Signal Adapter Integration:**
```python
# signal_adapter.py

@app.post("/webhook/signal")
async def handle_signal_message(message: SignalMessage):
    user = await user_service.resolve_identity(type="signal_phone", phone=message.from_phone)

    # Get or create active Signal conversation for this user
    conversation = await get_or_create_signal_conversation(user.id, message.text)

    # Add user message to conversation
    await conversation_service.add_message(
        conversation_id=conversation.id,
        message={
            "role": "user",
            "content": message.text,
            "model": None,
            "source_interface": "signal",
            "metadata": {"phone": hash_phone_number(message.from_phone)}
        }
    )

    # Get conversation history for context
    messages = await conversation_service.get_conversation_messages(
        conversation_id=conversation.id,
        limit=10  # Last 10 messages for context
    )

    # Call Admin Service
    llm_response = await admin_service.chat_completions(
        body={"model": conversation.model, "messages": format_messages(messages)},
        headers={"X-User-Email": user.email}
    )

    # Add assistant message to conversation
    await conversation_service.add_message(
        conversation_id=conversation.id,
        message={
            "role": "assistant",
            "content": llm_response.choices[0].message.content,
            "model": conversation.model,
            "source_interface": "signal",
            "metadata": {
                "tokens": llm_response.usage.total_tokens,
                "cost": calculate_cost(llm_response)
            }
        }
    )

    # Send response via Signal
    await signal_cli.send_message(message.from_phone, llm_response.choices[0].message.content)

    return {"status": "success"}

async def get_or_create_signal_conversation(user_id: UUID, first_message: str) -> Conversation:
    """Get user's active Signal conversation or create new one"""
    # Check for recent Signal conversation (within last 2 hours)
    conversations = await conversation_service.get_user_conversations(user_id, interface="signal")

    if conversations and (datetime.now() - conversations[0].updated_at).seconds < 7200:
        return conversations[0]

    # Create new conversation
    title = generate_title(first_message)  # e.g., "Signal: Quick question about..."
    return await conversation_service.create_conversation({
        "user_id": user_id,
        "title": title,
        "model": "ollama/llama3.1:70b",  # Default model
        "interface": "signal"
    })
```

**LibreChat Integration:**

**Option 1: Minimal Changes (Read-Only Access)**
```javascript
// LibreChat frontend modification

// Fetch conversations from Conversation Service instead of MongoDB
async function fetchConversations(userId) {
  const response = await fetch(`/api/conversation-service/users/${userId}/conversations`);
  const conversations = await response.json();

  // Display with interface badges
  return conversations.map(conv => ({
    ...conv,
    interfaceBadge: conv.interface === 'signal' ? '📱 Signal' :
                    conv.interface === 'both' ? '🌐 Multi-platform' :
                    '💻 Web'
  }));
}

// When user selects conversation, fetch messages
async function loadConversation(conversationId) {
  const response = await fetch(`/api/conversation-service/conversations/${conversationId}/messages`);
  const messages = await response.json();

  // Display messages with source indicators
  return messages.map(msg => ({
    ...msg,
    sourceIcon: msg.source_interface === 'signal' ? '📱' : '💻'
  }));
}
```

**Option 2: Full Integration (Read-Write)**
```javascript
// LibreChat sends new messages to Conversation Service
async function sendMessage(conversationId, content, model) {
  // Add user message
  await fetch(`/api/conversation-service/conversations/${conversationId}/messages`, {
    method: 'POST',
    body: JSON.stringify({
      role: 'user',
      content: content,
      source_interface: 'web',
      metadata: {}
    })
  });

  // Call LLM
  const llmResponse = await fetch('/api/admin-service/v1/chat/completions', {
    method: 'POST',
    headers: {'X-User-Email': currentUser.email},
    body: JSON.stringify({model, messages: conversationMessages})
  });

  // Add assistant message
  await fetch(`/api/conversation-service/conversations/${conversationId}/messages`, {
    method: 'POST',
    body: JSON.stringify({
      role: 'assistant',
      content: llmResponse.choices[0].message.content,
      model: model,
      source_interface: 'web',
      metadata: {tokens: llmResponse.usage.total_tokens}
    })
  });
}
```

**Result:** LibreChat displays all conversations, including those from Signal ✅

**UI Mockup:**
```
LibreChat Sidebar:
┌─────────────────────────────────────┐
│ Conversations                        │
├─────────────────────────────────────┤
│ 💻 Web: Code review for PR #123     │  ← Started on web
│    2 hours ago                       │
├─────────────────────────────────────┤
│ 📱 Signal: Quick question           │  ← Started on Signal
│    5 minutes ago                     │
├─────────────────────────────────────┤
│ 🌐 Multi: Travel planning            │  ← Used on both
│    Yesterday                         │
└─────────────────────────────────────┘

When clicked:
┌─────────────────────────────────────┐
│ 📱 Signal: Quick question           │
│ Model: llama3.1:70b                  │
├─────────────────────────────────────┤
│ 📱 You (via Signal):                │
│ What's the capital of France?       │
│                                     │
│ 🤖 Assistant:                       │
│ The capital of France is Paris.     │
└─────────────────────────────────────┘
```

---

## Question 3: Can LibreChat Conversations Be Available as Context in Signal?

### Answer: YES - Shared Context Retrieval

**Implementation Approach:**

### Strategy 1: Automatic Context Continuation

**User Experience:**
```
USER (on LibreChat web):
  "I'm planning a trip to Japan. What are the must-see places in Tokyo?"

ASSISTANT (on LibreChat):
  "Great choice! For Tokyo, I recommend: [detailed response]"

[User leaves desk, pulls out phone]

USER (on Signal):
  "What about Kyoto?"

ASSISTANT (on Signal):
  "Based on our earlier discussion about your Japan trip, for Kyoto I recommend: [response with context]"
```

**Signal Adapter Logic:**
```python
# signal_adapter.py

async def get_context_for_signal_message(user_id: UUID, message_text: str) -> List[Message]:
    """
    Retrieve conversation context for Signal message

    Strategies:
    1. If user has active conversation (any interface), use it
    2. If message references recent topic, continue that conversation
    3. Otherwise, start new conversation
    """

    # Strategy 1: Check for recent active conversation (last 2 hours, any interface)
    conversations = await conversation_service.get_user_conversations(
        user_id=user_id,
        # Don't filter by interface - get ALL recent conversations
    )

    if conversations and (datetime.now() - conversations[0].updated_at).seconds < 7200:
        # User has active conversation, continue it
        active_conv = conversations[0]

        # Mark as multi-platform if it was web-only
        if active_conv.interface == "web":
            await conversation_service.update_conversation(
                conversation_id=active_conv.id,
                updates={"interface": "both"}
            )

        # Get recent messages for context
        messages = await conversation_service.get_conversation_messages(
            conversation_id=active_conv.id,
            limit=10  # Last 10 messages
        )

        # Add new user message
        await conversation_service.add_message(
            conversation_id=active_conv.id,
            message={
                "role": "user",
                "content": message_text,
                "source_interface": "signal"
            }
        )

        return active_conv, messages

    # Strategy 2: Semantic search for related conversation (optional, Phase 2)
    # related_conv = await find_semantically_related_conversation(user_id, message_text)
    # if related_conv:
    #     return related_conv, messages

    # Strategy 3: Start new conversation
    new_conv = await conversation_service.create_conversation({
        "user_id": user_id,
        "title": generate_title(message_text),
        "model": "ollama/llama3.1:70b",
        "interface": "signal"
    })

    await conversation_service.add_message(
        conversation_id=new_conv.id,
        message={
            "role": "user",
            "content": message_text,
            "source_interface": "signal"
        }
    )

    return new_conv, []
```

**Result:** Signal automatically continues LibreChat conversations ✅

### Strategy 2: Explicit Conversation Selection

**Signal Commands:**
```
/conversations                  # List recent conversations
/continue <conversation_id>     # Switch to specific conversation
/new                            # Start new conversation
```

**Signal Adapter Command Handler:**
```python
@app.post("/webhook/signal")
async def handle_signal_message(message: SignalMessage):
    user = await user_service.resolve_identity(type="signal_phone", phone=message.from_phone)

    # Check for commands
    if message.text.startswith("/"):
        return await handle_signal_command(user, message)

    # ... rest of message handling

async def handle_signal_command(user: User, message: SignalMessage):
    command_parts = message.text.split()
    command = command_parts[0]

    if command == "/conversations":
        # List user's recent conversations
        conversations = await conversation_service.get_user_conversations(
            user_id=user.id,
            limit=10
        )

        response = "Your recent conversations:\n\n"
        for i, conv in enumerate(conversations):
            interface_icon = "💻" if conv.interface == "web" else "📱" if conv.interface == "signal" else "🌐"
            response += f"{i+1}. {interface_icon} {conv.title}\n"
            response += f"   Last updated: {format_time(conv.updated_at)}\n"
            response += f"   ID: {conv.id[:8]}...\n\n"

        response += "Reply /continue <number> to continue a conversation"
        await signal_cli.send_message(message.from_phone, response)

    elif command == "/continue":
        # Switch to specific conversation
        try:
            conv_number = int(command_parts[1]) - 1
            conversations = await conversation_service.get_user_conversations(user_id=user.id, limit=10)
            selected_conv = conversations[conv_number]

            # Set active conversation for user (Redis session)
            await redis.set(f"signal:{user.id}:active_conversation", selected_conv.id, ex=7200)

            # Send recent messages as context
            messages = await conversation_service.get_conversation_messages(
                conversation_id=selected_conv.id,
                limit=5
            )

            response = f"Switched to: {selected_conv.title}\n\nRecent context:\n"
            for msg in messages[-3:]:  # Last 3 messages
                role_icon = "👤" if msg.role == "user" else "🤖"
                response += f"{role_icon}: {msg.content[:100]}...\n\n"

            await signal_cli.send_message(message.from_phone, response)

        except (IndexError, ValueError):
            await signal_cli.send_message(message.from_phone, "Usage: /continue <conversation_number>")

    elif command == "/new":
        # Clear active conversation, start fresh
        await redis.delete(f"signal:{user.id}:active_conversation")
        await signal_cli.send_message(message.from_phone, "Started new conversation. What would you like to discuss?")
```

**User Experience:**
```
USER (on Signal):
  /conversations

ASSISTANT (on Signal):
  Your recent conversations:

  1. 💻 Code review for authentication module
     Last updated: 2 hours ago
     ID: 550e8400...

  2. 💻 Japan trip planning
     Last updated: 5 minutes ago
     ID: 661f9511...

  3. 📱 Quick question about Python
     Last updated: Yesterday
     ID: 772fa622...

  Reply /continue <number> to continue a conversation

USER (on Signal):
  /continue 2

ASSISTANT (on Signal):
  Switched to: Japan trip planning

  Recent context:
  👤: I'm planning a trip to Japan. What are must-see places in Tokyo?
  🤖: Great choice! For Tokyo, I recommend Senso-ji Temple, Shibuya Crossing...
  👤: How many days should I spend in Tokyo?
  🤖: I'd recommend 4-5 days to see the main attractions...

USER (on Signal):
  What about Kyoto?

ASSISTANT (on Signal):
  [Response with full context from web conversation]
```

**Result:** Users can explicitly access and continue LibreChat conversations from Signal ✅

---

## Complete Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                          USER DEVICES                               │
│                                                                     │
│  ┌──────────────┐                          ┌──────────────┐        │
│  │   Browser    │                          │ Signal App   │        │
│  │  (Desktop)   │                          │   (Mobile)   │        │
│  └──────┬───────┘                          └──────┬───────┘        │
│         │                                         │                │
└─────────┼─────────────────────────────────────────┼────────────────┘
          │                                         │
          │ HTTPS                                   │ Signal Protocol
          │                                         │
┌─────────▼─────────────────────────────────────────▼────────────────┐
│                     PRESENTATION LAYER                              │
│                                                                     │
│  ┌────────────────────────┐         ┌──────────────────────────┐  │
│  │  LibreChat Container   │         │  Signal Bridge Service   │  │
│  │  - React UI            │         │  - signal-cli-rest-api   │  │
│  │  - JWT auth            │         │  - Signal Adapter        │  │
│  │  - Session mgmt        │         │  - Command parser        │  │
│  └────────┬───────────────┘         └──────────┬───────────────┘  │
│           │                                    │                   │
└───────────┼────────────────────────────────────┼───────────────────┘
            │                                    │
            │                                    │
            └────────────┬───────────────────────┘
                         │
                         │ Resolve identity
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│                  UNIFIED IDENTITY LAYER (NEW)                       │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  User Service                                                 │ │
│  │  - resolve_identity(jwt) → user_id, email                     │ │
│  │  - resolve_identity(phone) → user_id, email                   │ │
│  │  - link_signal_account(user_id, phone)                        │ │
│  └─────────────────────────┬─────────────────────────────────────┘ │
│                            │                                        │
│  ┌─────────────────────────▼─────────────────────────────────────┐ │
│  │  PostgreSQL: users + user_auth_methods                        │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                         │
                         │ user_id
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│               UNIFIED CONVERSATION LAYER (NEW)                      │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │  Conversation Service                                         │ │
│  │  - get_user_conversations(user_id) → [conversations]          │ │
│  │  - get_conversation_messages(conv_id) → [messages]            │ │
│  │  - add_message(conv_id, message)                              │ │
│  │  - create_conversation(user_id, title, interface)             │ │
│  └─────────────────────────┬─────────────────────────────────────┘ │
│                            │                                        │
│  ┌─────────────────────────▼─────────────────────────────────────┐ │
│  │  PostgreSQL: conversations + messages                         │ │
│  │  - Indexed by user_id, conversation_id                        │ │
│  │  - Tracks source_interface for each message                   │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
                         │
                         │ Conversation context
                         │
┌────────────────────────▼────────────────────────────────────────────┐
│                  BUSINESS LOGIC LAYER (Existing)                    │
│                                                                     │
│  Admin Service → Privacy Enforcement → LiteLLM → Providers          │
│  (No changes required)                                              │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Implementation Roadmap

### Phase 1: Foundation (Weeks 1-2)
**Goal:** Unified user identity

**Tasks:**
1. Create User Service microservice
2. Design PostgreSQL schema for users + user_auth_methods
3. Implement phone → user_id resolution
4. Update Signal Adapter to use User Service
5. Keep LibreChat using existing MongoDB auth (no changes yet)

**Deliverable:** Signal users correctly mapped to existing LibreChat user accounts

**Testing:**
- User logs into LibreChat as "alice@org.com"
- User sends Signal message from registered phone
- Both requests reach Admin Service with "X-User-Email: alice@org.com"

### Phase 2: Conversation Storage (Weeks 3-4)
**Goal:** Unified conversation database

**Tasks:**
1. Create Conversation Service microservice
2. Design PostgreSQL schema for conversations + messages
3. Implement CRUD APIs for conversations/messages
4. Update Signal Adapter to write to Conversation Service
5. Keep LibreChat using MongoDB (read-only dual access for now)

**Deliverable:** Signal conversations stored in PostgreSQL

**Testing:**
- User sends messages via Signal
- Conversations and messages correctly stored in PostgreSQL
- Can query conversations via API

### Phase 3: LibreChat Read Integration (Weeks 5-6)
**Goal:** LibreChat displays Signal conversations

**Tasks:**
1. Create LibreChat adapter service (proxy between LibreChat and Conversation Service)
2. Update LibreChat to fetch conversations from Conversation Service (via adapter)
3. Display conversations with interface badges (📱 Signal, 💻 Web, 🌐 Both)
4. Implement real-time updates (WebSocket) when Signal messages arrive

**Deliverable:** LibreChat shows Signal conversations in sidebar

**Testing:**
- User sends Signal message
- User opens LibreChat web UI
- Signal conversation appears in sidebar with 📱 badge
- Clicking conversation shows full message history

### Phase 4: LibreChat Write Integration (Weeks 7-8)
**Goal:** LibreChat writes to Conversation Service

**Tasks:**
1. Update LibreChat to create conversations via Conversation Service
2. Update LibreChat to write messages via Conversation Service
3. Implement conversation syncing (MongoDB → PostgreSQL migration script)
4. Test bidirectional sync

**Deliverable:** LibreChat fully integrated with Conversation Service

**Testing:**
- User starts conversation in LibreChat
- User continues conversation in Signal
- User returns to LibreChat, sees Signal messages
- Context preserved across platforms

### Phase 5: Cross-Platform Context (Weeks 9-10)
**Goal:** Seamless context continuation

**Tasks:**
1. Implement automatic conversation continuation in Signal
2. Add Signal commands (/conversations, /continue, /new)
3. Implement conversation switching logic
4. Test edge cases (stale conversations, multi-device, etc.)

**Deliverable:** Users can seamlessly switch between platforms mid-conversation

**Testing:**
- User starts conversation in LibreChat about Japan trip
- User sends follow-up via Signal ("What about Kyoto?")
- Signal automatically continues web conversation
- Response includes full context

### Phase 6: MongoDB Migration (Weeks 11-12)
**Goal:** Retire MongoDB, consolidate on PostgreSQL

**Tasks:**
1. Create migration script (MongoDB conversations → PostgreSQL)
2. Run migration in staging environment
3. Verify data integrity (no message loss)
4. Update LibreChat to use PostgreSQL exclusively
5. Remove MongoDB dependency from docker-compose.yml

**Deliverable:** Single source of truth for all conversations

**Testing:**
- All historical conversations migrated
- LibreChat works without MongoDB
- Signal works without changes
- System resource usage reduced

---

## Database Schema (Complete)

```sql
-- User identity and authentication
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE user_auth_methods (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    auth_type VARCHAR(50) NOT NULL,  -- 'email_password', 'signal_phone', 'api_key'
    identifier VARCHAR(255) NOT NULL,  -- Email, hashed phone, or hashed key
    credential VARCHAR(255),  -- Password hash (bcrypt) or NULL for phone/key
    verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    last_used_at TIMESTAMP,
    UNIQUE(auth_type, identifier)
);

CREATE INDEX idx_user_auth_identifier ON user_auth_methods(auth_type, identifier);

-- User configuration (replaces ORGANIZATION_CONFIG)
CREATE TABLE user_config (
    user_id UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    role VARCHAR(50) DEFAULT 'standard',  -- 'admin', 'standard', 'restricted'
    litellm_key VARCHAR(255) NOT NULL,
    monthly_budget DECIMAL(10,2) DEFAULT 100.00,
    privacy_mode VARCHAR(50) DEFAULT 'balanced',  -- 'strict', 'balanced', 'flexible'
    cloud_allowed BOOLEAN DEFAULT TRUE,
    images_allowed BOOLEAN DEFAULT TRUE,
    content_filter BOOLEAN DEFAULT FALSE,
    config_json JSONB,  -- Additional flexible config
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Conversations
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(500),
    model VARCHAR(255),
    interface VARCHAR(50) DEFAULT 'web',  -- 'web', 'signal', 'both'
    archived BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_conversations_user_updated ON conversations(user_id, updated_at DESC);
CREATE INDEX idx_conversations_interface ON conversations(interface);

-- Messages
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(50) NOT NULL,  -- 'user', 'assistant', 'system'
    content TEXT NOT NULL,
    model VARCHAR(255),
    source_interface VARCHAR(50),  -- 'web' or 'signal'
    created_at TIMESTAMP DEFAULT NOW(),
    metadata JSONB  -- {tokens: 150, cost: 0.0045, phone_hash: "...", etc.}
);

CREATE INDEX idx_messages_conversation_created ON messages(conversation_id, created_at ASC);
CREATE INDEX idx_messages_source ON messages(source_interface);

-- Model whitelist (replaces allowed_models array)
CREATE TABLE user_allowed_models (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    model_name VARCHAR(255) NOT NULL,
    added_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (user_id, model_name)
);

-- Example data
INSERT INTO users (id, email, name) VALUES
    ('550e8400-e29b-41d4-a716-446655440000', 'alice@organization.com', 'Alice Smith');

INSERT INTO user_auth_methods (user_id, auth_type, identifier, credential, verified) VALUES
    ('550e8400-e29b-41d4-a716-446655440000', 'email_password', 'alice@organization.com', '$2b$12$abc123...', TRUE),
    ('550e8400-e29b-41d4-a716-446655440000', 'signal_phone', 'hashed_+12125551234', NULL, TRUE);

INSERT INTO user_config (user_id, role, litellm_key, monthly_budget, privacy_mode) VALUES
    ('550e8400-e29b-41d4-a716-446655440000', 'standard', 'sk-org-alice-001', 100.00, 'balanced');

INSERT INTO user_allowed_models (user_id, model_name) VALUES
    ('550e8400-e29b-41d4-a716-446655440000', 'ollama/llama3.1:70b'),
    ('550e8400-e29b-41d4-a716-446655440000', 'gpt-3.5-turbo'),
    ('550e8400-e29b-41d4-a716-446655440000', 'claude-3-sonnet-20240229');
```

---

## Migration Strategy: MongoDB → PostgreSQL

### Step 1: Schema Mapping

**LibreChat MongoDB → Enclave AI PostgreSQL**

```javascript
// MongoDB users collection
{
  _id: ObjectId("507f1f77bcf86cd799439011"),
  email: "alice@org.com",
  password: "$2b$12$hash...",
  name: "Alice Smith",
  createdAt: ISODate("2024-01-15"),
  role: "USER"
}

// Maps to PostgreSQL
INSERT INTO users (id, email, name, created_at)
VALUES (uuid_generate_v4(), 'alice@org.com', 'Alice Smith', '2024-01-15');

INSERT INTO user_auth_methods (user_id, auth_type, identifier, credential, verified)
VALUES (user_id, 'email_password', 'alice@org.com', '$2b$12$hash...', TRUE);
```

```javascript
// MongoDB conversations collection
{
  _id: ObjectId("507f191e810c19729de860ea"),
  user: ObjectId("507f1f77bcf86cd799439011"),
  title: "Japan trip planning",
  endpoint: "openAI",
  createdAt: ISODate("2024-06-10T14:30:00Z"),
  updatedAt: ISODate("2024-06-10T15:45:00Z")
}

// Maps to PostgreSQL
INSERT INTO conversations (id, user_id, title, model, interface, created_at, updated_at)
VALUES (
  uuid_generate_v4(),
  (SELECT id FROM users WHERE email = 'alice@org.com'),
  'Japan trip planning',
  'gpt-4',  -- Derive from endpoint
  'web',
  '2024-06-10T14:30:00Z',
  '2024-06-10T15:45:00Z'
);
```

```javascript
// MongoDB messages collection
{
  _id: ObjectId("507f191e810c19729de860eb"),
  conversationId: ObjectId("507f191e810c19729de860ea"),
  user: ObjectId("507f1f77bcf86cd799439011"),
  sender: "User",
  text: "What are must-see places in Tokyo?",
  isCreatedByUser: true,
  createdAt: ISODate("2024-06-10T14:30:00Z")
}

// Maps to PostgreSQL
INSERT INTO messages (id, conversation_id, role, content, source_interface, created_at, metadata)
VALUES (
  uuid_generate_v4(),
  conversation_uuid,  -- From conversations mapping
  'user',  -- Derive from sender/isCreatedByUser
  'What are must-see places in Tokyo?',
  'web',
  '2024-06-10T14:30:00Z',
  '{}'::jsonb
);
```

### Step 2: Migration Script

```python
# migrate_mongodb_to_postgres.py

from pymongo import MongoClient
import psycopg2
from datetime import datetime
import bcrypt

# Connect to databases
mongo_client = MongoClient(MONGO_URI)
mongo_db = mongo_client.LibreChat

pg_conn = psycopg2.connect(POSTGRES_URI)
pg_cursor = pg_conn.cursor()

# Step 1: Migrate users
print("Migrating users...")
mongo_users = mongo_db.users.find()
user_id_mapping = {}  # MongoDB ObjectId → PostgreSQL UUID

for user in mongo_users:
    pg_cursor.execute("""
        INSERT INTO users (email, name, created_at)
        VALUES (%s, %s, %s)
        RETURNING id
    """, (user['email'], user.get('name', ''), user.get('createdAt', datetime.now())))

    pg_user_id = pg_cursor.fetchone()[0]
    user_id_mapping[str(user['_id'])] = pg_user_id

    # Migrate auth method
    pg_cursor.execute("""
        INSERT INTO user_auth_methods (user_id, auth_type, identifier, credential, verified)
        VALUES (%s, 'email_password', %s, %s, TRUE)
    """, (pg_user_id, user['email'], user.get('password', '')))

    # Migrate config from ORGANIZATION_CONFIG
    org_config = ORGANIZATION_CONFIG.get(user['email'], {})
    pg_cursor.execute("""
        INSERT INTO user_config (user_id, role, litellm_key, monthly_budget, privacy_mode, cloud_allowed)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        pg_user_id,
        org_config.get('role', 'standard'),
        org_config.get('litellm_key', f"sk-{pg_user_id}"),
        org_config.get('monthly_budget', 100.00),
        org_config.get('privacy_mode', 'balanced'),
        org_config.get('cloud_allowed', True)
    ))

pg_conn.commit()
print(f"Migrated {len(user_id_mapping)} users")

# Step 2: Migrate conversations
print("Migrating conversations...")
mongo_conversations = mongo_db.conversations.find()
conversation_id_mapping = {}  # MongoDB ObjectId → PostgreSQL UUID

for conv in mongo_conversations:
    pg_user_id = user_id_mapping.get(str(conv['user']))
    if not pg_user_id:
        print(f"Skipping conversation {conv['_id']}: user not found")
        continue

    # Map endpoint to model name
    model = map_endpoint_to_model(conv.get('endpoint', 'openAI'))

    pg_cursor.execute("""
        INSERT INTO conversations (user_id, title, model, interface, created_at, updated_at)
        VALUES (%s, %s, %s, 'web', %s, %s)
        RETURNING id
    """, (
        pg_user_id,
        conv.get('title', 'Untitled'),
        model,
        conv.get('createdAt', datetime.now()),
        conv.get('updatedAt', datetime.now())
    ))

    pg_conv_id = pg_cursor.fetchone()[0]
    conversation_id_mapping[str(conv['_id'])] = pg_conv_id

pg_conn.commit()
print(f"Migrated {len(conversation_id_mapping)} conversations")

# Step 3: Migrate messages
print("Migrating messages...")
mongo_messages = mongo_db.messages.find()
message_count = 0

for msg in mongo_messages:
    pg_conv_id = conversation_id_mapping.get(str(msg['conversationId']))
    if not pg_conv_id:
        print(f"Skipping message {msg['_id']}: conversation not found")
        continue

    # Determine role
    role = 'user' if msg.get('isCreatedByUser', True) else 'assistant'

    pg_cursor.execute("""
        INSERT INTO messages (conversation_id, role, content, source_interface, created_at, metadata)
        VALUES (%s, %s, %s, 'web', %s, %s::jsonb)
    """, (
        pg_conv_id,
        role,
        msg.get('text', ''),
        msg.get('createdAt', datetime.now()),
        json.dumps(msg.get('metadata', {}))
    ))

    message_count += 1

    if message_count % 1000 == 0:
        pg_conn.commit()
        print(f"Migrated {message_count} messages...")

pg_conn.commit()
print(f"Migrated {message_count} total messages")

# Step 4: Verify migration
print("\nVerification:")
pg_cursor.execute("SELECT COUNT(*) FROM users")
print(f"PostgreSQL users: {pg_cursor.fetchone()[0]}")

pg_cursor.execute("SELECT COUNT(*) FROM conversations")
print(f"PostgreSQL conversations: {pg_cursor.fetchone()[0]}")

pg_cursor.execute("SELECT COUNT(*) FROM messages")
print(f"PostgreSQL messages: {pg_cursor.fetchone()[0]}")

print("\nMigration complete!")
```

---

## UX Considerations & Edge Cases

### Conversation Continuity Scenarios

**Scenario 1: Seamless Continuation (Ideal)**
```
10:00 AM - User on LibreChat:
  "Help me write a Python function for data validation"

10:15 AM - User leaves desk, switches to phone
  Signal: "Can you add error handling to that function?"

System behavior:
  ✅ Automatically continues web conversation
  ✅ Includes previous context (Python function)
  ✅ Marks conversation as 'both' interface
  ✅ Updates visible in LibreChat in real-time
```

**Scenario 2: Stale Conversation**
```
Monday 9:00 AM - User on LibreChat:
  "Analyze this sales data..."

Wednesday 2:00 PM - User on Signal:
  "What's the weather today?"

System behavior:
  ✅ Detects conversation is >2 hours old
  ✅ Starts NEW conversation for weather query
  ✅ Old conversation remains accessible via /conversations
```

**Scenario 3: Parallel Conversations**
```
User starts two topics:
  LibreChat (web): "Code review for authentication module"
  Signal (mobile): "Quick question about Python syntax"

System behavior:
  ✅ Maintains TWO separate conversations
  ✅ Signal defaults to most recent (Python)
  ✅ User can switch via /continue command
  ✅ Both visible in LibreChat sidebar
```

**Scenario 4: Model Mismatch**
```
User starts conversation on LibreChat with GPT-4
User continues on Signal (default: llama3.1:70b)

System behavior:
  Option A: Continue with original model (GPT-4)
  Option B: Switch to Signal default (llama3.1:70b)
  Option C: Ask user to confirm model switch

Recommendation: Option A (preserve original model for consistency)
```

### Privacy & Security

**Question:** If conversation started with sensitive data on LibreChat (local only), should Signal be able to access it?

**Answer:** Yes, but with warnings:

```python
async def check_conversation_privacy(conversation_id: UUID) -> dict:
    """Check if conversation contains sensitive data"""
    messages = await db.query("""
        SELECT COUNT(*) as total,
               SUM(CASE WHEN metadata->>'privacy_mode' = 'strict' THEN 1 ELSE 0 END) as strict_count
        FROM messages
        WHERE conversation_id = ?
    """, conversation_id)

    if messages['strict_count'] > 0:
        return {
            "has_sensitive_data": True,
            "warning": "This conversation contains sensitive data that was processed locally. "
                      "Continuing via Signal may route future messages to cloud if local models are unavailable."
        }

    return {"has_sensitive_data": False}

# Signal adapter
if check_result['has_sensitive_data']:
    await signal_cli.send_message(
        phone,
        "⚠️ Warning: This conversation contains sensitive data. "
        "New messages will use privacy mode 'strict' (local only). "
        "Reply YES to continue or NO to start a new conversation."
    )
```

### Conflict Resolution

**Question:** What if user edits/deletes message on one platform?

**LibreChat allows:**
- Editing previous messages
- Deleting messages
- Regenerating responses

**Signal limitations:**
- Cannot edit sent messages
- Can delete messages (but only from your device)

**Solution:**
```python
# Conversation Service API
@app.patch("/messages/{message_id}")
async def edit_message(message_id: UUID, new_content: str, source: str):
    """Edit message (web only)"""
    if source != "web":
        raise HTTPException(400, "Message editing only available on web")

    # Update message
    await db.execute("""
        UPDATE messages
        SET content = ?,
            metadata = jsonb_set(metadata, '{edited}', 'true'),
            metadata = jsonb_set(metadata, '{edited_at}', to_jsonb(NOW()))
        WHERE id = ?
    """, new_content, message_id)

    # Trigger re-generation if needed
    # Notify other interfaces via WebSocket

@app.delete("/messages/{message_id}")
async def delete_message(message_id: UUID):
    """Soft delete message"""
    await db.execute("""
        UPDATE messages
        SET metadata = jsonb_set(metadata, '{deleted}', 'true'),
            metadata = jsonb_set(metadata, '{deleted_at}', to_jsonb(NOW()))
        WHERE id = ?
    """, message_id)

    # Don't actually delete (preserve context integrity)
    # Hide in UI but keep in database
```

---

## Summary: Answers to Your Questions

### 1. Should Signal associate users the same way as LibreChat?

**YES** - Implement unified user identity:

- **Phase 1:** Map phone numbers to existing email accounts via ORGANIZATION_CONFIG
- **Phase 2:** Database-backed user identity with multiple auth methods per user
- **Result:** Both platforms identify users by the same canonical email/user_id

### 2. Can Signal conversations be visible in LibreChat?

**YES** - With conversation synchronization:

- **Implementation:** Signal writes to shared PostgreSQL conversation database
- **UI:** LibreChat displays all conversations with interface badges (📱 Signal, 💻 Web, 🌐 Both)
- **Real-time:** WebSocket updates when Signal messages arrive

### 3. Can LibreChat conversations be available as context in Signal?

**YES** - With shared context retrieval:

- **Automatic:** Signal continues recent conversations from any interface (< 2 hours old)
- **Manual:** `/conversations` and `/continue` commands for explicit selection
- **Context:** Full message history available across platforms

---

## Final Recommendation

**Implement the unified architecture in phases:**

1. **Phase 1 (Weeks 1-2):** Unified user identity
   - Enable cross-platform authentication
   - Single user account, multiple auth methods

2. **Phase 2 (Weeks 3-4):** Unified conversation storage
   - PostgreSQL database for all conversations
   - Signal writes to shared storage

3. **Phase 3 (Weeks 5-6):** LibreChat read integration
   - Display Signal conversations in web UI
   - Real-time synchronization

4. **Phase 4 (Weeks 7-8):** LibreChat write integration
   - Web conversations in shared storage
   - Bidirectional sync complete

5. **Phase 5 (Weeks 9-10):** Cross-platform context
   - Automatic conversation continuation
   - Manual conversation switching

6. **Phase 6 (Weeks 11-12):** MongoDB retirement
   - Migrate historical data
   - Single source of truth

**Total Timeline:** 12 weeks to fully unified experience

**Benefits:**
- True multi-platform continuity
- Start conversation anywhere, continue anywhere
- Single conversation history across all devices
- Consistent user experience
- Reduced infrastructure complexity (one database instead of two)
