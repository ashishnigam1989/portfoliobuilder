"""M4 publish, public resolve, reserved slugs, and fail-closed custom hosts."""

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
from app.wiring import ArqEnqueuer

PASSWORD = "correct-horse-battery"


def _require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for integration tests")
    return value


@pytest.fixture(autouse=True)
def _m4_env(monkeypatch: pytest.MonkeyPatch) -> None:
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


def _headers(
    token: str, *, version: int | None = None, idempotency: bool = False
) -> dict[str, str]:
    headers = {"X-CSRF-Token": token}
    if version is not None:
        headers["If-Match"] = f'"v{version}"'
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


async def _set_headline(client: AsyncClient, workspace_id: str, token: str, headline: str) -> None:
    current = await client.get(f"/api/v1/workspaces/{workspace_id}/profile")
    assert current.status_code == 200, current.text
    profile = current.json()["profile"]
    assert isinstance(profile, dict)
    response = await client.patch(
        f"/api/v1/workspaces/{workspace_id}/profile",
        headers=_headers(token, version=int(profile["version"])),
        json={"headline": headline, "version": profile["version"]},
    )
    assert response.status_code == 200, response.text


async def _create_portfolio(
    client: AsyncClient, workspace_id: str, token: str
) -> dict[str, object]:
    catalog = await client.get("/api/v1/templates", params={"template_kind": "PORTFOLIO"})
    assert catalog.status_code == 200, catalog.text
    items = catalog.json()["items"]
    assert isinstance(items, list)
    chosen = next(item for item in items if item["slug"] == "developer-minimal")
    latest = chosen["latest_version"]
    response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios",
        headers=_headers(token, idempotency=True),
        json={"title": "Public site", "template_version_id": latest["template_version_id"]},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _portfolio(body: dict[str, object]) -> dict[str, object]:
    portfolio = body["portfolio"]
    assert isinstance(portfolio, dict)
    return portfolio


async def _claim(
    client: AsyncClient, workspace_id: str, portfolio_id: str, token: str, slug: str
) -> dict[str, object]:
    response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
        headers=_headers(token, idempotency=True),
        json={"slug": slug, "enable_path_mode": True, "enable_subdomain_mode": True},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


async def _publish(
    client: AsyncClient, workspace_id: str, portfolio_id: str, token: str, version: int
) -> dict[str, object]:
    response = await client.post(
        f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish",
        headers=_headers(token, version=version, idempotency=True),
        json={"version": version, "release_note": "First public version"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _snapshot_headline(body: dict[str, object]) -> str:
    snapshot = body["snapshot"]
    assert isinstance(snapshot, dict)
    identity = snapshot["identity"]
    assert isinstance(identity, dict)
    return str(identity["headline"])


async def test_publish_isolates_snapshot_from_later_profile_edits() -> None:
    email = _email("publish")
    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Original headline")
        created = await _create_portfolio(client, workspace_id, token)
        portfolio = _portfolio(created)
        portfolio_id = str(portfolio["id"])
        await _claim(client, workspace_id, portfolio_id, token, f"aarav{uuid4().hex[:6]}")
        published = await _publish(
            client, workspace_id, portfolio_id, token, int(portfolio["version"])
        )
        first_version = published["published_version"]
        assert isinstance(first_version, dict)
        urls = published["reachable_urls"]
        assert isinstance(urls, dict)
        assert urls["path_url"]
        assert urls["subdomain_url"]
        assert urls["custom_domain_url"] is None
        slug = str(urls["path_url"]).rsplit("/", 1)[-1]
        resolved = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
            headers={"Cookie": "pb_session_dev=not-used"},
        )
        assert resolved.status_code == 200, resolved.text
        assert "set-cookie" not in {name.lower() for name in resolved.headers}
        assert resolved.headers["cache-control"].startswith("public")
        assert "cookie" not in resolved.headers.get("vary", "").lower()
        first = resolved.json()
        assert _snapshot_headline(first) == "Original headline"
        etag = resolved.headers["etag"]
        cached = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "SUBDOMAIN", "slug": slug},
            headers={"If-None-Match": etag},
        )
        assert cached.status_code == 304
        await _set_headline(client, workspace_id, token, "Edited after publish")
        unchanged = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert _snapshot_headline(unchanged.json()) == "Original headline"
        draft = await client.get(f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}")
        current = _portfolio(draft.json())
        again = await _publish(
            client, workspace_id, portfolio_id, token, int(current["version"])
        )
        changed = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert _snapshot_headline(changed.json()) == "Edited after publish"
        rolled = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/rollback",
            headers=_headers(token, version=int(again["portfolio_version"]), idempotency=True),
            json={
                "version": again["portfolio_version"],
                "source_version_number": 1,
            },
        )
        assert rolled.status_code == 201, rolled.text
        rolled_body = rolled.json()
        rolled_version = rolled_body["published_version"]
        assert isinstance(rolled_version, dict)
        assert rolled_version["rollback_source_version_id"] == first_version["id"]
        assert rolled_version["version_number"] == 3
        restored = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert _snapshot_headline(restored.json()) == "Original headline"
        hidden = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/unpublish",
            headers=_headers(token, version=int(rolled_body["portfolio_version"])),
            json={"version": rolled_body["portfolio_version"]},
        )
        assert hidden.status_code == 200, hidden.text
        missing = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": slug},
        )
        assert missing.status_code == 404
        assert missing.json()["detail"] == "This page is not available."


