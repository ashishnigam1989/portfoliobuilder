"""DB-ISO-01 and DB-ISO-06 for the M1 tenant tables."""

import os

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for isolation tests")
    return value


async def test_db_iso_01_no_workspace_context_sees_zero_profile_rows() -> None:
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            count = await connection.scalar(text("SELECT count(*) FROM professional_profiles"))
    finally:
        await engine.dispose()
    assert count == 0


async def test_db_iso_06_app_role_cannot_update_or_delete_audit_logs() -> None:
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            with pytest.raises(DBAPIError):
                await connection.execute(text("UPDATE audit_logs SET action_key = 'tampered'"))
            await connection.rollback()
            with pytest.raises(DBAPIError):
                await connection.execute(text("DELETE FROM audit_logs"))
            await connection.rollback()
    finally:
        await engine.dispose()
