"""Admin moderation, reserved handles, template admin, and support reads."""

import json
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.pagination import decode_cursor, encode_cursor, filter_digest
from app.core.problems import Problem
from app.core.redis_keys import cache_key_prefix
from app.core.rls import apply_platform_admin, apply_public_resolver
from app.core.tokens import uuid7
from app.modules.admin.application.diagnostics import read_workspace_diagnostics
from app.modules.admin.domain.handles import normalize_handle
from app.modules.admin.domain.targets import classify_reported_url
from app.modules.audit.application.service import AuditLogWriter
from app.modules.publishing.application.moderation import apply_moderation_visibility
from app.modules.templates.application import admin_publish

_logger = logging.getLogger(__name__)

PlatformRole = Callable[[UUID], Awaitable[str | None]]


class JobQueue(Protocol):
    async def enqueue(self, name: str, *args: str, job_id: str | None = None) -> None: ...


class AdminService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        audit: AuditLogWriter,
        redis: Redis,
        queue: JobQueue,
        platform_role: PlatformRole,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._audit = audit
        self._redis = redis
        self._queue = queue
        self._platform_role = platform_role

    async def submit_public_report(
        self,
        *,
        reported_url: str,
        reason_category: str,
        reporter_notes: str | None,
    ) -> dict[str, str]:
        target = classify_reported_url(reported_url, self._settings.platform_domain)
        if target is None:
            return {"status": "ACCEPTED"}
        kind, value = target
        async with self._session_factory() as session, session.begin():
            await apply_public_resolver(session)
            located = await self._locate(session, kind, value)
            if located is None:
                return {"status": "ACCEPTED"}
            notes = reporter_notes.strip() if reporter_notes else None
            await session.execute(
                text(
                    """
                    INSERT INTO moderation_cases (
                        id, target_workspace_id, target_portfolio_id, target_custom_domain_id,
                        source, reason_category, reporter_notes, status
                    ) VALUES (
                        :id, :workspace_id, :portfolio_id, :domain_id,
                        'PUBLIC_REPORT', :reason_category, :notes, 'OPEN'
                    )
                    """
                ),
                {
                    "id": uuid7(),
                    "workspace_id": located["workspace_id"],
                    "portfolio_id": located["portfolio_id"],
                    "domain_id": located["domain_id"],
                    "reason_category": reason_category,
                    "notes": notes or None,
                },
            )
        return {"status": "ACCEPTED"}

    async def list_cases(
        self,
        *,
        user_id: UUID,
        limit: int,
        cursor: str | None,
        status: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        digest = filter_digest(f"cases:{status or '*'}")
        cursor_ts = None
        cursor_id = None
        if cursor:
            cursor_ts, cursor_id = decode_cursor(
                secret=self._settings.session_secret, cursor=cursor, filter_sha256=digest
            )
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            rows = (
                await session.execute(
                    text(
                        """
                        SELECT id, case_number, status, reason_category, source,
                               target_workspace_id, target_portfolio_id, created_at, version
                        FROM moderation_cases
                        WHERE (CAST(:status AS text) IS NULL OR status = :status)
                          AND (
                            CAST(:cursor_ts AS timestamptz) IS NULL
                            OR (created_at, id) < (
                                CAST(:cursor_ts AS timestamptz), CAST(:cursor_id AS uuid)
                            )
                          )
                        ORDER BY created_at DESC, id DESC
                        LIMIT :limit
                        """
                    ),
                    {
                        "status": status,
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
                secret=self._settings.session_secret,
                sort_val=_iso(last["created_at"]) or "",
                item_id=str(last["id"]),
                filter_sha256=digest,
            )
        return {
            "items": [_case_summary(row) for row in page],
            "page_info": {"limit": limit, "has_next_page": has_next, "next_cursor": next_cursor},
        }

    async def get_case(self, *, user_id: UUID, case_id: UUID) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            row = await self._case(session, case_id)
        return _case_detail(row)

    async def act_on_case(
        self,
        *,
        user_id: UUID,
        case_id: UUID,
        action: str,
        justification: str,
        expected_version: int,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        if action not in {"SUSPEND_PORTFOLIO", "DISMISS", "RESTORE_PORTFOLIO"}:
            raise _invalid_action()
        dispatch: dict[str, object] | None = None
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            current = await self._case(session, case_id)
            stored_version = current["version"]
            if not isinstance(stored_version, int) or stored_version != expected_version:
                raise _version_conflict()
            status = str(current["status"])
            portfolio_id = current["target_portfolio_id"]
            workspace_id = current["target_workspace_id"]
            if not isinstance(workspace_id, UUID):
                raise _missing_case()
            if action == "SUSPEND_PORTFOLIO":
                if status not in {"OPEN", "UNDER_REVIEW"} or not isinstance(portfolio_id, UUID):
                    raise _invalid_action()
                dispatch = await apply_moderation_visibility(
                    session,
                    workspace_id=workspace_id,
                    portfolio_id=portfolio_id,
                    suspend=True,
                    cache_prefix=cache_key_prefix(self._settings.app_env),
                )
                next_status = "ACTIONED_SUSPENDED"
            elif action == "RESTORE_PORTFOLIO":
                if status != "ACTIONED_SUSPENDED" or not isinstance(portfolio_id, UUID):
                    raise _invalid_action()
                dispatch = await apply_moderation_visibility(
                    session,
                    workspace_id=workspace_id,
                    portfolio_id=portfolio_id,
                    suspend=False,
                    cache_prefix=cache_key_prefix(self._settings.app_env),
                )
                next_status = "RESTORED"
            else:
                if status not in {"OPEN", "UNDER_REVIEW"}:
                    raise _invalid_action()
                next_status = "DISMISSED"
            updated = (
                await session.execute(
                    text(
                        """
                        UPDATE moderation_cases
                        SET status = :status,
                            action_taken = :action,
                            assigned_admin_id = :admin_id,
                            resolution_justification = :justification,
                            resolved_at = now(),
                            version = version + 1,
                            updated_at = now()
                        WHERE id = :case_id AND version = :version
                        RETURNING id, case_number, status, action_taken, target_portfolio_id,
                                  resolved_at, version
                        """
                    ),
                    {
                        "status": next_status,
                        "action": action,
                        "admin_id": user_id,
                        "justification": justification,
                        "case_id": case_id,
                        "version": expected_version,
                    },
                )
            ).mappings().one_or_none()
            if updated is None:
                raise _version_conflict()
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="PLATFORM_ADMIN",
                actor_type="PLATFORM_ADMIN",
                workspace_id=workspace_id,
                action_key=f"admin.moderation.{action.lower()}",
                target_entity_type="MODERATION_CASE",
                target_entity_id=str(case_id),
                ticket_or_reason_code=ticket_id,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                metadata_json=json.dumps(
                    {
                        "schema_version": 1,
                        "reason_code": reason_code,
                        "action": action,
                        "portfolio_id": None if portfolio_id is None else str(portfolio_id),
                    }
                ),
            )
            body = {
                "case_id": str(updated["id"]),
                "case_number": int(updated["case_number"]),
                "status": updated["status"],
                "action_taken": updated["action_taken"],
                "target_portfolio_id": (
                    None
                    if updated["target_portfolio_id"] is None
                    else str(updated["target_portfolio_id"])
                ),
                "edge_cache_purge_enqueued": False,
                "resolved_at": _iso(updated["resolved_at"]),
                "version": int(updated["version"]),
            }
        if dispatch is not None:
            body["edge_cache_purge_enqueued"] = await self._purge(
                dispatch, user_id=user_id, workspace_id=workspace_id
            )
        return body

    async def list_handles(
        self,
        *,
        user_id: UUID,
        limit: int,
        cursor: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN", "SUPPORT_ADMIN"})
        digest = filter_digest("handles")
        cursor_ts = None
        cursor_id = None
        if cursor:
            cursor_ts, cursor_id = decode_cursor(
                secret=self._settings.session_secret, cursor=cursor, filter_sha256=digest
            )
        async with self._session_factory() as session, session.begin():
            rows = (
                await session.execute(
                    text(
                        """
                        SELECT handle_normalized, reservation_scope, category, reason,
                               is_system_locked, created_at
                        FROM system_reserved_handles
                        WHERE (
                            CAST(:cursor_ts AS timestamptz) IS NULL
                            OR (created_at, handle_normalized)
                                < (CAST(:cursor_ts AS timestamptz), :cursor_id)
                        )
                        ORDER BY created_at DESC, handle_normalized DESC
                        LIMIT :limit
                        """
                    ),
                    {"cursor_ts": cursor_ts, "cursor_id": cursor_id, "limit": limit + 1},
                )
            ).mappings().all()
        has_next = len(rows) > limit
        page = rows[:limit]
        next_cursor = None
        if has_next and page:
            last = page[-1]
            next_cursor = encode_cursor(
                secret=self._settings.session_secret,
                sort_val=_iso(last["created_at"]) or "",
                item_id=str(last["handle_normalized"]),
                filter_sha256=digest,
            )
        return {
            "items": [
                {
                    "handle": row["handle_normalized"],
                    "reservation_scope": row["reservation_scope"],
                    "category": row["category"],
                    "reason": row["reason"],
                    "is_system_locked": bool(row["is_system_locked"]),
                    "created_at": _iso(row["created_at"]),
                }
                for row in page
            ],
            "page_info": {"limit": limit, "has_next_page": has_next, "next_cursor": next_cursor},
        }

    async def create_handle(
        self,
        *,
        user_id: UUID,
        handle: str,
        reservation_scope: str,
        category: str,
        reason: str,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        normalized = normalize_handle(handle)
        if normalized is None:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                "Enter a lowercase handle without spaces.",
            )
        if reservation_scope not in {"BOTH", "PATH_ONLY", "SUBDOMAIN_ONLY"}:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Request validation failed",
                "Choose a reservation scope.",
            )
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            inserted = await session.execute(
                text(
                    """
                    INSERT INTO system_reserved_handles (
                        handle_normalized, reservation_scope, category, reason,
                        is_system_locked, created_by_user_id
                    ) VALUES (
                        :handle, :scope, :category, :reason, false, :user_id
                    )
                    ON CONFLICT (handle_normalized) DO NOTHING
                    RETURNING handle_normalized, reservation_scope, category, reason,
                              is_system_locked, created_at
                    """
                ),
                {
                    "handle": normalized,
                    "scope": reservation_scope,
                    "category": category,
                    "reason": reason,
                    "user_id": user_id,
                },
            )
            row = inserted.mappings().one_or_none()
            if row is None:
                raise Problem(
                    409,
                    "SLUG_UNAVAILABLE_OR_RESERVED",
                    "Handle already reserved",
                    "That handle is already reserved.",
                )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="PLATFORM_ADMIN",
                actor_type="PLATFORM_ADMIN",
                workspace_id=None,
                action_key="admin.reserved_handle.created",
                target_entity_type="RESERVED_HANDLE",
                target_entity_id=normalized,
                ticket_or_reason_code=ticket_id,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                metadata_json=json.dumps({"schema_version": 1, "reason_code": reason_code}),
            )
        return {
            "handle": row["handle_normalized"],
            "reservation_scope": row["reservation_scope"],
            "category": row["category"],
            "reason": row["reason"],
            "is_system_locked": bool(row["is_system_locked"]),
            "created_at": _iso(row["created_at"]),
        }

    async def delete_handle(
        self,
        *,
        user_id: UUID,
        handle: str,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> None:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        normalized = normalize_handle(handle)
        if normalized is None:
            raise Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That handle was not found.")
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            locked = await session.scalar(
                text(
                    """
                    SELECT is_system_locked
                    FROM system_reserved_handles
                    WHERE handle_normalized = :handle
                    """
                ),
                {"handle": normalized},
            )
            if locked is None:
                raise Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That handle was not found.")
            if locked is True:
                raise Problem(
                    409,
                    "INVALID_STATE_TRANSITION",
                    "Handle is locked",
                    "System-locked handles cannot be deleted.",
                )
            await session.execute(
                text("DELETE FROM system_reserved_handles WHERE handle_normalized = :handle"),
                {"handle": normalized},
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="PLATFORM_ADMIN",
                actor_type="PLATFORM_ADMIN",
                workspace_id=None,
                action_key="admin.reserved_handle.deleted",
                target_entity_type="RESERVED_HANDLE",
                target_entity_id=normalized,
                ticket_or_reason_code=ticket_id,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                metadata_json=json.dumps({"schema_version": 1, "reason_code": reason_code}),
            )

    async def list_templates(self, *, user_id: UUID) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            items = await admin_publish.list_for_admin(session)
        return {"items": items}

    async def create_template(
        self,
        *,
        user_id: UUID,
        slug: str,
        template_kind: str,
        display_name: str,
        description: str,
        persona_category: str,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            created = await admin_publish.create_template(
                session,
                slug=slug,
                template_kind=template_kind,
                display_name=display_name,
                description=description,
                persona_category=persona_category,
            )
            await self._staff_audit(
                session,
                user_id=user_id,
                action_key="admin.template.created",
                target_entity_type="TEMPLATE",
                target_entity_id=str(created["id"]),
                ticket_id=ticket_id,
                reason_code=reason_code,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                workspace_id=None,
            )
        return created

    async def publish_template_version(
        self,
        *,
        user_id: UUID,
        template_id: UUID,
        semver: str,
        source_template_version_id: UUID,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            published = await admin_publish.publish_version(
                session,
                template_id=template_id,
                semver=semver,
                source_template_version_id=source_template_version_id,
                published_by_user_id=user_id,
            )
            await self._staff_audit(
                session,
                user_id=user_id,
                action_key="admin.template.version_published",
                target_entity_type="TEMPLATE",
                target_entity_id=str(template_id),
                ticket_id=ticket_id,
                reason_code=reason_code,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                workspace_id=None,
            )
        return published

    async def update_template_status(
        self,
        *,
        user_id: UUID,
        template_id: UUID,
        status: str,
        expected_version: int,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> dict[str, object]:
        await self._require(user_id, {"PLATFORM_ADMIN"})
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            updated = await admin_publish.update_status(
                session,
                template_id=template_id,
                status=status,
                expected_version=expected_version,
            )
            await self._staff_audit(
                session,
                user_id=user_id,
                action_key="admin.template.status_changed",
                target_entity_type="TEMPLATE",
                target_entity_id=str(template_id),
                ticket_id=ticket_id,
                reason_code=reason_code,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                workspace_id=None,
            )
        return updated

    async def support_diagnostics(
        self,
        *,
        user_id: UUID,
        workspace_id: UUID,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
    ) -> dict[str, object]:
        role = await self._require(user_id, {"PLATFORM_ADMIN", "SUPPORT_ADMIN"})
        async with self._session_factory() as session, session.begin():
            await apply_platform_admin(session, user_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                actor_type=role,
                workspace_id=workspace_id,
                action_key="support.workspace.inspected",
                target_entity_type="WORKSPACE",
                target_entity_id=str(workspace_id),
                ticket_or_reason_code=ticket_id,
                correlation_id=correlation_id,
                ip_prefix=ip_prefix,
                metadata_json=json.dumps({"schema_version": 1, "reason_code": reason_code}),
            )
        async with self._session_factory() as session, session.begin():
            return await read_workspace_diagnostics(
                session, user_id=user_id, workspace_id=workspace_id
            )

    async def _require(self, user_id: UUID, allowed: set[str]) -> str:
        role = await self._platform_role(user_id)
        if role not in allowed:
            permission = (
                "platform:admin" if allowed == {"PLATFORM_ADMIN"} else "platform:support_read"
            )
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "This action requires a platform staff role.",
                meta={"required_permission": permission},
            )
        if role is None:
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "This action requires a platform staff role.",
            )
        return role

    async def _locate(
        self, session: AsyncSession, kind: str, value: str
    ) -> dict[str, UUID | None] | None:
        if kind == "SLUG":
            row = (
                await session.execute(
                    text(
                        """
                        SELECT workspace_id, portfolio_id
                        FROM slug_reservations
                        WHERE slug_normalized = :slug AND status = 'ACTIVE'
                        """
                    ),
                    {"slug": value},
                )
            ).mappings().one_or_none()
            if row is None or not isinstance(row["workspace_id"], UUID):
                return None
            portfolio_id = row["portfolio_id"] if isinstance(row["portfolio_id"], UUID) else None
            return {
                "workspace_id": row["workspace_id"],
                "portfolio_id": portfolio_id,
                "domain_id": None,
            }
        row = (
            await session.execute(
                text(
                    """
                    SELECT id, workspace_id, portfolio_id
                    FROM custom_domains
                    WHERE hostname_normalized = :hostname
                      AND status IN ('ACTIVE', 'DEGRADED')
                    """
                ),
                {"hostname": value},
            )
        ).mappings().one_or_none()
        if row is None or not isinstance(row["workspace_id"], UUID):
            return None
        return {
            "workspace_id": row["workspace_id"],
            "portfolio_id": row["portfolio_id"] if isinstance(row["portfolio_id"], UUID) else None,
            "domain_id": row["id"] if isinstance(row["id"], UUID) else None,
        }

    async def _case(self, session: AsyncSession, case_id: UUID) -> dict[str, object]:
        row = (
            await session.execute(
                text("SELECT * FROM moderation_cases WHERE id = :case_id"),
                {"case_id": case_id},
            )
        ).mappings().one_or_none()
        if row is None:
            raise _missing_case()
        return dict(row)

    async def _staff_audit(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        action_key: str,
        target_entity_type: str,
        target_entity_id: str,
        ticket_id: str,
        reason_code: str,
        correlation_id: UUID,
        ip_prefix: str | None,
        workspace_id: UUID | None,
    ) -> None:
        await self._audit.append(
            session,
            actor_user_id=user_id,
            actor_role="PLATFORM_ADMIN",
            actor_type="PLATFORM_ADMIN",
            workspace_id=workspace_id,
            action_key=action_key,
            target_entity_type=target_entity_type,
            target_entity_id=target_entity_id,
            ticket_or_reason_code=ticket_id,
            correlation_id=correlation_id,
            ip_prefix=ip_prefix,
            metadata_json=json.dumps({"schema_version": 1, "reason_code": reason_code}),
        )

    async def _purge(
        self, dispatch: dict[str, object], *, user_id: UUID, workspace_id: UUID
    ) -> bool:
        keys = dispatch.get("redis_keys")
        if isinstance(keys, list) and keys:
            try:
                await self._redis.delete(*[item for item in keys if isinstance(item, str)])
            except Exception:
                _logger.warning("admin.cache_delete_failed")
        outbox_id = dispatch.get("outbox_id")
        if not isinstance(outbox_id, str):
            return False
        try:
            await self._queue.enqueue(
                "invalidate_edge_caches", outbox_id, str(workspace_id), str(user_id)
            )
        except Exception:
            _logger.warning("admin.enqueue_failed")
            return False
        return True


def _case_summary(row: Any) -> dict[str, object]:
    portfolio_id = row["target_portfolio_id"]
    return {
        "id": str(row["id"]),
        "case_number": int(row["case_number"]),
        "status": row["status"],
        "reason_category": row["reason_category"],
        "source": row["source"],
        "target_workspace_id": str(row["target_workspace_id"]),
        "target_portfolio_id": None if portfolio_id is None else str(portfolio_id),
        "created_at": _iso(row["created_at"]),
        "version": int(row["version"]),
    }


def _case_detail(row: dict[str, object]) -> dict[str, object]:
    body = _case_summary(row)
    body["reporter_notes"] = row.get("reporter_notes")
    body["action_taken"] = row.get("action_taken")
    body["resolution_justification"] = row.get("resolution_justification")
    body["resolved_at"] = _iso(row.get("resolved_at"))
    return body


def _iso(value: object) -> str | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return None


def _missing_case() -> Problem:
    return Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That moderation case was not found.")


def _version_conflict() -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "Reload the case and try again.",
    )


def _invalid_action() -> Problem:
    return Problem(
        409,
        "INVALID_STATE_TRANSITION",
        "Action not allowed",
        "That moderation action does not apply to this case.",
    )
