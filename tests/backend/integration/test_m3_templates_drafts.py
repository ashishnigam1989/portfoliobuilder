"""M3 template catalog, draft portfolios, overrides, and preview."""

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
from app.modules.templates.application.catalog import seed_statements

PASSWORD = "correct-horse-battery"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m3_env(monkeypatch: pytest.MonkeyPatch) -> None:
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
            yield client


def _email(label: str) -> str:
    return f"{label}.{uuid4().hex[:10]}@example.com"


async def _register(
    client: AsyncClient, email: str, *, name: str = "Aarav Shah"
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": f"{name} {uuid4().hex[:6]}",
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


def _headers(
    token: str, *, version: int | None = None, idempotency: bool = False
) -> dict[str, str]:
    headers = {"X-CSRF-Token": token}
    if version is not None:
        headers["If-Match"] = f'"v{version}"'
    if idempotency:
        headers["Idempotency-Key"] = str(uuid4())
    return headers


async def _catalog_item(client: AsyncClient, slug: str) -> dict[str, object]:
    response = await client.get("/api/v1/templates", params={"template_kind": "PORTFOLIO"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    items = body["items"]
    assert isinstance(items, list)
    for item in items:
        assert isinstance(item, dict)
        if item["slug"] == slug:
            return item
    raise AssertionError(slug)


async def _create_portfolio(
    client: AsyncClient, workspace_id: str, token: str, *, slug: str, title: str
) -> dict[str, object]:
    item = await _catalog_item(client, slug)
    latest = item["latest_version"]
    assert isinstance(latest, dict)
    response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios",
        headers=_headers(token, idempotency=True),
        json={"title": title, "template_version_id": latest["template_version_id"]},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _portfolio(body: dict[str, object]) -> dict[str, object]:
    portfolio = body["portfolio"]
    assert isinstance(portfolio, dict)
    return portfolio


async def test_catalog_is_schema_not_html_and_seed_is_idempotent() -> None:
    async with _client() as client:
        response = await client.get("/api/v1/templates/developer-minimal/versions/1.0.0")
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    assert "html" not in body
    version = body["version"]
    assert isinstance(version, dict)
    assert "slot_schema" in version
    assert "theme_token_schema" in version
    assert "default_tokens" in version
    note = str(body["catalog_note"]).lower()
    assert "does not close" in note
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            before = await connection.scalar(text("SELECT count(*) FROM templates"))
            for statement, params in seed_statements():
                await connection.execute(text(statement), params)
            after = await connection.scalar(text("SELECT count(*) FROM templates"))
    finally:
        await engine.dispose()
    assert before == after
    assert int(before or 0) >= 9


async def test_hiding_an_item_leaves_the_profile_row() -> None:
    async with _client() as client:
        registered = await _register(client, _email("hide"), name="Hidden Item")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        project = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/projects",
            headers=_headers(token),
            json={"title": "Capstone kept"},
        )
        assert project.status_code == 201, project.text
        created = await _create_portfolio(
            client, workspace_id, token, slug="freelancer-showcase", title="Draft one"
        )
        portfolio = _portfolio(created)
        sections = created["sections"]
        assert isinstance(sections, list)
        projects = next(
            row
            for row in sections
            if isinstance(row, dict) and row["section_slot_key"] == "PROJECTS"
        )
        selections = created["item_selections"]
        assert isinstance(selections, list)
        chosen = next(
            row
            for row in selections
            if isinstance(row, dict) and row["section_config_id"] == projects["id"]
        )
        hidden = await client.put(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio['id']}/sections/{projects['id']}/items",
            headers=_headers(token),
            json={
                "items": [
                    {
                        "source_entity_type": chosen["source_entity_type"],
                        "source_entity_id": chosen["source_entity_id"],
                        "is_visible": False,
                        "is_featured": False,
                        "sort_order": 0,
                    }
                ]
            },
        )
        assert hidden.status_code == 200, hidden.text
        profile = await client.get(f"/api/v1/workspaces/{workspace_id}/profile/projects")
        assert profile.status_code == 200
        listed = profile.json()["items"]
        assert isinstance(listed, list)
        assert any(isinstance(row, dict) and row["title"] == "Capstone kept" for row in listed)


async def test_template_switch_preserves_items_and_warns() -> None:
    async with _client() as client:
        registered = await _register(client, _email("switch"), name="Switch User")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/projects",
            headers=_headers(token),
            json={"title": "Still selected"},
        )
        created = await _create_portfolio(
            client, workspace_id, token, slug="freelancer-showcase", title="Showcase"
        )
        portfolio = _portfolio(created)
        before = created["item_selections"]
        assert isinstance(before, list)
        target = await _catalog_item(client, "developer-minimal")
        switched = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio['id']}/switch-template",
            headers=_headers(token, version=int(portfolio["version"])),
            json={
                "version": portfolio["version"],
                "target_template_id": target["template_id"],
                "preserve_compatible_theme_tokens": True,
            },
        )
        assert switched.status_code == 200, switched.text
        body = switched.json()
        assert body["preserved_item_selections_count"] == len(before)
        assert body["live_published_version_untouched"] is True
        warnings = body["unmapped_slot_warnings"]
        assert isinstance(warnings, list)
        assert any(
            isinstance(row, dict) and row["section_slot_key"] == "SERVICES" for row in warnings
        )
        draft = await client.get(f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio['id']}")
        assert draft.status_code == 200
        again = draft.json()["item_selections"]
        assert isinstance(again, list)
        assert len(again) == len(before)
        projects = await client.get(f"/api/v1/workspaces/{workspace_id}/profile/projects")
        assert "Still selected" in projects.text


