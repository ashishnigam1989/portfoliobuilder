"""Workspace commands for the tenancy kernel."""

import asyncio
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, cast
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.problems import Problem
from app.core.rls import apply_principal, apply_tenant
from app.core.tokens import sha256_hex, uuid7
from app.modules.audit.application.service import AuditLogWriter
from app.modules.workspace.domain.slug import slug_candidates, workspace_display_name

_logger = structlog.get_logger("workspace")


@dataclass(frozen=True, slots=True)
class CreatedWorkspace:
    id: UUID
    slug: str
    display_name: str


@dataclass(frozen=True, slots=True)
class WorkspaceView:
    id: UUID
    slug: str
    display_name: str
    workspace_kind: str
    status: str
    settings_jsonb: dict[str, object]
    version: int
    role: str
    primary_profile_id: UUID | None


class JobEnqueuer:
    async def enqueue(self, name: str, *args: str) -> None:
        """Overridden by the ARQ adapter in the composition root."""


class ProfileLookup(Protocol):
    async def primary_profile_id(self, session: AsyncSession, workspace_id: UUID) -> UUID | None:
        """Structural stand-in. The profile module supplies the real method."""

    async def create_shell(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        full_name: str,
        career_stage: str | None,
    ) -> UUID: ...


class WorkspaceService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        audit: AuditLogWriter,
        profiles: ProfileLookup,
        queue: JobEnqueuer,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._audit = audit
        self._profiles = profiles
        self._queue = queue

    async def create_personal(
        self,
        session: AsyncSession,
        *,
        owner_user_id: UUID,
        full_name: str,
    ) -> CreatedWorkspace:
        slug = await self._available_slug(session, full_name)
        workspace_id = uuid7()
        display_name = workspace_display_name(full_name)
        await apply_tenant(session, workspace_id, owner_user_id)
        await session.execute(
            text(
                """
                INSERT INTO workspaces (
                    id, slug_normalized, display_name, workspace_kind, owner_user_id,
                    status, settings_jsonb, version
                ) VALUES (
                    :id, :slug, :display_name, 'PERSONAL', :owner, 'ACTIVE',
                    '{"schema_version": 1}'::jsonb, 1
                )
                """
            ),
            {
                "id": workspace_id,
                "slug": slug,
                "display_name": display_name,
                "owner": owner_user_id,
            },
        )
        await session.execute(
            text(
                """
                INSERT INTO workspace_memberships (
                    id, workspace_id, user_id, role, status, version
                ) VALUES (
                    :id, :workspace_id, :user_id, 'WS_OWNER', 'ACTIVE', 1
                )
                """
            ),
            {"id": uuid7(), "workspace_id": workspace_id, "user_id": owner_user_id},
        )
        return CreatedWorkspace(id=workspace_id, slug=slug, display_name=display_name)

    async def list_for_user(self, user_id: UUID) -> list[WorkspaceView]:
        async with self._session_factory() as session, session.begin():
            await apply_principal(session, user_id)
            rows = (
                await session.execute(
                    text(
                        """
                        SELECT w.id, w.slug_normalized, w.display_name, w.workspace_kind,
                               w.status, w.settings_jsonb, w.version, m.role
                        FROM workspaces AS w
                        JOIN workspace_memberships AS m
                          ON m.workspace_id = w.id
                         AND m.user_id = :user_id
                         AND m.status = 'ACTIVE'
                        ORDER BY w.created_at
                        """
                    ),
                    {"user_id": user_id},
                )
            ).mappings()
            views: list[WorkspaceView] = []
            for row in rows:
                await apply_tenant(session, row["id"], user_id)
                profile_id = await self._profiles.primary_profile_id(session, row["id"])
                views.append(_view(cast(Mapping[str, Any], row), profile_id))
            return views

    async def get(self, user_id: UUID, workspace_id: UUID) -> WorkspaceView:
        role = await self.active_role(user_id, workspace_id)
        if role is None:
            raise _missing_workspace()
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            row = await _workspace_row(session, workspace_id, user_id)
            if row is None:
                raise _missing_workspace()
            profile_id = await self._profiles.primary_profile_id(session, workspace_id)
            return _view(row, profile_id)

    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None:
        async with self._session_factory() as session, session.begin():
            await apply_principal(session, user_id)
            role = await session.scalar(
                text(
                    """
                    SELECT role FROM workspace_memberships
                    WHERE workspace_id = :workspace_id
                      AND user_id = :user_id
                      AND status = 'ACTIVE'
                    """
                ),
                {"workspace_id": workspace_id, "user_id": user_id},
            )
            return role if isinstance(role, str) else None

    async def update(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        display_name: str,
        settings_jsonb: dict[str, object],
        version: int,
        correlation_id: UUID,
    ) -> WorkspaceView:
        await self._require_owner(user_id, workspace_id)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            updated = (
                (
                    await session.execute(
                        text(
                            """
                        UPDATE workspaces
                        SET display_name = :display_name,
                            settings_jsonb = CAST(:settings AS jsonb),
                            version = version + 1,
                            updated_at = now()
                        WHERE id = :id AND version = :version
                        RETURNING id, slug_normalized, display_name, workspace_kind, status,
                                  settings_jsonb, version
                        """
                        ),
                        {
                            "id": workspace_id,
                            "display_name": display_name,
                            "settings": json.dumps(settings_jsonb),
                            "version": version,
                        },
                    )
                )
                .mappings()
                .one_or_none()
            )
            if updated is None:
                current = await session.scalar(
                    text("SELECT version FROM workspaces WHERE id = :id"),
                    {"id": workspace_id},
                )
                if current is None:
                    raise _missing_workspace()
                raise Problem(
                    409,
                    "CONCURRENCY_VERSION_MISMATCH",
                    "Version conflict",
                    "Reload the workspace and try again.",
                    meta={"current_version": current},
                )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="workspace.updated",
                target_entity_type="WORKSPACE",
                target_entity_id=str(workspace_id),
                correlation_id=correlation_id,
            )
            profile_id = await self._profiles.primary_profile_id(session, workspace_id)
            return _view({**updated, "role": "WS_OWNER"}, profile_id)

    async def deny_invitation(self, user_id: UUID, workspace_id: UUID) -> None:
        """OQ-WS-04 stays Open. No invitation row is written."""

        await self._require_owner(user_id, workspace_id)
        if not self._settings.collaborator_invites_enabled:
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Invitations are not enabled",
                "Workspace invitations are not enabled.",
                meta={
                    "required_permission": "workspace:manage_members",
                    "open_question": "OQ-WS-04",
                },
            )
        raise Problem(
            403,
            "INSUFFICIENT_ROLE_PERMISSION",
            "Invitations are not enabled",
            "Workspace invitations are not enabled.",
            meta={"required_permission": "workspace:manage_members", "open_question": "OQ-WS-04"},
        )

    async def request_export(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._require_owner(user_id, workspace_id)
        job_id = uuid7()
        expires_at = datetime.now(UTC) + timedelta(hours=72)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            await session.execute(
                text(
                    """
                    INSERT INTO workspace_export_jobs (
                        id, workspace_id, requested_by_user_id, status, expires_at
                    ) VALUES (
                        :id, :workspace_id, :user_id, 'QUEUED', :expires_at
                    )
                    """
                ),
                {
                    "id": job_id,
                    "workspace_id": workspace_id,
                    "user_id": user_id,
                    "expires_at": expires_at,
                },
            )
            created_at = await session.scalar(
                text("SELECT created_at FROM workspace_export_jobs WHERE id = :id"),
                {"id": job_id},
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="workspace.export.requested",
                target_entity_type="WORKSPACE_EXPORT",
                target_entity_id=str(job_id),
                correlation_id=correlation_id,
            )
        try:
            await self._queue.enqueue(
                "generate_workspace_export",
                str(workspace_id),
                str(user_id),
                str(job_id),
            )
        except Exception:
            _logger.info("workspace.export_enqueue_failed", job_id=str(job_id))
        return {
            "export_job_id": job_id,
            "workspace_id": workspace_id,
            "status": "QUEUED",
            "created_at": created_at,
            "expires_at": expires_at,
        }

    async def run_export(self, workspace_id: UUID, user_id: UUID, job_id: UUID) -> None:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            profile_id = await self._profiles.primary_profile_id(session, workspace_id)
            full_name = await session.scalar(
                text(
                    """
                    SELECT full_name FROM professional_profiles
                    WHERE workspace_id = :workspace_id AND is_primary = true
                    """
                ),
                {"workspace_id": workspace_id},
            )
            body = json.dumps(
                {
                    "schema_version": 1,
                    "workspace_id": str(workspace_id),
                    "primary_profile_id": None if profile_id is None else str(profile_id),
                    "full_name": full_name,
                }
            ).encode()
            directory = Path(self._settings.export_storage_dir) / str(workspace_id)
            await asyncio.to_thread(directory.mkdir, parents=True, exist_ok=True)
            path = directory / f"{job_id}.json"
            await asyncio.to_thread(path.write_bytes, body)
            await session.execute(
                text(
                    """
                    UPDATE workspace_export_jobs
                    SET status = 'READY',
                        private_s3_key = :key,
                        file_size_bytes = :size,
                        checksum_sha256 = :checksum,
                        completed_at = now()
                    WHERE id = :id AND workspace_id = :workspace_id
                    """
                ),
                {
                    "id": job_id,
                    "workspace_id": workspace_id,
                    "key": str(path),
                    "size": len(body),
                    "checksum": sha256_hex(body.decode()),
                },
            )

    async def read_export(self, user_id: UUID, workspace_id: UUID, job_id: UUID) -> bytes:
        await self._require_owner(user_id, workspace_id)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            row = (
                (
                    await session.execute(
                        text(
                            """
                        SELECT status, private_s3_key
                        FROM workspace_export_jobs
                        WHERE id = :id AND workspace_id = :workspace_id
                        """
                        ),
                        {"id": job_id, "workspace_id": workspace_id},
                    )
                )
                .mappings()
                .one_or_none()
            )
        if row is None:
            raise Problem(404, "RESOURCE_NOT_FOUND", "Not found", "Export was not found.")
        if row["status"] != "READY" or not row["private_s3_key"]:
            raise Problem(
                409,
                "INVALID_STATE_TRANSITION",
                "Export is not ready",
                "The export is not ready to download.",
            )
        export_path = Path(str(row["private_s3_key"]))
        return await asyncio.to_thread(export_path.read_bytes)

    async def request_deletion(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        confirmation_slug: str,
        reason: str,
        correlation_id: UUID,
    ) -> dict[str, object]:
        view = await self.get(user_id, workspace_id)
        if view.role != "WS_OWNER":
            raise _not_owner()
        if confirmation_slug != view.slug:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Confirmation did not match",
                "Type the workspace slug to confirm deletion.",
            )
        now = datetime.now(UTC)
        scheduled = now + timedelta(days=self._settings.erasure_grace_days)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            await session.execute(
                text(
                    """
                    UPDATE workspaces
                    SET status = 'PENDING_DELETION',
                        deletion_requested_at = :now,
                        version = version + 1,
                        updated_at = :now
                    WHERE id = :id AND status = 'ACTIVE'
                    """
                ),
                {"id": workspace_id, "now": now},
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="workspace.deletion.initiated",
                target_entity_type="WORKSPACE",
                target_entity_id=str(workspace_id),
                correlation_id=correlation_id,
                metadata_json=json.dumps({"schema_version": 1, "reason": reason}),
            )
        return {
            "status": "PENDING_DELETION",
            "public_urls_unpublished": True,
            "deletion_requested_at": now,
            "scheduled_permanent_purge_at": scheduled,
        }

    async def cancel_deletion(
        self, user_id: UUID, workspace_id: UUID, correlation_id: UUID
    ) -> dict[str, str]:
        await self._require_owner(user_id, workspace_id)
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            updated = await session.execute(
                text(
                    """
                    UPDATE workspaces
                    SET status = 'ACTIVE',
                        deletion_requested_at = NULL,
                        version = version + 1,
                        updated_at = now()
                    WHERE id = :id AND status = 'PENDING_DELETION'
                    """
                ),
                {"id": workspace_id},
            )
            if not isinstance(updated, CursorResult) or updated.rowcount != 1:
                raise Problem(
                    409,
                    "INVALID_STATE_TRANSITION",
                    "Nothing to cancel",
                    "This workspace is not pending deletion.",
                )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="workspace.deletion.cancelled",
                target_entity_type="WORKSPACE",
                target_entity_id=str(workspace_id),
                correlation_id=correlation_id,
            )
        return {"status": "ACTIVE"}

    async def create_additional(self, user_id: UUID, full_name: str) -> None:
        """OQ-WS-02 stays Open. The default flag does not create a row."""

        if not self._settings.additional_personal_workspaces_enabled:
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Additional workspaces are not enabled",
                "Additional personal workspaces are not enabled.",
                meta={
                    "required_permission": "workspace:create_additional",
                    "open_question": "OQ-WS-02",
                },
            )
        async with self._session_factory() as session, session.begin():
            created = await self.create_personal(
                session, owner_user_id=user_id, full_name=full_name
            )
            await self._profiles.create_shell(
                session,
                workspace_id=created.id,
                full_name=full_name,
                career_stage=None,
            )

    async def _require_owner(self, user_id: UUID, workspace_id: UUID) -> None:
        role = await self.active_role(user_id, workspace_id)
        if role is None:
            raise _missing_workspace()
        if role != "WS_OWNER":
            raise _not_owner()

    async def _available_slug(self, session: AsyncSession, full_name: str) -> str:
        for candidate in slug_candidates(full_name):
            taken = await session.scalar(
                text("SELECT app_workspace_slug_exists(:slug)"),
                {"slug": candidate},
            )
            if not taken:
                return candidate
        raise Problem(
            409, "INVALID_STATE_TRANSITION", "Slug unavailable", "Choose a different name."
        )


