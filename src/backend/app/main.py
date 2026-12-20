"""FastAPI app factory. M0 mounts health probes and nothing else."""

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
from app.core.health import router as health_router
from app.core.logging import configure_logging
from app.core.telemetry import configure_telemetry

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
        info["x-api-phase"] = "M0 health only"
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
            "M0 exposes health probes only."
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
    app.include_router(health_router)

    @app.middleware("http")
    async def access_log(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = request.headers.get("x-request-id") or str(uuid4())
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
