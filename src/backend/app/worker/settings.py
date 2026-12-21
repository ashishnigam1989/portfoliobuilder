"""ARQ WorkerSettings. M1 registers tenancy jobs. Later milestones stay named only."""

from typing import ClassVar

from arq import cron
from arq.connections import RedisSettings
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.telemetry import configure_telemetry
from app.wiring import build_runtime
from app.worker.tasks import (
    audit_retention_noop,
    execute_workspace_purge,
    expire_stale_ai_suggestions,
    generate_workspace_export,
    invalidate_edge_caches,
    maintain_audit_partitions,
    noop_health_task,
    parse_staged_resume_import,
    purge_deleted_media,
    purge_expired_auth_material,
    render_resume_export_pdf,
    rollup_ai_usage_metrics,
    validate_and_finalize_media,
)


async def startup(ctx: dict[str, object]) -> None:
    settings = get_settings()
    configure_logging(settings)
    configure_telemetry(settings)
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    redis_cache = Redis.from_url(settings.redis_url, decode_responses=True)
    ctx["engine"] = engine
    ctx["redis_cache"] = redis_cache
    ctx["runtime"] = build_runtime(settings, engine, redis_cache)


async def shutdown(ctx: dict[str, object]) -> None:
    redis_cache = ctx.get("redis_cache")
    engine = ctx.get("engine")
    if redis_cache is not None:
        await redis_cache.aclose()  # type: ignore[attr-defined]
    if engine is not None:
        await engine.dispose()  # type: ignore[attr-defined]


class WorkerSettings:
    functions: ClassVar[list[object]] = [
        noop_health_task,
        generate_workspace_export,
        execute_workspace_purge,
        purge_expired_auth_material,
        maintain_audit_partitions,
        validate_and_finalize_media,
        purge_deleted_media,
        parse_staged_resume_import,
        invalidate_edge_caches,
        render_resume_export_pdf,
        expire_stale_ai_suggestions,
        rollup_ai_usage_metrics,
        audit_retention_noop,
    ]
    cron_jobs: ClassVar[list[object]] = [
        cron(purge_expired_auth_material, hour=3, minute=15),
        cron(maintain_audit_partitions, hour=3, minute=20),
        cron(execute_workspace_purge, hour=3, minute=25),
        cron(expire_stale_ai_suggestions, hour=4, minute=10),
        cron(rollup_ai_usage_metrics, hour=4, minute=20),
        cron(audit_retention_noop, hour=3, minute=40),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_queue_url)
    max_tries = 3
    job_timeout = 120
