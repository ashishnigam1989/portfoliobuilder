"""Portfolio visibility hold used by admin takedown.

The published snapshot row is not rewritten. Public resolve hides it because
``publishing_version_is_live`` requires ``PUBLISHED_PUBLIC`` and a null
``suspended_at``.
"""

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.problems import Problem
from app.core.tokens import uuid7


async def apply_moderation_visibility(
    session: AsyncSession,
    *,
    workspace_id: UUID,
    portfolio_id: UUID,
    suspend: bool,
    cache_prefix: str,
) -> dict[str, object]:
    expected = "PUBLISHED_PUBLIC" if suspend else "SUSPENDED_MODERATION"
    visibility = "SUSPENDED_MODERATION" if suspend else "PUBLISHED_PUBLIC"
    result = await session.execute(
        text(
            """
            UPDATE portfolios
            SET visibility_mode = :visibility,
                suspended_at = CASE WHEN :suspend THEN now() ELSE NULL END,
                version = version + 1,
                updated_at = now()
            WHERE workspace_id = :workspace_id
              AND id = :portfolio_id
              AND visibility_mode = :expected
            """
        ),
        {
            "visibility": visibility,
            "suspend": suspend,
            "workspace_id": workspace_id,
            "portfolio_id": portfolio_id,
            "expected": expected,
        },
    )
    if getattr(result, "rowcount", 0) != 1:
        raise Problem(
            409,
            "INVALID_STATE_TRANSITION",
            "Moderation state conflict",
            "That portfolio is not in the state this action requires.",
        )
    slugs = (
        await session.execute(
            text(
                """
                SELECT slug_normalized
                FROM slug_reservations
                WHERE workspace_id = :workspace_id
                  AND portfolio_id = :portfolio_id
                  AND status = 'ACTIVE'
                """
            ),
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )
    ).scalars().all()
    keys = [f"{cache_prefix}pub:idx:{portfolio_id}"]
    tags = [f"site:{portfolio_id}"]
    for slug in slugs:
        if isinstance(slug, str):
            keys.append(f"{cache_prefix}pub:slug:{slug}")
            tags.append(f"slug:{slug}")
    outbox_id = uuid7()
    payload = {
        "schema_version": 1,
        "cache_tags": tags,
        "redis_keys": keys,
        "reason": "moderation_suspend" if suspend else "moderation_restore",
    }
    await session.execute(
        text(
            """
            INSERT INTO publishing_cache_outbox (
                id, workspace_id, portfolio_id, reason, payload_jsonb, status
            ) VALUES (
                :id, :workspace_id, :portfolio_id, :reason, CAST(:payload AS jsonb), 'PENDING'
            )
            """
        ),
        {
            "id": outbox_id,
            "workspace_id": workspace_id,
            "portfolio_id": portfolio_id,
            "reason": payload["reason"],
            "payload": json.dumps(payload),
        },
    )
    return {
        "outbox_id": str(outbox_id),
        "redis_keys": keys,
        "visibility_mode": visibility,
    }
