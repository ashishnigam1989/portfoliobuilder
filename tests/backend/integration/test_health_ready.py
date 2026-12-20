"""Readiness probe against PostgreSQL 16 and Redis 7."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.db import build_session_factory
from app.core.migration_guards import (
    LOCK_TIMEOUT,
    STATEMENT_TIMEOUT,
    apply_migration_session_guards,
    release_migration_session_guards,
)
from app.core.uow import SqlAlchemyUnitOfWork
from app.main import create_app


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@asynccontextmanager
async def _started_client() -> AsyncIterator[AsyncClient]:
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


async def test_readiness_reports_postgres_and_both_redis_databases() -> None:
    async with _started_client() as client:
        response = await client.get("/health/ready")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"] == {
        "postgres": "ok",
        "redis_cache": "ok",
        "redis_queue": "ok",
    }
    assert body["timestamp"].endswith("Z")
    assert "password" not in response.text
    assert "://" not in response.text


async def test_migration_guards_set_timeouts_and_advisory_lock() -> None:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            await connection.run_sync(apply_migration_session_guards)
            lock_timeout = await connection.scalar(text("SHOW lock_timeout"))
            statement_timeout = await connection.scalar(text("SHOW statement_timeout"))
            held = await connection.scalar(
                text(
                    "SELECT COUNT(*) FROM pg_locks "
                    "WHERE locktype = 'advisory' AND granted AND pid = pg_backend_pid()"
                )
            )
            await connection.run_sync(release_migration_session_guards)
            await connection.commit()
    finally:
        await engine.dispose()
    assert lock_timeout == LOCK_TIMEOUT
    assert statement_timeout in {STATEMENT_TIMEOUT, "1min", "60000ms"}
    assert held == 1


async def test_unit_of_work_sets_local_workspace_context() -> None:
    engine = create_async_engine(_require_env("DATABASE_URL"))
    workspace_id = "00000000-0000-7000-8000-000000000001"
    user_id = "00000000-0000-7000-8000-000000000002"
    try:
        uow = SqlAlchemyUnitOfWork(build_session_factory(engine))
        from uuid import UUID

        async with uow.tenant_transaction(UUID(workspace_id), UUID(user_id)) as session:
            current_workspace = await session.scalar(
                text("SELECT current_setting('app.current_workspace_id', true)")
            )
            mode = await session.scalar(text("SELECT current_setting('app.rls_mode', true)"))
            assert current_workspace == workspace_id
            assert mode == "TENANT"
    finally:
        await engine.dispose()
