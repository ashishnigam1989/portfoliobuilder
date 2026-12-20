"""M6 suggestion gate: review, grounding, isolation, and publish exclusion."""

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
from app.modules.ai.infrastructure.adapters.gateway import ScriptedAIGateway

PASSWORD = "correct-horse-battery"
HEADLINE = "Backend engineer building reliable webhook workers"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m6_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SESSION_SECRET", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    _require_env("DATABASE_URL")
    _require_env("MIGRATOR_DATABASE_URL")
    redis_url = _require_env("REDIS_URL")
    _require_env("REDIS_QUEUE_URL")
    from redis import Redis

    Redis.from_url(redis_url).flushdb()
    get_settings.cache_clear()


@asynccontextmanager
async def _clients(
    gateway: ScriptedAIGateway | None = None,
) -> AsyncIterator[tuple[AsyncClient, AsyncClient, ScriptedAIGateway]]:
    app = create_app()
    scripted = gateway or ScriptedAIGateway()
    async with app.router.lifespan_context(app):
        app.state.ai_service.bind_gateway(scripted)
        transport = ASGITransport(app=app)
        async with (
            AsyncClient(transport=transport, base_url="http://test") as left,
            AsyncClient(transport=transport, base_url="http://test") as right,
        ):
            yield left, right, scripted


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


def _profile_id(body: dict[str, object]) -> str:
    workspace = body["default_workspace"]
    assert isinstance(workspace, dict)
    return str(workspace["primary_profile_id"])


def _headers(token: str, *, idempotency: bool = False) -> dict[str, str]:
    headers = {"X-CSRF-Token": token}
    if idempotency:
        headers["Idempotency-Key"] = str(uuid4())
    return headers


