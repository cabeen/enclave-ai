"""Admin Dashboard - FastAPI application for Enclave AI management."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse

from . import config
from .database import init_db, close_pool, get_pool
from .auth import get_current_user
from .routers import auth, dashboard, users, system, activity, logs, chat, documents, settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting admin dashboard...")
    await init_db()
    logger.info("Database initialized")
    yield
    # Shutdown
    logger.info("Shutting down admin dashboard...")
    await close_pool()


app = FastAPI(
    title="Enclave AI Admin Dashboard",
    description="Web-based admin interface for Enclave AI",
    version="1.0.0",
    lifespan=lifespan
)

# Mount static files
import os
static_dir = os.path.join(os.path.dirname(__file__), 'static')
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Templates
templates_dir = os.path.join(os.path.dirname(__file__), 'templates')
templates = Jinja2Templates(directory=templates_dir)

# Include routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(users.router)
app.include_router(system.router)
app.include_router(activity.router)
app.include_router(logs.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(settings.router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute('SELECT 1')
        return {"status": "healthy", "service": "admin-dashboard", "database": "connected"}
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {"status": "unhealthy", "service": "admin-dashboard", "error": str(e)}


@app.get("/")
async def root(request: Request):
    """Redirect to dashboard or login."""
    user = await get_current_user(request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=302)
    return RedirectResponse(url="/login", status_code=302)


# Make templates available to routers
app.state.templates = templates
