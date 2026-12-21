"""M0 unit coverage: live probe, strict models, logging, and the import DAG."""

import json
import os
import subprocess
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.db import Base
from app.core.logging import redact_value, scrub_text
from app.core.redis_keys import cache_key_prefix
from app.core.schemas import StrictRequestModel
from app.core.security import CSRF_HEADER_NAME, SESSION_COOKIE_NAME, csrf_header
from app.main import create_app
from app.worker.settings import WorkerSettings
from app.worker.tasks import DEFERRED_CRONS, DEFERRED_JOBS, noop_health_task

BACKEND_ROOT = Path(__file__).resolve().parents[3] / "src" / "backend"


class _SampleRequest(StrictRequestModel):
    display_name: str


def test_metadata_registers_m2_tables() -> None:
    import app.model_registry  # noqa: F401

    names = set(Base.metadata.tables)
    assert "users" in names
    assert "workspaces" in names
    assert "professional_profiles" in names
    assert "audit_logs" in names
    assert "billing_plans" in names
    assert "organizations" in names
    assert "profile_experiences" in names
    assert "profile_import_stagings" in names
    assert "media_assets" in names
    assert "published_media_pins" in names
    assert "templates" in names
    assert "template_versions" in names
    assert "portfolios" in names
    assert "portfolio_section_configs" in names
    assert "portfolio_item_selections" in names
    assert "portfolio_copy_overrides" in names
    assert "cms_review_comments" in names
    assert "published_versions" in names
    assert "slug_reservations" in names
    assert "custom_domains" in names
    assert "shared_access_links" in names
    assert "publishing_cache_outbox" in names
    assert "system_reserved_handles" in names
    assert "ai_prompt_templates" in names
    assert "ai_suggestions" in names
    assert "ai_usage_ledger" in names
    assert "moderation_cases" in names


def test_strict_request_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        _SampleRequest.model_validate({"display_name": "Aarav", "workspace_id": "injected"})


def test_cache_prefix_is_environment_scoped() -> None:
    assert cache_key_prefix("local") == "pb:local:v1:"


def test_session_cookie_name_is_host_scoped() -> None:
    assert SESSION_COOKIE_NAME == "__Host-pb_session"
    assert csrf_header("abc") == {CSRF_HEADER_NAME: "abc"}


def test_redaction_removes_secrets_emails_and_signatures() -> None:
    payload = {
        "email": "person@example.com",
        "password": "hunter2",
        "note": "Bearer abc.def.ghi and token=raw-token",
        "url": "https://bucket.example/file?X-Amz-Signature=secretvalue",
        "phone": "+919876543210",
    }
    rendered = json.dumps(redact_value(payload))
    assert "person@example.com" not in rendered
    assert "hunter2" not in rendered
    assert "raw-token" not in rendered
    assert "secretvalue" not in rendered
    assert "+919876543210" not in rendered
    assert scrub_text("write me at person@example.com") == "write me at [redacted-email]"


async def test_liveness_does_not_require_dependencies() -> None:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        live = await client.get("/health/live")
        ready = await client.get("/health/ready")
    assert live.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready.status_code == 503
    body = ready.json()
    assert body["status"] == "unavailable"
    assert set(body["checks"]) == {"postgres", "redis_cache", "redis_queue"}
    assert "localhost" not in json.dumps(body)
    assert "/health/live" in app.openapi()["paths"]
    assert "/api/v1/auth/register" in app.openapi()["paths"]


async def test_noop_health_task_returns_without_io() -> None:
    assert await noop_health_task({}) == "ok"


def test_worker_registers_m2_jobs_and_leaves_later_jobs_deferred() -> None:
    registered = [function.__name__ for function in WorkerSettings.functions]
    assert "noop_health_task" in registered
    assert "generate_workspace_export" in registered
    assert "execute_workspace_purge" in registered
    assert "purge_expired_auth_material" in registered
    assert "maintain_audit_partitions" in registered
    assert "validate_and_finalize_media" in registered
    assert "purge_deleted_media" in registered
    assert "parse_staged_resume_import" in registered
    assert "invalidate_edge_caches" in registered
    assert "render_resume_export_pdf" in registered
    assert "render_resume_export_pdf" not in DEFERRED_JOBS
    assert "expire_stale_ai_suggestions" in registered
    assert "rollup_ai_usage_metrics" in registered
    assert "expire_stale_ai_suggestions" not in DEFERRED_JOBS
    assert "audit_retention_noop" in registered
    assert len(WorkerSettings.cron_jobs) == 6
    assert "process_billing_webhook" in DEFERRED_JOBS
    assert "cron_rollup_analytics" in DEFERRED_CRONS
    assert "cron_maintain_partitions" not in DEFERRED_CRONS
    assert set(DEFERRED_JOBS).isdisjoint(registered)


def test_repository_import_contracts_hold() -> None:
    result = subprocess.run(
        ["uv", "run", "lint-imports"],
        cwd=BACKEND_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_forbidden_upward_import_fails_lint(tmp_path: Path) -> None:
    package = tmp_path / "samplepkg"
    (package / "high").mkdir(parents=True)
    (package / "low").mkdir()
    (package / "__init__.py").write_text("")
    (package / "high" / "__init__.py").write_text("")
    (package / "low" / "__init__.py").write_text("import samplepkg.high\n")
    config = tmp_path / ".importlinter"
    config.write_text(
        "\n".join(
            [
                "[importlinter]",
                "root_packages =",
                "    samplepkg",
                "[importlinter:contract:layers]",
                "name = Lower does not import higher",
                "type = layers",
                "layers =",
                "    samplepkg.high",
                "    samplepkg.low",
                "",
            ]
        )
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = str(tmp_path)
    result = subprocess.run(
        ["uv", "run", "lint-imports", "--config", str(config)],
        cwd=BACKEND_ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode != 0
    assert "samplepkg.low" in result.stdout + result.stderr
