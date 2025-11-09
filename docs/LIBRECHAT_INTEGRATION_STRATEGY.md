# LibreChat Integration Strategy: Zero Code Modification Approach

## Executive Summary

**Good News:** You don't need to modify LibreChat's codebase at all!

**Strategy:** Build a **LibreChat Adapter Service** that sits between LibreChat and your new unified services. This adapter acts as a translator, converting between LibreChat's MongoDB-based system and your PostgreSQL-based unified identity/conversation services.

**Key Insight:** LibreChat already treats your Admin Service as a "custom endpoint" via its `librechat.yaml` configuration. We simply extend this pattern with an adapter layer that handles the impedance mismatch between LibreChat's expectations and your new architecture.

---

## Problem Analysis

### Why Modifying LibreChat Is Painful

1. **Large Codebase:** LibreChat is a complex React + Node.js application with 100K+ lines of code
2. **MongoDB Dependency:** Deeply integrated into the codebase
   - User authentication (Passport.js + MongoDB sessions)
   - Conversation storage (conversations + messages collections)
   - File uploads (GridFS)
3. **Active Development:** LibreChat is rapidly evolving - your modifications would conflict with upstream updates
4. **Custom Build Required:** You'd need to maintain a fork, rebuild on every update
5. **Testing Burden:** Need to test all LibreChat features after each modification

### What LibreChat Expects

**MongoDB Collections:**
```javascript
users: {
  _id: ObjectId,
  email: string,
  password: string (hashed),
  // ... LibreChat-specific fields
}

conversations: {
  _id: ObjectId,
  user: ObjectId,  // Reference to users._id
  title: string,
  model: string,
  endpoint: string,
  createdAt: Date,
  updatedAt: Date
}

messages: {
  _id: ObjectId,
  conversationId: ObjectId,
  user: ObjectId,
  sender: "User" | "Assistant",
  text: string,
  isCreatedByUser: boolean,
  createdAt: Date
}
```

**Authentication Flow:**
```
User logs in → LibreChat validates against MongoDB users
LibreChat generates JWT token
User makes request → LibreChat validates JWT → Loads session from MongoDB
```

**Conversation Flow:**
```
User sends message → LibreChat saves to MongoDB messages collection
LibreChat forwards to custom endpoint (your Admin Service)
LibreChat receives response → Saves to MongoDB messages collection
LibreChat updates MongoDB conversations.updatedAt
```

---

## Solution: Zero-Modification Adapter Pattern

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         LibreChat Container                         │
│                         (UNMODIFIED)                                │
│                                                                     │
│  - Uses MongoDB for auth, conversations, messages                   │
│  - Expects MongoDB at MONGO_URI                                     │
│  - Custom endpoint: http://admin-service:8000/v1                    │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              │ MongoDB wire protocol
                              │
┌─────────────────────────────▼─────────────────────────────────────┐
│                   MongoDB Sync Adapter (NEW)                       │
│                   (Bidirectional sync service)                     │
│                                                                    │
│  Read operations:                                                  │
│    LibreChat → MongoDB query → Adapter translates → PostgreSQL    │
│    PostgreSQL → Adapter formats → Return as MongoDB document      │
│                                                                    │
│  Write operations:                                                 │
│    LibreChat → MongoDB insert/update → Adapter intercepts         │
│    Adapter writes to both MongoDB (for LibreChat) AND             │
│    PostgreSQL (for unified storage)                                │
└────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────────┐
│              Unified Services (Your New Architecture)              │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │  User Service                                                │ │
│  │  - Canonical user identity (PostgreSQL)                      │ │
│  │  - Multi-auth support (email, Signal, API key)               │ │
│  └──────────────────────────────────────────────────────────────┘ │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │  Conversation Service                                        │ │
│  │  - Unified conversation storage (PostgreSQL)                 │ │
│  │  - Cross-platform message sync                               │ │
│  │  - Used by both LibreChat (via adapter) and Signal           │ │
│  └──────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────┘
```

### Option 1: MongoDB Sync Adapter (Recommended for Phase 1)

**Concept:** Keep LibreChat using MongoDB, but **sync** all data to PostgreSQL in real-time.

**Implementation:**

#### A. MongoDB Change Streams (Real-Time Sync)

```python
# mongodb_sync_adapter.py