async def test_reserved_slug_and_rename_redirect() -> None:
    email = _email("slug")
    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Slug headline")
        created = await _create_portfolio(client, workspace_id, token)
        portfolio_id = str(_portfolio(created)["id"])
        reserved = await client.get(
            f"/api/v1/workspaces/{workspace_id}/slugs/check",
            params={"slug": "admin"},
        )
        assert reserved.status_code == 200, reserved.text
        assert reserved.json()["reason_code"] == "RESERVED_SYSTEM_HANDLE"
        assert reserved.json()["is_available"] is False
        blocked = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/slug",
            headers=_headers(token, idempotency=True),
            json={"slug": "admin"},
        )
        assert blocked.status_code == 409
        old = f"old{uuid4().hex[:6]}"
        new = f"new{uuid4().hex[:6]}"
        await _claim(client, workspace_id, portfolio_id, token, old)
        version = int(_portfolio(created)["version"])
        await _publish(client, workspace_id, portfolio_id, token, version)
        renamed = await _claim(client, workspace_id, portfolio_id, token, new)
        assert renamed["status"] == "ACTIVE"
        redirect = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "PATH", "slug": old},
        )
        assert redirect.status_code == 200, redirect.text
        body = redirect.json()
        assert body["resolution_outcome"] == "REDIRECT"
        assert body["http_redirect_status"] == 308
        assert new in body["redirect_target_url"]


async def test_cross_workspace_publish_is_rejected() -> None:
    owner_email = _email("owner")
    other_email = _email("other")
    async with _client() as client:
        first = await _register(client, owner_email)
        owner_cookies = dict(client.cookies)
        second = await _register(client, other_email)
        other_cookies = dict(client.cookies)
        await _verify(owner_email)
        await _verify(other_email)
        client.cookies.clear()
        client.cookies.update(owner_cookies)
        workspace_id = _workspace_id(first)
        token = _csrf(first)
        await _set_headline(client, workspace_id, token, "Private")
        created = await _create_portfolio(client, workspace_id, token)
        portfolio_id = str(_portfolio(created)["id"])
        client.cookies.clear()
        client.cookies.update(other_cookies)
        foreign = await client.post(
            f"/api/v1/workspaces/{workspace_id}/portfolios/{portfolio_id}/publish",
            headers=_headers(_csrf(second), version=1, idempotency=True),
            json={"version": 1},
        )
        assert foreign.status_code == 404


