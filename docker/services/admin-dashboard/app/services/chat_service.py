"""Chat service - conversation management for web chat interface."""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

import httpx

from ..database import get_pool
from ..config import ADMIN_SERVICE_URL

logger = logging.getLogger(__name__)


async def get_user_conversations(user_email: str, limit: int = 50) -> List[Dict[str, Any]]:
    """Get all conversations for a user, ordered by most recent."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch('''
            SELECT id, title, model, created_at, updated_at
            FROM conversations
            WHERE user_email = $1
            ORDER BY updated_at DESC
            LIMIT $2
        ''', user_email, limit)

        return [dict(row) for row in rows]


async def create_conversation(user_email: str, model: str, title: Optional[str] = None) -> int:
    """Create a new conversation and return its ID."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            INSERT INTO conversations (user_email, model, title)
            VALUES ($1, $2, $3)
            RETURNING id
        ''', user_email, model, title or "New Conversation")

        return row['id']


async def get_conversation(conversation_id: int, user_email: str) -> Optional[Dict[str, Any]]:
    """Get a conversation by ID, ensuring it belongs to the user."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT id, user_email, title, model, created_at, updated_at
            FROM conversations
            WHERE id = $1 AND user_email = $2
        ''', conversation_id, user_email)

        if row:
            return dict(row)
        return None


async def get_conversation_messages(conversation_id: int, user_email: str) -> List[Dict[str, Any]]:
    """Get all messages for a conversation, ensuring it belongs to the user."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        # First verify ownership
        owner = await conn.fetchval('''
            SELECT user_email FROM conversations WHERE id = $1
        ''', conversation_id)

        if owner != user_email:
            return []

        rows = await conn.fetch('''
            SELECT id, role, content, created_at
            FROM conversation_messages
            WHERE conversation_id = $1
            ORDER BY created_at ASC
        ''', conversation_id)

        return [dict(row) for row in rows]


async def add_message(conversation_id: int, role: str, content: str) -> int:
    """Add a message to a conversation."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            INSERT INTO conversation_messages (conversation_id, role, content)
            VALUES ($1, $2, $3)
            RETURNING id
        ''', conversation_id, role, content)

        # Update conversation timestamp
        await conn.execute('''
            UPDATE conversations SET updated_at = NOW() WHERE id = $1
        ''', conversation_id)

        return row['id']


async def update_conversation_title(conversation_id: int, title: str) -> bool:
    """Update the title of a conversation."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute('''
            UPDATE conversations SET title = $1 WHERE id = $2
        ''', title, conversation_id)

        return result == "UPDATE 1"


async def update_conversation_model(conversation_id: int, model: str) -> bool:
    """Update the model of a conversation."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute('''
            UPDATE conversations SET model = $1 WHERE id = $2
        ''', model, conversation_id)

        return result == "UPDATE 1"


async def delete_conversation(conversation_id: int, user_email: str) -> bool:
    """Delete a conversation, ensuring it belongs to the user."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        result = await conn.execute('''
            DELETE FROM conversations
            WHERE id = $1 AND user_email = $2
        ''', conversation_id, user_email)

        return result == "DELETE 1"


async def send_message_to_llm(
    user_email: str,
    model: str,
    messages: List[Dict[str, str]],
    rag_context: Optional[str] = None
) -> Dict[str, Any]:
    """Send a message to the LLM via admin-service and return the response."""

    # If RAG context is provided, prepend it as a system message
    if rag_context:
        context_message = {
            "role": "system",
            "content": f"Use the following context to answer the user's question:\n\n{rag_context}"
        }
        messages = [context_message] + messages

    # Call admin-service /chat endpoint
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{ADMIN_SERVICE_URL}/chat",
                json={
                    "model": model,
                    "messages": messages
                },
                headers={
                    "X-User-Email": user_email,
                    "Content-Type": "application/json"
                },
                timeout=120.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                error_detail = response.text
                try:
                    error_json = response.json()
                    error_detail = error_json.get("detail", error_detail)
                except:
                    pass

                return {
                    "error": True,
                    "status_code": response.status_code,
                    "message": error_detail
                }

        except httpx.TimeoutException:
            return {
                "error": True,
                "status_code": 504,
                "message": "Request timed out"
            }
        except Exception as e:
            logger.error(f"Error calling LLM: {e}")
            return {
                "error": True,
                "status_code": 500,
                "message": str(e)
            }


async def query_documents(user_email: str, query: str, top_k: int = 5) -> Optional[str]:
    """Query the user's documents and return relevant context."""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{ADMIN_SERVICE_URL}/rag/query",
                json={
                    "query": query,
                    "top_k": top_k
                },
                headers={
                    "X-User-Email": user_email,
                    "Content-Type": "application/json"
                },
                timeout=30.0
            )

            if response.status_code == 200:
                data = response.json()
                chunks = data.get("chunks", [])
                if chunks:
                    # Format context from chunks
                    context_parts = []
                    for i, chunk in enumerate(chunks, 1):
                        source = chunk.get("source", "Unknown")
                        content = chunk.get("content", "")
                        context_parts.append(f"[Source {i}: {source}]\n{content}")

                    return "\n\n---\n\n".join(context_parts)

            return None

        except Exception as e:
            logger.error(f"Error querying documents: {e}")
            return None


async def generate_title_from_message(
    user_email: str,
    model: str,
    first_message: str,
    assistant_response: Optional[str] = None
) -> str:
    """Generate a concise title summarizing the conversation using the LLM."""

    # Build a prompt to generate a title
    prompt_content = f"User: {first_message[:500]}"
    if assistant_response:
        prompt_content += f"\n\nAssistant: {assistant_response[:500]}"

    messages = [
        {
            "role": "system",
            "content": "Generate a very short title (3-6 words) that summarizes this conversation. Return ONLY the title, no quotes or punctuation at the end."
        },
        {
            "role": "user",
            "content": prompt_content
        }
    ]

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ADMIN_SERVICE_URL}/chat",
                json={
                    "model": model,
                    "messages": messages
                },
                headers={
                    "X-User-Email": user_email,
                    "Content-Type": "application/json"
                },
                timeout=30.0
            )

            if response.status_code == 200:
                data = response.json()
                choices = data.get("choices", [])
                if choices:
                    title = choices[0].get("message", {}).get("content", "").strip()
                    # Clean up the title
                    title = title.strip('"\'').strip()
                    if title and len(title) <= 60:
                        return title
    except Exception as e:
        logger.error(f"Error generating title: {e}")

    # Fallback: simple truncation
    title = first_message.strip().replace("\n", " ")
    if len(title) > 50:
        title = title[:47] + "..."

    return title if title else "New Conversation"
