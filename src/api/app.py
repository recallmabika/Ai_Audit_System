"""
FastAPI application entry point.
Wires up all routes, middleware, CORS, and lifecycle events.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config.database import close_db, init_db
from config.logging_config import setup_logging
from config.settings import get_settings
from src.api.middleware.error_handler import ErrorHandlerMiddleware
from src.api.middleware.logging import LoggingMiddleware
from src.api.middleware.rate_limit import RateLimitMiddleware
from src.api.routes import alerts, analytics, audit, auth, reports, settings, transactions, users

settings_obj = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    setup_logging()
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title=settings_obj.APP_NAME,
    version=settings_obj.APP_VERSION,
    description="AI-powered financial tracking system for continuous audit automation.",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ─── Middleware (order matters: outermost first) ─────────────────────────────

app.add_middleware(ErrorHandlerMiddleware)
app.add_middleware(LoggingMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Routes ──────────────────────────────────────────────────────────────────

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(transactions.router)
app.include_router(alerts.router)
app.include_router(audit.router)
app.include_router(reports.router)
app.include_router(reports.ml_router)
app.include_router(analytics.router)
app.include_router(settings.router)

# WebSocket
from src.api.websocket.live_monitor import router as ws_router
app.include_router(ws_router)


# ─── Health Checks ───────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
async def health_check():
    """Basic health check."""
    return {"status": "healthy", "version": settings_obj.APP_VERSION}


@app.get("/ready", tags=["Health"])
async def readiness_check():
    """Readiness check (verifies DB connection)."""
    from config.database import async_engine
    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return JSONResponse(status_code=503, content={"status": "not ready", "error": str(e)})


@app.get("/", tags=["Root"])
async def root():
    """API root endpoint."""
    return {
        "name": settings_obj.APP_NAME,
        "version": settings_obj.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }


# Fix: import text for readiness check
from sqlalchemy import text
