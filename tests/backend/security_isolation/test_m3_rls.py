"""Portfolio rows stay inside the tenant RLS policy."""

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


async def test_portfolio_rows_are_invisible_without_tenant_context() -> None:
    suffix = uuid4().hex[:8]
    workspace_id = str(uuid4())
    user_id = str(uuid4())
    profile_id = str(uuid4())
    portfolio_id = str(uuid4())
    migrator = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with migrator.begin() as connection:
            template_version_id = await connection.scalar(
                text(
                    """
                    SELECT latest_version_id FROM templates
                    WHERE slug = 'developer-minimal'
                    """
                )
            )
            template_id = await connection.scalar(
                text("SELECT id FROM templates WHERE slug = 'developer-minimal'")
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO users (id, email_normalized, email_display, full_name)
                    VALUES (:user_id, :email, :email, 'Owner A')
                    """
                ),
                {"user_id": user_id, "email": f"m3-{suffix}@example.com"},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO workspaces (id, slug_normalized, display_name, owner_user_id)
                    VALUES (:workspace_id, :slug, 'M3 Workspace', :user_id)
                    """
                ),
                {
                    "workspace_id": workspace_id,
                    "slug": f"m3{suffix}",
                    "user_id": user_id,
                },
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
                    INSERT INTO portfolios (
                        id, workspace_id, profile_id, title, template_id,
                        pinned_template_version_id
                    ) VALUES (
                        :portfolio_id, :workspace_id, :profile_id, 'Secret draft',
                        :template_id, :template_version_id
                    )
                    """
                ),
                {
                    "portfolio_id": portfolio_id,
                    "workspace_id": workspace_id,
                    "profile_id": profile_id,
                    "template_id": template_id,
                    "template_version_id": template_version_id,
                },
            )
    finally:
        await migrator.dispose()

    app_engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with app_engine.connect() as connection:
            hidden = await connection.scalar(text("SELECT count(*) FROM portfolios"))
            await connection.rollback()
        async with app_engine.begin() as connection:
            await connection.execute(text("SELECT set_config('app.rls_mode', 'TENANT', true)"))
            await connection.execute(
                text("SELECT set_config('app.current_workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": user_id},
            )
            visible = await connection.scalar(
                text("SELECT count(*) FROM portfolios WHERE id = :id"),
                {"id": portfolio_id},
            )
    finally:
        await app_engine.dispose()
    assert hidden == 0
    assert visible == 1
