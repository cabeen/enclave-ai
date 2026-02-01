"""Activity feed routes."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
import redis.asyncio as redis
import httpx
from datetime import datetime, timezone

from ..auth import require_auth
from ..database import get_pool
from .. import config

router = APIRouter(prefix="/activity", tags=["activity"])


async def get_signal_registrations(limit: int = 10) -> list:
    """Get recent Signal registrations from Redis."""
    try:
        r = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            password=config.REDIS_PASSWORD or None,
            decode_responses=True
        )

        # Get registered users from Redis
        # The signal adapter stores registrations as signal:user:{phone}
        keys = await r.keys("signal:user:*")
        registrations = []

        for key in keys[:limit]:
            phone = key.replace("signal:user:", "")
            data = await r.hgetall(key)
            if data:
                registrations.append({
                    "phone": phone,
                    "email": data.get("email", "unknown"),
                    "registered_at": data.get("registered_at", "unknown")
                })

        await r.close()
        return registrations
    except Exception:
        return []


async def get_message_stats() -> dict:
    """Get message count statistics from LiteLLM spend logs."""
    stats = {
        "today": 0,
        "total": 0,
        "total_tokens": 0,
        "total_spend": 0.0
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            # Get all spend logs (up to a reasonable limit)
            response = await client.get(
                f"{config.LITELLM_URL}/spend/logs",
                headers=headers,
                params={"limit": 10000}
            )

            if response.status_code == 200:
                logs = response.json()

                if isinstance(logs, list):
                    stats["total"] = len(logs)

                    # Get today's date in UTC
                    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

                    for log in logs:
                        stats["total_tokens"] += log.get("total_tokens", 0)
                        stats["total_spend"] += log.get("spend", 0.0)

                        # Check if this request was today
                        start_time = log.get("startTime", "")
                        if start_time.startswith(today):
                            stats["today"] += 1

    except Exception:
        pass

    return stats


@router.get("", response_class=HTMLResponse)
async def activity_feed(request: Request, page: int = 1, limit: int = 20):
    """Activity feed page."""
    user = await require_auth(request)
    templates = request.app.state.templates
    pool = await get_pool()

    offset = (page - 1) * limit

    async with pool.acquire() as conn:
        # Get activity log entries
        activities = await conn.fetch('''
            SELECT id, timestamp, actor_email, action, target_email, details
            FROM activity_log
            ORDER BY timestamp DESC
            LIMIT $1 OFFSET $2
        ''', limit, offset)

        # Get total count
        total = await conn.fetchval('SELECT COUNT(*) FROM activity_log')

    # Get Signal registrations
    signal_registrations = await get_signal_registrations()

    # Get message stats
    message_stats = await get_message_stats()

    total_pages = (total + limit - 1) // limit

    return templates.TemplateResponse("activity.html", {
        "request": request,
        "user": user,
        "activities": activities,
        "signal_registrations": signal_registrations,
        "message_stats": message_stats,
        "page": page,
        "total_pages": total_pages,
        "total": total
    })


@router.get("/api/recent")
async def recent_activity(limit: int = 10):
    """API endpoint for recent activity (for HTMX)."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        activities = await conn.fetch('''
            SELECT id, timestamp, actor_email, action, target_email, details
            FROM activity_log
            ORDER BY timestamp DESC
            LIMIT $1
        ''', limit)

    return [dict(a) for a in activities]
