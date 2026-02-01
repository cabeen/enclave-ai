"""
Signal Adapter Service for Enclave AI
Bridges Signal messaging with the Admin Control Service
"""

from fastapi import FastAPI, Request, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import httpx
import redis
import json
import os
import logging
import asyncio
import websockets
import base64
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

app = FastAPI(title="Enclave AI - Signal Adapter")

# Configuration
SIGNAL_CLI_REST_API_URL = os.getenv("SIGNAL_CLI_REST_API_URL", "http://signal-cli-rest-api:8080")
SIGNAL_PHONE_NUMBER = os.getenv("SIGNAL_PHONE_NUMBER")
ADMIN_SERVICE_URL = os.getenv("ADMIN_SERVICE_URL", "http://admin-service:8000")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

# Redis connection
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD if REDIS_PASSWORD else None,
    decode_responses=True
)

# Context TTL (24 hours)
CONTEXT_TTL = 86400


class SignalMessage(BaseModel):
    """Incoming Signal message from signal-cli-rest-api webhook"""
    envelope: Dict[str, Any]


class SignalCommand(BaseModel):
    """Parsed Signal command"""
    command: str
    args: List[str] = []


def parse_command(text: str) -> Optional[SignalCommand]:
    """Parse Signal message for commands"""
    text = text.strip()
    if not text.startswith("/"):
        return None

    parts = text[1:].split(maxsplit=1)
    command = parts[0].lower()
    args = parts[1].split() if len(parts) > 1 else []

    return SignalCommand(command=command, args=args)


def get_conversation_key(sender_id: str, model: Optional[str] = None) -> str:
    """Get Redis key for conversation context

    Args:
        sender_id: Signal sender UUID
        model: Optional model name for per-model context separation
    """
    if model:
        # Replace slashes to avoid Redis key issues: ollama/llama3.1:8b -> ollama:llama3.1:8b
        safe_model = model.replace("/", ":")
        return f"signal:context:{sender_id}:{safe_model}"
    return f"signal:context:{sender_id}"


def get_rate_limit_key(phone_number: str, window: str) -> str:
    """Get Redis key for rate limiting"""
    return f"signal:ratelimit:{phone_number}:{window}"


def get_uuid_mapping_key(uuid: str) -> str:
    """Get Redis key for UUID to email mapping"""
    return f"signal:uuid_to_email:{uuid}"


def save_uuid_user_mapping(uuid: str, email: str):
    """Save UUID to user email mapping in Redis (permanent)"""
    key = get_uuid_mapping_key(uuid)
    redis_client.set(key, email)
    logger.info(f"Saved UUID→email mapping: {uuid} → {email}")


def get_email_from_uuid(uuid: str) -> Optional[str]:
    """Get user email from UUID mapping"""
    key = get_uuid_mapping_key(uuid)
    email = redis_client.get(key)
    return email


def get_conversation_context(sender_id: str, model: Optional[str] = None) -> List[Dict]:
    """Retrieve conversation context from Redis

    Args:
        sender_id: Signal sender UUID
        model: Optional model name for per-model context
    """
    key = get_conversation_key(sender_id, model)
    context_json = redis_client.get(key)

    if context_json:
        return json.loads(context_json)
    return []


def save_conversation_context(sender_id: str, context: List[Dict], model: Optional[str] = None):
    """Save conversation context to Redis

    Args:
        sender_id: Signal sender UUID
        context: Conversation messages
        model: Optional model name for per-model context
    """
    key = get_conversation_key(sender_id, model)
    redis_client.setex(
        key,
        CONTEXT_TTL,
        json.dumps(context)
    )


def add_to_context(sender_id: str, role: str, content: str, model: Optional[str] = None):
    """Add message to conversation context

    Args:
        sender_id: Signal sender UUID
        role: Message role (user/assistant)
        content: Message content
        model: Optional model name for per-model context
    """
    context = get_conversation_context(sender_id, model)
    context.append({
        "role": role,
        "content": content,
        "timestamp": datetime.utcnow().isoformat()
    })

    # Keep only last 20 messages (10 exchanges)
    if len(context) > 20:
        context = context[-20:]

    save_conversation_context(sender_id, context, model)


