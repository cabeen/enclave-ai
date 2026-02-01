"""Chat router - web chat interface routes."""

import logging
import json
import gzip
import io
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, Response

import httpx

from ..auth import require_auth
from ..services import chat_service
from ..config import ADMIN_SERVICE_URL

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])

# Patterns that indicate embedding models (not suitable for chat)
EMBEDDING_MODEL_PATTERNS = ['embed', 'embedding', 'nomic-embed']


def filter_chat_models(models: list) -> list:
    """Filter out embedding models from the model list."""
    return [
        m for m in models
        if not any(pattern in m.lower() for pattern in EMBEDDING_MODEL_PATTERNS)
    ]


@router.get("", response_class=HTMLResponse)
async def chat_page(request: Request):
    """Render the chat interface."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Get user's conversations
    conversations = await chat_service.get_user_conversations(user['email'])

    # Get available models for the user (excluding embedding models)
    models = []
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{ADMIN_SERVICE_URL}/user/{user['email']}/models",
                timeout=10.0
            )
            if response.status_code == 200:
                data = response.json()
                models = filter_chat_models(data.get("models", []))
    except Exception as e:
        logger.error(f"Error fetching models: {e}")
        models = ["anthropic/claude-sonnet-4-20250514"]  # Fallback

    return templates.TemplateResponse("chat.html", {
        "request": request,
        "user": user,
        "conversations": conversations,
        "models": models,
        "current_conversation": None,
        "messages": []
    })


@router.get("/{conversation_id}", response_class=HTMLResponse)
async def chat_conversation(request: Request, conversation_id: int):
    """Render the chat interface with a specific conversation loaded."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Get the conversation
    conversation = await chat_service.get_conversation(conversation_id, user['email'])
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Get user's conversations for sidebar
    conversations = await chat_service.get_user_conversations(user['email'])

    # Get messages for this conversation
    messages = await chat_service.get_conversation_messages(conversation_id, user['email'])

    # Get available models for the user (excluding embedding models)
    models = []
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{ADMIN_SERVICE_URL}/user/{user['email']}/models",
                timeout=10.0
            )
            if response.status_code == 200:
                data = response.json()
                models = filter_chat_models(data.get("models", []))
    except Exception as e:
        logger.error(f"Error fetching models: {e}")
        models = ["anthropic/claude-sonnet-4-20250514"]

    return templates.TemplateResponse("chat.html", {
        "request": request,
        "user": user,
        "conversations": conversations,
        "models": models,
        "current_conversation": conversation,
        "messages": messages
    })


@router.post("/new")
async def new_conversation(
    request: Request,
    model: str = Form(...)
):
    """Create a new conversation."""
    user = await require_auth(request)
    conversation_id = await chat_service.create_conversation(user['email'], model)

    return {"conversation_id": conversation_id, "redirect": f"/chat/{conversation_id}"}


