"""LiteLLM API key management service."""

import httpx
import logging
from typing import Optional
import secrets

from .. import config

logger = logging.getLogger(__name__)


async def create_litellm_key(
    email: str,
    key_prefix: str = "usr",
    budget: float = 100.0
) -> Optional[str]:
    """Create a new LiteLLM API key for a user."""
    try:
        # Generate a unique key
        key_suffix = secrets.token_hex(16)
        key = f"sk-{key_prefix}-{key_suffix}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            # Create the key in LiteLLM
            response = await client.post(
                f"{config.LITELLM_URL}/key/generate",
                headers=headers,
                json={
                    "key": key,
                    "user_id": email,
                    "max_budget": budget,
                    "metadata": {
                        "email": email,
                        "created_by": "admin-dashboard"
                    }
                }
            )

            if response.status_code == 200:
                logger.info(f"Created LiteLLM key for {email}")
                return key
            else:
                logger.error(f"Failed to create LiteLLM key: {response.text}")
                return None

    except Exception as e:
        logger.error(f"Error creating LiteLLM key: {e}")
        return None


async def delete_litellm_key(key: str) -> bool:
    """Delete a LiteLLM API key."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            response = await client.post(
                f"{config.LITELLM_URL}/key/delete",
                headers=headers,
                json={"keys": [key]}
            )

            if response.status_code == 200:
                logger.info(f"Deleted LiteLLM key: {key[:20]}...")
                return True
            else:
                logger.error(f"Failed to delete LiteLLM key: {response.text}")
                return False

    except Exception as e:
        logger.error(f"Error deleting LiteLLM key: {e}")
        return False


async def update_litellm_key_budget(key: str, new_budget: float) -> bool:
    """Update the budget for a LiteLLM key."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            response = await client.post(
                f"{config.LITELLM_URL}/key/update",
                headers=headers,
                json={
                    "key": key,
                    "max_budget": new_budget
                }
            )

            return response.status_code == 200

    except Exception as e:
        logger.error(f"Error updating LiteLLM key budget: {e}")
        return False


async def get_user_spend(key: str) -> Optional[float]:
    """Get current spend for a LiteLLM key."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            response = await client.get(
                f"{config.LITELLM_URL}/key/info",
                headers=headers,
                params={"key": key}
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("info", {}).get("spend", 0.0)

    except Exception as e:
        logger.debug(f"Error getting user spend: {e}")

    return None


async def get_litellm_stats() -> dict:
    """Get overall LiteLLM statistics."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            # Get model list
            models_response = await client.get(
                f"{config.LITELLM_URL}/models",
                headers=headers
            )

            model_count = 0
            if models_response.status_code == 200:
                data = models_response.json()
                model_count = len(data.get("data", []))

            return {
                "model_count": model_count,
                "status": "connected"
            }

    except Exception as e:
        logger.error(f"Error getting LiteLLM stats: {e}")
        return {
            "model_count": 0,
            "status": "disconnected"
        }


async def get_key_info(key: str) -> Optional[dict]:
    """Get detailed info about a LiteLLM key."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            response = await client.get(
                f"{config.LITELLM_URL}/key/info",
                headers=headers,
                params={"key": key}
            )

            if response.status_code == 200:
                return response.json().get("info")

    except Exception as e:
        logger.debug(f"Error getting key info: {e}")

    return None


async def get_user_usage_stats(key: str) -> dict:
    """Get usage statistics for a user from LiteLLM spend logs."""
    stats = {
        "total_requests": 0,
        "total_tokens": 0,
        "total_spend": 0.0,
        "last_request_at": None,
        "first_request_at": None,
        "models_used": {},
        "budget_reset_at": None,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            # Get key info for budget reset date
            key_response = await client.get(
                f"{config.LITELLM_URL}/key/info",
                headers=headers,
                params={"key": key}
            )

            if key_response.status_code == 200:
                key_data = key_response.json().get("info", {})
                stats["total_spend"] = key_data.get("spend", 0.0)
                stats["budget_reset_at"] = key_data.get("budget_reset_at")

            # Get spend logs for detailed stats
            logs_response = await client.get(
                f"{config.LITELLM_URL}/spend/logs",
                headers=headers,
                params={"api_key": key, "limit": 1000}
            )

            if logs_response.status_code == 200:
                logs = logs_response.json()

                if isinstance(logs, list) and logs:
                    stats["total_requests"] = len(logs)

                    for log in logs:
                        # Token counts
                        stats["total_tokens"] += log.get("total_tokens", 0)

                        # Track models used
                        model = log.get("model", "unknown")
                        if model not in stats["models_used"]:
                            stats["models_used"][model] = {"requests": 0, "tokens": 0}
                        stats["models_used"][model]["requests"] += 1
                        stats["models_used"][model]["tokens"] += log.get("total_tokens", 0)

                        # Track first and last request times
                        start_time = log.get("startTime")
                        if start_time:
                            if stats["last_request_at"] is None or start_time > stats["last_request_at"]:
                                stats["last_request_at"] = start_time
                            if stats["first_request_at"] is None or start_time < stats["first_request_at"]:
                                stats["first_request_at"] = start_time

    except Exception as e:
        logger.error(f"Error getting user usage stats: {e}")

    return stats