def clear_context(sender_id: str, model: Optional[str] = None):
    """Clear conversation context

    Args:
        sender_id: Signal sender UUID
        model: Optional model name. If None, clears all contexts for this sender
    """
    if model:
        # Clear specific model's context
        key = get_conversation_key(sender_id, model)
        redis_client.delete(key)
    else:
        # Clear all model contexts for this sender
        pattern = f"signal:context:{sender_id}:*"
        keys = redis_client.keys(pattern)
        if keys:
            redis_client.delete(*keys)
        # Also clear the base context key (legacy/no-model context)
        base_key = get_conversation_key(sender_id)
        redis_client.delete(base_key)


def check_rate_limit(phone_number: str, limits: Dict[str, int]) -> tuple[bool, str]:
    """
    Check if user is within rate limits
    Returns: (is_allowed, error_message)
    """
    # Check hourly limit
    hour_key = get_rate_limit_key(phone_number, "hour")
    hour_count = redis_client.get(hour_key)

    if hour_count and int(hour_count) >= limits.get("messages_per_hour", 50):
        return False, "Hourly message limit reached. Please try again later."

    # Check daily limit
    day_key = get_rate_limit_key(phone_number, "day")
    day_count = redis_client.get(day_key)

    if day_count and int(day_count) >= limits.get("messages_per_day", 500):
        return False, "Daily message limit reached. Please try again tomorrow."

    return True, ""


def increment_rate_limit(phone_number: str):
    """Increment rate limit counters"""
    hour_key = get_rate_limit_key(phone_number, "hour")
    day_key = get_rate_limit_key(phone_number, "day")

    # Increment hourly counter (1 hour TTL)
    redis_client.incr(hour_key)
    redis_client.expire(hour_key, 3600)

    # Increment daily counter (24 hour TTL)
    redis_client.incr(day_key)
    redis_client.expire(day_key, 86400)


async def resolve_uuid_to_phone(uuid: str) -> Optional[str]:
    """Resolve Signal UUID to phone number using contacts API"""
    url = f"{SIGNAL_CLI_REST_API_URL}/v1/identities/{SIGNAL_PHONE_NUMBER}/{uuid}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=10.0)
            if response.status_code == 200:
                data = response.json()
                phone = data.get("number")
                if phone:
                    logger.info(f"Resolved UUID {uuid} to phone {phone}")
                    return phone
            logger.warning(f"Could not resolve UUID {uuid} to phone number")
            return None
        except Exception as e:
            logger.error(f"Failed to resolve UUID {uuid}: {e}")
            return None


async def add_signal_contact(uuid: str, name: str):
    """Add or update a contact in Signal CLI"""
    url = f"{SIGNAL_CLI_REST_API_URL}/v1/contacts/{SIGNAL_PHONE_NUMBER}"

    payload = {
        "recipient": uuid,
        "name": name
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.put(url, json=payload, timeout=10.0)
            response.raise_for_status()
            logger.info(f"Added/updated contact: {name} ({uuid})")
        except Exception as e:
            logger.warning(f"Failed to add contact {name}: {e}")
            # Don't raise - this is not critical


async def send_signal_message(phone_or_uuid: str, message: str, quote_timestamp: int = None, quote_author: str = None, quote_text: str = None):
    """Send a Signal message via signal-cli-rest-api with optional threading support"""
    url = f"{SIGNAL_CLI_REST_API_URL}/v2/send"

    payload = {
        "message": message,
        "number": SIGNAL_PHONE_NUMBER,
        "recipients": [phone_or_uuid]
    }

    # Add quote for message threading
    if quote_timestamp and quote_author:
        payload["quote_timestamp"] = quote_timestamp
        payload["quote_author"] = quote_author
        if quote_text:
            payload["quote_text"] = quote_text
        logger.debug(f"Including quote: timestamp={quote_timestamp}, author={quote_author}")

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload, timeout=30.0)
            response.raise_for_status()
            logger.info(f"Sent message to {phone_or_uuid}")
        except Exception as e:
            logger.error(f"Failed to send message to {phone_or_uuid}: {e}")
            raise


