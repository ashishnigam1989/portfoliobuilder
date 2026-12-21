"""FastAPI app factory. M1 mounts the tenancy kernel on top of the health probes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Any
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings, get_settings
from app.core.db import build_session_factory
from app.core.health import router as health_router
from app.core.logging import configure_logging
from app.core.problems import install_problem_handlers
from app.core.telemetry import configure_telemetry
from app.modules.admin.api.router import router as admin_router
from app.modules.ai.api.router import router as ai_router
from app.modules.audit.api.router import router as audit_router
from app.modules.authorization.api.router import router as authorization_router
from app.modules.billing.api.router import router as billing_router
from app.modules.cms.api.router import router as cms_router
from app.modules.identity.api.router import router as identity_router
from app.modules.media.api.router import router as media_router
from app.modules.organization.api.router import router as organization_router
from app.modules.portfolio.api.router import router as portfolio_router
from app.modules.profile.api.router import router as profile_router
from app.modules.publishing.api.router import internal_router as publishing_internal_router
from app.modules.publishing.api.router import router as publishing_router
from app.modules.resume.api.router import router as resume_router
from app.modules.templates.api.router import router as templates_router
from app.modules.workspace.api.router import router as workspace_router
from app.wiring import build_runtime

_SECURITY_SCHEMES: dict[str, Any] = {
    "SessionCookieAuth": {
        "type": "apiKey",
        "in": "cookie",
        "name": "__Host-pb_session",
        "description": "Opaque revocable server session cookie. Not issued in M0.",
    },
    "CsrfTokenHeader": {
        "type": "apiKey",
        "in": "header",
        "name": "X-CSRF-Token",
        "description": "Session-bound CSRF header. Not enforced until cookie auth exists.",
    },
}


def _install_openapi(app: FastAPI) -> None:
    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = FastAPI.openapi(app)
        schema["openapi"] = "3.1.0"
        components = schema.setdefault("components", {})
        schemes = components.setdefault("securitySchemes", {})
        schemes.update(_SECURITY_SCHEMES)
        info = schema.setdefault("info", {})
        info["x-api-phase"] = "M7 admin audit moderation"
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    configure_logging(settings)
    configure_telemetry(settings, app)
    engine: AsyncEngine = create_async_engine(settings.database_url, pool_pre_ping=True)
    redis_cache: Redis = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    redis_queue: Redis = Redis.from_url(
        settings.redis_queue_url,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    app.state.engine = engine
    app.state.redis_cache = redis_cache
    app.state.redis_queue = redis_queue
    runtime = build_runtime(settings, engine, redis_cache)
    app.state.runtime = runtime
    app.state.identity_service = runtime.identity
    app.state.workspace_service = runtime.workspace
    app.state.billing_service = runtime.billing
    app.state.organization_service = runtime.organization
    app.state.media_service = runtime.media
    app.state.profile_service = runtime.profile
    app.state.template_service = runtime.templates
    app.state.portfolio_service = runtime.portfolio
    app.state.publishing_service = runtime.publishing
    app.state.resume_service = runtime.resume
    app.state.ai_service = runtime.ai
    app.state.cms_service = runtime.cms
    app.state.admin_service = runtime.admin
    app.state.audit_query_service = runtime.audit_query
    app.state.email_outbox = runtime.email
    app.state.session_factory = build_session_factory(engine)
    try:
        yield
    finally:
        await redis_cache.aclose()
        await redis_queue.aclose()
        await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings if settings is not None else get_settings()
    configure_logging(resolved)
    app = FastAPI(
        title="Portfolio Builder Modular Monolith API",
        version="0.0.0",
        summary=(
            "Authoritative HTTP contract for Portfolio Builder. "
            "M7 adds admin takedown, read-only support diagnostics, and workspace audit read."
        ),
        lifespan=lifespan,
        servers=[
            {
                "url": "http://localhost:8000",
                "description": "Local API. The production host stays parameterized (OQ-PROD-01).",
            }
        ],
    )
    app.state.settings = resolved
    _install_openapi(app)
    install_problem_handlers(app)
    app.include_router(health_router)
    app.include_router(identity_router)
    app.include_router(workspace_router)
    app.include_router(authorization_router)
    app.include_router(billing_router)
    app.include_router(organization_router)
    app.include_router(profile_router)
    app.include_router(media_router)
    app.include_router(templates_router)
    app.include_router(portfolio_router)
    app.include_router(publishing_router)
    app.include_router(publishing_internal_router)
    app.include_router(resume_router)
    app.include_router(ai_router)
    app.include_router(cms_router)
    app.include_router(admin_router)
    app.include_router(audit_router)

    @app.middleware("http")
    async def bind_principal(request: Request, call_next):  # type: ignore[no-untyped-def]
        request.state.principal = None
        if request.url.path == "/api/v1/public/portfolios/resolve":
            return await call_next(request)
        identity = getattr(request.app.state, "identity_service", None)
        settings = getattr(request.app.state, "settings", None)
        if identity is not None and settings is not None:
            raw = request.cookies.get(settings.session_cookie_name())
            if raw:
                request.state.principal = await identity.authenticate(raw)
        return await call_next(request)

    @app.middleware("http")
    async def access_log(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = request_id
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = perf_counter()
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.clear_contextvars()
        duration_ms = round((perf_counter() - started) * 1000, 3)
        structlog.get_logger("http").info(
            "http.request",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        response.headers["X-Request-ID"] = request_id
        return response

    return app


app = create_app()
