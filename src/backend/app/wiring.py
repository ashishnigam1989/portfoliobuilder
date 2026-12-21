"""Composition root. Module packages do not import their siblings."""

from dataclasses import dataclass
from uuid import UUID

from arq import create_pool
from arq.connections import RedisSettings
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.db import build_session_factory
from app.core.email import LogEmailDeliveryAdapter
from app.core.problems import Problem
from app.modules.admin.application.service import AdminService
from app.modules.ai.application.service import AIService
from app.modules.ai.infrastructure.adapters.gateway import build_gateway
from app.modules.audit.application.queries import AuditQueryService
from app.modules.audit.application.service import AuditLogWriter
from app.modules.authorization.domain.permissions import permissions_for_role
from app.modules.billing.application.service import BillingQueryService
from app.modules.cms.application.service import CmsService
from app.modules.cms.domain.rich_text import RichTextRejected, sanitize_rich_text
from app.modules.identity.application.service import (
    IdentityService,
    LinkedWorkspace,
    ProvisionedWorkspace,
)
from app.modules.media.application.service import MediaService
from app.modules.organization.application.service import OrganizationService
from app.modules.portfolio.application import ai_text as portfolio_ai
from app.modules.portfolio.application.service import PortfolioService
from app.modules.profile.application import ai_text as profile_ai
from app.modules.profile.application.commands import ProfileService
from app.modules.profile.application.service import ProfileShellService
from app.modules.profile.domain.documents import NarrativeRejected
from app.modules.publishing.application.service import PublishingService
from app.modules.resume.application import ai_text as resume_ai
from app.modules.resume.application.service import ResumeService
from app.modules.templates.application.service import TemplateCatalogService
from app.modules.templates.application.tokens import (
    ThemeRejected,
    compatible_tokens,
    validate_theme_tokens,
)
from app.modules.workspace.application.service import JobEnqueuer, WorkspaceService, WorkspaceView


class ArqEnqueuer(JobEnqueuer):
    def __init__(self, redis_queue_url: str) -> None:
        self._redis_queue_url = redis_queue_url
        self._pool: object | None = None

    async def enqueue(self, name: str, *args: str, job_id: str | None = None) -> None:
        if self._pool is None:
            self._pool = await create_pool(RedisSettings.from_dsn(self._redis_queue_url))
        if job_id is None:
            await self._pool.enqueue_job(name, *args)  # type: ignore[attr-defined]
            return
        await self._pool.enqueue_job(name, *args, _job_id=job_id)  # type: ignore[attr-defined]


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


def role_allows(role: str | None, permission: str) -> bool:
    if role is None:
        return False
    return permission in permissions_for_role(role)


class WorkspaceHeaderAdapter:
    def __init__(self, workspaces: WorkspaceService) -> None:
        self._workspaces = workspaces

    async def header(self, user_id: object, workspace_id: object) -> dict[str, object]:
        view: WorkspaceView = await self._workspaces.get(user_id, workspace_id)  # type: ignore[arg-type]
        return {
            "id": str(view.id),
            "slug": view.slug,
            "display_name": view.display_name,
            "workspace_kind": view.workspace_kind,
            "my_role": view.role,
            "sponsoring_organization": None,
        }


class CareerTextAdapter:
    """Routes approved text to the module that owns the target row."""

    async def read(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        target: dict[str, object],
    ) -> dict[str, object]:
        domain = str(target["target_domain"])
        if domain == "PROFILE":
            return await profile_ai.read_profile_field(session, workspace_id, target)
        if domain == "PORTFOLIO_OVERRIDE":
            return await portfolio_ai.read_override(session, workspace_id, target)
        if domain == "RESUME_OVERRIDE":
            return await resume_ai.read_override(session, workspace_id, target)
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Unknown suggestion target.")

    async def apply(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        target: dict[str, object],
        payload: dict[str, object],
        expected_version: int,
    ) -> int:
        domain = str(target["target_domain"])
        if domain == "PROFILE":
            return await profile_ai.apply_profile_field(
                session, workspace_id, target, payload, expected_version
            )
        if domain == "PORTFOLIO_OVERRIDE":
            return await portfolio_ai.apply_override(
                session, workspace_id, target, payload, expected_version
            )
        if domain == "RESUME_OVERRIDE":
            return await resume_ai.apply_override(
                session, workspace_id, target, payload, expected_version
            )
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Unknown suggestion target.")


class ThemeTokenAdapter:
    def validate(self, payload: dict[str, object], schema: dict[str, object]) -> dict[str, object]:
        try:
            return validate_theme_tokens(payload, schema)
        except ThemeRejected as exc:
            raise Problem(422, exc.code, "Theme tokens rejected", exc.detail) from exc

    def merge(
        self,
        current: dict[str, object],
        defaults: dict[str, object],
        schema: dict[str, object],
        *,
        preserve: bool,
    ) -> dict[str, object]:
        try:
            return compatible_tokens(current, defaults, schema, preserve=preserve)
        except ThemeRejected as exc:
            raise Problem(422, exc.code, "Theme tokens rejected", exc.detail) from exc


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
    templates: TemplateCatalogService
    portfolio: PortfolioService
    publishing: PublishingService
    resume: ResumeService
    ai: AIService
    cms: CmsService
    admin: AdminService
    audit_query: AuditQueryService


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
    templates = TemplateCatalogService(session_factory)
    portfolio = PortfolioService(
        session_factory,
        workspaces,
        billing,
        profile,
        media,
        audit,
        role_allows,
        sanitize_narrative,
        ThemeTokenAdapter(),
    )
    resume = ResumeService(
        session_factory,
        settings,
        workspaces,
        billing,
        profile,
        audit,
        role_allows,
        queue,
    )
    publishing = PublishingService(
        session_factory,
        settings,
        workspaces,
        billing,
        role_allows,
        portfolio,
        profile,
        media,
        audit,
        queue,
        redis_cache,
    )
    ai = AIService(
        session_factory,
        settings,
        workspaces,
        role_allows,
        billing,
        CareerTextAdapter(),
        audit,
        redis_cache,
        build_gateway(
            openai_api_key=settings.openai_api_key,
            anthropic_api_key=settings.anthropic_api_key,
        ),
    )
    cms = CmsService(
        session_factory, WorkspaceHeaderAdapter(workspaces), profile, portfolio, resume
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

    async def audit_access(user_id: UUID, workspace_id: UUID) -> str:
        role = await workspaces.active_role(user_id, workspace_id)
        if role is None:
            return "missing"
        if "audit:read_workspace" not in permissions_for_role(role):
            return "denied"
        return "ok"

    admin = AdminService(
        session_factory,
        settings,
        audit,
        redis_cache,
        queue,
        identity.platform_role,
    )
    audit_query = AuditQueryService(
        session_factory,
        cursor_secret=settings.session_secret,
        access=audit_access,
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
        templates=templates,
        portfolio=portfolio,
        publishing=publishing,
        resume=resume,
        ai=ai,
        cms=cms,
        admin=admin,
        audit_query=audit_query,
    )
