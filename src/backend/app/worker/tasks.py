"""ARQ entrypoints.

Product jobs are named here and are not registered on the worker until the
milestone that owns them. M0 runs only ``noop_health_task``.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

# Names from DOC-P7-01 and DOC-P4-05. Values are the milestone that implements them.
DEFERRED_JOBS: Mapping[str, str] = MappingProxyType(
    {
        "generate_workspace_export": "M1",
        "execute_workspace_purge": "M1",
        "validate_and_finalize_media": "M2",
        "purge_deleted_media": "M2",
        "parse_staged_resume_import": "M2",
        "invalidate_edge_caches": "M4",
        "render_resume_export_pdf": "M5",
        "expire_stale_ai_suggestions": "M6",
        "rollup_ai_usage_metrics": "M6",
        "process_billing_webhook": "M8",
        "reconcile_subscriptions": "M8",
        "verify_custom_domain_dns": "M9",
        "poll_acm_certificate_status": "M9",
        "aggregate_portfolio_views": "M10",
        "process_bulk_cohort_invites": "M11",
    }
)

DEFERRED_CRONS: Mapping[str, str] = MappingProxyType(
    {
        "cron_poll_pending_domains": "M9",
        "cron_publish_acm_quota_metrics": "M9",
        "cron_rollup_analytics": "M10",
        "cron_maintain_partitions": "M1",
        "cron_execute_erasure_purges": "M1",
    }
)


async def noop_health_task(_ctx: dict[str, Any]) -> str:
    """Boot probe. It does not read or write domain data."""

    return "ok"
