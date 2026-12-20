"""M2 profile collections, media quarantine, and import staging."""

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
from app.worker.tasks import parse_staged_resume_import, validate_and_finalize_media

PASSWORD = "correct-horse-battery"
PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m2_env(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SESSION_SECRET", "0123456789abcdef0123456789abcdef")
    monkeypatch.setenv("MEDIA_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("PROFILE_IMPORT_ENABLED", "false")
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


async def _count(sql: str, **params: object) -> int:
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            value = await connection.scalar(text(sql), params)
    finally:
        await engine.dispose()
    return int(value or 0)


def _email(label: str) -> str:
    return f"{label}.{uuid4().hex[:10]}@example.com"


async def _register(
    client: AsyncClient, email: str, *, name: str = "Aarav Shah", stage: str = "STUDENT"
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": f"{name} {uuid4().hex[:6]}",
            "initial_career_stage": stage,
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


def _headers(token: str, *, version: int | None = None) -> dict[str, str]:
    headers = {"X-CSRF-Token": token}
    if version is not None:
        headers["If-Match"] = f'"v{version}"'
    return headers


async def test_profile_requires_auth_and_hides_other_workspaces() -> None:
    async with _client() as outsider:
        missing = await outsider.get(
            "/api/v1/workspaces/00000000-0000-7000-8000-000000000099/profile"
        )
        assert missing.status_code == 401
        owner = await _register(outsider, _email("owner"), name="Workspace Owner")
        other_app = create_app()
        async with other_app.router.lifespan_context(other_app):
            transport = ASGITransport(app=other_app)
            async with AsyncClient(transport=transport, base_url="http://test") as stranger:
                stranger_body = await _register(stranger, _email("stranger"), name="Hidden Person")
                response = await stranger.get(
                    f"/api/v1/workspaces/{_workspace_id(owner)}/profile"
                )
        assert response.status_code == 404
        assert "Hidden Person" not in response.text
        assert "Workspace Owner" not in response.text
        assert stranger_body["default_workspace"]


async def test_student_saves_education_projects_and_skills_without_experience() -> None:
    async with _client() as client:
        registered = await _register(client, _email("student"), name="Student One")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        education = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/educations",
            headers=_headers(token),
            json={"institution_name": "State College", "credential_type": "BSc"},
        )
        project = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/projects",
            headers=_headers(token),
            json={"title": "Capstone"},
        )
        skill = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/skills",
            headers=_headers(token),
            json={"name": "Python"},
        )
        experiences = await client.get(f"/api/v1/workspaces/{workspace_id}/profile/experiences")
    assert education.status_code == 201, education.text
    assert project.status_code == 201, project.text
    assert skill.status_code == 201, skill.text
    assert experiences.status_code == 200
    assert experiences.json()["items"] == []


async def test_experience_id_is_stable_and_start_after_end_is_rejected() -> None:
    async with _client() as client:
        registered = await _register(client, _email("dates"), stage="WORKING_PROFESSIONAL")
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        rejected = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences",
            headers=_headers(token),
            json={
                "engagement_type": "FULL_TIME",
                "role_title": "Engineer",
                "organization_name": "Northwind",
                "start_year_month": "2024-06",
                "end_year_month": "2020-01",
            },
        )
        created = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences",
            headers=_headers(token),
            json={
                "engagement_type": "FULL_TIME",
                "role_title": "Engineer",
                "organization_name": "Northwind",
                "start_year_month": "2020-01",
                "end_year_month": "2024-06",
            },
        )
        item = created.json()["item"]
        updated = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/profile/experiences/{item['id']}",
            headers=_headers(token, version=item["version"]),
            json={"role_title": "Senior Engineer", "version": item["version"]},
        )
    assert rejected.status_code == 422
    assert created.status_code == 201, created.text
    assert updated.status_code == 200, updated.text
    assert updated.json()["item"]["id"] == item["id"]
    assert updated.json()["item"]["role_title"] == "Senior Engineer"


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("educations", {"institution_name": "College", "credential_type": "BA"}),
        ("skills", {"name": "Writing"}),
        ("projects", {"title": "Case study"}),
        (
            "certifications",
            {"name": "AWS", "issuing_organization": "Amazon"},
        ),
        ("publications", {"title": "Notes"}),
        ("achievements", {"title": "Award", "category": "AWARD"}),
        ("services", {"service_title": "Consulting"}),
        ("testimonials", {"author_name": "Sam", "quote_text": "Clear and careful."}),
        ("custom-sections", {"section_title": "Languages"}),
        ("social-links", {"platform": "GITHUB", "url": "https://github.com/example"}),
    ],
)
async def test_each_collection_creates(path: str, payload: dict[str, object]) -> None:
    async with _client() as client:
        registered = await _register(client, _email(path.replace("-", "")))
        workspace_id = _workspace_id(registered)
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/{path}",
            headers=_headers(_csrf(registered)),
            json=payload,
        )
    assert response.status_code == 201, response.text
    assert response.json()["item"]["id"]


