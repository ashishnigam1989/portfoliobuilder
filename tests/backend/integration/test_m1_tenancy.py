"""M1 tenancy kernel: register transaction, auth, and workspace isolation."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.main import create_app
from app.modules.profile.application.service import ProfileShellService

PASSWORD = "correct-horse-battery"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m1_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SESSION_SECRET", "0123456789abcdef0123456789abcdef")
    _require_env("DATABASE_URL")
    _require_env("MIGRATOR_DATABASE_URL")
    redis_url = _require_env("REDIS_URL")
    _require_env("REDIS_QUEUE_URL")
    from redis import Redis

    Redis.from_url(redis_url).flushdb()
    get_settings.cache_clear()


@asynccontextmanager
async def _client() -> AsyncIterator[AsyncClient]:
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            client.app = app  # type: ignore[attr-defined]
            yield client


async def _count(sql: str) -> int:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            value = await connection.scalar(text(sql))
    finally:
        await engine.dispose()
    return int(value or 0)


def _email(label: str) -> str:
    return f"{label}.{uuid4().hex[:10]}@example.com"


async def _register(client: AsyncClient, email: str, name: str = "Aarav Shah") -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": name,
            "initial_career_stage": "FRESHER",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _csrf(body: dict[str, object]) -> str:
    session = body["session"]
    assert isinstance(session, dict)
    token = session["csrf_token"]
    assert isinstance(token, str)
    return token


def _workspace_id(body: dict[str, object]) -> str:
    workspace = body["default_workspace"]
    assert isinstance(workspace, dict)
    return str(workspace["id"])


async def test_register_creates_user_workspace_profile_and_audit() -> None:
    async with _client() as client:
        body = await _register(client, _email("register"), "Meera Sharma")
    user = body["user"]
    workspace = body["default_workspace"]
    assert isinstance(user, dict)
    assert user["status"] == "PENDING_VERIFICATION"
    assert isinstance(workspace, dict)
    assert workspace["role"] == "WS_OWNER"
    assert workspace["workspace_kind"] == "PERSONAL"
    assert workspace["primary_profile_id"]
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            audit_count = await connection.scalar(
                text(
                    "SELECT count(*) FROM audit_logs "
                    "WHERE action_key = 'identity.registered' AND workspace_id = :workspace_id"
                ),
                {"workspace_id": workspace["id"]},
            )
            profile = await connection.scalar(
                text(
                    "SELECT full_name FROM professional_profiles WHERE id = :profile_id"
                ),
                {"profile_id": workspace["primary_profile_id"]},
            )
    finally:
        await engine.dispose()
    assert audit_count == 1
    assert profile == "Meera Sharma"


async def test_duplicate_email_does_not_reveal_the_account_or_create_a_row() -> None:
    email = _email("duplicate")
    async with _client() as client:
        await _register(client, email)
        before = await _count("SELECT count(*) FROM users")
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": PASSWORD,
                "full_name": "Someone Else",
            },
        )
    assert response.status_code == 202
    rendered = response.text.lower()
    assert "already" not in rendered
    assert "exists" not in rendered
    assert "duplicate" not in rendered
    assert await _count("SELECT count(*) FROM users") == before


async def test_register_rolls_back_when_profile_shell_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fail_shell(self: object, session: object, **kwargs: object) -> None:
        raise RuntimeError("profile shell failed")

    monkeypatch.setattr(ProfileShellService, "create_shell", fail_shell)
    email = _email("rollback")
    before = await _count(f"SELECT count(*) FROM users WHERE email_normalized = '{email}'")
    async with _client() as client:
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": PASSWORD,
                "full_name": "Rollback Owner",
            },
        )
    assert response.status_code == 503
    assert response.json()["error_code"] == "SERVICE_TEMPORARILY_UNAVAILABLE"
    assert "profile shell" not in response.text
    assert "traceback" not in response.text.lower()
    after = await _count(f"SELECT count(*) FROM users WHERE email_normalized = '{email}'")
    assert after == before


async def test_cross_workspace_read_is_404_and_unauthenticated_is_401() -> None:
    async with _client() as client:
        email_a = _email("iso-a")
        owner_a = await _register(client, email_a, "Owner A")
        owner_b = await _register(client, _email("iso-b"), "Owner B")
        workspace_b = _workspace_id(owner_b)
        client.cookies.clear()
        anonymous = await client.get(f"/api/v1/workspaces/{workspace_b}")
        assert anonymous.status_code == 401
        assert anonymous.headers["content-type"].startswith("application/problem+json")
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": email_a, "password": PASSWORD},
        )
        assert login.status_code == 200
        probed = await client.get(f"/api/v1/workspaces/{workspace_b}")
    assert probed.status_code == 404
    assert probed.json()["error_code"] == "WORKSPACE_NOT_FOUND"
    assert "Owner B" not in probed.text
    assert _workspace_id(owner_a) != workspace_b


async def test_csrf_missing_blocks_logout_and_password_reset_revokes_the_session() -> None:
    async with _client() as client:
        email = _email("csrf")
        body = await _register(client, email)
        denied = await client.post("/api/v1/auth/logout")
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "CSRF_TOKEN_INVALID"
        still = await client.get("/api/v1/auth/session")
        assert still.status_code == 200
        reset = await client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": email},
        )
        assert reset.status_code == 202
        outbox = client.app.state.email_outbox.messages  # type: ignore[attr-defined]
        token = outbox[-1].body.split("token: ", 1)[1].strip()
        confirmed = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": token, "password": "a-new-password-value"},
        )
        assert confirmed.status_code == 200
        reused = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": token, "password": "another-password-value"},
        )
        assert reused.status_code == 422
        old_session = await client.get("/api/v1/auth/session")
        assert old_session.status_code == 401
        client.cookies.clear()
        relogin = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "a-new-password-value"},
        )
        assert relogin.status_code == 200
        assert _csrf(body)


async def test_policy_gates_do_not_create_rows_and_permissions_ignore_client_role() -> None:
    async with _client() as client:
        email = _email("policy")
        body = await _register(client, email)
        csrf = _csrf(body)
        workspace_id = _workspace_id(body)
        headers = {"X-CSRF-Token": csrf, "X-Role": "PLATFORM_ADMIN"}
        orgs_before = await _count("SELECT count(*) FROM organizations")
        invites_before = await _count("SELECT count(*) FROM workspace_invitations")
        workspaces_before = await _count(
            "SELECT count(*) FROM workspaces WHERE owner_user_id = "
            f"(SELECT id FROM users WHERE email_normalized = '{email}')"
        )
        created = await client.post("/api/v1/workspaces", headers=headers)
        invited = await client.post(
            f"/api/v1/workspaces/{workspace_id}/invitations",
            headers=headers,
            json={"invitee_email": "friend@example.com", "role": "WS_EDITOR"},
        )
        org = await client.post(
            "/api/v1/organizations",
            headers=headers,
            json={"legal_name": "College"},
        )
        permissions = await client.get(
            f"/api/v1/workspaces/{workspace_id}/my-permissions",
            headers={"X-Workspace-Role": "PLATFORM_ADMIN"},
        )
        admin = await client.get("/api/v1/admin/access-check")
        oauth = await client.get("/api/v1/auth/oauth/GOOGLE/authorize")
        plans = await client.get("/api/v1/billing/plans")
    assert created.status_code == 403
    assert created.json()["meta"]["open_question"] == "OQ-WS-02"
    assert invited.status_code == 403
    assert invited.json()["meta"]["open_question"] == "OQ-WS-04"
    assert org.status_code == 403
    assert org.json()["meta"]["open_question"] == "OQ-B2B-04"
    assert admin.status_code == 403
    assert admin.json()["error_code"] == "INSUFFICIENT_ROLE_PERMISSION"
    assert oauth.status_code == 404
    assert oauth.json()["error_code"] == "PROVIDER_NOT_ENABLED"
    assert permissions.status_code == 200
    assert permissions.json()["role"] == "WS_OWNER"
    assert "workspace:manage_members" not in permissions.json()["effective_permissions"]
    assert plans.status_code == 200
    rendered_plans = plans.text.lower()
    assert "price" not in rendered_plans
    assert "DEFAULT_LAUNCH_B2C" in plans.text
    assert await _count("SELECT count(*) FROM organizations") == orgs_before
    assert await _count("SELECT count(*) FROM workspace_invitations") == invites_before
    assert (
        await _count(
            "SELECT count(*) FROM workspaces WHERE owner_user_id = "
            f"(SELECT id FROM users WHERE email_normalized = '{email}')"
        )
        == workspaces_before
    )


async def test_workspace_settings_require_a_version_and_reject_unknown_fields() -> None:
    async with _client() as client:
        email = _email("settings")
        body = await _register(client, email)
        csrf = _csrf(body)
        workspace_id = _workspace_id(body)
        headers = {"X-CSRF-Token": csrf}
        missing = await client.patch(
            f"/api/v1/workspaces/{workspace_id}",
            headers=headers,
            json={"display_name": "Renamed", "settings_jsonb": {"schema_version": 1}},
        )
        assert missing.status_code == 428
        updated = await client.patch(
            f"/api/v1/workspaces/{workspace_id}",
            headers={**headers, "If-Match": '"v1"'},
            json={"display_name": "Renamed studio", "settings_jsonb": {"schema_version": 1}},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["version"] == 2
        extra = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": PASSWORD, "role": "ADMIN"},
        )
        assert extra.status_code == 422
        assert extra.json()["error_code"] == "VALIDATION_ERROR"
