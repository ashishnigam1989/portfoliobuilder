"""Workspace dashboard and authenticated draft preview.

Workspace rows are read through an injected header port so this module
does not import the workspace package.
"""

from typing import Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.problems import Problem
from app.core.rls import apply_tenant
from app.modules.ai.application.summary import empty_ai_activity
from app.modules.portfolio.application.service import PortfolioService
from app.modules.profile.application.commands import ProfileService
from app.modules.resume.application.service import ResumeService


class WorkspaceHeader(Protocol):
    async def header(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]: ...


class CmsService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        workspaces: WorkspaceHeader,
        profiles: ProfileService,
        portfolios: PortfolioService,
        resumes: ResumeService,
    ) -> None:
        self._session_factory = session_factory
        self._workspaces = workspaces
        self._profiles = profiles
        self._portfolios = portfolios
        self._resumes = resumes

    async def dashboard(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        workspace = await self._workspaces.header(user_id, workspace_id)
        profile = await self._profiles.dashboard_summary(user_id, workspace_id)
        portfolios = await self._portfolios.summarize(user_id, workspace_id)
        resumes = await self._resumes.summarize(user_id, workspace_id)
        return {
            "workspace": workspace,
            "profile_summary": profile,
            "portfolios_summary": portfolios,
            "resumes_summary": resumes,
            "ai_activity_summary": empty_ai_activity(),
            "open_review_comments_count": await self._open_comments(user_id, workspace_id),
        }

    async def preview(
        self, user_id: UUID, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        return await self._portfolios.build_preview(user_id, workspace_id, portfolio_id)

    async def list_comments(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._workspaces.header(user_id, workspace_id)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            rows = (
                (
                    await session.execute(
                        text(
                            """
                            SELECT id, status FROM cms_review_comments
                            WHERE workspace_id = :workspace_id
                            ORDER BY created_at, id
                            """
                        ),
                        {"workspace_id": workspace_id},
                    )
                )
                .mappings()
                .all()
            )
        return {"items": [{"id": str(row["id"]), "status": row["status"]} for row in rows]}

    def deny_comment_write(self) -> None:
        raise Problem(
            403,
            "INSUFFICIENT_ROLE_PERMISSION",
            "Permission denied",
            "Review comments stay unavailable while reviewer roles are undecided.",
            meta={"required_permission": "review:comment", "open_question": "OQ-WS-04"},
        )

    async def _open_comments(self, user_id: UUID, workspace_id: UUID) -> int:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            count = await session.scalar(
                text(
                    """
                    SELECT count(*) FROM cms_review_comments
                    WHERE workspace_id = :workspace_id AND status = 'OPEN'
                    """
                ),
                {"workspace_id": workspace_id},
            )
        return int(count or 0)