@router.post("/{conversation_id}/message", response_class=HTMLResponse)
async def send_message(
    request: Request,
    conversation_id: int,
    content: str = Form(...),
    model: Optional[str] = Form(None),
    search_docs: str = Form("false")
):
    """Send a message and get a response."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Verify conversation ownership
    conversation = await chat_service.get_conversation(conversation_id, user['email'])
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Update model if changed
    use_model = model or conversation['model']
    if model and model != conversation['model']:
        await chat_service.update_conversation_model(conversation_id, model)

    # Search documents if checkbox is checked
    rag_context = None
    if search_docs.lower() == "true":
        rag_context = await chat_service.query_documents(user['email'], content)

    # Save user message
    await chat_service.add_message(conversation_id, "user", content)

    # Get conversation history for context
    messages = await chat_service.get_conversation_messages(conversation_id, user['email'])

    # Format messages for LLM
    llm_messages = [{"role": m['role'], "content": m['content']} for m in messages]

    # Send to LLM
    response = await chat_service.send_message_to_llm(
        user['email'],
        use_model,
        llm_messages,
        rag_context=rag_context
    )

    if response.get("error"):
        assistant_content = f"Error: {response.get('message', 'Unknown error')}"
    else:
        # Extract assistant message from response
        choices = response.get("choices", [])
        if choices:
            assistant_content = choices[0].get("message", {}).get("content", "No response")
        else:
            assistant_content = "No response from model"

    # Save assistant message
    await chat_service.add_message(conversation_id, "assistant", assistant_content)

    # Update conversation title if this is the first message
    if len(messages) <= 1:
        title = await chat_service.generate_title_from_message(
            user['email'], use_model, content, assistant_content
        )
        await chat_service.update_conversation_title(conversation_id, title)

    # Return the new messages as HTML partial
    return templates.TemplateResponse("partials/chat_messages.html", {
        "request": request,
        "messages": [
            {"role": "user", "content": content},
            {"role": "assistant", "content": assistant_content}
        ],
        "rag_context": rag_context is not None
    })


@router.post("/{conversation_id}/stream")
async def stream_message(
    request: Request,
    conversation_id: int
):
    """Stream a message response using Server-Sent Events."""
    user = await require_auth(request)

    # Parse form data
    form = await request.form()
    content = form.get("content", "")
    model = form.get("model")
    search_docs = form.get("search_docs", "false")

    # Verify conversation ownership
    conversation = await chat_service.get_conversation(conversation_id, user['email'])
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    use_model = model or conversation['model']
    if model and model != conversation['model']:
        await chat_service.update_conversation_model(conversation_id, model)

    # Search documents if checkbox is checked
    rag_context = None
    if str(search_docs).lower() == "true":
        rag_context = await chat_service.query_documents(user['email'], content)

    # Save user message
    await chat_service.add_message(conversation_id, "user", content)

    # Get conversation history
    messages = await chat_service.get_conversation_messages(conversation_id, user['email'])
    llm_messages = [{"role": m['role'], "content": m['content']} for m in messages]

    async def event_generator():
        full_response = ""

        try:
            # If RAG context, prepend it
            if rag_context:
                context_message = {
                    "role": "system",
                    "content": f"Use the following context to answer the user's question:\n\n{rag_context}"
                }
                stream_messages = [context_message] + llm_messages
            else:
                stream_messages = llm_messages

            async with httpx.AsyncClient() as client:
                async with client.stream(
                    "POST",
                    f"{ADMIN_SERVICE_URL}/chat/stream",
                    json={
                        "model": use_model,
                        "messages": stream_messages,
                        "stream": True
                    },
                    headers={
                        "X-User-Email": user['email'],
                        "Content-Type": "application/json"
                    },
                    timeout=120.0
                ) as response:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data = line[6:]
                            if data == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data)
                                delta = chunk.get("choices", [{}])[0].get("delta", {})
                                content_chunk = delta.get("content", "")
                                if content_chunk:
                                    full_response += content_chunk
                                    yield f"data: {json.dumps({'content': content_chunk})}\n\n"
                            except json.JSONDecodeError:
                                continue

        except Exception as e:
            logger.error(f"Streaming error: {e}")
            error_msg = f"Error: {str(e)}"
            full_response = error_msg
            yield f"data: {json.dumps({'content': error_msg, 'error': True})}\n\n"

        # Save assistant message after streaming
        if full_response:
            await chat_service.add_message(conversation_id, "assistant", full_response)

        # Update title if first exchange
        if len(messages) <= 1:
            title = await chat_service.generate_title_from_message(
                user['email'], use_model, content, full_response
            )
            await chat_service.update_conversation_title(conversation_id, title)

        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


@router.delete("/{conversation_id}")
async def delete_conversation(
    request: Request,
    conversation_id: int
):
    """Delete a conversation."""
    user = await require_auth(request)
    success = await chat_service.delete_conversation(conversation_id, user['email'])
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")

    return {"success": True}


@router.post("/{conversation_id}/title")
async def update_title(
    request: Request,
    conversation_id: int,
    title: str = Form(...)
):
    """Update conversation title."""
    user = await require_auth(request)
    conversation = await chat_service.get_conversation(conversation_id, user['email'])
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await chat_service.update_conversation_title(conversation_id, title)
    return {"success": True}


@router.get("/export/all")
async def export_chats(request: Request):
    """Export all conversations as a compressed JSON file."""
    user = await require_auth(request)

    # Get all conversations for the user
    conversations = await chat_service.get_user_conversations(user['email'])

    # Build export data structure
    export_data = {
        "export_version": "1.0",
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "user_email": user['email'],
        "conversation_count": len(conversations),
        "conversations": []
    }

    # Get messages for each conversation
    for conv in conversations:
        messages = await chat_service.get_conversation_messages(conv['id'], user['email'])

        conv_data = {
            "id": conv['id'],
            "title": conv['title'],
            "model": conv.get('model', 'unknown'),
            "created_at": conv['created_at'].isoformat() if conv.get('created_at') else None,
            "updated_at": conv['updated_at'].isoformat() if conv.get('updated_at') else None,
            "message_count": len(messages),
            "messages": [
                {
                    "role": msg['role'],
                    "content": msg['content'],
                    "created_at": msg['created_at'].isoformat() if msg.get('created_at') else None
                }
                for msg in messages
            ]
        }
        export_data["conversations"].append(conv_data)

    # Convert to JSON and compress with gzip
    json_bytes = json.dumps(export_data, indent=2, ensure_ascii=False).encode('utf-8')

    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb') as gz:
        gz.write(json_bytes)

    compressed_data = buffer.getvalue()

    # Generate filename with timestamp
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"enclave_chats_export_{timestamp}.json.gz"

    return Response(
        content=compressed_data,
        media_type="application/gzip",
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )
