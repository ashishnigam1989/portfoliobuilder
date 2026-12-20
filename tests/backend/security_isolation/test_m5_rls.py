"""Resume rows stay inside the tenant RLS policy."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for isolation tests")
    return value


async def test_resume_rows_are_invisible_without_tenant_context() -> None:
    suffix = uuid4().hex[:8]
    workspace_id = str(uuid4())
    user_id = str(uuid4())
    profile_id = str(uuid4())
    resume_id = str(uuid4())
    migrator = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    app = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with migrator.begin() as connection:
            template_version_id = await connection.scalar(
                text(
                    """
                    SELECT latest_version_id FROM templates
                    WHERE slug = 'ats-classic-single-column'
                    """
                )
            )
            template_id = await connection.scalar(
                text("SELECT id FROM templates WHERE slug = 'ats-classic-single-column'")
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO users (id, email_normalized, email_display, full_name)
                    VALUES (:user_id, :email, :email, 'Owner A')
                    """
                ),
                {"user_id": user_id, "email": f"m5-{suffix}@example.com"},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO workspaces (id, slug_normalized, display_name, owner_user_id)
                    VALUES (:workspace_id, :slug, 'M5 Workspace', :user_id)
                    """
                ),
                {"workspace_id": workspace_id, "slug": f"m5{suffix}", "user_id": user_id},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO professional_profiles (id, workspace_id, full_name)
                    VALUES (:profile_id, :workspace_id, 'Owner A')
                    """
                ),
                {"profile_id": profile_id, "workspace_id": workspace_id},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO resumes (
                        id, workspace_id, profile_id, title, target_role_title,
                        template_id, pinned_template_version_id
                    ) VALUES (
                        :resume_id, :workspace_id, :profile_id, 'Secret resume',
                        'Analyst', :template_id, :template_version_id
                    )
                    """
                ),
                {
                    "resume_id": resume_id,
                    "workspace_id": workspace_id,
                    "profile_id": profile_id,
                    "template_id": template_id,
                    "template_version_id": template_version_id,
                },
            )
        async with app.connect() as connection:
            visible = await connection.scalar(text("SELECT count(*) FROM resumes"))
        assert visible == 0
    finally:
        await app.dispose()
        async with migrator.begin() as connection:
            await connection.execute(
                text("DELETE FROM workspaces WHERE id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id = :user_id"),
                {"user_id": user_id},
            )
        await migrator.dispose()
