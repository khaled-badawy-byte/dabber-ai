"""DABBER AI — FastAPI application entrypoint."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.rate_limit import limiter
from app.core.utils import utcnow
from app.database.session import create_all, session_scope
from app.services import auth as auth_service
from app.services import subscriptions
from app.webapp import mount_frontend
from app.workers import scheduler

log = logging.getLogger("dabber")
API_VERSION = "1.0.0"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path.endswith("/health"):
            return await call_next(request)
        key = request.headers.get("x-forwarded-for") or (
            request.client.host if request.client else "unknown"
        )
        limiter.check(f"ip:{key}")
        return await call_next(request)


def _startup_seed() -> None:
    with session_scope() as session:
        subscriptions.seed_plans(session)
        auth_service.bootstrap_admin(session)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level)
    if settings.env in {"development", "test"}:
        create_all()
    _startup_seed()
    task = None
    if settings.env != "test":
        task = asyncio.create_task(scheduler.loop())
    log.info("%s started (env=%s, ai=%s)", settings.app_name, settings.env, settings.ai_enabled)
    try:
        yield
    finally:
        if task is not None:
            task.cancel()


def create_app() -> FastAPI:
    app = FastAPI(
        title="DABBER AI — دَبِّر",
        description=(
            "منصة إدارة أعمال متعددة الشركات: مخزون، مبيعات، فواتير، مصروفات، "
            "عملاء، طلبات، تقارير ومساعد ذكاء اصطناعي."
        ),
        version=API_VERSION,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware)
    register_error_handlers(app)

    app.include_router(api_router, prefix=settings.api_prefix)
    upload_dir = settings.upload_path
    app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")

    # Single-service deployments: the API serves the built Mini App at "/".
    if not mount_frontend(app):

        @app.get("/")
        def root():
            return {
                "name": settings.app_name,
                "tagline": settings.app_tagline,
                "version": API_VERSION,
                "docs": "/docs",
                "time": utcnow().isoformat() + "Z",
            }

    return app


app = create_app()
