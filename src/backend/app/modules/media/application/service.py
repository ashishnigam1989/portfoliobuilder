"""Workspace media intents, quarantine, and private download URLs."""

import hashlib
import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.problems import Problem
from app.core.rls import apply_tenant
from app.core.tokens import secrets_match, uuid7
from app.modules.media.domain.magic import inspect_bytes

_logger = structlog.get_logger("media")
_IMAGE_PURPOSES = frozenset(
    {"AVATAR", "PROJECT_VISUAL", "CERT_BADGE", "OG_IMAGE", "TESTIMONIAL_AVATAR"}
)
_DOC_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_IMAGE_MIMES = frozenset({"image/jpeg", "image/png", "image/webp"})
_DOC_MIMES = frozenset({"application/pdf", _DOC_MIME})
_MAX_BYTES = 20 * 1024 * 1024


class RoleLookup(Protocol):
    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None: ...


class EntitlementLookup(Protocol):
    async def check(self, capability_key: str, used: int = 0) -> bool: ...


class JobQueue(Protocol):
    async def enqueue(self, name: str, *args: str) -> None: ...


class MediaService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        roles: RoleLookup,
        entitlements: EntitlementLookup,
        queue: JobQueue,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._roles = roles
        self._entitlements = entitlements
        self._queue = queue

    async def create_intent(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        purpose: str,
        original_filename: str,
        declared_mime_type: str,
        size_bytes: int,
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        if not _mime_allowed(purpose, declared_mime_type):
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "That file type is not allowed for this purpose.",
            )
        if not 1 <= size_bytes <= _MAX_BYTES:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "File size must be between 1 byte and 20 MiB.",
            )
        filename = _safe_filename(original_filename)
        async with self._tenant(user_id, workspace_id) as session:
            used = await session.scalar(
                text(
                    """
                    SELECT COALESCE(SUM(size_bytes), 0) FROM media_assets
                    WHERE workspace_id = :workspace_id AND status <> 'DELETED'
                    """
                ),
                {"workspace_id": workspace_id},
            )
            allowed = await self._entitlements.check(
                "MEDIA_STORAGE_BYTES", _as_int(used) + size_bytes
            )
            if not allowed:
                raise Problem(
                    403,
                    "INSUFFICIENT_ROLE_PERMISSION",
                    "Storage limit reached",
                    "This workspace cannot store that file.",
                    meta={
                        "required_permission": "media:write",
                        "capability_key": "MEDIA_STORAGE_BYTES",
                    },
                )
            media_id = uuid7()
            key = f"workspaces/{workspace_id}/media/{media_id}/object"
            await session.execute(
                text(
                    """
                    INSERT INTO media_assets (
                        id, workspace_id, uploaded_by_user_id, purpose, original_filename,
                        declared_mime_type, size_bytes, private_s3_key, status, version
                    ) VALUES (
                        :id, :workspace_id, :user_id, :purpose, :filename,
                        :mime, :size_bytes, :storage_key, 'PENDING_UPLOAD', 1
                    )
                    """
                ),
                {
                    "id": media_id,
                    "workspace_id": workspace_id,
                    "user_id": user_id,
                    "purpose": purpose,
                    "filename": filename,
                    "mime": declared_mime_type,
                    "size_bytes": size_bytes,
                    "storage_key": key,
                },
            )
        expires_at = datetime.now(UTC) + timedelta(minutes=5)
        return {
            "media_id": str(media_id),
            "status": "PENDING_UPLOAD",
            "upload_method": "PUT",
            "presigned_upload_url": (
                f"/api/v1/workspaces/{workspace_id}/media/{media_id}/local-bytes"
            ),
            "required_headers": {
                "Content-Type": declared_mime_type,
                "Content-Length": str(size_bytes),
            },
            "expires_at": _iso(expires_at),
        }

    async def write_local(
        self,
        user_id: UUID,
        workspace_id: UUID,
        media_id: UUID,
        *,
        payload: bytes,
        content_type: str,
    ) -> None:
        await self._owner(user_id, workspace_id, write=True)
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None or row["status"] != "PENDING_UPLOAD":
                raise _missing()
            mime = content_type.split(";", 1)[0].strip()
            if mime != row["declared_mime_type"] or len(payload) != _as_int(row["size_bytes"]):
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "The upload does not match the reserved type and size.",
                )
            self._write_file(str(row["private_s3_key"]), payload)

    async def complete(
        self, user_id: UUID, workspace_id: UUID, media_id: UUID
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None:
                raise _missing()
            if row["status"] != "PENDING_UPLOAD":
                raise Problem(
                    409,
                    "VALIDATION_ERROR",
                    "Upload is not pending",
                    "This upload was already completed.",
                )
            if not self._path(str(row["private_s3_key"])).is_file():
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Upload the file before completing it.",
                )
            await session.execute(
                text(
                    """
                    UPDATE media_assets
                    SET status = 'VALIDATING', version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": media_id},
            )
        await self._enqueue(
            "validate_and_finalize_media", str(workspace_id), str(media_id), str(user_id)
        )
        return {"media_id": str(media_id), "status": "VALIDATING"}

    async def finalize(self, workspace_id: UUID, media_id: UUID, user_id: UUID) -> None:
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None or row["status"] != "VALIDATING":
                return
            path = self._path(str(row["private_s3_key"]))
            if not path.is_file():
                await self._store_verdict(
                    session,
                    workspace_id,
                    media_id,
                    status="QUARANTINED",
                    reason="MISSING_OBJECT",
                    verified=None,
                    digest=None,
                    width=None,
                    height=None,
                )
                return
            payload = path.read_bytes()
            verdict = inspect_bytes(str(row["declared_mime_type"]), payload)
            if verdict.ok:
                await self._store_verdict(
                    session,
                    workspace_id,
                    media_id,
                    status="READY_PRIVATE",
                    reason=None,
                    verified=verdict.verified_mime,
                    digest=hashlib.sha256(payload).hexdigest(),
                    width=verdict.width,
                    height=verdict.height,
                )
                return
            await self._store_verdict(
                session,
                workspace_id,
                media_id,
                status="QUARANTINED",
                reason=verdict.reason,
                verified=None,
                digest=None,
                width=verdict.width,
                height=verdict.height,
            )

    async def list_assets(
        self, user_id: UUID, workspace_id: UUID, *, limit: int
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        bounded = min(max(limit, 1), 100)
        async with self._tenant(user_id, workspace_id) as session:
            rows = await session.execute(
                text(
                    """
                    SELECT * FROM media_assets
                    WHERE workspace_id = :workspace_id AND status <> 'DELETED'
                    ORDER BY created_at DESC, id DESC
                    LIMIT :limit
                    """
                ),
                {"workspace_id": workspace_id, "limit": bounded + 1},
            )
            items = [_view(row) for row in rows.mappings()]
        has_next = len(items) > bounded
        return {
            "items": items[:bounded],
            "page_info": {"limit": bounded, "has_next_page": has_next, "next_cursor": None},
        }

    async def get_asset(
        self, user_id: UUID, workspace_id: UUID, media_id: UUID
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None or row["status"] == "DELETED":
                raise _missing()
            return {key: value for key, value in row.items() if key != "private_s3_key"}

    async def download_url(
        self, user_id: UUID, workspace_id: UUID, media_id: UUID
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None or row["status"] == "DELETED":
                raise _missing()
            if row["status"] != "READY_PRIVATE":
                raise Problem(
                    409,
                    "MEDIA_NOT_READY",
                    "Media is not ready",
                    "This asset is not available for download.",
                )
        expires = int((datetime.now(UTC) + timedelta(seconds=60)).timestamp())
        signature = self._sign(media_id, expires)
        return {
            "download_url": (
                f"/api/v1/workspaces/{workspace_id}/media/{media_id}/content"
                f"?exp={expires}&sig={signature}"
            ),
            "expires_at": _iso(datetime.fromtimestamp(expires, UTC)),
        }

    async def read_signed(
        self, workspace_id: UUID, media_id: UUID, expires: int, signature: str
    ) -> tuple[bytes, str]:
        if expires < int(datetime.now(UTC).timestamp()) or not self._signature_ok(
            media_id, expires, signature
        ):
            raise _missing()
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, media_id)
            row = await self._row(session, workspace_id, media_id)
        if row is None or row["status"] != "READY_PRIVATE":
            raise _missing()
        path = self._path(str(row["private_s3_key"]))
        if not path.is_file():
            raise _missing()
        mime = row.get("verified_mime_type") or row["declared_mime_type"]
        return path.read_bytes(), str(mime)

    async def delete_asset(self, user_id: UUID, workspace_id: UUID, media_id: UUID) -> None:
        await self._owner(user_id, workspace_id, write=True)
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None or row["status"] == "DELETED":
                raise _missing()
            pinned = await session.scalar(
                text(
                    """
                    SELECT 1 FROM published_media_pins
                    WHERE workspace_id = :workspace_id AND media_asset_id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": media_id},
            )
            if pinned is not None:
                raise Problem(
                    409,
                    "VALIDATION_ERROR",
                    "Media is pinned",
                    "This asset is pinned to a published snapshot.",
                )
            await session.execute(
                text(
                    """
                    UPDATE media_assets
                    SET status = 'DELETED', deleted_at = now(),
                        version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": media_id},
            )
        await self._enqueue("purge_deleted_media", str(workspace_id), str(media_id), str(user_id))

    async def purge(self, workspace_id: UUID, media_id: UUID, user_id: UUID) -> None:
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._row(session, workspace_id, media_id)
            if row is None or row["status"] != "DELETED":
                return
            path = self._path(str(row["private_s3_key"]))
            if path.is_file():
                path.unlink()

    async def require_asset(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        media_id: UUID,
        purpose: str,
    ) -> None:
        result = await session.execute(
            text(
                """
                SELECT purpose, status FROM media_assets
                WHERE workspace_id = :workspace_id AND id = :id
                """
            ),
            {"workspace_id": workspace_id, "id": media_id},
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise Problem(
                422,
                "CROSS_WORKSPACE_REFERENCE_INVALID",
                "Invalid reference",
                "That media asset is not in this workspace.",
            )
        if row["status"] != "READY_PRIVATE" or row["purpose"] != purpose:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "Media must be a ready private asset for that purpose.",
            )

    async def pin_publish_assets(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        published_version_id: UUID,
        media_ids: list[UUID],
    ) -> list[dict[str, object]]:
        """Copy ready private bytes to the public snapshot prefix and record pins."""

        pinned: list[dict[str, object]] = []
        seen: set[UUID] = set()
        for media_id in media_ids:
            if media_id in seen:
                continue
            seen.add(media_id)
            result = await session.execute(
                text(
                    """
                    SELECT id, status, sha256_hex, private_s3_key, verified_mime_type,
                           declared_mime_type
                    FROM media_assets
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": media_id},
            )
            row = result.mappings().one_or_none()
            if row is None or row["status"] != "READY_PRIVATE":
                raise Problem(
                    422,
                    "PUBLISH_READINESS_FAILED",
                    "Publish is not ready",
                    "Selected media is not ready to publish.",
                )
            private_key = str(row["private_s3_key"])
            source = self._path(private_key)
            if not source.is_file():
                raise Problem(
                    422,
                    "PUBLISH_READINESS_FAILED",
                    "Publish is not ready",
                    "Selected media is not ready to publish.",
                )
            payload = source.read_bytes()
            digest = row["sha256_hex"] or hashlib.sha256(payload).hexdigest()
            extension = _public_extension(
                str(row["verified_mime_type"] or row["declared_mime_type"])
            )
            public_key = f"snapshots/{workspace_id}/{digest}.{extension}"
            self._write_file(public_key, payload)
            cdn = f"https://media.{self._settings.platform_domain}/{public_key}"
            await session.execute(
                text(
                    """
                    INSERT INTO published_media_pins (
                        id, workspace_id, published_version_id, media_asset_id,
                        public_s3_key, public_cdn_path, content_sha256
                    ) VALUES (
                        :id, :workspace_id, :published_version_id, :media_id,
                        :public_key, :cdn, :digest
                    )
                    """
                ),
                {
                    "id": uuid7(),
                    "workspace_id": workspace_id,
                    "published_version_id": published_version_id,
                    "media_id": media_id,
                    "public_key": public_key,
                    "cdn": cdn,
                    "digest": digest,
                },
            )
            pinned.append(
                {
                    "media_asset_id": str(media_id),
                    "public_s3_key": public_key,
                    "public_cdn_url": cdn,
                    "sha256": str(digest),
                }
            )
        return pinned

    async def _store_verdict(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        media_id: UUID,
        *,
        status: str,
        reason: str | None,
        verified: str | None,
        digest: str | None,
        width: int | None,
        height: int | None,
    ) -> None:
        await session.execute(
            text(
                """
                UPDATE media_assets
                SET status = :status,
                    rejection_reason = :reason,
                    verified_mime_type = :verified,
                    sha256_hex = :digest,
                    width_px = :width,
                    height_px = :height,
                    validated_at = now(),
                    version = version + 1,
                    updated_at = now()
                WHERE workspace_id = :workspace_id AND id = :id
                """
            ),
            {
                "status": status,
                "reason": reason,
                "verified": verified,
                "digest": digest,
                "width": width,
                "height": height,
                "workspace_id": workspace_id,
                "id": media_id,
            },
        )

    async def _owner(self, user_id: UUID, workspace_id: UUID, *, write: bool) -> None:
        role = await self._roles.active_role(user_id, workspace_id)
        if role is None:
            raise Problem(
                404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found."
            )
        if role != "WS_OWNER":
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "You cannot change media in this workspace."
                if write
                else "You cannot read this media.",
                meta={"required_permission": "media:write" if write else "media:read"},
            )

    @asynccontextmanager
    async def _tenant(self, user_id: UUID, workspace_id: UUID) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            yield session

    async def _row(
        self, session: AsyncSession, workspace_id: UUID, media_id: UUID
    ) -> dict[str, object] | None:
        result = await session.execute(
            text(
                """
                SELECT * FROM media_assets
                WHERE workspace_id = :workspace_id AND id = :id
                """
            ),
            {"workspace_id": workspace_id, "id": media_id},
        )
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return _view(row, include_key=True)

    def _write_file(self, key: str, payload: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)

    def _path(self, key: str) -> Path:
        root = Path(self._settings.media_storage_dir).resolve()
        target = (root / key).resolve()
        if not target.is_relative_to(root):
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Storage key is not valid.")
        return target

    def _sign(self, media_id: UUID, expires: int) -> str:
        secret = self._settings.session_secret.encode("utf-8")
        return hmac.new(secret, f"{media_id}.{expires}".encode(), hashlib.sha256).hexdigest()

    def _signature_ok(self, media_id: UUID, expires: int, signature: str) -> bool:
        if not signature:
            return False
        return secrets_match(signature, self._sign(media_id, expires))

    async def _enqueue(self, name: str, *args: str) -> None:
        try:
            await self._queue.enqueue(name, *args)
        except Exception:
            _logger.warning("media.enqueue_failed", job=name)


def _mime_allowed(purpose: str, mime: str) -> bool:
    if purpose in _IMAGE_PURPOSES:
        return mime in _IMAGE_MIMES
    if purpose == "RESUME_IMPORT_DOC":
        return mime in _DOC_MIMES
    return False


def _safe_filename(name: str) -> str:
    cleaned = Path(name.replace("\x00", "")).name.strip()
    if cleaned in {"", ".", ".."}:
        return "upload"
    return cleaned[:255]


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _public_extension(mime: str) -> str:
    return {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}.get(mime, "bin")


def _view(row: Any, *, include_key: bool = False) -> dict[str, object]:
    hidden = {"private_s3_key"} if not include_key else set()
    payload: dict[str, object] = {}
    for key, value in row.items():
        if key in hidden:
            continue
        if isinstance(value, UUID):
            payload[key] = str(value)
        elif isinstance(value, datetime):
            payload[key] = _iso(value)
        else:
            payload[key] = value
    return payload


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int | str):
        return 0
    return int(value)


def _missing() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Not found", "That media asset was not found in this workspace."
    )
