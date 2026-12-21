"""M7 moderation, reserved handles, template admin, support reads, and audit query."""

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

PASSWORD = "correct-horse-battery"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m7_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SESSION_SECRET", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("INTERNAL_SERVICE_KEY", "internal-test-key")
    monkeypatch.setenv("PLATFORM_DOMAIN", "portfoliobuilder.example")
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
            yield client


def _email(label: str) -> str:
    return f"{label}.{uuid4().hex[:10]}@example.com"


async def _register(client: AsyncClient, email: str) -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": f"Aarav Shah {uuid4().hex[:6]}",
            "initial_career_stage": "DEVELOPER",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _csrf(body: dict[str, object]) -> str:
    session = body["session"]
    assert isinstance(session, dict)
    return str(session["csrf_token"])


def _workspace_id(body: dict[str, object]) -> str:
    workspace = body["default_workspace"]
    assert isinstance(workspace, dict)
    return str(workspace["id"])


def _staff_headers(token: str, *, version: int | None = None) -> dict[str, str]:
    headers = {
        "X-CSRF-Token": token,
        "X-Admin-Ticket-Id": "MOD-2026-0094",
        "X-Admin-Reason-Code": "ABUSE_MODERATION",
    }
    if version is not None:
        headers["If-Match"] = f'"v{version}"'
    return headers


async def _sql(statement: str, params: dict[str, object] | None = None) -> None:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            await connection.execute(text(statement), params or {})
    finally:
        await engine.dispose()


async def _scalar(statement: str, params: dict[str, object] | None = None) -> object:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            return await connection.scalar(text(statement), params or {})
    finally:
        await engine.dispose()


async def _verify(email: str) -> None:
    await _sql(
        """
        UPDATE users
        SET email_verified_at = now(), status = 'ACTIVE'
        WHERE email_normalized = :email
        """,
        {"email": email},
    )


async def _set_platform_role(email: str, role: str | None) -> None:
    await _sql(
        "UPDATE users SET platform_role = :role WHERE email_normalized = :email",
        {"email": email, "role": role},
    )


async def _clear_step_up(email: str) -> None:
    await _sql(
        """
        UPDATE auth_sessions
        SET step_up_verified_at = NULL
        WHERE user_id = (SELECT id FROM users WHERE email_normalized = :email)
        """,
        {"email": email},
    )


async def _set_headline(client: AsyncClient, workspace_id: str, token: str, headline: str) -> None:
    current = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
    assert current.status_code == 200, current.text
    profile = current.json()["profile"]
    assert isinstance(profile, dict)
    response = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/profile",
        headers={"X-CSRF-Token": token, "If-Match": f'"v{profile["version"]}"'},
        json={"headline": headline, "version": profile["version"]},
    )
    assert response.status_code == 200, response.text


async def _publish_site(
    client: AsyncClient, workspace_id: str, token: str
) -> tuple[str, str]:
    catalog = await client.get("/api/v1/templates", params={"template_kind": "PORTFOLIO"})
    assert catalog.status_code == 200, catalog.text
    items = catalog.json()["items"]
    assert isinstance(items, list)
    chosen = next(item for item in items if item["slug"] == "developer-minimal")
    latest = chosen["latest_version"]
    created = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios",
        headers={"X-CSRF-Token": token, "Idempotency-Key": str(uuid4())},
        json={"title": "Public site", "template_version_id": latest["template_version_id"]},
    )
    assert created.status_code == 201, created.text
    portfolio = created.json()["portfolio"]
    assert isinstance(portfolio, dict)
    portfolio_id = str(portfolio["id"])
    slug = f"aarav{uuid4().hex[:8]}"
    claimed = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
        headers={"X-CSRF-Token": token, "Idempotency-Key": str(uuid4())},
        json={"slug": slug, "enable_path_mode": True, "enable_subdomain_mode": True},
    )
    assert claimed.status_code == 200, claimed.text
    published = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish",
        headers={
            "X-CSRF-Token": token,
            "If-Match": f'"v{portfolio["version"]}"',
            "Idempotency-Key": str(uuid4()),
        },
        json={"version": portfolio["version"], "release_note": "First public version"},
    )
    assert published.status_code == 201, published.text
    return portfolio_id, slug


