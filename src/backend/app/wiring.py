"""Composition root. Module packages do not import their siblings."""

from dataclasses import dataclass

from arq import create_pool
from arq.connections import RedisSettings
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import build_session_factory
from app.core.email import LogEmailDeliveryAdapter
from app.modules.audit.application.service import AuditLogWriter
from app.modules.billing.application.service import BillingQueryService
from app.modules.cms.domain.rich_text import RichTextRejected, sanitize_rich_text
from app.modules.identity.application.service import (
    IdentityService,
    LinkedWorkspace,
    ProvisionedWorkspace,
)
from app.modules.media.application.service import MediaService
from app.modules.organization.application.service import OrganizationService
from app.modules.profile.application.commands import ProfileService
from app.modules.profile.application.service import ProfileShellService
from app.modules.profile.domain.documents import NarrativeRejected
from app.modules.workspace.application.service import JobEnqueuer, WorkspaceService


class ArqEnqueuer(JobEnqueuer):
    def __init__(self, redis_queue_url: str) -> None:
        self._redis_queue_url = redis_queue_url
        self._pool: object | None = None

    async def enqueue(self, name: str, *args: str) -> None:
        if self._pool is None:
            self._pool = await create_pool(RedisSettings.from_dsn(self._redis_queue_url))
        await self._pool.enqueue_job(name, *args)  # type: ignore[attr-defined]


class PersonalWorkspaceProvisioner:
    def __init__(self, workspaces: WorkspaceService, profiles: ProfileShellService) -> None:
        self._workspaces = workspaces
        self._profiles = profiles

    async def provision_personal_workspace(
        self,
        session: AsyncSession,
        *,
        owner_user_id: object,
        full_name: str,
        career_stage: str | None,
    ) -> ProvisionedWorkspace:
        created = await self._workspaces.create_personal(
            session,
            owner_user_id=owner_user_id,  # type: ignore[arg-type]
            full_name=full_name,
        )
        profile_id = await self._profiles.create_shell(
            session,
            workspace_id=created.id,
            full_name=full_name,
            career_stage=career_stage,
        )
        return ProvisionedWorkspace(
            workspace_id=created.id,
            slug=created.slug,
            display_name=created.display_name,
            role="WS_OWNER",
            primary_profile_id=profile_id,
        )


def sanitize_narrative(value: object, *, max_bytes: int, max_chars: int) -> dict[str, object]:
    """Cms sanitizer, translated so profile does not import cms."""

    try:
        return sanitize_rich_text(value, max_bytes=max_bytes, max_chars=max_chars)
    except RichTextRejected as exc:
        raise NarrativeRejected(exc.code) from exc


class WorkspaceDirectoryAdapter:
    def __init__(self, workspaces: WorkspaceService) -> None:
        self._workspaces = workspaces

    async def list_for_user(self, user_id: object) -> list[LinkedWorkspace]:
        rows = await self._workspaces.list_for_user(user_id)  # type: ignore[arg-type]
        return [
            LinkedWorkspace(
                id=row.id,
                slug=row.slug,
                display_name=row.display_name,
                workspace_kind=row.workspace_kind,
                role=row.role,
                primary_profile_id=row.primary_profile_id,
            )
            for row in rows
        ]


@dataclass
class Runtime:
    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]
    email: LogEmailDeliveryAdapter
    identity: IdentityService
    workspace: WorkspaceService
    billing: BillingQueryService
    organization: OrganizationService
    media: MediaService
    profile: ProfileService


def build_runtime(settings: Settings, engine: AsyncEngine, redis_cache: Redis) -> Runtime:
    session_factory = build_session_factory(engine)
    audit = AuditLogWriter()
    profiles = ProfileShellService()
    queue = ArqEnqueuer(settings.redis_queue_url)
    workspaces = WorkspaceService(
        session_factory,
        settings,
        audit,
        profiles,
        queue,
    )
    email = LogEmailDeliveryAdapter()
    billing = BillingQueryService(session_factory)
    media = MediaService(session_factory, settings, workspaces, billing, queue)
    profile = ProfileService(
        session_factory,
        settings,
        workspaces,
        media,
        audit,
        queue,
        sanitize_narrative,
        profiles,
    )
    identity = IdentityService(
        session_factory,
        settings,
        email,
        audit,
        PersonalWorkspaceProvisioner(workspaces, profiles),
        WorkspaceDirectoryAdapter(workspaces),
        redis_cache,
    )
    return Runtime(
        settings=settings,
        session_factory=session_factory,
        email=email,
        identity=identity,
        workspace=workspaces,
        billing=billing,
        organization=OrganizationService(settings),
        media=media,
        profile=profile,
    )