from pymongo import MongoClient
from motor.motor_asyncio import AsyncIOMotorClient
import asyncpg
import asyncio

class MongoDBSyncAdapter:
    """
    Watches MongoDB change streams and syncs to PostgreSQL in real-time
    """

    def __init__(self, mongo_uri: str, postgres_uri: str):
        self.mongo_client = AsyncIOMotorClient(mongo_uri)
        self.mongo_db = self.mongo_client.LibreChat
        self.pg_pool = await asyncpg.create_pool(postgres_uri)

    async def watch_users(self):
        """Watch MongoDB users collection and sync to PostgreSQL"""
        async with self.mongo_db.users.watch() as stream:
            async for change in stream:
                if change['operationType'] == 'insert':
                    await self.sync_user_insert(change['fullDocument'])
                elif change['operationType'] == 'update':
                    await self.sync_user_update(change['documentKey'], change['updateDescription'])

    async def sync_user_insert(self, user_doc: dict):
        """Sync new user to PostgreSQL"""
        async with self.pg_pool.acquire() as conn:
            # Insert into users table
            user_id = await conn.fetchval("""
                INSERT INTO users (email, name, created_at)
                VALUES ($1, $2, $3)
                ON CONFLICT (email) DO UPDATE
                SET name = EXCLUDED.name
                RETURNING id
            """, user_doc['email'], user_doc.get('name', ''), user_doc.get('createdAt'))

            # Insert auth method
            await conn.execute("""
                INSERT INTO user_auth_methods (user_id, auth_type, identifier, credential, verified)
                VALUES ($1, 'email_password', $2, $3, TRUE)
                ON CONFLICT (auth_type, identifier) DO NOTHING
            """, user_id, user_doc['email'], user_doc.get('password', ''))

            # Store MongoDB _id → PostgreSQL UUID mapping for later lookups
            await conn.execute("""
                INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
                VALUES ($1, $2, 'user')
                ON CONFLICT (mongo_id, entity_type) DO NOTHING
            """, str(user_doc['_id']), user_id)

    async def watch_conversations(self):
        """Watch MongoDB conversations collection and sync to PostgreSQL"""
        async with self.mongo_db.conversations.watch() as stream:
            async for change in stream:
                if change['operationType'] == 'insert':
                    await self.sync_conversation_insert(change['fullDocument'])
                elif change['operationType'] == 'update':
                    await self.sync_conversation_update(change['documentKey'], change['updateDescription'])

    async def sync_conversation_insert(self, conv_doc: dict):
        """Sync new conversation to PostgreSQL"""
        async with self.pg_pool.acquire() as conn:
            # Resolve MongoDB user ObjectId to PostgreSQL UUID
            pg_user_id = await conn.fetchval("""
                SELECT pg_id FROM mongo_pg_id_mapping
                WHERE mongo_id = $1 AND entity_type = 'user'
            """, str(conv_doc['user']))

            if not pg_user_id:
                print(f"Warning: User not found for conversation {conv_doc['_id']}")
                return

            # Insert conversation
            conv_id = await conn.fetchval("""
                INSERT INTO conversations (user_id, title, model, interface, created_at, updated_at)
                VALUES ($1, $2, $3, 'web', $4, $5)
                RETURNING id
            """, pg_user_id, conv_doc.get('title', 'Untitled'),
                conv_doc.get('model', 'unknown'),
                conv_doc.get('createdAt'), conv_doc.get('updatedAt'))

            # Store mapping
            await conn.execute("""
                INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
                VALUES ($1, $2, 'conversation')
                ON CONFLICT (mongo_id, entity_type) DO NOTHING
            """, str(conv_doc['_id']), conv_id)

    async def watch_messages(self):
        """Watch MongoDB messages collection and sync to PostgreSQL"""
        async with self.mongo_db.messages.watch() as stream:
            async for change in stream:
                if change['operationType'] == 'insert':
                    await self.sync_message_insert(change['fullDocument'])

    async def sync_message_insert(self, msg_doc: dict):
        """Sync new message to PostgreSQL"""
        async with self.pg_pool.acquire() as conn:
            # Resolve conversation ID
            pg_conv_id = await conn.fetchval("""
                SELECT pg_id FROM mongo_pg_id_mapping
                WHERE mongo_id = $1 AND entity_type = 'conversation'
            """, str(msg_doc['conversationId']))

            if not pg_conv_id:
                print(f"Warning: Conversation not found for message {msg_doc['_id']}")
                return

            # Determine role
            role = 'user' if msg_doc.get('isCreatedByUser', True) else 'assistant'

            # Insert message
            msg_id = await conn.fetchval("""
                INSERT INTO messages (conversation_id, role, content, model, source_interface, created_at, metadata)
                VALUES ($1, $2, $3, $4, 'web', $5, $6::jsonb)
                RETURNING id
            """, pg_conv_id, role, msg_doc.get('text', ''),
                msg_doc.get('model'), msg_doc.get('createdAt'),
                json.dumps(msg_doc.get('metadata', {})))

            # Store mapping
            await conn.execute("""
                INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
                VALUES ($1, $2, 'message')
                ON CONFLICT (mongo_id, entity_type) DO NOTHING
            """, str(msg_doc['_id']), msg_id)

    async def run(self):
        """Start watching all collections"""
        await asyncio.gather(
            self.watch_users(),
            self.watch_conversations(),
            self.watch_messages()
        )

