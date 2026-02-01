"""System status routes."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
import httpx
import redis.asyncio as redis

from ..auth import require_auth
from .. import config
from ..database import get_pool

router = APIRouter(prefix="/system", tags=["system"])


async def check_service_health(url: str, timeout: float = 5.0, headers: dict = None) -> dict:
    """Check if a service is healthy."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(f"{url}/health", headers=headers)
            if response.status_code == 200:
                return {"status": "healthy", "data": response.json()}
            return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
    except httpx.ConnectError:
        return {"status": "offline", "error": "Connection refused"}
    except httpx.TimeoutException:
        return {"status": "timeout", "error": "Request timed out"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


async def check_litellm() -> dict:
    """Check LiteLLM health with authentication."""
    try:
        # LiteLLM health check tests all models, so it can be slow - use longer timeout
        async with httpx.AsyncClient(timeout=30.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}
            response = await client.get(f"{config.LITELLM_URL}/health", headers=headers)
            if response.status_code == 200:
                data = response.json()
                healthy = data.get("healthy_count", 0)
                unhealthy = data.get("unhealthy_count", 0)
                return {"status": "healthy", "version": f"{healthy} models healthy"}
            return {"status": "unhealthy", "error": f"HTTP {response.status_code}"}
    except httpx.ConnectError:
        return {"status": "offline", "error": "Connection refused"}
    except httpx.TimeoutException:
        return {"status": "timeout", "error": "Request timed out"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


async def check_postgres() -> dict:
    """Check PostgreSQL connection."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            result = await conn.fetchval('SELECT version()')
            return {"status": "healthy", "version": result.split(',')[0]}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


async def check_redis() -> dict:
    """Check Redis connection."""
    try:
        r = redis.Redis(
            host=config.REDIS_HOST,
            port=config.REDIS_PORT,
            password=config.REDIS_PASSWORD or None,
            decode_responses=True
        )
        await r.ping()
        info = await r.info("server")
        await r.close()
        return {"status": "healthy", "version": info.get("redis_version", "unknown")}
    except Exception as e:
        return {"status": "unhealthy", "error": str(e)}


async def get_litellm_models() -> list:
    """Get available models from LiteLLM."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            headers = {"Authorization": f"Bearer {config.LITELLM_MASTER_KEY}"}
            response = await client.get(f"{config.LITELLM_URL}/models", headers=headers)
            if response.status_code == 200:
                data = response.json()
                return data.get("data", [])
    except Exception:
        pass
    return []


@router.get("", response_class=HTMLResponse)
async def system_status(request: Request):
    """System status page showing all service health."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Check all services
    services = {
        "postgres": await check_postgres(),
        "redis": await check_redis(),
        "litellm": await check_litellm(),
        "admin_service": await check_service_health(config.ADMIN_SERVICE_URL)
    }

    # Get available models
    models = await get_litellm_models()

    return templates.TemplateResponse("system.html", {
        "request": request,
        "user": user,
        "services": services,
        "models": models
    })


@router.get("/api/status")
async def api_status():
    """API endpoint for system status (for HTMX polling)."""
    services = {
        "postgres": await check_postgres(),
        "redis": await check_redis(),
        "litellm": await check_litellm(),
        "admin_service": await check_service_health(config.ADMIN_SERVICE_URL)
    }

    all_healthy = all(s.get("status") == "healthy" for s in services.values())

    return {
        "overall": "healthy" if all_healthy else "degraded",
        "services": services
    }
