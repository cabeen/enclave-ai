"""Session-based authentication for admin dashboard."""

import secrets
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional
import bcrypt
import logging

from fastapi import Request, HTTPException, status
from fastapi.responses import RedirectResponse

from . import config
from .database import get_pool

logger = logging.getLogger(__name__)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against its hash."""
    return bcrypt.checkpw(password.encode(), hashed.encode())


def generate_session_token() -> str:
    """Generate a secure random session token."""
    return secrets.token_hex(32)


async def create_session(email: str) -> str:
    """Create a new session for a user."""
    pool = await get_pool()
    token = generate_session_token()
    expires_at = datetime.now(timezone.utc) + timedelta(hours=config.SESSION_EXPIRE_HOURS)

    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO admin_sessions (session_token, user_email, expires_at)
            VALUES ($1, $2, $3)
        ''', token, email, expires_at)

    return token


async def validate_session(token: str) -> Optional[dict]:
    """Validate a session token and return user info if valid."""
    if not token:
        return None

    pool = await get_pool()

    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT s.user_email, s.expires_at, u.role
            FROM admin_sessions s
            JOIN users u ON s.user_email = u.email
            WHERE s.session_token = $1 AND s.expires_at > NOW()
        ''', token)

        if row:
            return {
                'email': row['user_email'],
                'role': row['role']
            }

    return None


async def delete_session(token: str):
    """Delete a session."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        await conn.execute('''
            DELETE FROM admin_sessions WHERE session_token = $1
        ''', token)


async def cleanup_expired_sessions():
    """Remove expired sessions."""
    pool = await get_pool()

    async with pool.acquire() as conn:
        result = await conn.execute('''
            DELETE FROM admin_sessions WHERE expires_at < NOW()
        ''')
        logger.debug(f"Cleaned up expired sessions")


async def get_current_user(request: Request) -> Optional[dict]:
    """Get the current authenticated user from request cookies."""
    token = request.cookies.get('session_token')
    if token:
        return await validate_session(token)
    return None


async def require_auth(request: Request) -> dict:
    """Require authentication, redirect to login if not authenticated."""
    user = await get_current_user(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_302_FOUND,
            headers={'Location': '/login'}
        )
    return user


async def require_admin(request: Request) -> dict:
    """Require admin role."""
    user = await require_auth(request)
    if user['role'] != 'admin':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return user


async def log_activity(actor_email: str, action: str, target_email: Optional[str] = None, details: Optional[dict] = None):
    """Log an admin activity."""
    pool = await get_pool()

    import json
    details_json = json.dumps(details) if details else None

    async with pool.acquire() as conn:
        await conn.execute('''
            INSERT INTO activity_log (actor_email, action, target_email, details)
            VALUES ($1, $2, $3, $4)
        ''', actor_email, action, target_email, details_json)