async def test_suspend_removes_the_public_url_and_writes_audit() -> None:
    email = _email("moderator")
    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        await _set_platform_role(email, "PLATFORM_ADMIN")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Public headline")
        portfolio_id, slug = await _publish_site(client, workspace_id, token)
        visible = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert visible.status_code == 200, visible.text
        reported = await client.post(
            "/api/v1/public/abuse-reports",
            json={
                "reported_url": f"https://portfoliobuilder.example/{slug}",
                "reason_category": "PHISHING",
                "reporter_notes": "Credential harvesting page.",
            },
        )
        assert reported.status_code == 202, reported.text
        assert reported.json() == {"status": "ACCEPTED"}
        listed = await client.get(
            "/api/v1/admin/moderation-cases",
            headers=_staff_headers(token),
            params={"status": "OPEN"},
        )
        assert listed.status_code == 200, listed.text
        items = listed.json()["items"]
        assert isinstance(items, list)
        match = next(item for item in items if item["target_portfolio_id"] == portfolio_id)
        denied = await client.post(
            f"/api/v1/admin/moderation-cases/{match['id']}/actions",
            headers=_staff_headers(token, version=int(match["version"]) + 9),
            json={
                "version": int(match["version"]) + 9,
                "action": "SUSPEND_PORTFOLIO",
                "resolution_justification": "Verified phishing links on the public page.",
            },
        )
        assert denied.status_code == 409, denied.text
        still_visible = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert still_visible.status_code == 200, still_visible.text
        suspended = await client.post(
            f"/api/v1/admin/moderation-cases/{match['id']}/actions",
            headers=_staff_headers(token, version=int(match["version"])),
            json={
                "version": match["version"],
                "action": "SUSPEND_PORTFOLIO",
                "resolution_justification": "Verified phishing links on the public page.",
            },
        )
        assert suspended.status_code == 200, suspended.text
        body = suspended.json()
        assert body["status"] == "ACTIONED_SUSPENDED"
        assert body["action_taken"] == "SUSPEND_PORTFOLIO"
        hidden = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert hidden.status_code == 404, hidden.text
        subdomain = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "SUBDOMAIN", "slug": slug},
        )
        assert subdomain.status_code == 404, subdomain.text
        audit_key = await _scalar(
            """
            SELECT action_key FROM audit_logs
            WHERE target_entity_id = :case_id
              AND actor_type = 'PLATFORM_ADMIN'
              AND ticket_or_reason_code = 'MOD-2026-0094'
            """,
            {"case_id": str(match["id"])},
        )
        assert audit_key == "admin.moderation.suspend_portfolio"
        hidden_count = await _app_count("SELECT count(*) FROM moderation_cases")
        assert hidden_count == 0
        visible_count = await _scalar("SELECT count(*) FROM moderation_cases")
        assert isinstance(visible_count, int)
        assert visible_count >= 1


