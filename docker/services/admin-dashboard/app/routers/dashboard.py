"""Dashboard routes - main dashboard view."""

from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse

from ..auth import require_auth
from ..database import get_pool
from ..services.litellm_service import get_litellm_stats

router = APIRouter(tags=["dashboard"])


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

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "user": user,
        "stats": {
            "total_users": total_users,
            "active_users": active_users,
            "admin_users": admin_users
        },
        "recent_activity": recent_activity,
        "litellm_stats": litellm_stats
    })
