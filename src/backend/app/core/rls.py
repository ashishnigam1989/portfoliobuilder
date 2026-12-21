"""SET LOCAL tenant context. Values live only for the current transaction."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_PRINCIPAL = text(
    "SELECT "
    "set_config('app.rls_mode', 'TENANT', true), "
    "set_config('app.current_user_id', :user_id, true), "
    "set_config('app.current_workspace_id', '', true), "
    "set_config('app.current_org_id', '', true)"
)

_TENANT = text(
    "SELECT "
    "set_config('app.rls_mode', 'TENANT', true), "
    "set_config('app.current_user_id', :user_id, true), "
    "set_config('app.current_workspace_id', :workspace_id, true), "
    "set_config('app.current_org_id', '', true)"
)


async def apply_principal(session: AsyncSession, user_id: UUID) -> None:
    """Tenant mode for the signed-in user before a workspace id is chosen."""

    await session.execute(_PRINCIPAL, {"user_id": str(user_id)})


async def apply_tenant(session: AsyncSession, workspace_id: UUID, user_id: UUID) -> None:
    await session.execute(
        _TENANT,
        {"user_id": str(user_id), "workspace_id": str(workspace_id)},
    )


_PLATFORM = text(
    "SELECT "
    "set_config('app.rls_mode', 'PLATFORM_ADMIN', true), "
    "set_config('app.current_user_id', :user_id, true), "
    "set_config('app.current_workspace_id', '', true), "
    "set_config('app.current_org_id', '', true)"
)

_PUBLIC = text(
    "SELECT "
    "set_config('app.rls_mode', 'PUBLIC_RESOLVER', true), "
    "set_config('app.current_user_id', '', true), "
    "set_config('app.current_workspace_id', '', true), "
    "set_config('app.current_org_id', '', true)"
)

_SUPPORT = text(
    "SELECT "
    "set_config('app.rls_mode', 'SUPPORT_READONLY', true), "
    "set_config('app.current_user_id', :user_id, true), "
    "set_config('app.current_workspace_id', '', true), "
    "set_config('app.current_org_id', '', true)"
)


async def apply_platform_admin(session: AsyncSession, user_id: UUID) -> None:
    """Staff write context. Callers must already have checked platform role."""

    await session.execute(_PLATFORM, {"user_id": str(user_id)})


async def apply_public_resolver(session: AsyncSession) -> None:
    await session.execute(_PUBLIC)


async def apply_support_readonly(session: AsyncSession, user_id: UUID) -> None:
    """Support read context. The caller sets the transaction read only first."""

    await session.execute(_SUPPORT, {"user_id": str(user_id)})