async def test_unknown_field_and_missing_csrf_are_rejected() -> None:
    async with _client() as client:
        registered = await _register(client, _email("csrf"))
        workspace_id = _workspace_id(registered)
        extra = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/skills",
            headers=_headers(_csrf(registered)),
            json={"name": "SQL", "workspace_id": workspace_id},
        )
        missing = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/skills",
            json={"name": "SQL"},
        )
    assert extra.status_code == 422
    assert extra.json()["error_code"] == "VALIDATION_ERROR"
    assert missing.status_code == 403


async def test_stale_version_conflicts() -> None:
    async with _client() as client:
        registered = await _register(client, _email("version"))
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        created = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/skills",
            headers=_headers(token),
            json={"name": "Go"},
        )
        item = created.json()["item"]
        response = await client.patch(
            f"/api/v1/workspaces/{workspace_id}/profile/skills/{item['id']}",
            headers=_headers(token, version=99),
            json={"name": "Golang", "version": 99},
        )
    assert response.status_code == 409


async def test_reorder_is_a_permutation() -> None:
    async with _client() as client:
        registered = await _register(client, _email("order"))
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        first = (
            await client.post(
                f"/api/v1/workspaces/{workspace_id}/profile/skills",
                headers=_headers(token),
                json={"name": "One"},
            )
        ).json()["item"]["id"]
        second = (
            await client.post(
                f"/api/v1/workspaces/{workspace_id}/profile/skills",
                headers=_headers(token),
                json={"name": "Two"},
            )
        ).json()["item"]["id"]
        reordered = await client.put(
            f"/api/v1/workspaces/{workspace_id}/profile/sections/skills/reorder",
            headers=_headers(token),
            json={"ordered_ids": [second, first]},
        )
        listed = await client.get(f"/api/v1/workspaces/{workspace_id}/profile/skills")
    assert reordered.status_code == 200, reordered.text
    assert [item["id"] for item in listed.json()["items"]] == [second, first]


async def test_disallowed_mime_is_rejected_and_bad_magic_stays_quarantined() -> None:
    async with _client() as client:
        registered = await _register(client, _email("media"))
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        before = await _count(
            "SELECT count(*) FROM media_assets WHERE workspace_id = :workspace_id",
            workspace_id=workspace_id,
        )
        rejected = await client.post(
            f"/api/v1/workspaces/{workspace_id}/media/upload-intents",
            headers={**_headers(token), "Idempotency-Key": "svg-upload-intent-1"},
            json={
                "purpose": "PROJECT_VISUAL",
                "original_filename": "logo.svg",
                "declared_mime_type": "image/svg+xml",
                "size_bytes": 32,
            },
        )
        after = await _count(
            "SELECT count(*) FROM media_assets WHERE workspace_id = :workspace_id",
            workspace_id=workspace_id,
        )
        intent = await client.post(
            f"/api/v1/workspaces/{workspace_id}/media/upload-intents",
            headers={**_headers(token), "Idempotency-Key": "html-upload-intent-1"},
            json={
                "purpose": "PROJECT_VISUAL",
                "original_filename": "note.png",
                "declared_mime_type": "image/png",
                "size_bytes": len(b"<html><script>alert(1)</script></html>"),
            },
        )
        media_id = intent.json()["media_id"]
        uploaded = await client.put(
            intent.json()["presigned_upload_url"],
            headers={**_headers(token), "Content-Type": "image/png"},
            content=b"<html><script>alert(1)</script></html>",
        )
        completed = await client.post(
            f"/api/v1/workspaces/{workspace_id}/media/{media_id}/complete",
            headers=_headers(token),
        )
        await validate_and_finalize_media(
            {"runtime": client.app.state.runtime},  # type: ignore[attr-defined]
            workspace_id,
            media_id,
            str(registered["user"]["id"]),  # type: ignore[index]
        )
        asset = await client.get(f"/api/v1/workspaces/{workspace_id}/media/{media_id}")
        download = await client.get(
            f"/api/v1/workspaces/{workspace_id}/media/{media_id}/download-url"
        )
        public = await client.get(f"/api/v1/public/media/{media_id}")
        unsigned = await client.get(
            f"/api/v1/workspaces/{workspace_id}/media/{media_id}/content?exp=1&sig=nope"
        )
    assert rejected.status_code == 422
    assert before == after == 0
    assert intent.status_code == 201, intent.text
    assert uploaded.status_code == 204, uploaded.text
    assert completed.status_code == 202
    assert asset.json()["status"] == "QUARANTINED"
    assert download.status_code == 409
    assert "download_url" not in download.json()
    assert public.status_code == 404
    assert unsigned.status_code == 404