async def test_failed_enqueue_keeps_the_snapshot() -> None:
    email = _email("outbox")

    async def fail(self: object, name: str, *args: str) -> None:
        raise ConnectionError(name)

    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Outbox headline")
        created = await _create_portfolio(client, workspace_id, token)
        portfolio = _portfolio(created)
        portfolio_id = str(portfolio["id"])
        await _claim(client, workspace_id, portfolio_id, token, f"box{uuid4().hex[:6]}")
        original = ArqEnqueuer.enqueue
        ArqEnqueuer.enqueue = fail  # type: ignore[method-assign]
        try:
            published = await _publish(
                client, workspace_id, portfolio_id, token, int(portfolio["version"])
            )
        finally:
            ArqEnqueuer.enqueue = original  # type: ignore[method-assign]
        assert published["visibility_mode"] == "PUBLISHED_PUBLIC"
    engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
    try:
        async with engine.connect() as connection:
            pending = await connection.scalar(
                text(
                    """
                    SELECT count(*) FROM publishing_cache_outbox
                    WHERE portfolio_id = :portfolio_id AND status = 'PENDING'
                      AND reason = 'PORTFOLIO_PUBLISHED'
                    """
                ),
                {"portfolio_id": portfolio_id},
            )
    finally:
        await engine.dispose()
    assert int(pending or 0) == 1


async def test_unverified_custom_host_is_not_routable_and_requests_no_certificate() -> None:
    email = _email("domain")
    async with _client() as client:
        registered = await _register(client, email)
        await _verify(email)
        workspace_id = _workspace_id(registered)
        token = _csrf(registered)
        await _set_headline(client, workspace_id, token, "Domain headline")
        created = await _create_portfolio(client, workspace_id, token)
        portfolio_id = str(_portfolio(created)["id"])
        pending_host = f"www.{uuid4().hex[:8]}.example.com"
        allowed_host = f"www.{uuid4().hex[:8]}.scale-customer.com"
        engine = create_async_engine(_require_env("MIGRATOR_DATABASE_URL"))
        try:
            async with engine.begin() as connection:
                await connection.execute(
                    text(
                        """
                        INSERT INTO custom_domains (
                            workspace_id, portfolio_id, hostname_normalized,
                            txt_challenge_name, txt_challenge_value, expected_cname_target,
                            status
                        ) VALUES (
                            :workspace_id, :portfolio_id, :hostname,
                            :txt_name, 'pb-verify=abc',
                            'domains.portfoliobuilder.example', 'PENDING_DNS'
                        )
                        """
                    ),
                    {
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "hostname": pending_host,
                        "txt_name": f"_portfoliobuilder-verify.{pending_host}",
                    },
                )
                await connection.execute(
                    text(
                        """
                        INSERT INTO custom_domains (
                            workspace_id, portfolio_id, hostname_normalized,
                            txt_challenge_name, txt_challenge_value, expected_cname_target,
                            status, tls_tier, verified_at
                        ) VALUES (
                            :workspace_id, :portfolio_id, :hostname,
                            :txt_name, 'pb-verify=def',
                            'domains.portfoliobuilder.example', 'PROVISIONING_TLS',
                            'TIER2_NLB_ACME', now()
                        )
                        """
                    ),
                    {
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "hostname": allowed_host,
                        "txt_name": f"_portfoliobuilder-verify.{allowed_host}",
                    },
                )
        finally:
            await engine.dispose()
        missing = await client.get(
            "/api/v1/public/portfolios/resolve",
            params={"mode": "CUSTOM_DOMAIN", "hostname": pending_host},
        )
        assert missing.status_code == 404
        denied = await client.get(
            "/internal/v1/domains/tls-allow",
            params={"domain": pending_host},
            headers={"X-Internal-Service-Key": "internal-test-key"},
        )
        assert denied.status_code == 403
        allowed = await client.get(
            "/internal/v1/domains/tls-allow",
            params={"domain": allowed_host},
            headers={"X-Internal-Service-Key": "internal-test-key"},
        )
        assert allowed.status_code == 200, allowed.text
        assert allowed.json()["allow_tls"] is True
        anonymous = await client.get(
            "/internal/v1/domains/tls-allow",
            params={"domain": allowed_host},
        )
        assert anonymous.status_code == 403
    app = create_app()
    paths = app.openapi()["paths"]
    assert "/api/v1/public/portfolios/resolve" in paths
    assert not any("shared-links" in path for path in paths)
    assert not any(path.endswith("/domains") for path in paths)
    joined = "\n".join(paths)
    assert "RequestCertificate" not in joined
