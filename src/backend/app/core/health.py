"""Liveness and readiness probes (DOC-P5-05). No product data is read."""

from datetime import UTC, datetime
from typing import Literal

import structlog
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

router = APIRouter(tags=["health"])
_logger = structlog.get_logger("health")


class LivenessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["alive"]


class ReadinessChecks(BaseModel):
    model_config = ConfigDict(extra="forbid")

    postgres: Literal["ok", "error"]
    redis_cache: Literal["ok", "error"]
    redis_queue: Literal["ok", "error"]


class ReadinessResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ready", "unavailable"]
    checks: ReadinessChecks
    timestamp: str


def utc_timestamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


async def _ping_postgres(engine: AsyncEngine) -> Literal["ok", "error"]:
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except Exception:
        _logger.info("health.postgres_unavailable")
        return "error"
    return "ok"


async def _ping_redis(client: Redis, check_name: str) -> Literal["ok", "error"]:
    try:
        pong = await client.ping()
    except Exception:
        _logger.info("health.redis_unavailable", check=check_name)
        return "error"
    if pong:
        return "ok"
    return "error"


def _checks_from_request(request: Request) -> tuple[AsyncEngine, Redis, Redis] | None:
    engine = getattr(request.app.state, "engine", None)
    cache = getattr(request.app.state, "redis_cache", None)
    queue = getattr(request.app.state, "redis_queue", None)
    if engine is None or cache is None or queue is None:
        return None
    return engine, cache, queue


@router.get("/health/live", operation_id="health_liveness", response_model=LivenessResponse)
async def liveness() -> LivenessResponse:
    """Process is up. This probe does not touch PostgreSQL or Redis."""

    return LivenessResponse(status="alive")


@router.get(
    "/health/ready",
    operation_id="health_readiness",
    response_model=ReadinessResponse,
    responses={503: {"model": ReadinessResponse}},
)
async def readiness(request: Request) -> JSONResponse:
    """SELECT 1 plus PING on Redis DB 0 (cache) and DB 1 (queue)."""

    dependencies = _checks_from_request(request)
    if dependencies is None:
        payload = ReadinessResponse(
            status="unavailable",
            checks=ReadinessChecks(postgres="error", redis_cache="error", redis_queue="error"),
            timestamp=utc_timestamp(),
        )
        return JSONResponse(status_code=503, content=payload.model_dump())

    engine, cache, queue = dependencies
    postgres = await _ping_postgres(engine)
    redis_cache = await _ping_redis(cache, "redis_cache")
    redis_queue = await _ping_redis(queue, "redis_queue")
    ready = postgres == "ok" and redis_cache == "ok" and redis_queue == "ok"
    payload = ReadinessResponse(
        status="ready" if ready else "unavailable",
        checks=ReadinessChecks(
            postgres=postgres,
            redis_cache=redis_cache,
            redis_queue=redis_queue,
        ),
        timestamp=utc_timestamp(),
    )
    return JSONResponse(
        status_code=200 if ready else 503,
        content=payload.model_dump(),
    )
