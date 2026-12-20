"""DB-ISO-02, DB-ISO-03, DB-ISO-04, and DB-ISO-07 for profile and media."""

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.main import create_app

PASSWORD = "correct-horse-battery"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for isolation tests")
    return value


@pytest.fixture(autouse=True)
def _m2_env(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SESSION_SECRET", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("MEDIA_STORAGE_DIR", str(tmp_path))
    _require_env("DATABASE_URL")
    _require_env("MIGRATOR_DATABASE_URL")
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    from redis import Redis

    Redis.from_url(redis_url).flushdb()
    get_settings.cache_clear()


async def _register(client: AsyncClient, name: str) -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"{name.lower().replace(' ', '')}.{uuid4().hex[:8]}@example.com",
            "password": PASSWORD,
            "full_name": f"{name} {uuid4().hex[:6]}",
            "initial_career_stage": "WORKING_PROFESSIONAL",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _workspace(body: dict[str, object]) -> str:
    workspace = body["default_workspace"]
    assert isinstance(workspace, dict)
    return str(workspace["id"])


def _csrf(body: dict[str, object]) -> str:
    session = body["session"]
    assert isinstance(session, dict)
    return str(session["csrf_token"])


async def _seed() -> dict[str, str]:
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with (
            AsyncClient(transport=transport, base_url="http://test") as left,
            AsyncClient(transport=transport, base_url="http://test") as right,
        ):
            owner_a = await _register(left, "Owner A")
            owner_b = await _register(right, "Owner B")
            workspace_a = _workspace(owner_a)
            workspace_b = _workspace(owner_b)
            experience = await right.post(
                f"/api/v1/workspaces/{workspace_b}/profile/experiences",
                headers={"X-CSRF-Token": _csrf(owner_b)},
                json={
                    "engagement_type": "FULL_TIME",
                    "role_title": "Engineer",
                    "organization_name": "Contoso",
                    "start_year_month": "2021-01",
                },
            )
            project = await left.post(
                f"/api/v1/workspaces/{workspace_a}/profile/projects",
                headers={"X-CSRF-Token": _csrf(owner_a)},
                json={"title": "Local project"},
            )
            media = await right.post(
                f"/api/v1/workspaces/{workspace_b}/media/upload-intents",
                headers={
                    "X-CSRF-Token": _csrf(owner_b),
                    "Idempotency-Key": f"iso-media-{uuid4().hex[:8]}",
                },
                json={
                    "purpose": "AVATAR",
                    "original_filename": "a.png",
                    "declared_mime_type": "image/png",
                    "size_bytes": 8,
                },
            )
    assert experience.status_code == 201, experience.text
    assert project.status_code == 201, project.text
    assert media.status_code == 201, media.text
    return {
        "workspace_a": workspace_a,
        "workspace_b": workspace_b,
        "user_a": str(owner_a["user"]["id"]),  # type: ignore[index]
        "experience_b": str(experience.json()["item"]["id"]),
        "profile_b": str(owner_b["default_workspace"]["primary_profile_id"]),  # type: ignore[index]
        "project_a": str(project.json()["item"]["id"]),
        "media_b": str(media.json()["media_id"]),
        "profile_a": str(owner_a["default_workspace"]["primary_profile_id"]),  # type: ignore[index]
    }


async def test_db_iso_02_workspace_context_cannot_see_other_experience() -> None:
    seed = await _seed()
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            await connection.execute(text("SELECT set_config('app.rls_mode', 'TENANT', true)"))
            await connection.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": seed["user_a"]},
            )
            await connection.execute(
                text("SELECT set_config('app.current_workspace_id', :workspace_id, true)"),
                {"workspace_id": seed["workspace_a"]},
            )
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
    finally:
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
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            await connection.execute(text("SELECT set_config('app.rls_mode', 'TENANT', true)"))
            await connection.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": seed["user_a"]},
            )
            await connection.execute(
                text("SELECT set_config('app.current_workspace_id', :workspace_id, true)"),
                {"workspace_id": seed["workspace_a"]},
            )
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
    finally:
        await engine.dispose()


async def test_db_iso_04_cross_workspace_media_fk_is_rejected() -> None:
    seed = await _seed()
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            await connection.execute(text("SELECT set_config('app.rls_mode', 'TENANT', true)"))
            await connection.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": seed["user_a"]},
            )
            await connection.execute(
                text("SELECT set_config('app.current_workspace_id', :workspace_id, true)"),
                {"workspace_id": seed["workspace_a"]},
            )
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
    finally:
        await engine.dispose()


async def test_db_iso_07_deleting_media_nulls_avatar_and_keeps_workspace() -> None:
    seed = await _seed()
    migrator = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    app_engine = create_async_engine(_require_env("DATABASE_URL"))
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
        async with app_engine.begin() as connection:
            await connection.execute(text("SELECT set_config('app.rls_mode', 'TENANT', true)"))
            await connection.execute(
                text("SELECT set_config('app.current_user_id', :user_id, true)"),
                {"user_id": seed["user_a"]},
            )
            await connection.execute(
                text("SELECT set_config('app.current_workspace_id', :workspace_id, true)"),
                {"workspace_id": seed["workspace_b"]},
            )
            await connection.execute(
                text("DELETE FROM media_assets WHERE id = :id"),
                {"id": seed["media_b"]},
            )
    finally:
        await migrator.dispose()
        await app_engine.dispose()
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