def _missing_workspace() -> Problem:
    return Problem(404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found.")


def _not_owner() -> Problem:
    return Problem(
        403,
        "INSUFFICIENT_ROLE_PERMISSION",
        "Permission denied",
        "This action requires the workspace owner.",
        meta={"required_permission": "workspace:manage_settings"},
    )


async def _workspace_row(
    session: AsyncSession, workspace_id: UUID, user_id: UUID
) -> dict[str, object] | None:
    row = (
        (
            await session.execute(
                text(
                    """
                SELECT w.id, w.slug_normalized, w.display_name, w.workspace_kind, w.status,
                       w.settings_jsonb, w.version, m.role
                FROM workspaces AS w
                JOIN workspace_memberships AS m
                  ON m.workspace_id = w.id AND m.user_id = :user_id AND m.status = 'ACTIVE'
                WHERE w.id = :workspace_id
                """
                ),
                {"workspace_id": workspace_id, "user_id": user_id},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    return dict(row)


def _view(row: Mapping[str, Any], profile_id: UUID | None) -> WorkspaceView:
    settings = row["settings_jsonb"]
    if isinstance(settings, str):
        settings = json.loads(settings)
    workspace_id = row["id"]
    if not isinstance(workspace_id, UUID):
        raise TypeError("workspace id")
    version = row["version"]
    return WorkspaceView(
        id=workspace_id,
        slug=str(row["slug_normalized"]),
        display_name=str(row["display_name"]),
        workspace_kind=str(row["workspace_kind"]),
        status=str(row["status"]),
        settings_jsonb=settings if isinstance(settings, dict) else {"schema_version": 1},
        version=version if isinstance(version, int) else int(version),
        role=str(row["role"]),
        primary_profile_id=profile_id,
    )


async def purge_due_workspaces(
    session_factory: async_sessionmaker[AsyncSession], cutoff: datetime
) -> int:
    async with session_factory() as session, session.begin():
        value = await session.scalar(
            text("SELECT app_purge_due_workspaces(:cutoff)"),
            {"cutoff": cutoff},
        )
    return int(value or 0)
