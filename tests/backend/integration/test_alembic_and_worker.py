"""Empty Alembic head and the ARQ no-op task."""

import os
import subprocess
from pathlib import Path

import pytest
from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import Worker
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.worker.tasks import noop_health_task

BACKEND_ROOT = Path(__file__).resolve().parents[3] / "src" / "backend"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


def _alembic(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "alembic", *args],
        cwd=BACKEND_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def test_single_empty_head_round_trips() -> None:
    _require_env("MIGRATOR_DATABASE_URL")
    upgrade = _alembic("upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr
    heads = _alembic("heads")
    assert heads.returncode == 0, heads.stderr
    head_lines = [line for line in heads.stdout.splitlines() if "(head)" in line]
    assert head_lines == ["0008_m7_admin_audit_moderation (head)"]
    check = _alembic("check")
    assert check.returncode == 0, check.stdout + check.stderr
    down = _alembic("downgrade", "base")
    assert down.returncode == 0, down.stderr
    again = _alembic("upgrade", "head")
    assert again.returncode == 0, again.stderr


async def test_upgrade_creates_m2_profile_and_media_tables() -> None:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
                )
            )
            names = [row[0] for row in rows]
    finally:
        await engine.dispose()
    assert "users" in names
    assert "workspaces" in names
    assert "professional_profiles" in names
    assert "audit_logs" in names
    assert "billing_plans" in names
    assert "profile_experiences" in names
    assert "media_assets" in names
    assert "templates" in names
    assert "template_versions" in names
    assert "portfolios" in names
    assert "portfolio_section_configs" in names
    assert "cms_review_comments" in names


async def test_worker_executes_noop_health_task() -> None:
    redis_settings = RedisSettings.from_dsn(_require_env("REDIS_QUEUE_URL"))
    pool = await create_pool(redis_settings)
    try:
        job = await pool.enqueue_job("noop_health_task")
        assert job is not None
        worker = Worker(
            functions=[noop_health_task],
            redis_settings=redis_settings,
            burst=True,
            max_jobs=1,
            handle_signals=False,
            health_check_interval=3600,
        )
        await worker.async_run()
        assert await job.result(timeout=10) == "ok"
    finally:
        await pool.aclose()
