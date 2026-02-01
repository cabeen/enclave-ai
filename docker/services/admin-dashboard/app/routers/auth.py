"""Authentication routes - login and logout."""

from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

from ..database import get_pool
from ..auth import verify_password, create_session, delete_session, get_current_user, log_activity

router = APIRouter(tags=["auth"])


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = None):
    """Render the login page."""
    templates = request.app.state.templates
    user = await get_current_user(request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": error
    })


@router.post("/login")
async def login(request: Request, email: str = Form(...), password: str = Form(...)):
    """Process login form."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        user = await conn.fetchrow('''
            SELECT email, admin_password_hash, role, is_active
            FROM users
            WHERE email = $1
        ''', email)

    if not user:
        return RedirectResponse(url="/login?error=Invalid+credentials", status_code=302)

    if not user['is_active']:
        return RedirectResponse(url="/login?error=Account+disabled", status_code=302)

    if not user['admin_password_hash']:
        return RedirectResponse(url="/login?error=No+dashboard+access+configured", status_code=302)

    if not verify_password(password, user['admin_password_hash']):
        return RedirectResponse(url="/login?error=Invalid+credentials", status_code=302)

    # Create session
    token = await create_session(email)
    await log_activity(email, "login", email)

    response = RedirectResponse(url="/dashboard", status_code=302)
    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=86400  # 24 hours
    )
    return response


@router.get("/logout")
async def logout(request: Request):
    """Log out the current user."""
    token = request.cookies.get("session_token")
    user = await get_current_user(request)

    if token:
        await delete_session(token)

    if user:
        await log_activity(user['email'], "logout", user['email'])

    response = RedirectResponse(url="/login", status_code=302)
    response.delete_cookie("session_token")
    return response