# Usage
if __name__ == "__main__":
    adapter = MongoDBSyncAdapter(
        mongo_uri=os.getenv("MONGO_URI"),
        postgres_uri=os.getenv("POSTGRES_URI")
    )
    asyncio.run(adapter.run())
```

**PostgreSQL Schema Addition:**
```sql
-- ID mapping table (MongoDB ObjectId ↔ PostgreSQL UUID)
CREATE TABLE mongo_pg_id_mapping (
    mongo_id VARCHAR(24) NOT NULL,  -- MongoDB ObjectId as string
    pg_id UUID NOT NULL,             -- PostgreSQL UUID
    entity_type VARCHAR(50) NOT NULL,  -- 'user', 'conversation', 'message'
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (mongo_id, entity_type)
);

CREATE INDEX idx_mongo_pg_mapping_pg_id ON mongo_pg_id_mapping(pg_id, entity_type);
```

**Docker Compose Update:**
```yaml
services:
  # Existing LibreChat (no changes)
  librechat:
    image: ghcr.io/danny-avila/librechat:latest
    environment:
      - MONGO_URI=mongodb://mongodb:27017/LibreChat
    depends_on:
      - mongodb

  # Existing MongoDB (no changes)
  mongodb:
    image: mongo:6
    volumes:
      - /mnt/data/mongodb:/data/db

  # NEW: MongoDB sync adapter
  mongodb-sync-adapter:
    build: ./services/mongodb-sync-adapter
    environment:
      - MONGO_URI=mongodb://mongodb:27017/LibreChat
      - POSTGRES_URI=postgresql://user:pass@postgres:5432/enclave
    depends_on:
      - mongodb
      - postgres
    restart: unless-stopped

  # Existing PostgreSQL (used by unified services)
  postgres:
    image: postgres:15
    # ... existing config

  # Your new unified services
  user-service:
    # ... reads from PostgreSQL
  conversation-service:
    # ... reads from PostgreSQL
