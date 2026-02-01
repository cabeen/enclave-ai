"""User management routes."""

from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from typing import Optional, List

from ..auth import require_auth, require_admin, log_activity, hash_password
from ..database import get_pool
from ..services.user_service import (
    get_all_users, get_user_by_email, create_user, update_user, delete_user,
    generate_registration_password, reset_registration_password
)
from ..services.litellm_service import create_litellm_key, delete_litellm_key, get_user_spend, get_user_usage_stats

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_class=HTMLResponse)
async def list_users(request: Request):
    """List all users."""
    user = await require_auth(request)
    templates = request.app.state.templates

    users = await get_all_users()

    # Get spend info for each user
    for u in users:
        u['current_spend'] = await get_user_spend(u['litellm_key'])

    return templates.TemplateResponse("users/list.html", {
        "request": request,
        "user": user,
        "users": users
    })


@router.get("/new", response_class=HTMLResponse)
async def new_user_form(request: Request):
    """Show create user form."""
    user = await require_admin(request)
    templates = request.app.state.templates

    return templates.TemplateResponse("users/form.html", {
        "request": request,
        "user": user,
        "edit_user": None,
        "form_action": "/users/create"
    })


@router.post("/create")
async def create_user_handler(
    request: Request,
    email: str = Form(...),
    role: str = Form("standard"),
    monthly_budget: float = Form(100.0),
    privacy_mode: str = Form("balanced"),
    cloud_allowed: bool = Form(False),
    signal_enabled: bool = Form(False),
    messages_per_hour: int = Form(20),
    messages_per_day: int = Form(200),
    allowed_models: str = Form("*"),
    admin_password: Optional[str] = Form(None)
):
    """Create a new user."""
    admin = await require_admin(request)

    # Check if user already exists
    existing = await get_user_by_email(email)
    if existing:
        return RedirectResponse(url=f"/users/new?error=User+already+exists", status_code=302)

    # Create LiteLLM key
    key_prefix = role[:3].lower()
    litellm_key = await create_litellm_key(email, key_prefix, monthly_budget)
    if not litellm_key:
        return RedirectResponse(url=f"/users/new?error=Failed+to+create+API+key", status_code=302)

    # Generate registration password
    reg_password = generate_registration_password()

    # Parse allowed models
    models_list = [m.strip() for m in allowed_models.split(',')]

    # Hash admin password if provided
    admin_hash = hash_password(admin_password) if admin_password else None

    # Create user
    await create_user(
        email=email,
        role=role,
        litellm_key=litellm_key,
        monthly_budget=monthly_budget,
        privacy_mode=privacy_mode,
        cloud_allowed=cloud_allowed,
        signal_enabled=signal_enabled,
        registration_password=reg_password,
        messages_per_hour=messages_per_hour,
        messages_per_day=messages_per_day,
        allowed_models=models_list,
        admin_password_hash=admin_hash
    )

    await log_activity(admin['email'], "create_user", email, {
        "role": role,
        "monthly_budget": monthly_budget
    })

    return RedirectResponse(url=f"/users/{email}?created=true", status_code=302)


@router.get("/{email}", response_class=HTMLResponse)
async def view_user(request: Request, email: str, created: bool = False):
    """View user details."""
    user = await require_auth(request)
    templates = request.app.state.templates

    target_user = await get_user_by_email(email)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    # Get usage stats from LiteLLM
    usage_stats = await get_user_usage_stats(target_user['litellm_key'])
    target_user['current_spend'] = usage_stats.get('total_spend', 0.0)

    return templates.TemplateResponse("users/view.html", {
        "request": request,
        "user": user,
        "target_user": target_user,
        "usage_stats": usage_stats,
        "created": created
    })


@router.get("/{email}/edit", response_class=HTMLResponse)
async def edit_user_form(request: Request, email: str):
    """Show edit user form."""
    user = await require_admin(request)
    templates = request.app.state.templates

    edit_user = await get_user_by_email(email)
    if not edit_user:
        raise HTTPException(status_code=404, detail="User not found")

    return templates.TemplateResponse("users/form.html", {
        "request": request,
        "user": user,
        "edit_user": edit_user,
        "form_action": f"/users/{email}/update"
    })


@router.post("/{email}/update")
async def update_user_handler(
    request: Request,
    email: str,
    role: str = Form("standard"),
    monthly_budget: float = Form(100.0),
    privacy_mode: str = Form("balanced"),
    cloud_allowed: bool = Form(False),
    signal_enabled: bool = Form(False),
    messages_per_hour: int = Form(20),
    messages_per_day: int = Form(200),
    allowed_models: str = Form("*"),
    is_active: bool = Form(False),
    admin_password: Optional[str] = Form(None)
):
    """Update an existing user."""
    admin = await require_admin(request)

    target_user = await get_user_by_email(email)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    # Parse allowed models
    models_list = [m.strip() for m in allowed_models.split(',')]

    # Prepare update data
    update_data = {
        "role": role,
        "monthly_budget": monthly_budget,
        "privacy_mode": privacy_mode,
        "cloud_allowed": cloud_allowed,
        "signal_enabled": signal_enabled,
        "messages_per_hour": messages_per_hour,
        "messages_per_day": messages_per_day,
        "allowed_models": models_list,
        "is_active": is_active
    }

    # Hash new admin password if provided
    if admin_password:
        update_data["admin_password_hash"] = hash_password(admin_password)

    await update_user(email, update_data)

    await log_activity(admin['email'], "update_user", email, update_data)

    return RedirectResponse(url=f"/users/{email}", status_code=302)


@router.post("/{email}/delete")
async def delete_user_handler(request: Request, email: str):
    """Delete a user."""
    admin = await require_admin(request)

    target_user = await get_user_by_email(email)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    # Delete LiteLLM key
    await delete_litellm_key(target_user['litellm_key'])

    # Delete user from database
    await delete_user(email)

    await log_activity(admin['email'], "delete_user", email)

    return RedirectResponse(url="/users", status_code=302)


@router.post("/{email}/reset-password")
async def reset_password_handler(request: Request, email: str):
    """Reset a user's registration password."""
    admin = await require_admin(request)

    target_user = await get_user_by_email(email)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    new_password = await reset_registration_password(email)

    await log_activity(admin['email'], "reset_password", email)

    return RedirectResponse(url=f"/users/{email}?password_reset=true", status_code=302)


@router.post("/{email}/toggle-active")
async def toggle_active_handler(request: Request, email: str):
    """Toggle user active status."""
    admin = await require_admin(request)

    target_user = await get_user_by_email(email)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    new_status = not target_user['is_active']
    await update_user(email, {"is_active": new_status})

    await log_activity(admin['email'], "toggle_active", email, {"is_active": new_status})

    return RedirectResponse(url=f"/users/{email}", status_code=302)