async def test_override_does_not_change_profile_until_promote_and_clear_restores_preview() -> None:
    async with _client() as client:
        registered = await _register(client, _email("copy"), name="Copy User")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        profile = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
        version = int(profile.json()["profile"]["version"])
        patched = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/profile",
            headers=_headers(token, version=version),
            json={"version": version, "headline": "Canonical headline"},
        )
        assert patched.status_code == 200, patched.text
        created = await _create_portfolio(
            client, workspace_id, token, slug="developer-minimal", title="Copy draft"
        )
        portfolio_id = _portfolio(created)["id"]
        saved = await client.put(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides",
            headers=_headers(token),
            json={
                "target_entity_type": "PROFILE",
                "field_key": "headline",
                "override_payload": {
                    "schema_version": 1,
                    "value_kind": "PLAIN_TEXT",
                    "plain_text": "Draft headline only",
                    "canonical_source_sha256": "a" * 64,
                },
            },
        )
        assert saved.status_code == 200, saved.text
        unchanged = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
        assert unchanged.json()["profile"]["headline"] == "Canonical headline"
        preview = await client.get(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/preview"
        )
        assert preview.status_code == 200
        assert preview.headers["cache-control"] == "private, no-store"
        assert preview.json()["identity"]["headline"] == "Draft headline only"
        override_id = saved.json()["id"]
        override_version = int(saved.json()["version"])
        cleared = await client.delete(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides/{override_id}",
            headers=_headers(token),
        )
        assert cleared.status_code == 204
        restored = await client.get(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/preview"
        )
        assert restored.json()["identity"]["headline"] == "Canonical headline"
        again = await client.put(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides",
            headers=_headers(token),
            json={
                "target_entity_type": "PROFILE",
                "field_key": "headline",
                "override_payload": {
                    "schema_version": 1,
                    "value_kind": "PLAIN_TEXT",
                    "plain_text": "Promoted headline",
                    "canonical_source_sha256": "b" * 64,
                },
            },
        )
        assert again.status_code == 200, again.text
        promoted = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides/{again.json()['id']}/promote",
            headers=_headers(token, version=int(again.json()["version"])),
        )
        assert promoted.status_code == 200, promoted.text
        assert promoted.json()["promoted"] is True
        final_profile = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
        assert final_profile.json()["profile"]["headline"] == "Promoted headline"
        assert override_version >= 1