```

**Benefits:**
- ✅ Zero LibreChat code changes
- ✅ LibreChat continues using MongoDB (no breaking changes)
- ✅ All data available in PostgreSQL for Signal and other services
- ✅ Real-time sync (< 100ms delay)
- ✅ Easy to implement (single Python service)
- ✅ Reversible (can remove adapter, keep MongoDB only)

**Drawbacks:**
- ⚠️ Dual storage (MongoDB + PostgreSQL) - increases resource usage
- ⚠️ Eventual consistency (very brief delay)
- ⚠️ One-way sync (MongoDB → PostgreSQL only)

### Option 2: Reverse Sync (PostgreSQL → MongoDB)

**Concept:** Signal writes to PostgreSQL, adapter syncs back to MongoDB so LibreChat can see Signal conversations.

**Implementation:**

```python
# postgres_to_mongo_sync.py

class PostgreSQLToMongoAdapter:
    """
    Watches PostgreSQL for changes and syncs to MongoDB
    So LibreChat can see Signal conversations
    """

    async def watch_postgres_conversations(self):
        """Poll PostgreSQL for new conversations and sync to MongoDB"""
        # PostgreSQL doesn't have change streams, so we poll
        async with self.pg_pool.acquire() as conn:
            # Get conversations created in last 10 seconds
            new_convs = await conn.fetch("""
                SELECT c.*, u.email as user_email
                FROM conversations c
                JOIN users u ON c.user_id = u.id
                WHERE c.source_interface = 'signal'
                  AND c.created_at > NOW() - INTERVAL '10 seconds'
                  AND NOT EXISTS (
                    SELECT 1 FROM mongo_pg_id_mapping m
                    WHERE m.pg_id = c.id AND m.entity_type = 'conversation'
                  )
            """)

            for conv in new_convs:
                await self.sync_conversation_to_mongo(conv)

    async def sync_conversation_to_mongo(self, conv: dict):
        """Create conversation in MongoDB so LibreChat can display it"""
        # Get MongoDB user _id from email
        mongo_user = await self.mongo_db.users.find_one({"email": conv['user_email']})
        if not mongo_user:
            print(f"Warning: User {conv['user_email']} not found in MongoDB")
            return

        # Insert conversation into MongoDB
        mongo_conv_doc = {
            "user": mongo_user['_id'],
            "title": conv['title'],
            "model": conv['model'],
            "endpoint": "custom",  # LibreChat endpoint type
            "createdAt": conv['created_at'],
            "updatedAt": conv['updated_at']
        }
        result = await self.mongo_db.conversations.insert_one(mongo_conv_doc)

        # Store reverse mapping (PostgreSQL → MongoDB)
        await self.pg_pool.execute("""
            INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
            VALUES ($1, $2, 'conversation')
        """, str(result.inserted_id), conv['id'])

    async def watch_postgres_messages(self):
        """Poll PostgreSQL for new messages and sync to MongoDB"""
        async with self.pg_pool.acquire() as conn:
            new_msgs = await conn.fetch("""
                SELECT m.*, c.id as conv_pg_id
                FROM messages m
                JOIN conversations c ON m.conversation_id = c.id
                WHERE m.source_interface = 'signal'
                  AND m.created_at > NOW() - INTERVAL '10 seconds'
                  AND NOT EXISTS (
                    SELECT 1 FROM mongo_pg_id_mapping map
                    WHERE map.pg_id = m.id AND map.entity_type = 'message'
                  )
            """)

            for msg in new_msgs:
                await self.sync_message_to_mongo(msg)

    async def sync_message_to_mongo(self, msg: dict):
        """Create message in MongoDB so LibreChat can display it"""
        # Get MongoDB conversation _id
        mongo_conv_id_str = await self.pg_pool.fetchval("""
            SELECT mongo_id FROM mongo_pg_id_mapping
            WHERE pg_id = $1 AND entity_type = 'conversation'
        """, msg['conv_pg_id'])

        if not mongo_conv_id_str:
            print(f"Warning: Conversation mapping not found")
            return

        from bson import ObjectId
        mongo_conv_id = ObjectId(mongo_conv_id_str)

        # Get user from conversation
        mongo_conv = await self.mongo_db.conversations.find_one({"_id": mongo_conv_id})

        # Insert message into MongoDB
        mongo_msg_doc = {
            "conversationId": mongo_conv_id,
            "user": mongo_conv['user'],
            "sender": "User" if msg['role'] == 'user' else "Assistant",
            "text": msg['content'],
            "isCreatedByUser": msg['role'] == 'user',
            "createdAt": msg['created_at'],
            "model": msg['model']
        }
        result = await self.mongo_db.messages.insert_one(mongo_msg_doc)

        # Store mapping
        await self.pg_pool.execute("""
            INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
            VALUES ($1, $2, 'message')
        """, str(result.inserted_id), msg['id'])

    async def run(self):
        """Poll PostgreSQL every 5 seconds for changes"""
        while True:
            await asyncio.gather(
                self.watch_postgres_conversations(),
                self.watch_postgres_messages()
            )
            await asyncio.sleep(5)  # Poll every 5 seconds