async def test_ready_png_can_be_downloaded_and_foreign_media_is_rejected() -> None:
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with (
            AsyncClient(transport=transport, base_url="http://test") as owner,
            AsyncClient(transport=transport, base_url="http://test") as other,
        ):
            owner.app = app  # type: ignore[attr-defined]
            registered = await _register(owner, _email("png"))
            workspace_id = _workspace_id(registered)
            token = _csrf(registered)
            intent = await owner.post(
                f"/api/v1/workspaces/{workspace_id}/media/upload-intents",
                headers={**_headers(token), "Idempotency-Key": "png-upload-intent-01"},
                json={
                    "purpose": "PROJECT_VISUAL",
                    "original_filename": "dot.png",
                    "declared_mime_type": "image/png",
                    "size_bytes": len(PNG),
                },
            )
            media_id = intent.json()["media_id"]
            await owner.put(
                intent.json()["presigned_upload_url"],
                headers={**_headers(token), "Content-Type": "image/png"},
                content=PNG,
            )
            await owner.post(
                f"/api/v1/workspaces/{workspace_id}/media/{media_id}/complete",
                headers=_headers(token),
            )
            await validate_and_finalize_media(
                {"runtime": app.state.runtime},
                workspace_id,
                media_id,
                str(registered["user"]["id"]),  # type: ignore[index]
            )
            download = await owner.get(
                f"/api/v1/workspaces/{workspace_id}/media/{media_id}/download-url"
            )
            content = await owner.get(download.json()["download_url"])
            stranger = await _register(other, _email("other"), name="Other Owner")
            other_workspace = _workspace_id(stranger)
            project = await other.post(
                f"/api/v1/workspaces/{other_workspace}/profile/projects",
                headers=_headers(_csrf(stranger)),
                json={"title": "Borrowed"},
            )
            attached = await other.put(
                f"/api/v1/workspaces/{other_workspace}/profile/projects/"
                f"{project.json()['item']['id']}/media",
                headers=_headers(_csrf(stranger)),
                json={"items": [{"media_asset_id": media_id, "caption": "nope"}]},
            )
            visible = await other.get(f"/api/v1/workspaces/{other_workspace}/media")
    assert intent.status_code == 201, intent.text
    assert download.status_code == 200, download.text
    assert content.status_code == 200
    assert content.content == PNG
    assert attached.status_code == 422
    assert attached.json()["error_code"] == "CROSS_WORKSPACE_REFERENCE_INVALID"
    assert media_id not in visible.text


async def test_import_flag_off_writes_nothing() -> None:
    async with _client() as client:
        registered = await _register(client, _email("importoff"))
        workspace_id = _workspace_id(registered)
        before = await _count("SELECT count(*) FROM profile_educations")
        response = await client.post(
            f"/api/v1/workspaces/{workspace_id}/profile/imports",
            headers=_headers(_csrf(registered)),
            json={
                "import_source_type": "RESUME_PDF_MEDIA",
                "source_media_id": "00000000-0000-7000-8000-000000000111",
            },
        )
        after = await _count("SELECT count(*) FROM profile_educations")
        staged = await _count(
            "SELECT count(*) FROM profile_import_stagings WHERE workspace_id = :workspace_id",
            workspace_id=workspace_id,
        )
    assert response.status_code == 403
    assert response.json()["meta"]["open_question"] == "OQ-PROF-02"
    assert before == after
    assert staged == 0