async def test_reserved_handle_blocks_a_later_slug_claim() -> None:
    email = _email("handles")
    handle = f"hold{uuid4().hex[:8]}"
    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        await _set_platform_role(email, "PLATFORM_ADMIN")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Handle headline")
        created = await client.post(
            "/api/v1/admin/reserved-handles",
            headers=_staff_headers(token),
            json={
                "handle": handle,
                "reservation_scope": "BOTH",
                "category": "BRAND",
                "reason": "Hold this address for a later campaign.",
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["is_system_locked"] is False
        portfolio_id, _slug = await _publish_site(client, workspace_id, token)
        blocked = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
            headers={"X-CSRF-Token": token, "Idempotency-Key": str(uuid4())},
            json={"slug": handle, "enable_path_mode": True, "enable_subdomain_mode": False},
        )
        assert blocked.status_code == 409, blocked.text
        assert blocked.json()["error_code"] == "SLUG_UNAVAILABLE_OR_RESERVED"
        locked = await client.delete(
            "/api/v1/admin/reserved-handles/admin",
            headers=_staff_headers(token),
        )
        assert locked.status_code == 409, locked.text
        removed = await client.delete(
            f"/api/v1/admin/reserved-handles/{handle}",
            headers=_staff_headers(token),
        )
        assert removed.status_code == 204, removed.text


async def test_deprecating_a_template_keeps_the_published_pin() -> None:
    email = _email("templates")
    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        await _set_platform_role(email, "PLATFORM_ADMIN")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Template headline")
        portfolio_id, slug = await _publish_site(client, workspace_id, token)
        pin_before = await _scalar(
            """
            SELECT template_version_id::text
            FROM published_versions
            WHERE portfolio_id = :portfolio_id
            """,
            {"portfolio_id": portfolio_id},
        )
        template = await _scalar(
            """
            SELECT templates.id::text || ':' || templates.version::text
            FROM portfolios
            JOIN templates ON templates.id = portfolios.template_id
            WHERE portfolios.id = :portfolio_id
            """,
            {"portfolio_id": portfolio_id},
        )
        assert isinstance(template, str)
        template_id, version_text = template.split(":")
        try:
            deprecated = await client.patch(
                f"/api/v1/admin/templates/{template_id}",
                headers=_staff_headers(token, version=int(version_text)),
                json={"version": int(version_text), "status": "DEPRECATED"},
            )
            assert deprecated.status_code == 200, deprecated.text
            assert deprecated.json()["status"] == "DEPRECATED"
            pin_after = await _scalar(
                """
                SELECT template_version_id::text
                FROM published_versions
                WHERE portfolio_id = :portfolio_id
                """,
                {"portfolio_id": portfolio_id},
            )
            assert pin_after == pin_before
            resolved = await client.get(
                "/api/v1/public/portfolios/resolve",
                params={"mode": "PATH", "slug": slug},
            )
            assert resolved.status_code == 200, resolved.text
            catalog = await client.get("/api/v1/templates", params={"template_kind": "PORTFOLIO"})
            slugs = [item["slug"] for item in catalog.json()["items"]]
            assert "developer-minimal" not in slugs
        finally:
            current_version = await _scalar(
                "SELECT version FROM templates WHERE id = :template_id",
                {"template_id": template_id},
            )
            restored = await client.patch(
                f"/api/v1/admin/templates/{template_id}",
                headers=_staff_headers(token, version=int(current_version or 0)),
                json={"version": int(current_version or 0), "status": "ACTIVE"},
            )
            assert restored.status_code == 200, restored.text


async def test_support_diagnostics_are_read_only_and_reject_owners() -> None:
    owner_email = _email("owner")
    support_email = _email("support")
    async with _client() as client:
        owner = await _register(client, owner_email)
        await _verify(owner_email)
        workspace_id = _workspace_id(owner)
        owner_token = _csrf(owner)
        await _set_headline(client, workspace_id, owner_token, "Support headline")
        version_before = await _scalar(
            "SELECT version FROM portfolios WHERE workspace_id = :workspace_id",
            {"workspace_id": workspace_id},
        )
        forbidden = await client.get(
            f"/api/v1/support/workspaces/{workspace_id}/diagnostics",
            headers=_staff_headers(owner_token),
        )
        assert forbidden.status_code == 403, forbidden.text
        assert forbidden.json()["error_code"] == "INSUFFICIENT_ROLE_PERMISSION"
        support = await _register(client, support_email)
        await _set_platform_role(support_email, "SUPPORT_ADMIN")
        support_token = _csrf(support)
        await _clear_step_up(support_email)
        needs_step_up = await client.get(
            f"/api/v1/support/workspaces/{workspace_id}/diagnostics",
            headers=_staff_headers(support_token),
        )
        assert needs_step_up.status_code == 403, needs_step_up.text
        assert needs_step_up.json()["error_code"] == "AUTH_STEP_UP_REQUIRED"
        stepped = await client.post(
            "/api/v1/auth/step-up/verify",
            headers={"X-CSRF-Token": support_token},
            json={"method": "PASSWORD", "password": PASSWORD},
        )
        assert stepped.status_code == 200, stepped.text
        missing_ticket = await client.get(
            f"/api/v1/support/workspaces/{workspace_id}/diagnostics",
            headers={"X-CSRF-Token": support_token},
        )
        assert missing_ticket.status_code == 400, missing_ticket.text
        assert missing_ticket.json()["error_code"] == "ADMIN_JUSTIFICATION_REQUIRED"
        diagnostics = await client.get(
            f"/api/v1/support/workspaces/{workspace_id}/diagnostics",
            headers=_staff_headers(support_token),
        )
        assert diagnostics.status_code == 200, diagnostics.text
        payload = diagnostics.json()
        assert payload["workspace_id"] == workspace_id
        assert "email" not in payload
        rendered = str(payload)
        assert "password" not in rendered
        assert "txt_challenge" not in rendered
        version_after = await _scalar(
            "SELECT version FROM portfolios WHERE workspace_id = :workspace_id",
            {"workspace_id": workspace_id},
        )
        assert version_after == version_before
        inspected = await _scalar(
            """
            SELECT count(*) FROM audit_logs
            WHERE workspace_id = :workspace_id
              AND action_key = 'support.workspace.inspected'
              AND actor_type = 'SUPPORT_ADMIN'
              AND ticket_or_reason_code = 'MOD-2026-0094'
            """,
            {"workspace_id": workspace_id},
        )
        assert inspected == 1


async def test_workspace_audit_is_keyset_paginated_and_isolated() -> None:
    email = _email("audit")
    other = _email("other")
    async with _client() as client:
        registered = await _register(client, email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "First headline")
        await _set_headline(client, workspace_id, token, "Second headline")
        first = await client.get(
            f"/api/v1/workspaces/{workspace_id}/audit-logs",
            params={"limit": 1},
        )
        assert first.status_code == 200, first.text
        page = first.json()
        assert page["page_info"]["has_next_page"] is True
        assert len(page["items"]) == 1
        second = await client.get(
            f"/api/v1/workspaces/{workspace_id}/audit-logs",
            params={"limit": 1, "cursor": page["page_info"]["next_cursor"]},
        )
        assert second.status_code == 200, second.text
        assert second.json()["items"][0]["id"] != page["items"][0]["id"]
        stranger = await _register(client, other)
        hidden = await client.get(
            f"/api/v1/workspaces/{workspace_id}/audit-logs",
            headers={"X-CSRF-Token": _csrf(stranger)},
        )
        assert hidden.status_code == 404, hidden.text
        assert hidden.json()["error_code"] == "WORKSPACE_NOT_FOUND"


async def _app_count(statement: str) -> int:
    engine = create_async_engine(_require_env("DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            value = await connection.scalar(text(statement))
    finally:
        await engine.dispose()
    assert isinstance(value, int)
    return value