async def test_preview_requires_auth_and_dashboard_is_workspace_scoped() -> None:
    async with _client() as outsider:
        missing = await outsider.get(
            "/api/v1/workspaces/00000000-0000-7000-8000-000000000099/portfolios/00000000-0000-7000-8000-000000000088/preview"
        )
        assert missing.status_code == 401
        owner = await _register(outsider, _email("dash"), name="Dashboard Owner")
        created = await _create_portfolio(
            outsider,
            _workspace_id(owner),
            _csrf(owner),
            slug="general-modern",
            title="Only mine",
        )
        portfolio_id = _portfolio(created)["id"]
        anonymous = create_app()
        async with anonymous.router.lifespan_context(anonymous):
            transport = ASGITransport(app=anonymous)
            async with AsyncClient(transport=transport, base_url="http://test") as stranger:
                denied = await stranger.get(
                    f"/api/v1/workspaces/{_workspace_id(owner)}/portfolios/{portfolio_id}/preview"
                )
                other = await _register(stranger, _email("other"), name="Other Owner")
                other_dash = await stranger.get(
                    f"/api/v1/workspaces/{_workspace_id(other)}/dashboard"
                )
                foreign = await stranger.get(
                    f"/api/v1/workspaces/{_workspace_id(owner)}/portfolios"
                )
        assert denied.status_code == 401
        assert other_dash.status_code == 200, other_dash.text
        summary = other_dash.json()["portfolios_summary"]
        assert isinstance(summary, dict)
        assert summary["total_count"] == 0
        assert "Only mine" not in other_dash.text
        assert foreign.status_code == 404
        own = await outsider.get(f"/api/v1/workspaces/{_workspace_id(owner)}/dashboard")
        assert own.status_code == 200
        own_summary = own.json()["portfolios_summary"]
        assert isinstance(own_summary, dict)
        assert own_summary["total_count"] == 1
        assert own.json()["resumes_summary"]["total_count"] == 0
        assert own.json()["ai_activity_summary"]["monthly_requests_limit"] is None


async def test_contrast_failure_is_not_saved_and_unknown_token_is_422() -> None:
    async with _client() as client:
        registered = await _register(client, _email("theme"), name="Theme User")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        created = await _create_portfolio(
            client, workspace_id, token, slug="developer-minimal", title="Theme draft"
        )
        portfolio = _portfolio(created)
        original = portfolio["theme_tokens_jsonb"]
        failed = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio['id']}",
            headers=_headers(token, version=int(portfolio["version"])),
            json={
                "version": portfolio["version"],
                "theme_tokens": {
                    "schema_version": 1,
                    "palette_preset_id": "slate-indigo",
                    "accent_hex": "#F8FAFC",
                    "heading_font_id": "inter",
                    "body_font_id": "inter",
                    "density": "COMFORTABLE",
                    "color_mode": "SYSTEM",
                },
            },
        )
        assert failed.status_code == 422
        assert failed.json()["error_code"] == "THEME_CONTRAST_VIOLATION"
        current = await client.get(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio['id']}"
        )
        assert current.json()["portfolio"]["theme_tokens_jsonb"] == original
        extra = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio['id']}",
            headers=_headers(token, version=int(portfolio["version"])),
            json={
                "version": portfolio["version"],
                "theme_tokens": {
                    "schema_version": 1,
                    "palette_preset_id": "slate-indigo",
                    "accent_hex": "#3B5BDB",
                    "heading_font_id": "inter",
                    "body_font_id": "inter",
                    "density": "COMFORTABLE",
                    "color_mode": "SYSTEM",
                    "custom_css": "x",
                },
            },
        )
        assert extra.status_code == 422
        assert extra.json()["error_code"] == "VALIDATION_ERROR"
        comments = await client.post(
            f"/api/v1/workspaces/{workspace_id}/review-comments",
            headers=_headers(token),
        )
        assert comments.status_code == 403, comments.text
        assert comments.json()["meta"]["open_question"] == "OQ-WS-04"
