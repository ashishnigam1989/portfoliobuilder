"""SqlAlchemyUnitOfWork. SET LOCAL keeps tenant context off the pooled connection."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class SqlAlchemyUnitOfWork:
    """One transaction helper. Product commands arrive in M1 and use this type."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    @asynccontextmanager
    async def tenant_transaction(
        self,
        workspace_id: UUID,
        user_id: UUID,
    ) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                text(
                    "SELECT "
                    "set_config('app.rls_mode', 'TENANT', true), "
                    "set_config('app.current_workspace_id', :ws_id, true), "
                    "set_config('app.current_user_id', :user_id, true)"
                ),
                {"ws_id": str(workspace_id), "user_id": str(user_id)},
            )
            yield session
