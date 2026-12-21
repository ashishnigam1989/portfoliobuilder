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
    }
)


async def noop_health_task(_ctx: dict[str, Any]) -> str:
    """Boot probe. It does not read or write domain data."""

    return "ok"


async def generate_workspace_export(
    ctx: dict[str, Any], workspace_id: str, user_id: str, job_id: str
) -> str:
    from uuid import UUID

    await ctx["runtime"].workspace.run_export(UUID(workspace_id), UUID(user_id), UUID(job_id))
    return "ok"


async def execute_workspace_purge(ctx: dict[str, Any]) -> str:
    from datetime import UTC, datetime, timedelta

    from app.modules.workspace.application import purge_due_workspaces

    settings = ctx["runtime"].settings
    cutoff = datetime.now(UTC) - timedelta(days=settings.erasure_grace_days)
    await purge_due_workspaces(ctx["runtime"].session_factory, cutoff)
    return "ok"


async def purge_expired_auth_material(ctx: dict[str, Any]) -> str:
    from app.modules.identity.application import purge_expired_auth_rows

    await purge_expired_auth_rows(ctx["runtime"].session_factory)
    return "ok"


async def validate_and_finalize_media(
    ctx: dict[str, Any], workspace_id: str, media_id: str, user_id: str
) -> str:
    from uuid import UUID

    await ctx["runtime"].media.finalize(UUID(workspace_id), UUID(media_id), UUID(user_id))
    return "ok"


async def purge_deleted_media(
    ctx: dict[str, Any], workspace_id: str, media_id: str, user_id: str
) -> str:
    from uuid import UUID

    await ctx["runtime"].media.purge(UUID(workspace_id), UUID(media_id), UUID(user_id))
    return "ok"


async def parse_staged_resume_import(
    ctx: dict[str, Any], workspace_id: str, staging_id: str, user_id: str
) -> str:
    from uuid import UUID

    await ctx["runtime"].profile.parse_import(UUID(workspace_id), UUID(staging_id), UUID(user_id))
    return "ok"


async def render_resume_export_pdf(
    ctx: dict[str, Any], workspace_id: str, export_id: str, user_id: str
) -> str:
    from uuid import UUID

    await ctx["runtime"].resume.render_queued_pdf(
        UUID(workspace_id), UUID(export_id), UUID(user_id)
    )
    return "ok"


async def invalidate_edge_caches(
    ctx: dict[str, Any], outbox_id: str, workspace_id: str, user_id: str
) -> str:
    from uuid import UUID

    await ctx["runtime"].publishing.run_cache_invalidation(
        UUID(workspace_id), UUID(user_id), UUID(outbox_id)
    )
    return "ok"


async def expire_stale_ai_suggestions(ctx: dict[str, Any]) -> str:
    expired = await ctx["runtime"].ai.expire_due()
    return str(expired)


async def rollup_ai_usage_metrics(ctx: dict[str, Any]) -> str:
    rolled = await ctx["runtime"].ai.rollup_usage()
    return str(rolled)


async def audit_retention_noop(ctx: dict[str, Any]) -> str:
    """Scheduled hook only. Archive compaction stays future while retention SLAs are open."""

    del ctx
    return "noop"


async def maintain_audit_partitions(ctx: dict[str, Any]) -> str:
    from sqlalchemy import text

    session_factory = ctx["runtime"].session_factory
    async with session_factory() as session, session.begin():
        await session.execute(text("SELECT maintain_audit_partitions()"))
    return "ok"
