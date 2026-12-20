"""M5 resume drafts, immutable versions, and private PDF export."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import get_settings
from app.main import create_app

PASSWORD = "correct-horse-battery"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m5_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SESSION_SECRET", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("ENABLED_RESUME_EXPORT_FORMATS", "PDF")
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


def _headers(
    token: str, *, version: int | None = None, idempotency: str | None = None
) -> dict[str, str]:
    headers = {"X-CSRF-Token": token}
    if version is not None:
        headers["If-Match"] = f'"v{version}"'
    if idempotency is not None:
        headers["Idempotency-Key"] = idempotency
    return headers


async def _resume_template(client: AsyncClient, slug: str) -> dict[str, object]:
    response = await client.get("/api/v1/templates", params={"template_kind": "RESUME"})
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert isinstance(items, list)
    for item in items:
        assert isinstance(item, dict)
        if item["slug"] == slug:
            return item
    raise AssertionError(slug)


async def test_layout_switch_keeps_items_and_leaves_profile_and_portfolio_unchanged() -> None:
    async with _client() as client:
        registered = await _register(client, _email("layout"))
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        experience = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences",
            headers=_headers(token),
            json={
                "engagement_type": "FULL_TIME",
                "role_title": "Engineer",
                "organization_name": "Northwind",
                "start_year_month": "2020-01",
                "end_year_month": "2024-06",
                "highlights": ["Shipped the ledger"],
            },
        )
        assert experience.status_code == 201, experience.text
        portfolio_template = await client.get(
            "/api/v1/templates", params={"template_kind": "PORTFOLIO"}
        )
        catalog = portfolio_template.json()["items"]
        assert isinstance(catalog, list)
        latest = catalog[0]["latest_version"]
        portfolio = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios",
            headers=_headers(token, idempotency=str(uuid4())),
            json={
                "title": "Untouched portfolio",
                "template_version_id": latest["template_version_id"],
            },
        )
        assert portfolio.status_code == 201, portfolio.text
        portfolio_body = portfolio.json()["portfolio"]
        created = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"target_role_title": "Senior product analyst"},
        )
        assert created.status_code == 201, created.text
        resume = created.json()["resume"]
        resume_id = resume["id"]
        before = created.json()["item_selections"]
        assert isinstance(before, list)
        assert before
        target = await _resume_template(client, "ats-modern-compact")
        switched = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/switch-layout",
            headers=_headers(token, version=int(resume["version"])),
            json={"version": resume["version"], "target_template_id": target["template_id"]},
        )
        assert switched.status_code == 200, switched.text
        assert switched.json()["preserved_item_selections_count"] == len(before)
        draft = await client.get(f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}")
        assert len(draft.json()["item_selections"]) == len(before)
        slots = {row["section_slot_key"] for row in draft.json()["sections"]}
        assert "PROJECTS" in slots
        assert "EXPERIENCE" in slots
        profile = await client.get(f"/api/v1/workspaces/{workspace_id}/profile/experiences")
        assert profile.json()["items"][0]["role_title"] == "Engineer"
        again = await client.get(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_body['id']}"
        )
        assert again.json()["portfolio"]["title"] == "Untouched portfolio"
        assert again.json()["portfolio"]["version"] == portfolio_body["version"]
        extra = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"target_role_title": "Analyst", "unexpected": True},
        )
        assert extra.status_code == 422
    async with _client() as anonymous:
        denied = await anonymous.get(f"/api/v1/workspaces/{workspace_id}/resumes")
        assert denied.status_code == 401


async def test_saved_version_ignores_later_profile_edits_and_restore_keeps_it() -> None:
    async with _client() as client:
        registered = await _register(client, _email("version"))
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        created_experience = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences",
            headers=_headers(token),
            json={
                "engagement_type": "FULL_TIME",
                "role_title": "Engineer",
                "organization_name": "Northwind",
                "start_year_month": "2020-01",
            },
        )
        assert created_experience.status_code == 201, created_experience.text
        experience = created_experience.json()["item"]
        highlight_response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences/{experience['id']}/highlights",
            headers=_headers(token),
            json={"highlight_text": "Shipped the ledger"},
        )
        assert highlight_response.status_code == 201, highlight_response.text
        highlight = highlight_response.json()["item"]
        resume = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"target_role_title": "Senior product analyst"},
        )
        assert resume.status_code == 201, resume.text
        resume_id = resume.json()["resume"]["id"]
        key = str(uuid4())
        saved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions",
            headers=_headers(token, idempotency=key),
            json={"version_label": "v1 - Acme application"},
        )
        assert saved.status_code == 201, saved.text
        replay = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions",
            headers=_headers(token, idempotency=key),
            json={"version_label": "v1 - Acme application"},
        )
        assert replay.status_code == 201
        assert replay.headers["idempotency-replayed"] == "true"
        version_id = saved.json()["id"]
        checksum = saved.json()["content_checksum_sha256"]
        patched = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences/{experience['id']}",
            headers=_headers(token, version=int(experience["version"])),
            json={"role_title": "Director", "version": experience["version"]},
        )
        assert patched.status_code == 200, patched.text
        highlight_patch = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences/{experience['id']}/highlights/{highlight['id']}",
            headers=_headers(token, version=int(highlight["version"])),
            json={"highlight_text": "Changed later", "version": highlight["version"]},
        )
        assert highlight_patch.status_code == 200, highlight_patch.text
        frozen = await client.get(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}"
        )
        assert frozen.status_code == 200, frozen.text
        assert frozen.json()["content_checksum_sha256"] == checksum
        assert "download_url" not in frozen.text
        snapshot = frozen.json()["snapshot"]
        experience_section = next(
            section for section in snapshot["sections"] if section["slot_key"] == "EXPERIENCE"
        )
        assert experience_section["items"][0]["role_title"] == "Engineer"
        assert experience_section["items"][0]["highlights"] == ["Shipped the ledger"]
        preview = await client.get(f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/preview")
        assert preview.status_code == 200
        assert preview.headers["cache-control"] == "private, no-store"
        assert "Director" in preview.text
        assert "download_url" not in preview.text
        section_id = next(
            section["id"]
            for section in resume.json()["sections"]
            if section["section_slot_key"] == "EXPERIENCE"
        )
        cleared = await client.put(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/sections/{section_id}/items",
            headers=_headers(token),
            json={"items": []},
        )
        assert cleared.status_code == 200, cleared.text
        current = await client.get(f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}")
        restored = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/restore-to-draft",
            headers=_headers(token, version=int(current.json()["resume"]["version"])),
        )
        assert restored.status_code == 200, restored.text
        assert restored.json()["item_selections"]
        again = await client.get(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}"
        )
        assert again.json()["content_checksum_sha256"] == checksum
        assert again.json()["snapshot"]["sections"] == snapshot["sections"]


async def test_pdf_export_is_private_and_docx_and_unsaved_drafts_are_rejected() -> None:
    async with _client() as client, _client() as other_client:
        registered = await _register(client, _email("pdf"))
        other = await _register(other_client, _email("other"))
        workspace_id = _workspace_id(registered)
        other_workspace = _workspace_id(other)
        token = _csrf(registered)
        other_token = _csrf(other)
        await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences",
            headers=_headers(token),
            json={
                "engagement_type": "FULL_TIME",
                "role_title": "Engineer",
                "organization_name": "Northwind",
                "start_year_month": "2020-01",
                "highlights": ["Shipped the ledger"],
            },
        )
        created = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"target_role_title": "Senior product analyst"},
        )
        assert created.status_code == 201, created.text
        resume_id = created.json()["resume"]["id"]
        missing = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{uuid4()}/exports",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"export_format": "PDF"},
        )
        assert missing.status_code == 422
        assert missing.json()["error_code"] == "RESUME_VERSION_REQUIRED"
        saved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions",
            headers=_headers(token, idempotency=str(uuid4())),
            json={
                "version_label": "v1 - Acme application",
                "auto_enqueue_export_formats": ["DOCX"],
            },
        )
        assert saved.status_code == 422
        assert saved.json()["error_code"] == "EXPORT_FORMAT_NOT_ENABLED"
        saved = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"version_label": "v1 - Acme application"},
        )
        assert saved.status_code == 201, saved.text
        version_id = saved.json()["id"]
        docx = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"export_format": "DOCX"},
        )
        assert docx.status_code == 422
        assert docx.json()["error_code"] == "EXPORT_FORMAT_NOT_ENABLED"
        queued = await client.post(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports",
            headers=_headers(token, idempotency=str(uuid4())),
            json={"export_format": "PDF"},
        )
        assert queued.status_code == 202, queued.text
        export_id = queued.json()["id"]
        assert "download_url" not in queued.text
        transport = client._transport
        assert isinstance(transport, ASGITransport)
        runtime = transport.app.state.runtime
        await runtime.resume.render_queued_pdf(
            UUID(workspace_id), UUID(export_id), UUID("00000000-0000-7000-8000-000000000001")
        )
        ready = await client.get(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}"
        )
        assert ready.status_code == 200
        assert ready.json()["status"] == "READY"
        assert "download_url" not in ready.text
        download = await client.get(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}/versions/{version_id}/exports/{export_id}/download"
        )
        assert download.status_code == 200, download.text
        body = download.json()
        assert body["download_url"].startswith("/api/v1/")
        assert "public/portfolios" not in body["download_url"]
        content = await client.get(body["download_url"])
        assert content.status_code == 200, content.text
        assert content.headers["content-type"].startswith("application/pdf")
        assert content.content.startswith(b"%PDF")
        assert b"Engineer" in content.content
        assert b"Director" not in content.content
        hidden = await other_client.get(
            f"/api/v1/workspaces/{other_workspace}/resumes/{resume_id}",
            headers={"X-CSRF-Token": other_token},
        )
        assert hidden.status_code == 404
        foreign_workspace = await other_client.get(
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}",
            headers={"X-CSRF-Token": other_token},
        )
        assert foreign_workspace.status_code == 404
        public = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": "not-a-resume"},
        )
        assert "download_url" not in public.text
        assert resume_id not in public.text