async def fetch_attachment(attachment_id: str) -> Optional[tuple[bytes, str]]:
    """Fetch attachment data from signal-cli-rest-api

    Args:
        attachment_id: The attachment ID from the message

    Returns:
        Tuple of (image_bytes, content_type) or None if failed
    """
    url = f"{SIGNAL_CLI_REST_API_URL}/v1/attachments/{attachment_id}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=30.0)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "application/octet-stream")
            logger.info(f"Fetched attachment {attachment_id}: {len(response.content)} bytes, type: {content_type}")
            return response.content, content_type
        except Exception as e:
            logger.error(f"Failed to fetch attachment {attachment_id}: {e}")
            return None


def is_vision_model(model_name: str) -> bool:
    """Check if a model supports vision/image inputs"""
    vision_models = [
        "llama3.2-vision",
        "llava",
        "moondream",
        "bakllava",
        "gpt-4-vision",
        "gpt-4o",
        "gpt-4-turbo",
        "claude-3",
        "claude-sonnet",  # Claude Sonnet 4+ supports vision
        "claude-opus",    # Claude Opus supports vision
        "gemini",
    ]
    model_lower = model_name.lower()
    return any(vm in model_lower for vm in vision_models)


async def get_user_by_email(email: str) -> Optional[Dict]:
    """Get user configuration from admin service by email"""
    url = f"{ADMIN_SERVICE_URL}/user/{email}"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=10.0)
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to get user by email {email}: {e}")
            return None


async def verify_registration_password(password: str) -> Optional[Dict]:
    """Verify registration password and return user if valid and unused"""
    url = f"{ADMIN_SERVICE_URL}/signal/verify-password"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                url,
                json={"password": password},
                timeout=10.0
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to verify registration password: {e}")
            return None


async def mark_password_used(email: str):
    """Mark registration password as used for a user"""
    url = f"{ADMIN_SERVICE_URL}/signal/mark-password-used"

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                url,
                json={"email": email},
                timeout=10.0
            )
            response.raise_for_status()
            logger.info(f"Marked registration password as used for {email}")
        except Exception as e:
            logger.error(f"Failed to mark password as used for {email}: {e}")


async def call_llm(user_email: str, sender_id: str, message: str, model: Optional[str] = None, images: Optional[List[Dict]] = None) -> str:
    """Call admin service to get LLM response

    Args:
        user_email: User's email address
        sender_id: Signal sender UUID
        message: User message
        model: Model to use for completion
        images: Optional list of image dicts with 'data' (base64) and 'media_type' keys
    """
    selected_model = model or "ollama/llama3.1:8b"

    # Get conversation context for this specific model
    context = get_conversation_context(sender_id, selected_model)

    # Build messages array
    messages = []
    for msg in context:
        messages.append({
            "role": msg["role"],
            "content": msg["content"]
        })

    # Build current user message content
    if images and is_vision_model(selected_model):
        # Multimodal message with images
        content = []

        # Add text first if present
        if message:
            content.append({
                "type": "text",
                "text": message
            })
        else:
            # Default prompt for image-only messages
            content.append({
                "type": "text",
                "text": "What's in this image?"
            })

        # Add images
        for img in images:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:{img['media_type']};base64,{img['data']}"
                }
            })

        messages.append({
            "role": "user",
            "content": content
        })
        logger.info(f"Built multimodal message with {len(images)} image(s)")
    else:
        # Text-only message
        messages.append({
            "role": "user",
            "content": message
        })

    # Call admin service
    url = f"{ADMIN_SERVICE_URL}/v1/chat/completions"

    logger.info(f"Sending to LLM - model: {selected_model}, user: {user_email}, has_images: {bool(images)}")

    payload = {
        "model": selected_model,
        "messages": messages,
        "user": user_email  # For LiteLLM Langfuse user attribution
    }

    headers = {
        "X-User-Email": user_email,
        "X-Signal-Phone": sender_id,
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, json=payload, headers=headers, timeout=120.0)
            response.raise_for_status()
            result = response.json()

            # Extract assistant response
            assistant_message = result["choices"][0]["message"]["content"]

            # Save to context (per-model) - only save text for context, not images
            context_message = message if message else "[Image]"
            add_to_context(sender_id, "user", context_message, selected_model)
            add_to_context(sender_id, "assistant", assistant_message, selected_model)

            # Track message counts for /usage
            today = datetime.now().strftime("%Y-%m-%d")
            month = datetime.now().strftime("%Y-%m")
            # Daily counter expires after 2 days, monthly after 35 days
            redis_client.incr(f"signal:messages:{sender_id}:{today}")
            redis_client.expire(f"signal:messages:{sender_id}:{today}", 172800)  # 2 days
            redis_client.incr(f"signal:messages:{sender_id}:{month}")
            redis_client.expire(f"signal:messages:{sender_id}:{month}", 3024000)  # 35 days

            return assistant_message

        except httpx.HTTPStatusError as e:
            if e.response.status_code == 403:
                return "❌ You don't have permission to use that model."
            elif e.response.status_code == 429:
                return "❌ Budget limit reached. Please contact your administrator."
            else:
                logger.error(f"LLM call failed: {e}")
                return "❌ Sorry, there was an error processing your request."
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return "❌ Sorry, there was an error processing your request."


