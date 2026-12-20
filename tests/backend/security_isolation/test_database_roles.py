"""pb_app_rw cannot create tables. Role attributes match DOC-P4-03."""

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


async def test_app_role_cannot_create_tables() -> None:
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            with pytest.raises(DBAPIError):
                await connection.execute(text("CREATE TABLE m0_privilege_probe (id integer)"))
            await connection.rollback()
    finally:
        await engine.dispose()


async def test_role_attributes_match_the_least_privilege_contract() -> None:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    expected = {
        "pb_migrator": {
            "rolsuper": False,
            "rolcreatedb": False,
            "rolcreaterole": True,
            "rolbypassrls": True,
        },
        "pb_app_rw": {
            "rolsuper": False,
            "rolcreatedb": False,
            "rolcreaterole": False,
            "rolbypassrls": False,
        },
        "pb_support_ro": {
            "rolsuper": False,
            "rolcreatedb": False,
            "rolcreaterole": False,
            "rolbypassrls": False,
        },
    }
    try:
        async with engine.connect() as connection:
            for role_name, attributes in expected.items():
                row = (
                    await connection.execute(
                        text(
                            "SELECT rolsuper, rolcreatedb, rolcreaterole, rolbypassrls "
                            "FROM pg_roles WHERE rolname = :role_name"
                        ),
                        {"role_name": role_name},
                    )
                ).one()
                assert {
                    "rolsuper": row.rolsuper,
                    "rolcreatedb": row.rolcreatedb,
                    "rolcreaterole": row.rolcreaterole,
                    "rolbypassrls": row.rolbypassrls,
                } == attributes
            support_config = await connection.scalar(
                text("SELECT rolconfig FROM pg_roles WHERE rolname = 'pb_support_ro'")
            )
    finally:
        await engine.dispose()
    assert support_config is not None
    assert "default_transaction_read_only=on" in support_config
