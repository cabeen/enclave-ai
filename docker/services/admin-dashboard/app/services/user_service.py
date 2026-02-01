"""User CRUD operations."""

from typing import Optional, List, Dict, Any
from ..database import get_pool
from .password_gen import generate_registration_password


async def get_all_users() -> List[Dict[str, Any]]:
    """Get all users."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        rows = await conn.fetch('''
            SELECT id, email, role, litellm_key, monthly_budget, privacy_mode,
                   cloud_allowed, signal_enabled, registration_password,
                   registration_password_used, messages_per_hour, messages_per_day,
                   allowed_models, is_active, admin_password_hash IS NOT NULL as has_dashboard_access,
                   created_at, updated_at
            FROM users
            ORDER BY email
        ''')

    return [dict(row) for row in rows]


async def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    """Get a user by email."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT id, email, role, litellm_key, monthly_budget, privacy_mode,
                   cloud_allowed, signal_enabled, registration_password,
                   registration_password_used, messages_per_hour, messages_per_day,
                   allowed_models, is_active, admin_password_hash IS NOT NULL as has_dashboard_access,
                   created_at, updated_at
            FROM users
            WHERE email = $1
        ''', email)

    return dict(row) if row else None


async def create_user(
    email: str,
    role: str,
    litellm_key: str,
    monthly_budget: float = 100.0,
    privacy_mode: str = "balanced",
    cloud_allowed: bool = True,
    signal_enabled: bool = True,
    registration_password: Optional[str] = None,
    messages_per_hour: int = 20,
    messages_per_day: int = 200,
    allowed_models: Optional[List[str]] = None,
    admin_password_hash: Optional[str] = None
) -> Dict[str, Any]:
    """Create a new user."""
    pool = await get_pool()

    if allowed_models is None:
        allowed_models = ["*"]

    if registration_password is None:
        registration_password = generate_registration_password()

    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            INSERT INTO users (
                email, role, litellm_key, monthly_budget, privacy_mode,
                cloud_allowed, signal_enabled, registration_password,
                messages_per_hour, messages_per_day, allowed_models,
                admin_password_hash
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
            RETURNING *
        ''', email, role, litellm_key, monthly_budget, privacy_mode,
            cloud_allowed, signal_enabled, registration_password,
            messages_per_hour, messages_per_day, allowed_models,
            admin_password_hash)

    return dict(row)


async def update_user(email: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Update a user."""
    pool = await get_pool()

    # Build dynamic update query
    set_clauses = []
    values = []
    param_idx = 1

    for key, value in updates.items():
        set_clauses.append(f"{key} = ${param_idx}")
        values.append(value)
        param_idx += 1

    values.append(email)

    query = f'''
        UPDATE users
        SET {", ".join(set_clauses)}
        WHERE email = ${param_idx}
        RETURNING *
    '''

    async with pool.acquire() as conn:
        row = await conn.fetchrow(query, *values)

    return dict(row) if row else None


async def delete_user(email: str) -> bool:
    """Delete a user."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        result = await conn.execute('''
            DELETE FROM users WHERE email = $1
        ''', email)

    return "DELETE 1" in result


async def reset_registration_password(email: str) -> str:
    """Reset a user's registration password."""
    new_password = generate_registration_password()
    pool = await get_pool()

    async with pool.acquire() as conn:
        await conn.execute('''
            UPDATE users
            SET registration_password = $1, registration_password_used = false
            WHERE email = $2
        ''', new_password, email)

    return new_password


async def get_user_by_litellm_key(key: str) -> Optional[Dict[str, Any]]:
    """Get a user by their LiteLLM key."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT * FROM users WHERE litellm_key = $1
        ''', key)

    return dict(row) if row else None


async def mark_registration_password_used(email: str) -> bool:
    """Mark a user's registration password as used."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        result = await conn.execute('''
            UPDATE users
            SET registration_password_used = true
            WHERE email = $1
        ''', email)

    return "UPDATE 1" in result
