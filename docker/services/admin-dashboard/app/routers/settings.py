"""Settings routes - user settings and profile management."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
import httpx
import bcrypt

from ..auth import require_auth
from ..database import get_pool
from .. import config

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings", tags=["settings"])


async def get_user_stats(user_email: str) -> dict:
    """Get usage statistics for a specific user."""
    stats = {
        "total_requests": 0,
        "requests_today": 0,
        "total_tokens": 0,
        "total_spend": 0.0,
        "document_count": 0,
        "conversation_count": 0
    }

    try:
        # Get LiteLLM usage stats
        async with httpx.AsyncClient(timeout=15.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}

            response = await client.get(
                f"{config.LITELLM_URL}/spend/logs",
                headers=headers,
                params={"user_id": user_email, "limit": 10000}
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

    except Exception as e:
        logger.error(f"Error fetching LiteLLM stats: {e}")

    # Get document and conversation counts from database
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            doc_count = await conn.fetchval(
                "SELECT COUNT(*) FROM documents WHERE user_email = $1",
                user_email
            )
            stats["document_count"] = doc_count or 0

            conv_count = await conn.fetchval(
                "SELECT COUNT(*) FROM conversations WHERE user_email = $1",
                user_email
            )
            stats["conversation_count"] = conv_count or 0

    except Exception as e:
        logger.error(f"Error fetching database stats: {e}")

    return stats


async def get_user_info(user_email: str) -> dict:
    """Get user information from database."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Check if display_name column exists
        try:
            row = await conn.fetchrow(
                "SELECT email, display_name, role, created_at FROM users WHERE email = $1",
                user_email
            )
        except Exception:
            # Fallback without display_name
            row = await conn.fetchrow(
                "SELECT email, role, created_at FROM users WHERE email = $1",
                user_email
            )
        if row:
            result = dict(row)
            if 'display_name' not in result:
                result['display_name'] = None
            return result
        return {'display_name': None, 'role': 'user', 'created_at': None}


@router.get("", response_class=HTMLResponse)
async def settings_page(request: Request):
    """Render the settings page."""
    user = await require_auth(request)
    templates = request.app.state.templates

    user_info = await get_user_info(user['email'])
    stats = await get_user_stats(user['email'])

    return templates.TemplateResponse("settings.html", {
        "request": request,
        "user": user,
        "user_info": user_info,
        "stats": stats,
        "success": request.query_params.get("success"),
        "error": request.query_params.get("error")
    })


@router.post("/update-profile", response_class=HTMLResponse)
async def update_profile(
    request: Request,
    display_name: str = Form(None)
):
    """Update user profile information."""
    user = await require_auth(request)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Try to add display_name column if it doesn't exist
            try:
                await conn.execute(
                    "ALTER TABLE users ADD COLUMN IF NOT EXISTS display_name VARCHAR(255)"
                )
            except Exception:
                pass  # Column might already exist or we don't have permissions

            try:
                await conn.execute(
                    "UPDATE users SET display_name = $1 WHERE email = $2",
                    display_name or None,
                    user['email']
                )
            except Exception:
                # display_name column doesn't exist, ignore
                pass

        return RedirectResponse(url="/settings?success=profile", status_code=303)

    except Exception as e:
        logger.error(f"Error updating profile: {e}")
        return RedirectResponse(url="/settings?error=profile", status_code=303)


@router.post("/change-password", response_class=HTMLResponse)
async def change_password(
    request: Request,
    current_password: str = Form(...),
    new_password: str = Form(...),
    confirm_password: str = Form(...)
):
    """Change user password."""
    user = await require_auth(request)

    if new_password != confirm_password:
        return RedirectResponse(url="/settings?error=mismatch", status_code=303)

    if len(new_password) < 8:
        return RedirectResponse(url="/settings?error=short", status_code=303)

    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            # Verify current password
            row = await conn.fetchrow(
                "SELECT password_hash FROM users WHERE email = $1",
                user['email']
            )

            if not row or not bcrypt.checkpw(
                current_password.encode('utf-8'),
                row['password_hash'].encode('utf-8')
            ):
                return RedirectResponse(url="/settings?error=wrongpass", status_code=303)

            # Update password
            new_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
            await conn.execute(
                "UPDATE users SET password_hash = $1 WHERE email = $2",
                new_hash.decode('utf-8'),
                user['email']
            )

        return RedirectResponse(url="/settings?success=password", status_code=303)

    except Exception as e:
        logger.error(f"Error changing password: {e}")
        return RedirectResponse(url="/settings?error=password", status_code=303)