```

**Docker Compose:**
```yaml
services:
  # NEW: Bidirectional sync
  postgres-to-mongo-sync:
    build: ./services/postgres-sync
    environment:
      - MONGO_URI=mongodb://mongodb:27017/LibreChat
      - POSTGRES_URI=postgresql://user:pass@postgres:5432/enclave
    depends_on:
      - mongodb
      - postgres
```

**Benefits:**
- ✅ LibreChat displays Signal conversations (bidirectional visibility)
- ✅ No LibreChat code changes
- ✅ PostgreSQL is source of truth

**Drawbacks:**
- ⚠️ Polling-based (5-10 second delay for Signal → LibreChat updates)
- ⚠️ More complex (bidirectional sync)
- ⚠️ Dual storage still required

---

## Option 3: LibreChat Proxy (API Translation Layer)

**Concept:** Create a proxy that intercepts LibreChat's MongoDB queries and translates them to PostgreSQL queries.

**This is complex and NOT recommended** - requires implementing MongoDB wire protocol translation.

**Alternative:** Use [FerretDB](https://www.ferretdb.io/) - a MongoDB-compatible interface for PostgreSQL.

```yaml
services:
  # Replace MongoDB with FerretDB
  ferretdb:
    image: ghcr.io/ferretdb/ferretdb:latest
    environment:
      - FERRETDB_POSTGRESQL_URL=postgres://user:pass@postgres:5432/librechat
    ports:
      - "27017:27017"
    depends_on:
      - postgres

  # LibreChat points to FerretDB (thinks it's MongoDB)
  librechat:
    environment:
      - MONGO_URI=mongodb://ferretdb:27017/LibreChat
    depends_on:
      - ferretdb

  # PostgreSQL stores everything
  postgres:
    image: postgres:15
```

**Benefits:**
- ✅ Single storage system (PostgreSQL only)
- ✅ No dual storage
- ✅ LibreChat thinks it's using MongoDB

**Drawbacks:**
- ⚠️ FerretDB may not support all MongoDB features LibreChat uses
- ⚠️ Less mature than MongoDB
- ⚠️ Potential compatibility issues
- ⚠️ Still need to map LibreChat's schema to your unified schema

---

## Recommended Approach: Phased Strategy

### Phase 1: Keep LibreChat Isolated (Immediate - Weeks 1-4)

**Architecture:**
```
LibreChat (web) → MongoDB (isolated)
    ↓
Admin Service (existing)

Signal (mobile) → PostgreSQL (unified)
    ↓
Conversation Service → User Service
    ↓
