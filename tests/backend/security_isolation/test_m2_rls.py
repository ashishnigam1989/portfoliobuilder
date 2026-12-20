"""DB-ISO-02, DB-ISO-03, DB-ISO-04, and DB-ISO-07 for profile and media.

Rows are inserted by the migrator role. The isolation job has Postgres and no Redis.
"""

import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for isolation tests")
    return value


async def _seed() -> dict[str, str]:
    suffix = uuid4().hex[:8]
    ids = {
        "user_a": str(uuid4()),
        "user_b": str(uuid4()),
        "workspace_a": str(uuid4()),
        "workspace_b": str(uuid4()),
        "profile_a": str(uuid4()),
        "profile_b": str(uuid4()),
        "experience_b": str(uuid4()),
        "project_a": str(uuid4()),
        "media_b": str(uuid4()),
    }
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO users (id, email_normalized, email_display, full_name)
                    VALUES
                        (:user_a, :email_a, :email_a, 'Owner A'),
                        (:user_b, :email_b, :email_b, 'Owner B')
                    """
                ),
                {
                    "user_a": ids["user_a"],
                    "user_b": ids["user_b"],
                    "email_a": f"iso-a-{suffix}@example.com",
                    "email_b": f"iso-b-{suffix}@example.com",
                },
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO workspaces (
                        id, slug_normalized, display_name, owner_user_id
                    ) VALUES
                        (:workspace_a, :slug_a, 'Workspace A', :user_a),
                        (:workspace_b, :slug_b, 'Workspace B', :user_b)
                    """
                ),
                {
                    **ids,
                    "slug_a": f"isoa{suffix}",
                    "slug_b": f"isob{suffix}",
                },
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO professional_profiles (id, workspace_id, full_name)
                    VALUES
                        (:profile_a, :workspace_a, 'Owner A'),
                        (:profile_b, :workspace_b, 'Owner B')
                    """
                ),
                ids,
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO profile_experiences (
                        id, workspace_id, profile_id, engagement_type, role_title,
                        organization_name, start_year_month
                    ) VALUES (
                        :experience_b, :workspace_b, :profile_b, 'FULL_TIME',
                        'Engineer', 'Contoso', '2021-01'
                    )
                    """
                ),
                ids,
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO profile_projects (id, workspace_id, profile_id, title)
                    VALUES (:project_a, :workspace_a, :profile_a, 'Local project')
                    """
                ),
                ids,
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO media_assets (
                        id, workspace_id, purpose, original_filename,
                        declared_mime_type, size_bytes, private_s3_key
                    ) VALUES (
                        :media_b, :workspace_b, 'AVATAR', 'a.png',
                        'image/png', 8, :storage_key
                    )
                    """
                ),
                {
                    **ids,
                    "storage_key": (
                        f"workspaces/{ids['workspace_b']}/media/{ids['media_b']}/object"
                    ),
                },
            )
    finally:
        await engine.dispose()
    return ids


async def _as_app(workspace_id: str, user_id: str):
    engine = create_async_engine(_require_env("DATABASE_URL"))
    connection = await engine.connect()
    transaction = await connection.begin()
    await connection.execute(text("SELECT set_config('app.rls_mode', 'TENANT', true)"))
    await connection.execute(
        text("SELECT set_config('app.current_user_id', :user_id, true)"),
        {"user_id": user_id},
    )
    await connection.execute(
        text("SELECT set_config('app.current_workspace_id', :workspace_id, true)"),
        {"workspace_id": workspace_id},
    )
    return engine, connection, transaction


async def test_db_iso_02_workspace_context_cannot_see_other_experience() -> None:
    seed = await _seed()
    engine, connection, transaction = await _as_app(seed["workspace_a"], seed["user_a"])
    try:
        visible = await connection.scalar(
            text("SELECT count(*) FROM profile_experiences WHERE id = :id"),
            {"id": seed["experience_b"]},
        )
        updated = await connection.execute(
            text("UPDATE profile_experiences SET role_title = 'Tampered' WHERE id = :id"),
            {"id": seed["experience_b"]},
        )
        deleted = await connection.execute(
            text("DELETE FROM profile_experiences WHERE id = :id"),
            {"id": seed["experience_b"]},
        )
        await transaction.commit()
    finally:
        await connection.close()
        await engine.dispose()
    assert visible == 0
    assert updated.rowcount == 0
    assert deleted.rowcount == 0
    untouched = await _scalar(
        "SELECT role_title FROM profile_experiences WHERE id = :id", id=seed["experience_b"]
    )
    assert untouched == "Engineer"


async def test_db_iso_03_insert_for_other_workspace_is_rejected() -> None:
    seed = await _seed()
    engine, connection, transaction = await _as_app(seed["workspace_a"], seed["user_a"])
    try:
        with pytest.raises(DBAPIError):
            await connection.execute(
                text(
                    """
                    INSERT INTO profile_experiences (
                        id, workspace_id, profile_id, engagement_type, role_title,
                        organization_name, start_year_month
                    ) VALUES (
                        gen_random_uuid(), :workspace_id, :profile_id, 'FULL_TIME',
                        'Nope', 'Elsewhere', '2022-01'
                    )
                    """
                ),
                {
                    "workspace_id": seed["workspace_b"],
                    "profile_id": seed["profile_b"],
                },
            )
        await transaction.rollback()
    finally:
        await connection.close()
        await engine.dispose()


async def test_db_iso_04_cross_workspace_media_fk_is_rejected() -> None:
    seed = await _seed()
    engine, connection, transaction = await _as_app(seed["workspace_a"], seed["user_a"])
    try:
        with pytest.raises(DBAPIError):
            await connection.execute(
                text(
                    """
                    INSERT INTO profile_project_media (
                        workspace_id, project_id, media_asset_id, sort_order
                    ) VALUES (
                        :workspace_id, :project_id, :media_id, 1000
                    )
                    """
                ),
                {
                    "workspace_id": seed["workspace_a"],
                    "project_id": seed["project_a"],
                    "media_id": seed["media_b"],
                },
            )
        await transaction.rollback()
    finally:
        await connection.close()
        await engine.dispose()


async def test_db_iso_07_deleting_media_nulls_avatar_and_keeps_workspace() -> None:
    seed = await _seed()
    migrator = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with migrator.begin() as connection:
            await connection.execute(
                text(
                    """
                    UPDATE professional_profiles
                    SET avatar_media_id = :media_id
                    WHERE id = :profile_id
                    """
                ),
                {"media_id": seed["media_b"], "profile_id": seed["profile_b"]},
            )
    finally:
        await migrator.dispose()
    engine, connection, transaction = await _as_app(seed["workspace_b"], seed["user_b"])
    try:
        await connection.execute(
            text("DELETE FROM media_assets WHERE id = :id"),
            {"id": seed["media_b"]},
        )
        await transaction.commit()
    finally:
        await connection.close()
        await engine.dispose()
    avatar = await _scalar(
        "SELECT avatar_media_id FROM professional_profiles WHERE id = :id",
        id=seed["profile_b"],
    )
    workspace_id = await _scalar(
        "SELECT workspace_id FROM professional_profiles WHERE id = :id",
        id=seed["profile_b"],
    )
    assert avatar is None
    assert str(workspace_id) == seed["workspace_b"]


async def _scalar(sql: str, **params: object) -> object:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            return await connection.scalar(text(sql), params)
    finally:
        await engine.dispose()