async def handle_command(sender_id: str, user: Dict, command: SignalCommand) -> str:
    """Handle Signal bot commands

    Args:
        sender_id: Signal sender UUID
        user: User configuration dict
        command: Parsed command
    """
    cmd = command.command

    if cmd == "help":
        return """🤖 **Enclave AI Commands**

/help - Show this help message
/models - List all available models
/model - Show current model
/model <number> - Switch by number (e.g., /model 2)
/model <name> - Switch by name
/usage - Show your usage statistics
/status - Show current model and settings
/clear - Clear current model's context
/clear all - Clear all models' context
/new - Start a new conversation (alias for /clear)

Just send a message to chat with the AI!

💡 **Note:** Each model has its own conversation history."""

    elif cmd == "models":
        # Get models available to this user from admin service
        url = f"{ADMIN_SERVICE_URL}/user/{user['email']}/models"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, timeout=10.0)
                response.raise_for_status()
                models_data = response.json()

                models = models_data.get("models", [])
                has_full_access = models_data.get("has_full_access", False)

                # Get current model to highlight it
                current_model = redis_client.get(f"signal:model:{sender_id}") or "ollama/llama3.1:8b"

                # Store the full model list in Redis for numbered selection
                redis_client.setex(f"signal:model_list:{sender_id}", CONTEXT_TTL, json.dumps(models))

                # Helper to format model line with current indicator
                def format_model(num, model):
                    if model == current_model:
                        return f"  {num}. {model} ◀"
                    return f"  {num}. {model}"

                # Categorize models by type
                local_models = [(i+1, m) for i, m in enumerate(models) if m.startswith("ollama/")]
                bedrock_models = [(models.index(m)+1, m) for m in models if m.startswith("bedrock/")]
                anthropic_models = [(models.index(m)+1, m) for m in models if m.startswith("anthropic/")]
                openai_models = [(models.index(m)+1, m) for m in models if m.startswith("gpt-") or m.startswith("o1-")]
                gemini_models = [(models.index(m)+1, m) for m in models if m.startswith("gemini/")]
                other_models = [(models.index(m)+1, m) for m in models if not any(
                    m.startswith(prefix) for prefix in ["ollama/", "bedrock/", "anthropic/", "gpt-", "gemini/", "o1-"]
                )]

                # Build response
                response_text = "📋 **Available Models:**\n\n"

                if local_models:
                    response_text += "**🏠 Local (Private):**\n"
                    for num, model in local_models:
                        response_text += format_model(num, model) + "\n"
                    response_text += "\n"

                if bedrock_models:
                    response_text += "**☁️ AWS Bedrock (Your Account):**\n"
                    for num, model in bedrock_models:
                        response_text += format_model(num, model) + "\n"
                    response_text += "\n"

                if anthropic_models:
                    response_text += "**🧠 Anthropic Direct API:**\n"
                    for num, model in anthropic_models:
                        response_text += format_model(num, model) + "\n"
                    response_text += "\n"

                if openai_models:
                    response_text += "**🤖 OpenAI:**\n"
                    for num, model in openai_models:
                        response_text += format_model(num, model) + "\n"
                    response_text += "\n"

                if gemini_models:
                    response_text += "**🔮 Google Gemini:**\n"
                    for num, model in gemini_models:
                        response_text += format_model(num, model) + "\n"
                    response_text += "\n"

                if other_models:
                    response_text += "**🌐 Other:**\n"
                    for num, model in other_models:
                        response_text += format_model(num, model) + "\n"
                    response_text += "\n"

                response_text += "💡 Use `/model <number>` or `/model <name>` to switch"

                return response_text

            except Exception as e:
                logger.error(f"Failed to get models: {e}")
                # Fallback to simple list
                allowed_models = user.get("allowed_models", [])
                current_model = redis_client.get(f"signal:model:{sender_id}") or "ollama/llama3.1:8b"
                if "*" in allowed_models:
                    return f"📋 **Available Models:**\n\nAll models available\nCurrent: {current_model}\n\nUse `/model <name>` to switch"
                else:
                    models_list = "\n".join([
                        f"{i+1}. {m} ◀" if m == current_model else f"{i+1}. {m}"
                        for i, m in enumerate(allowed_models)
                    ])
                    # Store fallback list too
                    redis_client.setex(f"signal:model_list:{sender_id}", CONTEXT_TTL, json.dumps(allowed_models))
                    return f"📋 **Available Models:**\n\n{models_list}\n\nUse `/model <number>` or `/model <name>` to switch"

    elif cmd == "model":
        # If no arguments, show current model
        if not command.args:
            current_model = redis_client.get(f"signal:model:{sender_id}") or "ollama/llama3.1:8b"

            # Try to get the model number if model list exists
            model_display = current_model
            model_list_json = redis_client.get(f"signal:model_list:{sender_id}")
            if model_list_json:
                try:
                    model_list = json.loads(model_list_json)
                    if current_model in model_list:
                        model_num = model_list.index(current_model) + 1
                        model_display = f"#{model_num} - {current_model}"
                except:
                    pass

            return f"""🤖 **Current Model:**

{model_display}

💡 Use `/model <number>` or `/model <name>` to switch
Use `/models` to see all available models"""

        model_input = command.args[0]

        # Check if input is a number
        if model_input.isdigit():
            model_number = int(model_input)

            # Retrieve the model list from Redis
            model_list_json = redis_client.get(f"signal:model_list:{sender_id}")
            if not model_list_json:
                return "❌ Please run `/models` first to see the numbered list."

            try:
                model_list = json.loads(model_list_json)

                # Check if number is valid
                if model_number < 1 or model_number > len(model_list):
                    return f"❌ Invalid model number. Please choose between 1 and {len(model_list)}.\n\nUse `/models` to see the list."

                # Get model name (model_number is 1-indexed)
                model_name = model_list[model_number - 1]

            except (json.JSONDecodeError, IndexError) as e:
                logger.error(f"Failed to parse model list: {e}")
                return "❌ Error retrieving model list. Please run `/models` again."
        else:
            # Treat as model name
            model_name = model_input

        # Store preferred model in Redis
        redis_client.setex(f"signal:model:{sender_id}", CONTEXT_TTL, model_name)
        return f"✅ Switched to model: {model_name}"

    elif cmd == "usage":
        # Get local usage stats from Redis
        current_model = redis_client.get(f"signal:model:{sender_id}") or "ollama/llama3.1:8b"

        # Get message counts (tracked per user)
        today = datetime.now().strftime("%Y-%m-%d")
        month = datetime.now().strftime("%Y-%m")
        messages_today = int(redis_client.get(f"signal:messages:{sender_id}:{today}") or 0)
        messages_month = int(redis_client.get(f"signal:messages:{sender_id}:{month}") or 0)

        # Get context size for current model
        context_count = len(get_conversation_context(sender_id, current_model))

        # Get budget info from admin service (may be zeros)
        budget_info = ""
        url = f"{ADMIN_SERVICE_URL}/user/{user['email']}/stats"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, timeout=5.0)
                if response.status_code == 200:
                    stats = response.json()
                    if stats.get('budget', 0) > 0:
                        budget_info = f"\n\nBudget: ${stats['budget']:.2f}/month\nSpend: ${stats.get('current_spend', 0):.2f}"
            except:
                pass

        return f"""📊 **Usage Statistics**

Current model: {current_model}
Context messages: {context_count}

Messages today: {messages_today}
Messages this month: {messages_month}{budget_info}

For detailed analytics, visit Langfuse dashboard."""

    elif cmd == "status":
        current_model = redis_client.get(f"signal:model:{sender_id}") or "ollama/llama3.1:8b"
        context_count = len(get_conversation_context(sender_id, current_model))

        # Try to get the model number if model list exists
        model_display = current_model
        model_list_json = redis_client.get(f"signal:model_list:{sender_id}")
        if model_list_json:
            try:
                model_list = json.loads(model_list_json)
                if current_model in model_list:
                    model_num = model_list.index(current_model) + 1
                    model_display = f"#{model_num} - {current_model}"
            except:
                pass

        return f"""⚙️ **Current Status**

Model: {model_display}
Context: {context_count} messages (for this model)
Privacy: {user.get('privacy_mode', 'balanced')}
Role: {user.get('role', 'standard')}"""

    elif cmd in ["clear", "new"]:
        # Check if "all" argument is provided
        clear_all = command.args and command.args[0].lower() == "all"

        if clear_all:
            # Clear all model contexts
            clear_context(sender_id, model=None)
            return "✅ Cleared conversation history for all models. Starting fresh!"
        else:
            # Clear current model's context only
            current_model = redis_client.get(f"signal:model:{sender_id}") or "ollama/llama3.1:8b"
            clear_context(sender_id, model=current_model)
            return f"✅ Cleared conversation history for {current_model}. Starting fresh!\n\n💡 Use `/clear all` to clear all models' history."

    else:
        return f"❌ Unknown command: /{cmd}\n\nUse /help to see available commands."