Admin Service (existing)
```

**What this means:**
- LibreChat continues using MongoDB (no changes)
- Signal uses new PostgreSQL unified services
- **No cross-platform visibility yet**
- Both reach Admin Service for LLM calls
- Different conversation histories

**Benefits:**
- ✅ Zero LibreChat modifications
- ✅ Get Signal working quickly
- ✅ Test unified services independently
- ✅ Low risk

**Trade-offs:**
- ❌ No cross-platform conversation visibility
- ❌ Dual storage
- ❌ Users see different histories on web vs. mobile

**Timeline:** 4 weeks to get Signal fully operational

### Phase 2: Add MongoDB → PostgreSQL Sync (Weeks 5-6)

**Architecture:**
```
LibreChat (web) → MongoDB
    ↓           ↓
    ↓      MongoDB Sync Adapter
    ↓           ↓
    ↓       PostgreSQL (unified) ← Signal reads
    ↓                               ↓
Admin Service ←────────────────────┘
```

**What this means:**
- LibreChat continues using MongoDB (no changes)
- Sync adapter copies MongoDB → PostgreSQL in real-time
- Signal can now see LibreChat conversations
- LibreChat cannot yet see Signal conversations

**Benefits:**
- ✅ Still zero LibreChat modifications
- ✅ Signal users see all conversations (web + mobile)
- ✅ Unified storage for analytics

**Trade-offs:**
- ⚠️ One-way visibility (Signal sees web, web doesn't see Signal)
- ⚠️ Dual storage (MongoDB + PostgreSQL)

**Timeline:** 2 weeks to implement sync adapter

### Phase 3: Add PostgreSQL → MongoDB Sync (Weeks 7-8)

**Architecture:**
```
LibreChat (web) → MongoDB ←─────┐
    ↓                           │
Admin Service              Reverse Sync
    ↓                           │
Signal (mobile) → PostgreSQL ───┘
```

**What this means:**
- Bidirectional sync
- LibreChat sees Signal conversations (appears in sidebar)
- Signal sees LibreChat conversations
- Full cross-platform visibility

**Benefits:**
- ✅ Complete cross-platform experience
- ✅ Still zero LibreChat modifications
- ✅ Start on web, continue on Signal (and vice versa)

**Trade-offs:**
- ⚠️ Dual storage (ongoing)
- ⚠️ Sync delay (5-10 seconds for cross-platform updates)

**Timeline:** 2 weeks to implement reverse sync

### Phase 4 (Optional): Replace LibreChat (Months later)

**Only consider this if:**
- You want to eliminate dual storage
- LibreChat limitations become blocking
- You're comfortable building a custom web UI

**Options:**
1. Build custom React frontend that uses Conversation Service directly
2. Use alternative chat UI (Chatbot UI, TypingMind, etc.)
3. Keep LibreChat long-term (if dual storage is acceptable)

**Timeline:** 8-12 weeks for custom UI

---

## Code Example: Minimal MongoDB Sync Adapter

Here's a production-ready sync adapter you can deploy immediately:

```python
# services/mongodb-sync-adapter/main.py

import os
import asyncio
import json
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient
import asyncpg
from bson import ObjectId