async def _verify(email: str) -> None:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    UPDATE users
                    SET email_verified_at = now(), status = 'ACTIVE'
                    WHERE email_normalized = :email
                    """
                ),
                {"email": email},
            )
    finally:
        await engine.dispose()


async def _headline(client: AsyncClient, workspace_id: str) -> str:
    response = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
    assert response.status_code == 200, response.text
    profile = response.json()["profile"]
    assert isinstance(profile, dict)
    value = profile.get("headline")
    return "" if value is None else str(value)


async def _set_headline(client: AsyncClient, workspace_id: str, token: str, headline: str) -> int:
    current = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
    profile = current.json()["profile"]
    assert isinstance(profile, dict)
    response = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/profile",
        headers={**_headers(token), "If-Match": f'"v{profile["version"]}"'},
        json={"headline": headline, "version": profile["version"]},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    return int(body["version"])


def _suggest_body(profile_id: str, **overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "capability_key": "AI_IMPROVE_HEADLINE",
        "target_domain": "PROFILE",
        "target_parent_id": profile_id,
        "target_entity_type": "PROFILE_ROOT",
        "target_entity_id": profile_id,
        "target_field_key": "headline",
        "tone_preset": "PROFESSIONAL",
    }
    body.update(overrides)
    return body


async def _suggest(
    client: AsyncClient,
    workspace_id: str,
    token: str,
    body: dict[str, object],
) -> object:
    return await client.post(
        f"/api/v1/workspaces/{workspace_id}/ai/suggestions",
        headers=_headers(token, idempotency=True),
        json=body,
    )


async def test_pending_suggestion_does_not_change_the_headline() -> None:
    email = _email("gate")
    async with _clients() as (client, _other, gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        profile_id = _profile_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(client, workspace_id, token, _suggest_body(profile_id))
        assert created.status_code == 201, created.text
        suggestion = created.json()
        assert suggestion["status"] == "PENDING_REVIEW"
        assert suggestion["suggested_payload"]["text"].startswith("clear wording:")
        assert await _headline(client, workspace_id) == HEADLINE
        assert gateway.requests
        grounded = gateway.requests[0].grounded_facts
        rendered = str(grounded)
        assert email not in rendered
        assert email not in gateway.requests[0].system_instructions
        assert "phone" not in grounded
        usage = await client.get(f"/api/v1/workspaces/{workspace_id}/ai/usage")
        assert usage.status_code == 200, usage.text
        assert usage.json()["request_cap"] is None
        assert usage.json()["token_cap"] is None
        ledger = await client.get(f"/api/v1/workspaces/{workspace_id}/ai/usage/ledger")
        assert ledger.status_code == 200, ledger.text
        assert email not in ledger.text
        assert "suggested_text" not in ledger.text


async def test_reject_leaves_the_saved_headline() -> None:
    email = _email("reject")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(
            client, workspace_id, token, _suggest_body(_profile_id(registered))
        )
        suggestion = created.json()
        rejected = await client.post(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}/reject",
            headers=_headers(token),
            json={
                "suggestion_version": suggestion["version"],
                "rejection_reason": "PREFER_ORIGINAL_VOICE",
            },
        )
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["status"] == "REJECTED"
        assert await _headline(client, workspace_id) == HEADLINE


async def test_approve_writes_the_suggestion_and_an_audit_row() -> None:
    email = _email("approve")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(
            client, workspace_id, token, _suggest_body(_profile_id(registered))
        )
        suggestion = created.json()
        approved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}/approve",
            headers=_headers(token, idempotency=True),
            json={
                "suggestion_version": suggestion["version"],
                "target_expected_version": suggestion["target"]["captured_target_version"],
            },
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "APPROVED"
        assert await _headline(client, workspace_id) == suggestion["suggested_payload"]["text"]
        engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
        try:
            async with engine.connect() as connection:
                found = await connection.scalar(
                    text(
                        """
                        SELECT count(*) FROM audit_logs
                        WHERE workspace_id = :workspace_id
                          AND action_key = 'ai.suggestion_approved'
                        """
                    ),
                    {"workspace_id": workspace_id},
                )
        finally:
            await engine.dispose()
        assert found == 1


async def test_edit_and_approve_saves_the_edited_text_not_the_model_text() -> None:
    email = _email("edit")
    async with _clients() as (client, _other, gateway):
        gateway.always(
            {
                "suggested_text": (
                    "clear wording: Backend engineer building reliable webhook workers"
                ),
                "coaching_notes": ["If you measured it, add 42% yourself."],
            }
        )
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(
            client, workspace_id, token, _suggest_body(_profile_id(registered))
        )
        suggestion = created.json()
        edited = "Backend engineer building reliable webhook workers for campus payments"
        saved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}/edit-and-approve",
            headers=_headers(token, idempotency=True),
            json={
                "suggestion_version": suggestion["version"],
                "target_expected_version": suggestion["target"]["captured_target_version"],
                "edited_payload": {"schema_version": 1, "value_kind": "PLAIN_TEXT", "text": edited},
                "coaching_notes": {"tips": ["do not save this"]},
            },
        )
        assert saved.status_code == 422, saved.text
        saved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}/edit-and-approve",
            headers=_headers(token, idempotency=True),
            json={
                "suggestion_version": suggestion["version"],
                "target_expected_version": suggestion["target"]["captured_target_version"],
                "edited_payload": {"schema_version": 1, "value_kind": "PLAIN_TEXT", "text": edited},
            },
        )
        assert saved.status_code == 200, saved.text
        assert saved.json()["status"] == "EDITED_AND_APPROVED"
        assert await _headline(client, workspace_id) == edited
        assert "42%" not in await _headline(client, workspace_id)


async def test_stale_target_version_does_not_overwrite() -> None:
    email = _email("conflict")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(
            client, workspace_id, token, _suggest_body(_profile_id(registered))
        )
        suggestion = created.json()
        await _set_headline(
            client, workspace_id, token, "Backend engineer shipping payment webhooks"
        )
        approved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}/approve",
            headers=_headers(token, idempotency=True),
            json={
                "suggestion_version": suggestion["version"],
                "target_expected_version": suggestion["target"]["captured_target_version"],
            },
        )
        assert approved.status_code == 409, approved.text
        assert approved.json()["error_code"] == "CONCURRENCY_VERSION_MISMATCH"
        assert await _headline(client, workspace_id) == "Backend engineer shipping payment webhooks"
        still = await client.get(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}"
        )
        assert still.json()["status"] == "PENDING_REVIEW"


async def test_fabrication_and_thin_notes_never_become_pending() -> None:
    email = _email("block")
    gateway = ScriptedAIGateway()
    gateway.always(
        {
            "suggested_text": "Increased revenue by 42% at Initech.",
            "coaching_notes": ["Consider adding a metric."],
        }
    )
    async with _clients(gateway) as (client, _other, scripted):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        profile_id = _profile_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Too short")
        thin = await _suggest(client, workspace_id, token, _suggest_body(profile_id))
        assert thin.status_code == 422, thin.text
        assert thin.json()["error_code"] == "AI_INSUFFICIENT_SOURCE_FACTS"
        assert scripted.requests == []
        await _set_headline(client, workspace_id, token, HEADLINE)
        blocked = await _suggest(client, workspace_id, token, _suggest_body(profile_id))
        assert blocked.status_code == 422, blocked.text
        assert blocked.json()["error_code"] == "AI_FABRICATION_BLOCKED"
        assert "42%" not in blocked.text
        assert "Initech" not in blocked.text
        assert await _headline(client, workspace_id) == HEADLINE
        listed = await client.get(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions",
            params={"status": "PENDING_REVIEW"},
        )
        assert listed.json()["items"] == []
        engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
        try:
            async with engine.connect() as connection:
                failed = await connection.scalar(
                    text(
                        """
                        SELECT count(*) FROM ai_suggestions
                        WHERE workspace_id = :workspace_id AND status = 'FAILED'
                        """
                    ),
                    {"workspace_id": workspace_id},
                )
                pending = await connection.scalar(
                    text(
                        """
                        SELECT count(*) FROM ai_suggestions
                        WHERE workspace_id = :workspace_id AND status = 'PENDING_REVIEW'
                        """
                    ),
                    {"workspace_id": workspace_id},
                )
        finally:
            await engine.dispose()
        assert failed == 1
        assert pending == 0


async def test_disabled_capability_and_unknown_field_are_denied() -> None:
    email = _email("policy")
    async with _clients() as (client, _other, gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        denied = await _suggest(
            client,
            workspace_id,
            token,
            _suggest_body(_profile_id(registered), capability_key="AI_TAILOR_RESUME_TO_ROLE"),
        )
        assert denied.status_code == 403, denied.text
        assert denied.json()["error_code"] == "CAPABILITY_NOT_ENABLED"
        extra = dict(_suggest_body(_profile_id(registered)))
        extra["workspace_id"] = workspace_id
        leaked = await _suggest(client, workspace_id, token, extra)
        assert leaked.status_code == 422
        assert leaked.json()["error_code"] == "VALIDATION_ERROR"
        assert gateway.requests == []
        assert await _headline(client, workspace_id) == HEADLINE


async def test_other_workspace_cannot_read_the_suggestion() -> None:
    email = _email("iso-a")
    async with _clients() as (owner, intruder, _gateway):
        registered = await _register(owner, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(owner, workspace_id, token, HEADLINE)
        created = await _suggest(owner, workspace_id, token, _suggest_body(_profile_id(registered)))
        suggestion_id = created.json()["id"]
        other_email = _email("iso-b")
        await _register(intruder, other_email)
        await _verify(other_email)
        hidden = await intruder.get(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}"
        )
        assert hidden.status_code == 404
        listed = await intruder.get(f"/api/v1/workspaces/{workspace_id}/ai/suggestions")
        assert listed.status_code == 404


async def test_publish_snapshot_excludes_pending_suggestion_text() -> None:
    email = _email("publish")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(
            client, workspace_id, token, _suggest_body(_profile_id(registered))
        )
        suggested = created.json()["suggested_payload"]["text"]
        catalog = await client.get("/api/v1/templates", params={"template_kind": "PORTFOLIO"})
        items = catalog.json()["items"]
        chosen = next(item for item in items if item["slug"] == "developer-minimal")
        portfolio = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios",
            headers=_headers(token, idempotency=True),
            json={
                "title": "Public site",
                "template_version_id": chosen["latest_version"]["template_version_id"],
            },
        )
        assert portfolio.status_code == 201, portfolio.text
        portfolio_id = portfolio.json()["portfolio"]["id"]
        version = portfolio.json()["portfolio"]["version"]
        slug = f"aarav{uuid4().hex[:6]}"
        claimed = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
            headers=_headers(token, idempotency=True),
            json={"slug": slug, "enable_path_mode": True, "enable_subdomain_mode": False},
        )
        assert claimed.status_code == 200, claimed.text
        published = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish",
            headers={**_headers(token, idempotency=True), "If-Match": f'"v{version}"'},
            json={"version": version, "release_note": "Ship the saved headline"},
        )
        assert published.status_code == 201, published.text
        resolved = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert resolved.status_code == 200, resolved.text
        assert suggested not in resolved.text
        assert HEADLINE in resolved.text


async def test_portfolio_override_approval_does_not_change_the_profile() -> None:
    email = _email("override")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        catalog = await client.get("/api/v1/templates", params={"template_kind": "PORTFOLIO"})
        items = catalog.json()["items"]
        chosen = next(item for item in items if item["slug"] == "developer-minimal")
        portfolio = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios",
            headers=_headers(token, idempotency=True),
            json={
                "title": "Draft site",
                "template_version_id": chosen["latest_version"]["template_version_id"],
            },
        )
        portfolio_id = portfolio.json()["portfolio"]["id"]
        created = await _suggest(
            client,
            workspace_id,
            token,
            _suggest_body(
                _profile_id(registered),
                target_domain="PORTFOLIO_OVERRIDE",
                target_parent_id=portfolio_id,
            ),
        )
        assert created.status_code == 201, created.text
        suggestion = created.json()
        approved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion['id']}/approve",
            headers=_headers(token, idempotency=True),
            json={
                "suggestion_version": suggestion["version"],
                "target_expected_version": suggestion["target"]["captured_target_version"],
            },
        )
        assert approved.status_code == 200, approved.text
        assert await _headline(client, workspace_id) == HEADLINE
        overrides = await client.get(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/copy-overrides"
        )
        assert overrides.status_code == 200, overrides.text
        assert suggestion["suggested_payload"]["text"] in overrides.text


async def test_experience_bullets_and_project_description_can_be_suggested() -> None:
    email = _email("fields")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        profile_id = _profile_id(registered)
        token = _csrf(registered)
        experience = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences",
            headers=_headers(token),
            json={
                "engagement_type": "INTERNSHIP",
                "role_title": "Backend Engineering Intern",
                "organization_name": "Acme Payments",
                "start_year_month": "2025-05",
                "highlights": ["Built a webhook retry worker across 3 gateways."],
            },
        )
        assert experience.status_code == 201, experience.text
        experience_id = experience.json()["item"]["id"]
        bullets = await _suggest(
            client,
            workspace_id,
            token,
            {
                "capability_key": "AI_POLISH_EXPERIENCE_BULLETS",
                "target_domain": "PROFILE",
                "target_parent_id": profile_id,
                "target_entity_type": "EXPERIENCE",
                "target_entity_id": experience_id,
                "target_field_key": "highlights",
                "tone_preset": "ACTION_ORIENTED",
            },
        )
        assert bullets.status_code == 201, bullets.text
        assert bullets.json()["suggested_payload"]["value_kind"] == "HIGHLIGHT_LIST"
        project = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/projects",
            headers=_headers(token),
            json={
                "title": "Campus payments",
                "summary_ast": {
                    "schema_version": 1,
                    "type": "doc",
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Designed a catalog service for campus payments.",
                                }
                            ],
                        }
                    ],
                },
            },
        )
        assert project.status_code == 201, project.text
        described = await _suggest(
            client,
            workspace_id,
            token,
            {
                "capability_key": "AI_POLISH_PROJECT_DESCRIPTION",
                "target_domain": "PROFILE",
                "target_parent_id": profile_id,
                "target_entity_type": "PROJECT",
                "target_entity_id": project.json()["item"]["id"],
                "target_field_key": "description",
                "tone_preset": "CONCISE",
            },
        )
        assert described.status_code == 201, described.text
        assert described.json()["status"] == "PENDING_REVIEW"


async def test_expiry_job_does_not_change_the_saved_headline() -> None:
    email = _email("expire")
    async with _clients() as (client, _other, _gateway):
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, HEADLINE)
        created = await _suggest(
            client, workspace_id, token, _suggest_body(_profile_id(registered))
        )
        suggestion_id = created.json()["id"]
        engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
        try:
            async with engine.begin() as connection:
                await connection.execute(
                    text(
                        """
                        UPDATE ai_suggestions
                        SET expires_at = now() - interval '1 day'
                        WHERE id = :id
                        """
                    ),
                    {"id": suggestion_id},
                )
        finally:
            await engine.dispose()
        transport = client._transport
        assert isinstance(transport, ASGITransport)
        await transport.app.state.ai_service.expire_due()
        current = await client.get(
            f"/api/v1/workspaces/{workspace_id}/ai/suggestions/{suggestion_id}"
        )
        assert current.json()["status"] == "EXPIRED"
        assert await _headline(client, workspace_id) == HEADLINE