async def process_signal_message(sender: str, message_text: str, timestamp: int = None, attachments: List[Dict] = None):
    """Process incoming Signal message with optional timestamp for threading and attachments

    Args:
        sender: Signal sender UUID or phone number
        message_text: Text content of the message
        timestamp: Message timestamp for threading
        attachments: List of attachment dicts with 'id', 'contentType', etc.
    """
    log_msg = message_text[:50] if message_text else "[No text]"
    attachment_info = f" + {len(attachments)} attachment(s)" if attachments else ""
    logger.info(f"Processing message from {sender}: {log_msg}...{attachment_info}")

    # Keep track of original sender (UUID) for threading
    original_sender = sender
    user_email = None

    # If sender is a UUID, try to get the mapped user email
    if not sender.startswith("+"):
        # This is a UUID, check if we have a user mapping
        user_email = get_email_from_uuid(sender)
        if user_email:
            logger.info(f"Resolved UUID {sender} to registered user {user_email}")

    # If no registered user found, check if this is a password registration attempt
    if not user_email:
        # Check if message is a registration password
        password = message_text.strip()
        user_data = await verify_registration_password(password)

        if user_data:
            # Valid password! Register this UUID to the user
            user_email = user_data["email"]
            save_uuid_user_mapping(original_sender, user_email)
            await mark_password_used(user_email)

            # Add user as a contact in Signal (so they don't show as "Unknown")
            # Handle both email addresses and plain identifiers
            contact_name = user_email.split("@")[0].title() if "@" in user_email else user_email.title()
            await add_signal_contact(original_sender, contact_name)

            await send_signal_message(
                original_sender,
                f"✅ Successfully registered!\n\nWelcome, {user_data.get('email')}!\n\nYou can now use the bot. Try sending a message or use /help to see available commands.",
                quote_timestamp=timestamp,
                quote_author=original_sender,
                quote_text=message_text
            )
            return
        else:
            # Not a valid password - prompt for registration
            logger.warning(f"Unregistered user attempted access: {original_sender}")
            await send_signal_message(
                original_sender,
                "👋 Welcome to Enclave AI!\n\nPlease send your registration password to get started.\n\nContact your administrator if you don't have a registration password.",
                quote_timestamp=timestamp,
                quote_author=original_sender,
                quote_text=message_text
            )
            return

    # Get full user configuration
    user = await get_user_by_email(user_email)

    if not user:
        logger.error(f"User email {user_email} mapped but not found in config")
        await send_signal_message(
            original_sender,
            "❌ Configuration error. Please contact your administrator.",
            quote_timestamp=timestamp,
            quote_author=original_sender,
            quote_text=message_text
        )
        return

    # Check rate limits
    rate_limits = user.get("signal_rate_limits", {})
    is_allowed, error_msg = check_rate_limit(sender, rate_limits)

    if not is_allowed:
        await send_signal_message(
            sender,
            f"❌ {error_msg}",
            quote_timestamp=timestamp,
            quote_author=original_sender,
            quote_text=message_text
        )
        return

    # Increment rate limit
    increment_rate_limit(sender)

    # Check if it's a command (only if there's text, not just an image)
    command = parse_command(message_text) if message_text else None

    if command:
        # Handle command
        response = await handle_command(sender, user, command)
        await send_signal_message(
            sender,
            response,
            quote_timestamp=timestamp,
            quote_author=original_sender,
            quote_text=message_text
        )
    else:
        # Get preferred model
        preferred_model = redis_client.get(f"signal:model:{sender}")
        logger.info(f"Retrieved model from Redis for {sender}: {preferred_model}")

        # Process image attachments if any
        images = []
        if attachments:
            for attachment in attachments:
                content_type = attachment.get("contentType", "")
                attachment_id = attachment.get("id")

                # Only process image attachments
                if content_type.startswith("image/") and attachment_id:
                    logger.info(f"Fetching image attachment: {attachment_id} ({content_type})")
                    result = await fetch_attachment(attachment_id)
                    if result:
                        image_bytes, actual_content_type = result
                        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
                        # Use actual content type from fetch response, not Signal's reported type
                        # Signal sometimes reports wrong content type (e.g., png when it's actually jpeg)
                        media_type = actual_content_type if actual_content_type.startswith("image/") else content_type
                        images.append({
                            "data": image_base64,
                            "media_type": media_type
                        })
                        logger.info(f"Successfully processed image attachment: {len(image_bytes)} bytes, media_type: {media_type}")
                    else:
                        logger.warning(f"Failed to fetch attachment {attachment_id}")
                else:
                    logger.info(f"Skipping non-image attachment: {content_type}")

        # Check if user is trying to send an image without a vision model
        if images and not is_vision_model(preferred_model or "ollama/llama3.1:8b"):
            response = f"""📷 Image received, but your current model doesn't support vision.

Your current model: {preferred_model or 'ollama/llama3.1:8b'}

To analyze images, switch to a vision model:
• `/model ollama/llava` (local, free)
• `/model ollama/llama3.2-vision` (local, free)
• `/model anthropic/claude-3-5-sonnet-latest` (cloud, $$)

Use `/models` to see all available options."""
            await send_signal_message(
                sender,
                response,
                quote_timestamp=timestamp,
                quote_author=original_sender,
                quote_text=message_text or "[Image]"
            )
            return

        # Call LLM
        logger.info(f"Calling LLM with model: {preferred_model}, images: {len(images)}")
        response = await call_llm(user["email"], sender, message_text or "", preferred_model, images if images else None)
        await send_signal_message(
            sender,
            response,
            quote_timestamp=timestamp,
            quote_author=original_sender,
            quote_text=message_text or "[Image]"
        )


