"""M7 rules that do not need Postgres."""

import inspect

from app.modules.admin.application.diagnostics import read_workspace_diagnostics
from app.modules.admin.domain.targets import classify_reported_url
from app.modules.templates.application.admin_publish import update_status
from app.worker.tasks import audit_retention_noop


def test_reported_url_classifies_path_subdomain_and_custom_host() -> None:
    domain = "portfoliobuilder.example"
    assert classify_reported_url(f"https://{domain}/aarav-site", domain) == ("SLUG", "aarav-site")
    assert classify_reported_url(f"https://aarav-site.{domain}/", domain) == ("SLUG", "aarav-site")
    custom = classify_reported_url("https://www.example.org/phish", domain)
    assert custom == ("HOST", "www.example.org")
    assert classify_reported_url("javascript:alert(1)", domain) is None


def test_support_reader_has_no_mutation_statement() -> None:
    source = inspect.getsource(read_workspace_diagnostics).lower()
    for verb in ("insert into", "update ", "delete from", "alter table", "drop table"):
        assert verb not in source
    assert "set transaction read only" in source


def test_template_status_change_does_not_name_published_versions() -> None:
    source = inspect.getsource(update_status).lower()
    assert "published_versions" not in source
    assert "pinned_template_version_id" not in source
    assert "update templates" in source


async def test_audit_retention_hook_is_a_noop() -> None:
    assert await audit_retention_noop({}) == "noop"