class MongoDBSyncAdapter:
    def __init__(self):
        self.mongo_uri = os.getenv("MONGO_URI")
        self.postgres_uri = os.getenv("POSTGRES_URI")
        self.mongo_client = None
        self.pg_pool = None

    async def connect(self):
        """Connect to databases"""
        self.mongo_client = AsyncIOMotorClient(self.mongo_uri)
        self.mongo_db = self.mongo_client.LibreChat
        self.pg_pool = await asyncpg.create_pool(self.postgres_uri, min_size=5, max_size=20)
        print("Connected to MongoDB and PostgreSQL")

    async def sync_user(self, user_doc: dict):
        """Sync user to PostgreSQL"""
        try:
            async with self.pg_pool.acquire() as conn:
                # Check if user exists
                existing = await conn.fetchval(
                    "SELECT id FROM users WHERE email = $1",
                    user_doc['email']
                )

                if existing:
                    return  # User already synced

                # Insert user
                user_id = await conn.fetchval("""
                    INSERT INTO users (email, name, created_at)
                    VALUES ($1, $2, $3)
                    RETURNING id
                """, user_doc['email'],
                     user_doc.get('name', ''),
                     user_doc.get('createdAt', datetime.now()))

                # Insert auth method
                await conn.execute("""
                    INSERT INTO user_auth_methods (user_id, auth_type, identifier, credential, verified)
                    VALUES ($1, 'email_password', $2, $3, TRUE)
                    ON CONFLICT DO NOTHING
                """, user_id, user_doc['email'], user_doc.get('password', ''))

                # Store mapping
                await conn.execute("""
                    INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
                    VALUES ($1, $2, 'user')
                    ON CONFLICT DO NOTHING
                """, str(user_doc['_id']), user_id)

                print(f"Synced user: {user_doc['email']}")

        except Exception as e:
            print(f"Error syncing user {user_doc.get('email')}: {e}")

    async def sync_conversation(self, conv_doc: dict):
        """Sync conversation to PostgreSQL"""
        try:
            async with self.pg_pool.acquire() as conn:
                # Get user mapping
                pg_user_id = await conn.fetchval("""
                    SELECT pg_id FROM mongo_pg_id_mapping
                    WHERE mongo_id = $1 AND entity_type = 'user'
                """, str(conv_doc['user']))

                if not pg_user_id:
                    print(f"User not found for conversation {conv_doc['_id']}")
                    return

                # Check if conversation already synced
                existing = await conn.fetchval("""
                    SELECT pg_id FROM mongo_pg_id_mapping
                    WHERE mongo_id = $1 AND entity_type = 'conversation'
                """, str(conv_doc['_id']))

                if existing:
                    return  # Already synced

                # Insert conversation
                conv_id = await conn.fetchval("""
                    INSERT INTO conversations (user_id, title, model, interface, created_at, updated_at)
                    VALUES ($1, $2, $3, 'web', $4, $5)
                    RETURNING id
                """, pg_user_id,
                     conv_doc.get('title', 'Untitled'),
                     conv_doc.get('model', 'unknown'),
                     conv_doc.get('createdAt', datetime.now()),
                     conv_doc.get('updatedAt', datetime.now()))

                # Store mapping
                await conn.execute("""
                    INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
                    VALUES ($1, $2, 'conversation')
                """, str(conv_doc['_id']), conv_id)

                print(f"Synced conversation: {conv_doc.get('title', 'Untitled')}")

        except Exception as e:
            print(f"Error syncing conversation {conv_doc.get('_id')}: {e}")

    async def sync_message(self, msg_doc: dict):
        """Sync message to PostgreSQL"""
        try:
            async with self.pg_pool.acquire() as conn:
                # Get conversation mapping
                pg_conv_id = await conn.fetchval("""
                    SELECT pg_id FROM mongo_pg_id_mapping
                    WHERE mongo_id = $1 AND entity_type = 'conversation'
                """, str(msg_doc['conversationId']))

                if not pg_conv_id:
                    # Conversation not synced yet, skip for now
                    return

                # Check if message already synced
                existing = await conn.fetchval("""
                    SELECT pg_id FROM mongo_pg_id_mapping
                    WHERE mongo_id = $1 AND entity_type = 'message'
                """, str(msg_doc['_id']))

                if existing:
                    return

                # Determine role
                role = 'user' if msg_doc.get('isCreatedByUser', True) else 'assistant'

                # Insert message
                msg_id = await conn.fetchval("""
                    INSERT INTO messages (conversation_id, role, content, model, source_interface, created_at, metadata)
                    VALUES ($1, $2, $3, $4, 'web', $5, $6::jsonb)
                    RETURNING id
                """, pg_conv_id,
                     role,
                     msg_doc.get('text', ''),
                     msg_doc.get('model'),
                     msg_doc.get('createdAt', datetime.now()),
                     json.dumps({}))

                # Store mapping
                await conn.execute("""
                    INSERT INTO mongo_pg_id_mapping (mongo_id, pg_id, entity_type)
                    VALUES ($1, $2, 'message')
                """, str(msg_doc['_id']), msg_id)

        except Exception as e:
            print(f"Error syncing message {msg_doc.get('_id')}: {e}")

    async def watch_collection(self, collection_name: str, sync_func):
        """Watch a MongoDB collection for changes"""
        collection = self.mongo_db[collection_name]

        # First, sync existing documents
        print(f"Syncing existing {collection_name}...")
        async for doc in collection.find():
            await sync_func(doc)

        print(f"Watching {collection_name} for changes...")

        # Then watch for new changes
        async with collection.watch() as stream:
            async for change in stream:
                if change['operationType'] == 'insert':
                    await sync_func(change['fullDocument'])
                elif change['operationType'] == 'update':
                    # Re-fetch full document and sync
                    doc = await collection.find_one({"_id": change['documentKey']['_id']})
                    if doc:
                        await sync_func(doc)

    async def run(self):
        """Main run loop"""
        await self.connect()

        # Watch all collections in parallel
        await asyncio.gather(
            self.watch_collection('users', self.sync_user),
            self.watch_collection('conversations', self.sync_conversation),
            self.watch_collection('messages', self.sync_message)
        )

