"""Activity feed routes."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
import redis.asyncio as redis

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
    """Get message count statistics from Redis."""
    try:
        r = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            password=config.REDIS_PASSWORD or None,
            decode_responses=True
        )

        # Get daily message counts
        # Signal adapter may store stats as signal:stats:messages:{date}
        today_key = "signal:stats:messages:today"
        today_count = await r.get(today_key) or 0

        total_key = "signal:stats:messages:total"
        total_count = await r.get(total_key) or 0

        await r.close()

        return {
            "today": int(today_count),
            "total": int(total_count)
        }
    except Exception:
        return {"today": 0, "total": 0}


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
