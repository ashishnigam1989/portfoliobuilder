"""Primary profile shell. Section CRUD is M2."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.tokens import uuid7


class ProfileShellService:
    async def create_shell(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        full_name: str,
        career_stage: str | None,
    ) -> UUID:
        profile_id = uuid7()
        await session.execute(
            text(
                """
                INSERT INTO professional_profiles (
                    id, workspace_id, is_primary, full_name, career_stage, version
                ) VALUES (
                    :id, :workspace_id, true, :full_name, :career_stage, 1
                )
                """
            ),
            {
                "id": profile_id,
                "workspace_id": workspace_id,
                "full_name": full_name,
                "career_stage": career_stage,
            },
        )
        return profile_id

    async def primary_profile_id(self, session: AsyncSession, workspace_id: UUID) -> UUID | None:
        value = await session.scalar(
            text(
                """
                SELECT id FROM professional_profiles
                WHERE workspace_id = :workspace_id AND is_primary = true
                """
            ),
            {"workspace_id": workspace_id},
        )
        return value if isinstance(value, UUID) else None
