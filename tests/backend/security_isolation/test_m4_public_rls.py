"""DB-ISO-05: the public resolver sees only the live published snapshot."""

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


async def test_public_resolver_hides_draft_suspended_and_old_versions() -> None:
    suffix = uuid4().hex[:8]
    user_id = str(uuid4())
    workspace_id = str(uuid4())
    profile_id = str(uuid4())
    draft_id = str(uuid4())
    live_id = str(uuid4())
    suspended_id = str(uuid4())
    draft_version = str(uuid4())
    old_version = str(uuid4())
    live_version = str(uuid4())
    suspended_version = str(uuid4())
    migrator = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    snapshot = '{"schema_version": 1}'
    try:
        async with migrator.begin() as connection:
            template_id = await connection.scalar(
                text("SELECT id FROM templates WHERE slug = 'developer-minimal'")
            )
            template_version_id = await connection.scalar(
                text(
                    """
                    SELECT latest_version_id FROM templates
                    WHERE slug = 'developer-minimal'
                    """
                )
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO users (id, email_normalized, email_display, full_name)
                    VALUES (:user_id, :email, :email, 'Owner')
                    """
                ),
                {"user_id": user_id, "email": f"iso5-{suffix}@example.com"},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO workspaces (id, slug_normalized, display_name, owner_user_id)
                    VALUES (:workspace_id, :slug, 'ISO', :user_id)
                    """
                ),
                {"workspace_id": workspace_id, "slug": f"iso{suffix}", "user_id": user_id},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO professional_profiles (id, workspace_id, full_name)
                    VALUES (:profile_id, :workspace_id, 'Owner')
                    """
                ),
                {"profile_id": profile_id, "workspace_id": workspace_id},
            )
            for portfolio_id, title in (
                (draft_id, "Draft"),
                (live_id, "Live"),
                (suspended_id, "Suspended"),
            ):
                await connection.execute(
                    text(
                        """
                        INSERT INTO portfolios (
                            id, workspace_id, profile_id, title, template_id,
                            pinned_template_version_id
                        ) VALUES (
                            :id, :workspace_id, :profile_id, :title,
                            :template_id, :template_version_id
                        )
                        """
                    ),
                    {
                        "id": portfolio_id,
                        "workspace_id": workspace_id,
                        "profile_id": profile_id,
                        "title": title,
                        "template_id": template_id,
                        "template_version_id": template_version_id,
                    },
                )
            for version_id, portfolio_id, number in (
                (draft_version, draft_id, 1),
                (old_version, live_id, 1),
                (live_version, live_id, 2),
                (suspended_version, suspended_id, 1),
            ):
                await connection.execute(
                    text(
                        """
                        INSERT INTO published_versions (
                            id, workspace_id, portfolio_id, version_number, template_id,
                            template_version_id, semver_string, renderer_key,
                            snapshot_payload_jsonb, content_checksum_sha256
                        ) VALUES (
                            :id, :workspace_id, :portfolio_id, :number, :template_id,
                            :template_version_id, '1.0.0', 'portfolio/developer-minimal@v1',
                            CAST(:snapshot AS jsonb), :checksum
                        )
                        """
                    ),
                    {
                        "id": version_id,
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "number": number,
                        "template_id": template_id,
                        "template_version_id": template_version_id,
                        "snapshot": snapshot,
                        "checksum": f"{number:064d}"[-64:],
                    },
                )
            await connection.execute(
                text(
                    """
                    UPDATE portfolios
                    SET visibility_mode = 'PUBLISHED_PUBLIC',
                        active_published_version_id = :version_id,
                        last_published_at = now()
                    WHERE id = :portfolio_id
                    """
                ),
                {"version_id": live_version, "portfolio_id": live_id},
            )
            await connection.execute(
                text(
                    """
                    UPDATE portfolios
                    SET visibility_mode = 'SUSPENDED_MODERATION',
                        active_published_version_id = :version_id,
                        suspended_at = now()
                    WHERE id = :portfolio_id
                    """
                ),
                {"version_id": suspended_version, "portfolio_id": suspended_id},
            )
    finally:
        await migrator.dispose()

    app_engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with app_engine.begin() as connection:
            await connection.execute(
                text("SELECT set_config('app.rls_mode', 'PUBLIC_RESOLVER', true)")
            )
            rows = await connection.scalars(text("SELECT id::text FROM published_versions"))
            visible = set(rows.all())
    finally:
        await app_engine.dispose()
    assert live_version in visible
    assert draft_version not in visible
    assert old_version not in visible
    assert suspended_version not in visible
