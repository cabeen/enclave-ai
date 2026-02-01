"""System logs routes."""

from fastapi import APIRouter, Request, Query
from fastapi.responses import HTMLResponse, PlainTextResponse
import asyncio
from typing import Optional

from ..auth import require_auth

router = APIRouter(prefix="/logs", tags=["logs"])

# Available services to view logs for
SERVICES = [
    "admin-dashboard",
    "admin-service",
    "signal-adapter",
    "litellm",
    "signal-cli-rest-api",
    "langfuse",
    "postgres",
    "redis"
]


async def get_container_logs(container_name: str, tail: int = 100) -> str:
    """Get logs from a Docker container."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "docker", "logs", "--tail", str(tail), container_name,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10.0)
        return stdout.decode("utf-8", errors="replace")
    except asyncio.TimeoutError:
        return f"Timeout fetching logs from {container_name}"
    except Exception as e:
        return f"Error fetching logs: {e}"


@router.get("", response_class=HTMLResponse)
async def logs_page(
    request: Request,
    service: str = "admin-service",
    tail: int = 100
):
    """System logs page."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Validate service
    if service not in SERVICES:
        service = "admin-service"

    # Get logs for selected service
    logs = await get_container_logs(service, tail)

    return templates.TemplateResponse("logs.html", {
        "request": request,
        "user": user,
        "services": SERVICES,
        "selected_service": service,
        "tail": tail,
        "logs": logs
    })


@router.get("/api/{service}")
async def get_logs_api(
    service: str,
    tail: int = Query(default=100, ge=10, le=1000)
) -> PlainTextResponse:
    """API endpoint to fetch logs (for HTMX refresh)."""
    if service not in SERVICES:
        return PlainTextResponse(f"Unknown service: {service}")

    logs = await get_container_logs(service, tail)
    return PlainTextResponse(logs)
