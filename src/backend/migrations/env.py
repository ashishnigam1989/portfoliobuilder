"""Alembic environment. Runs as pb_migrator, never from API startup."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import get_settings
from app.core.db import Base
from app.core.migration_guards import (
    apply_migration_session_guards,
    release_migration_session_guards,
)
from app.model_registry import audit_orm as _audit_orm

_ = _audit_orm


def include_object(object_: object, name: str | None, type_: str, reflected: bool, compare_to: object) -> bool:
    """Ignore monthly audit partitions. The parent table is the mapped relation."""

    if type_ == "table" and name is not None and (
        name.startswith("audit_logs_y")
        or name == "audit_logs_default"
        or name.startswith("ai_usage_ledger_y")
        or name == "ai_usage_ledger_default"
    ):
        return False
    return True

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    # ConfigParser treats % as interpolation. Escape it for Alembic's ini layer.
    return get_settings().migrator_database_url.replace("%", "%%")


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    apply_migration_session_guards(connection)
    connection.commit()
    try:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()
    finally:
        release_migration_session_guards(connection)
        connection.commit()


async def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _database_url()
    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
