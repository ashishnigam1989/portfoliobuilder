"""Read-only support diagnostics.

The statements below are selects. The transaction is read only, so a mutation
would fail before it returned a body. DNS attempt history is not queried:
that table arrives with custom-domain self-serve.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.problems import Problem
from app.core.rls import apply_support_readonly


async def read_workspace_diagnostics(
    session: AsyncSession,
    *,
    user_id: UUID,
    workspace_id: UUID,
) -> dict[str, object]:
    await session.execute(text("SET TRANSACTION READ ONLY"))
    await apply_support_readonly(session, user_id)
    workspace = (
        await session.execute(
            text(
                """
                SELECT id, status, workspace_kind, display_name
                FROM workspaces
                WHERE id = :workspace_id
                """
            ),
            {"workspace_id": workspace_id},
        )
    ).mappings().one_or_none()
    if workspace is None:
        raise Problem(
            404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found."
        )
    portfolios = (
        await session.execute(
            text(
                """
                SELECT id, visibility_mode, suspended_at, active_published_version_id, version
                FROM portfolios
                WHERE workspace_id = :workspace_id
                ORDER BY created_at DESC
                LIMIT 20
                """
            ),
            {"workspace_id": workspace_id},
        )
    ).mappings().all()
    domains = (
        await session.execute(
            text(
                """
                SELECT hostname_normalized, status, domain_role
                FROM custom_domains
                WHERE workspace_id = :workspace_id
                ORDER BY created_at DESC
                LIMIT 20
                """
            ),
            {"workspace_id": workspace_id},
        )
    ).mappings().all()
    usage = (
        await session.execute(
            text(
                """
                SELECT COUNT(*) AS requests,
                       COALESCE(SUM(input_tokens + output_tokens), 0) AS tokens
                FROM ai_usage_ledger
                WHERE workspace_id = :workspace_id
                """
            ),
            {"workspace_id": workspace_id},
        )
    ).mappings().one()
    audit_count = await session.scalar(
        text(
            """
            SELECT COUNT(*)
            FROM audit_logs
            WHERE workspace_id = :workspace_id
            """
        ),
        {"workspace_id": workspace_id},
    )
    return {
        "workspace_id": str(workspace["id"]),
        "workspace_status": workspace["status"],
        "workspace_kind": workspace["workspace_kind"],
        "display_name": workspace["display_name"],
        "portfolios": [
            {
                "id": str(row["id"]),
                "visibility_mode": row["visibility_mode"],
                "suspended_at": _iso(row["suspended_at"]),
                "active_published_version_id": (
                    None
                    if row["active_published_version_id"] is None
                    else str(row["active_published_version_id"])
                ),
                "version": int(row["version"]),
            }
            for row in portfolios
        ],
        "custom_domains": [
            {
                "hostname": row["hostname_normalized"],
                "status": row["status"],
                "domain_role": row["domain_role"],
            }
            for row in domains
        ],
        "ai_usage": {
            "requests": int(usage["requests"] or 0),
            "tokens": int(usage["tokens"] or 0),
        },
        "audit_event_count": int(audit_count or 0),
    }


def _iso(value: object) -> str | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return None
