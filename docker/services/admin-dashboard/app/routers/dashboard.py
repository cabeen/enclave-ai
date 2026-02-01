"""Dashboard routes - main dashboard view."""

from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from datetime import datetime, timezone
import httpx

from ..auth import require_auth
from ..database import get_pool
from ..services.litellm_service import get_litellm_stats
from .. import config

router = APIRouter(tags=["dashboard"])


async def get_usage_stats() -> dict:
    """Get overall usage statistics from LiteLLM."""
    stats = {
        "total_requests": 0,
        "requests_today": 0,
        "total_tokens": 0,
        "total_spend": 0.0
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            response = await client.get(
                f"{config.LITELLM_URL}/spend/logs",
                headers=headers,
                params={"limit": 10000}
            )

            if response.status_code == 200:
                logs = response.json()

                if isinstance(logs, list):
                    stats["total_requests"] = len(logs)
                    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

                    for log in logs:
                        stats["total_tokens"] += log.get("total_tokens", 0)
                        stats["total_spend"] += log.get("spend", 0.0)

                        start_time = log.get("startTime", "")
                        if start_time.startswith(today):
                            stats["requests_today"] += 1

    except Exception:
        pass

    return stats


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    user = await require_auth(request)
    templates = request.app.state.templates
    pool = await get_pool()

    async with pool.acquire() as conn:
        # Get user counts
        total_users = await conn.fetchval('SELECT COUNT(*) FROM users')
        active_users = await conn.fetchval('SELECT COUNT(*) FROM users WHERE is_active = true')
        admin_users = await conn.fetchval("SELECT COUNT(*) FROM users WHERE role = 'admin'")

        # Get recent activity
        recent_activity = await conn.fetch('''
            SELECT actor_email, action, target_email, timestamp, details
            FROM activity_log
            ORDER BY timestamp DESC
            LIMIT 5
        ''')

    # Get LiteLLM stats
    litellm_stats = await get_litellm_stats()

    # Get usage stats
    usage_stats = await get_usage_stats()

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "stats": {
            "total_users": total_users,
            "active_users": active_users,
            "admin_users": admin_users
        },
        "recent_activity": recent_activity,
        "litellm_stats": litellm_stats,
        "usage_stats": usage_stats
    })
