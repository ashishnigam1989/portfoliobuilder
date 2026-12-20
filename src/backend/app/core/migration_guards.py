"""Session guards applied by Alembic before any revision runs (DOC-P4-06)."""

from sqlalchemy import Connection, text

LOCK_TIMEOUT = "5s"
STATEMENT_TIMEOUT = "60s"
ADVISORY_LOCK_KEY = 72040001


def apply_migration_session_guards(connection: Connection) -> None:
    """Set fail-fast timeouts and take the deploy-wide advisory lock.

    ``pg_advisory_lock`` is session scoped, so it survives the transaction that
    Alembic opens for the revision. The caller releases it when the process ends.
    """

    connection.execute(text(f"SET lock_timeout = '{LOCK_TIMEOUT}'"))
    connection.execute(text(f"SET statement_timeout = '{STATEMENT_TIMEOUT}'"))
    connection.execute(
        text("SELECT pg_advisory_lock(:key)"),
        {"key": ADVISORY_LOCK_KEY},
    )


def release_migration_session_guards(connection: Connection) -> None:
    connection.execute(
        text("SELECT pg_advisory_unlock(:key)"),
        {"key": ADVISORY_LOCK_KEY},
    )