@app.post("/webhook")
async def signal_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Webhook endpoint for signal-cli-rest-api
    Receives incoming Signal messages
    """
    try:
        body = await request.json()
        logger.debug(f"Webhook received: {json.dumps(body)[:200]}")

        # Extract message details
        envelope = body.get("envelope", {})
        data_message = envelope.get("dataMessage", {})

        sender = envelope.get("source") or envelope.get("sourceNumber")
        message_text = data_message.get("message", "").strip()

        if not sender or not message_text:
            logger.warning("Received webhook without sender or message")
            return {"status": "ignored", "reason": "no_sender_or_message"}

        # Check if this is our bot (ignore our own messages)
        if sender == SIGNAL_PHONE_NUMBER:
            return {"status": "ignored", "reason": "self_message"}

        # Process message in background
        background_tasks.add_task(process_signal_message, sender, message_text)

        return {"status": "accepted"}

    except Exception as e:
        logger.error(f"Webhook processing error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    # Check Redis connection
    try:
        redis_client.ping()
        redis_status = "healthy"
    except:
        redis_status = "unhealthy"

    # Check Signal CLI connection
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{SIGNAL_CLI_REST_API_URL}/v1/about", timeout=5.0)
            signal_cli_status = "healthy" if response.status_code == 200 else "unhealthy"
    except:
        signal_cli_status = "unhealthy"

    return {
        "status": "healthy" if redis_status == "healthy" and signal_cli_status == "healthy" else "degraded",
        "service": "signal-adapter",
        "redis": redis_status,
        "signal_cli": signal_cli_status,
        "bot_number": SIGNAL_PHONE_NUMBER
    }


@app.get("/context/{sender_id}")
async def get_context_endpoint(sender_id: str, model: Optional[str] = None):
    """Get conversation context for a sender (admin/debug)

    Args:
        sender_id: Signal sender UUID
        model: Optional model name to get specific model's context
    """
    context = get_conversation_context(sender_id, model)
    return {
        "sender_id": sender_id,
        "model": model or "default",
        "message_count": len(context),
        "context": context
    }


@app.delete("/context/{sender_id}")
async def delete_context_endpoint(sender_id: str, model: Optional[str] = None):
    """Clear conversation context for a sender (admin)

    Args:
        sender_id: Signal sender UUID
        model: Optional model name. If None, clears all models' contexts
    """
    clear_context(sender_id, model)
    return {"status": "cleared", "sender_id": sender_id, "model": model or "all"}


@app.on_event("startup")
async def startup_event():
    """Start background message polling on startup"""
    asyncio.create_task(poll_signal_messages())


async def poll_signal_messages():
    """Background task to receive Signal messages via WebSocket"""
    logger.info("Starting Signal message WebSocket connection...")

    # Convert http:// to ws:// for WebSocket
    ws_url = SIGNAL_CLI_REST_API_URL.replace("http://", "ws://").replace("https://", "wss://")
    ws_url = f"{ws_url}/v1/receive/{SIGNAL_PHONE_NUMBER}"

    while True:
        try:
            async with websockets.connect(ws_url) as websocket:
                logger.info(f"Connected to Signal WebSocket: {ws_url}")

                async for message in websocket:
                    try:
                        # Parse JSON message
                        data = json.loads(message)

                        # Always log full message for debugging
                        logger.info(f"RAW WebSocket message: {json.dumps(data, indent=2)[:1000]}")

                        envelope = data.get("envelope", {})
                        data_message = envelope.get("dataMessage", {})
                        sync_message = envelope.get("syncMessage", {})

                        # Try to get sender phone number or UUID
                        sender = (
                            envelope.get("sourceNumber") or
                            envelope.get("sourceE164") or
                            envelope.get("source") or
                            envelope.get("sourceUuid")
                        )

                        # Get message text, handling None
                        message_text = data_message.get("message") or sync_message.get("message") or ""
                        if message_text:
                            message_text = message_text.strip()

                        # Extract attachments (images, etc.)
                        attachments = data_message.get("attachments", [])
                        if attachments:
                            logger.info(f"Message contains {len(attachments)} attachment(s): {[a.get('contentType') for a in attachments]}")

                        # Extract timestamp for threading
                        timestamp = envelope.get("timestamp")

                        # Process if we have sender AND (text OR attachments)
                        has_content = message_text or attachments
                        if sender and has_content and sender != SIGNAL_PHONE_NUMBER:
                            # If sender is a UUID (no + prefix), try to resolve it to phone number
                            if not sender.startswith("+"):
                                logger.info(f"Received UUID {sender}, attempting to resolve to phone number")
                                phone = await resolve_uuid_to_phone(sender)
                                if phone:
                                    sender = phone
                                else:
                                    logger.warning(f"Could not resolve UUID {sender} to phone, using UUID")

                            logger.info(f"Received message from {sender} (timestamp: {timestamp}), has_text: {bool(message_text)}, attachments: {len(attachments)}")
                            await process_signal_message(sender, message_text, timestamp, attachments if attachments else None)
                        elif not sender and has_content:
                            logger.warning(f"Received message but no sender identified: {json.dumps(envelope)[:200]}")

                    except json.JSONDecodeError as e:
                        logger.error(f"Failed to parse message: {e}")
                    except Exception as e:
                        logger.error(f"Error processing message: {e}", exc_info=True)

        except websockets.exceptions.WebSocketException as e:
            logger.error(f"WebSocket error: {e}")
            await asyncio.sleep(5)  # Wait before reconnecting
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            await asyncio.sleep(5)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