async def test_import_review_does_not_change_counts_until_commit() -> None:
    app = create_app()
    app.state.settings.profile_import_enabled = True
    async with app.router.lifespan_context(app):
        # Settings are read from the process object already constructed.
        app.state.profile_service._settings.profile_import_enabled = True
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            registered = await _register(client, _email("importon"))
            workspace_id = _workspace_id(registered)
            token = _csrf(registered)
            user_id = str(registered["user"]["id"])  # type: ignore[index]
            intent = await client.post(
                f"/api/v1/workspaces/{workspace_id}/media/upload-intents",
                headers={**_headers(token), "Idempotency-Key": "pdf-import-intent-01"},
                json={
                    "purpose": "RESUME_IMPORT_DOC",
                    "original_filename": "resume.pdf",
                    "declared_mime_type": "application/pdf",
                    "size_bytes": len(PDF),
                },
            )
            media_id = intent.json()["media_id"]
            await client.put(
                intent.json()["presigned_upload_url"],
                headers={**_headers(token), "Content-Type": "application/pdf"},
                content=PDF,
            )
            await client.post(
                f"/api/v1/workspaces/{workspace_id}/media/{media_id}/complete",
                headers=_headers(token),
            )
            await validate_and_finalize_media(
                {"runtime": app.state.runtime}, workspace_id, media_id, user_id
            )
            staged = await client.post(
                f"/api/v1/workspaces/{workspace_id}/profile/imports",
                headers=_headers(token),
                json={"import_source_type": "RESUME_PDF_MEDIA", "source_media_id": media_id},
            )
            staging_id = staged.json()["staging_id"]
            await parse_staged_resume_import(
                {"runtime": app.state.runtime}, workspace_id, staging_id, user_id
            )
            review = await client.get(
                f"/api/v1/workspaces/{workspace_id}/profile/imports/{staging_id}"
            )
            before = await _count(
                "SELECT count(*) FROM profile_educations WHERE workspace_id = :workspace_id",
                workspace_id=workspace_id,
            )
            curated = await client.patch(
                f"/api/v1/workspaces/{workspace_id}/profile/imports/{staging_id}",
                headers=_headers(token),
                json={
                    "extracted_payload_jsonb": {
                        "schema_version": 1,
                        "sections": {"educations": [{"institution_name": "Not saved"}]},
                    }
                },
            )
            midpoint = await _count(
                "SELECT count(*) FROM profile_educations WHERE workspace_id = :workspace_id",
                workspace_id=workspace_id,
            )
            discarded = await client.delete(
                f"/api/v1/workspaces/{workspace_id}/profile/imports/{staging_id}",
                headers=_headers(token),
            )
            after_discard = await _count(
                "SELECT count(*) FROM profile_educations WHERE workspace_id = :workspace_id",
                workspace_id=workspace_id,
            )
            again = await client.post(
                f"/api/v1/workspaces/{workspace_id}/profile/imports",
                headers=_headers(token),
                json={"import_source_type": "RESUME_PDF_MEDIA", "source_media_id": media_id},
            )
            second_id = again.json()["staging_id"]
            await parse_staged_resume_import(
                {"runtime": app.state.runtime}, workspace_id, second_id, user_id
            )
            committed = await client.post(
                f"/api/v1/workspaces/{workspace_id}/profile/imports/{second_id}/commit",
                headers=_headers(token),
                json={
                    "merge_strategy": "APPEND_NEW",
                    "educations": [
                        {"institution_name": "State College", "credential_type": "BSc"}
                    ],
                },
            )
            final = await _count(
                "SELECT count(*) FROM profile_educations WHERE workspace_id = :workspace_id",
                workspace_id=workspace_id,
            )
    assert intent.status_code == 201, intent.text
    assert staged.status_code == 202, staged.text
    assert review.status_code == 200
    assert review.json()["status"] == "PENDING_USER_REVIEW"
    assert curated.status_code == 200, curated.text
    assert before == midpoint == after_discard == 0
    assert discarded.status_code == 204
    assert committed.status_code == 200, committed.text
    assert committed.json()["committed_counts"]["educations"] == 1
    assert final == 1