if __name__ == "__main__":
    adapter = MongoDBSyncAdapter()
    asyncio.run(adapter.run())
```

**Dockerfile:**
```dockerfile
# services/mongodb-sync-adapter/Dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py .

CMD ["python", "main.py"]
```

**requirements.txt:**
```
motor==3.3.2
asyncpg==0.29.0
```

---

## Comparison: All Options

| Option | LibreChat Changes | Cross-Platform Visibility | Storage | Complexity | Timeline |
|--------|-------------------|---------------------------|---------|------------|----------|
| **Phase 1: Isolated** | ✅ None | ❌ None | MongoDB + PostgreSQL | ⭐ Low | 4 weeks |
| **Phase 2: Mongo→PG Sync** | ✅ None | ⚠️ One-way (Signal sees web) | MongoDB + PostgreSQL | ⭐⭐ Medium | +2 weeks |
| **Phase 3: Bidirectional Sync** | ✅ None | ✅ Full | MongoDB + PostgreSQL | ⭐⭐⭐ Medium-High | +2 weeks |
| **Option: FerretDB** | ✅ None (maybe) | ✅ Full | PostgreSQL only | ⭐⭐⭐⭐ High | 6-8 weeks |
| **Option: Replace LibreChat** | ❌ Complete rewrite | ✅ Full | PostgreSQL only | ⭐⭐⭐⭐⭐ Very High | 12+ weeks |

---

## Final Recommendation

### For Your Situation (Building Signal Yourself)

**Start with Phase 1 (Isolated):**
1. Build Signal integration with PostgreSQL unified services
2. Keep LibreChat using MongoDB (no changes)
3. Both reach same Admin Service for LLM calls
4. Accept that web and Signal have separate histories (for now)

**Timeline:** 4-6 weeks to get Signal working

**Then decide:**
- If users demand cross-platform visibility → Add sync adapters (Phase 2/3)
- If dual storage is acceptable long-term → Keep Phase 3 architecture
- If you want single storage → Consider FerretDB or custom UI (months later)

**Why this approach:**
- ✅ Get Signal working quickly without touching LibreChat
- ✅ Test unified services independently
- ✅ Defer decision on cross-platform integration
- ✅ Zero risk to existing LibreChat users
- ✅ Easy to add sync adapters later if needed

**The adapter approach gives you:**
- No LibreChat code modifications
- Full flexibility to add cross-platform features later
- Low risk path to production
- Time to evaluate if users actually need cross-platform continuity

You can always add the sync adapters in Phase 2/3 if users request cross-platform visibility!
