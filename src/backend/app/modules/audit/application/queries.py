"""Workspace audit read. Results stay inside the caller's workspace."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.pagination import decode_cursor, encode_cursor, filter_digest
from app.core.problems import Problem
from app.core.rls import apply_tenant

Access = Callable[[UUID, UUID], Awaitable[str]]


class AuditQueryService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        cursor_secret: str,
        access: Access,
    ) -> None:
        self._session_factory = session_factory
        self._secret = cursor_secret
        self._access = access

    async def list_workspace(
        self,
        *,
        user_id: UUID,
        workspace_id: UUID,
        limit: int,
        cursor: str | None,
    ) -> dict[str, object]:
        access = await self._access(user_id, workspace_id)
        if access == "missing":
            raise Problem(
                404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found."
            )
        if access != "ok":
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "You cannot read this audit trail.",
                meta={"required_permission": "audit:read_workspace"},
            )
        digest = filter_digest(f"workspace:{workspace_id}")
        cursor_ts, cursor_id = (None, None)
        if cursor:
            cursor_ts, cursor_id = decode_cursor(
                secret=self._secret, cursor=cursor, filter_sha256=digest
            )
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            rows = (
                await session.execute(
                    text(
                        """
                        SELECT id, occurred_at, actor_type, actor_role, action_key,
                               target_entity_type, target_entity_id
                        FROM audit_logs
                        WHERE workspace_id = :workspace_id
                          AND (
                            CAST(:cursor_ts AS timestamptz) IS NULL
                            OR (occurred_at, id) < (
                                CAST(:cursor_ts AS timestamptz), CAST(:cursor_id AS uuid)
                            )
                          )
                        ORDER BY occurred_at DESC, id DESC
                        LIMIT :limit
                        """
                    ),
                    {
                        "workspace_id": workspace_id,
                        "cursor_ts": cursor_ts,
                        "cursor_id": cursor_id,
                        "limit": limit + 1,
                    },
                )
            ).mappings().all()
        has_next = len(rows) > limit
        page = rows[:limit]
        next_cursor = None
        if has_next and page:
            last = page[-1]
            next_cursor = encode_cursor(
                secret=self._secret,
                sort_val=_iso(last["occurred_at"]),
                item_id=str(last["id"]),
                filter_sha256=digest,
            )
        return {
            "items": [_item(row) for row in page],
            "page_info": {
                "limit": limit,
                "has_next_page": has_next,
                "next_cursor": next_cursor,
            },
        }


def _item(row: Any) -> dict[str, object]:
    return {
        "id": str(row["id"]),
        "occurred_at": _iso(row["occurred_at"]),
        "actor_type": row["actor_type"],
        "actor_role": row["actor_role"],
        "action_key": row["action_key"],
        "target_entity_type": row["target_entity_type"],
        "target_entity_id": row["target_entity_id"],
    }


def _iso(value: object) -> str:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return str(value)
