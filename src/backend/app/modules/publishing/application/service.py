"""Publish, slug, and public resolve commands for Mode A and Mode B."""

import hashlib
import hmac
import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID

import structlog
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.problems import Problem
from app.core.redis_keys import cache_key_prefix
from app.core.rls import apply_tenant
from app.core.tokens import secrets_match, uuid7
from app.modules.audit.application.service import AuditLogWriter
from app.modules.publishing.domain.slugs import normalize_slug, slug_format_reason
from app.modules.publishing.domain.snapshot import build_snapshot
from app.modules.publishing.domain.urls import reachable_urls, redirect_url

_logger = structlog.get_logger("publishing")
_CACHE_CONTROL = "public, max-age=0, s-maxage=60, stale-while-revalidate=300"


class RoleLookup(Protocol):
    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None: ...


class EntitlementPort(Protocol):
    async def check(self, capability_key: str, used: int = 0) -> bool: ...


class PermissionCheck(Protocol):
    def __call__(self, role: str | None, permission: str) -> bool: ...


class BundlePort(Protocol):
    async def load_publish_bundle(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]: ...

    async def apply_publish_state(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        portfolio_id: UUID,
        expected_version: int,
        visibility_mode: str,
        active_published_version_id: UUID | None,
        touch_published_at: bool,
    ) -> int: ...


class FactsPort(Protocol):
    async def publication_facts(
        self, session: AsyncSession, workspace_id: UUID
    ) -> dict[str, object]: ...


class MediaPinPort(Protocol):
    async def pin_publish_assets(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        published_version_id: UUID,
        media_ids: list[UUID],
    ) -> list[dict[str, object]]: ...


class JobQueue(Protocol):
    async def enqueue(self, name: str, *args: str) -> None: ...


class PublishingService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        roles: RoleLookup,
        entitlements: EntitlementPort,
        allows: PermissionCheck,
        portfolios: BundlePort,
        profiles: FactsPort,
        media: MediaPinPort,
        audit: AuditLogWriter,
        queue: JobQueue,
        redis_cache: Redis,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._roles = roles
        self._entitlements = entitlements
        self._allows = allows
        self._portfolios = portfolios
        self._profiles = profiles
        self._media = media
        self._audit = audit
        self._queue = queue
        self._redis = redis_cache

    async def check_slug(
        self, user_id: UUID, workspace_id: UUID, raw_slug: str
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "workspace:read")
        normalized = normalize_slug(raw_slug)
        reason = slug_format_reason(normalized)
        if reason is None:
            async with self._tenant(user_id, workspace_id) as session:
                if await self._reserved(session, normalized, path=True, subdomain=True):
                    reason = "RESERVED_SYSTEM_HANDLE"
                elif await self._slug_taken(session, normalized):
                    reason = "ALREADY_CLAIMED_OR_COOLDOWN"
        available = reason is None
        return {
            "requested_slug": raw_slug,
            "normalized_slug": normalized,
            "is_available": available,
            "reason_code": "AVAILABLE" if available else reason,
            "suggested_alternatives": [] if available else _alternatives(normalized),
        }

    async def list_slugs(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "workspace:read")
        async with self._tenant(user_id, workspace_id) as session:
            rows = await self._rows(
                session,
                """
                SELECT * FROM slug_reservations
                WHERE workspace_id = :workspace_id
                ORDER BY created_at DESC, id DESC
                """,
                {"workspace_id": workspace_id},
            )
        return {"items": [_slug_view(row) for row in rows]}

    async def claim_slug(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        raw_slug: str,
        enable_path_mode: bool,
        enable_subdomain_mode: bool,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "domain:manage")
        self._require_mode(enable_path_mode, enable_subdomain_mode)
        normalized = normalize_slug(raw_slug)
        format_reason = slug_format_reason(normalized)
        if format_reason is not None:
            raise _invalid_slug()
        dispatch: dict[str, object] | None = None
        async with self._tenant(user_id, workspace_id) as session:
            await self._require_portfolio(session, workspace_id, portfolio_id)
            if await self._reserved(
                session,
                normalized,
                path=enable_path_mode,
                subdomain=enable_subdomain_mode,
            ):
                raise _reserved_slug()
            current = await self._active_slug(session, workspace_id, portfolio_id)
            if current is not None and str(current["slug_normalized"]) == normalized:
                updated = await self._set_modes(
                    session,
                    workspace_id,
                    _uuid(current["id"]),
                    path=enable_path_mode,
                    subdomain=enable_subdomain_mode,
                    expected_version=_as_int(current["version"]),
                )
                body = _slug_view(updated)
            else:
                await session.execute(
                    text("SELECT publishing_expire_slug_cooldowns(:slug)"),
                    {"slug": normalized},
                )
                if await self._slug_taken(session, normalized):
                    raise _taken_slug()
                if current is not None:
                    cooldown = datetime.now(UTC) + timedelta(days=self._settings.slug_cooldown_days)
                    await session.execute(
                        text(
                            """
                            UPDATE slug_reservations
                            SET status = 'COOLDOWN_REDIRECT',
                                redirect_to_slug = :redirect,
                                cooldown_until = :until,
                                version = version + 1,
                                updated_at = now()
                            WHERE workspace_id = :workspace_id AND id = :id
                            """
                        ),
                        {
                            "redirect": normalized,
                            "until": cooldown,
                            "workspace_id": workspace_id,
                            "id": current["id"],
                        },
                    )
                created_id = uuid7()
                await session.execute(
                    text(
                        """
                        INSERT INTO slug_reservations (
                            id, workspace_id, portfolio_id, slug_normalized,
                            enable_path_mode, enable_subdomain_mode, status
                        ) VALUES (
                            :id, :workspace_id, :portfolio_id, :slug,
                            :path_mode, :subdomain_mode, 'ACTIVE'
                        )
                        """
                    ),
                    {
                        "id": created_id,
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "slug": normalized,
                        "path_mode": enable_path_mode,
                        "subdomain_mode": enable_subdomain_mode,
                    },
                )
                stored = await self._slug_by_id(session, workspace_id, created_id)
                keys = [str(current["slug_normalized"])] if current is not None else []
                keys.append(normalized)
                dispatch = await self._stage_outbox(
                    session,
                    workspace_id,
                    portfolio_id,
                    reason="SLUG_CHANGED",
                    slugs=keys,
                )
                await self._audit.append(
                    session,
                    actor_user_id=user_id,
                    actor_role="WS_OWNER",
                    workspace_id=workspace_id,
                    action_key="slug.renamed" if current is not None else "slug.claimed",
                    target_entity_type="slug_reservation",
                    target_entity_id=str(created_id),
                    correlation_id=correlation_id,
                )
                body = _slug_view(stored)
            body["reachable_urls"] = self._urls_for(body)
        if dispatch is not None:
            await self._dispatch(user_id, workspace_id, dispatch)
        return body

    async def update_slug_modes(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        expected_version: int,
        enable_path_mode: bool,
        enable_subdomain_mode: bool,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "domain:manage")
        self._require_mode(enable_path_mode, enable_subdomain_mode)
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._active_slug(session, workspace_id, portfolio_id)
            if current is None:
                raise _missing_slug()
            if await self._reserved(
                session,
                str(current["slug_normalized"]),
                path=enable_path_mode,
                subdomain=enable_subdomain_mode,
            ):
                raise _reserved_slug()
            updated = await self._set_modes(
                session,
                workspace_id,
                _uuid(current["id"]),
                path=enable_path_mode,
                subdomain=enable_subdomain_mode,
                expected_version=expected_version,
            )
            dispatch = await self._stage_outbox(
                session,
                workspace_id,
                portfolio_id,
                reason="SLUG_MODES_UPDATED",
                slugs=[str(updated["slug_normalized"])],
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="slug.modes_updated",
                target_entity_type="slug_reservation",
                target_entity_id=str(updated["id"]),
                correlation_id=correlation_id,
            )
            body = _slug_view(updated)
            body["reachable_urls"] = self._urls_for(body)
        await self._dispatch(user_id, workspace_id, dispatch)
        return body

    async def release_slug(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        correlation_id: UUID,
    ) -> None:
        await self._allow(user_id, workspace_id, "domain:manage")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._active_slug(session, workspace_id, portfolio_id)
            if current is None:
                return
            cooldown = datetime.now(UTC) + timedelta(days=self._settings.slug_cooldown_days)
            await session.execute(
                text(
                    """
                    UPDATE slug_reservations
                    SET status = 'COOLDOWN_REDIRECT',
                        redirect_to_slug = NULL,
                        cooldown_until = :until,
                        version = version + 1,
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"until": cooldown, "workspace_id": workspace_id, "id": current["id"]},
            )
            dispatch = await self._stage_outbox(
                session,
                workspace_id,
                portfolio_id,
                reason="SLUG_RELEASED",
                slugs=[str(current["slug_normalized"])],
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="slug.released",
                target_entity_type="slug_reservation",
                target_entity_id=str(current["id"]),
                correlation_id=correlation_id,
            )
        await self._dispatch(user_id, workspace_id, dispatch)

    async def publish(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        email_verified: bool,
        expected_version: int,
        release_note: str | None,
        correlation_id: UUID,
    ) -> dict[str, object]:
        self._require_verified(email_verified)
        await self._allow(user_id, workspace_id, "portfolio:publish")
        async with self._tenant(user_id, workspace_id) as session:
            body, dispatch = await self._publish_current(
                session,
                user_id=user_id,
                workspace_id=workspace_id,
                portfolio_id=portfolio_id,
                expected_version=expected_version,
                release_note=release_note,
                correlation_id=correlation_id,
                rollback_source_id=None,
                copied_payload=None,
            )
        await self._dispatch(user_id, workspace_id, dispatch)
        return body

    async def unpublish(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        expected_version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:publish")
        async with self._tenant(user_id, workspace_id) as session:
            bundle = await self._portfolios.load_publish_bundle(
                session, workspace_id, portfolio_id
            )
            portfolio = _mapping(bundle["portfolio"])
            self._reject_suspended(str(portfolio["visibility_mode"]))
            version = await self._portfolios.apply_publish_state(
                session,
                workspace_id=workspace_id,
                portfolio_id=portfolio_id,
                expected_version=expected_version,
                visibility_mode="DRAFT_PRIVATE",
                active_published_version_id=None,
                touch_published_at=False,
            )
            slug = await self._active_slug(session, workspace_id, portfolio_id)
            slugs = [str(slug["slug_normalized"])] if slug is not None else []
            dispatch = await self._stage_outbox(
                session,
                workspace_id,
                portfolio_id,
                reason="PORTFOLIO_UNPUBLISHED",
                slugs=slugs,
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.unpublished",
                target_entity_type="portfolio",
                target_entity_id=str(portfolio_id),
                correlation_id=correlation_id,
            )
        await self._dispatch(user_id, workspace_id, dispatch)
        return {
            "portfolio_id": str(portfolio_id),
            "portfolio_version": version,
            "visibility_mode": "DRAFT_PRIVATE",
        }

    async def list_versions(
        self, user_id: UUID, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        async with self._tenant(user_id, workspace_id) as session:
            await self._require_portfolio(session, workspace_id, portfolio_id)
            rows = await self._rows(
                session,
                """
                SELECT * FROM published_versions
                WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
                ORDER BY version_number DESC, id DESC
                """,
                {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
            )
        return {
            "items": [_version_view(row) for row in rows],
            "page_info": {"limit": 25, "has_next_page": False, "next_cursor": None},
        }

    async def get_version(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        version_number: int,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._version(session, workspace_id, portfolio_id, version_number)
        return _version_view(row, include_snapshot=True)

    async def rollback(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        email_verified: bool,
        expected_version: int,
        source_version_number: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        self._require_verified(email_verified)
        await self._allow(user_id, workspace_id, "portfolio:publish")
        async with self._tenant(user_id, workspace_id) as session:
            source = await self._version(
                session, workspace_id, portfolio_id, source_version_number
            )
            body, dispatch = await self._publish_current(
                session,
                user_id=user_id,
                workspace_id=workspace_id,
                portfolio_id=portfolio_id,
                expected_version=expected_version,
                release_note=None,
                correlation_id=correlation_id,
                rollback_source_id=_uuid(source["id"]),
                copied_payload=_mapping(source["snapshot_payload_jsonb"]),
            )
        await self._dispatch(user_id, workspace_id, dispatch)
        return body

    async def resolve(
        self,
        *,
        mode: str,
        slug: str | None,
        hostname: str | None,
        if_none_match: str | None,
    ) -> tuple[int, dict[str, object] | None, dict[str, str]]:
        async with self._public_read() as session:
            if mode in {"PATH", "SUBDOMAIN"}:
                return await self._resolve_slug(
                    session, mode=mode, raw_slug=slug or "", if_none_match=if_none_match
                )
            if mode == "CUSTOM_DOMAIN":
                return await self._resolve_host(
                    session, hostname=hostname or "", if_none_match=if_none_match
                )
        raise _not_public()

    async def tls_allow(self, hostname: str, presented_key: str) -> dict[str, object]:
        expected = self._settings.internal_service_key
        if not expected or not secrets_match(presented_key, expected):
            raise _tls_denied()
        async with self._session_factory() as session, session.begin():
            allowed = await session.scalar(
                text("SELECT publishing_tls_allowed(:hostname)"),
                {"hostname": hostname},
            )
        if allowed is not True:
            raise _tls_denied()
        return {"hostname": hostname.strip().lower(), "allow_tls": True}

    async def run_cache_invalidation(
        self, workspace_id: UUID, user_id: UUID, outbox_id: UUID
    ) -> None:
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._one(
                session,
                """
                SELECT id, payload_jsonb, status
                FROM publishing_cache_outbox
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": outbox_id},
            )
            if row is None or row["status"] == "DONE":
                return
            payload = _mapping(row["payload_jsonb"])
            keys = payload.get("redis_keys")
            key_list = []
            if isinstance(keys, list):
                key_list = [item for item in keys if isinstance(item, str)]
        if key_list:
            await self._redis.delete(*key_list)
        async with self._tenant(user_id, workspace_id) as session:
            await session.execute(
                text(
                    """
                    UPDATE publishing_cache_outbox
                    SET status = 'DONE', updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": outbox_id},
            )

    async def _publish_current(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        expected_version: int,
        release_note: str | None,
        correlation_id: UUID,
        rollback_source_id: UUID | None,
        copied_payload: Mapping[str, object] | None,
    ) -> tuple[dict[str, object], dict[str, object]]:
        bundle = await self._portfolios.load_publish_bundle(session, workspace_id, portfolio_id)
        portfolio = _mapping(bundle["portfolio"])
        self._reject_suspended(str(portfolio["visibility_mode"]))
        used = await session.scalar(
            text(
                """
                SELECT count(*) FROM portfolios
                WHERE workspace_id = :workspace_id
                  AND visibility_mode = 'PUBLISHED_PUBLIC'
                  AND id <> :portfolio_id
                """
            ),
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )
        allowed = await self._entitlements.check("MAX_PUBLISHED_PORTFOLIOS", used=int(used or 0))
        if not allowed:
            raise Problem(
                403,
                "ENTITLEMENT_LIMIT_REACHED",
                "Publish limit reached",
                "This workspace cannot publish another portfolio.",
                meta={"capability_key": "MAX_PUBLISHED_PORTFOLIOS"},
            )
        slug = await self._active_slug(session, workspace_id, portfolio_id)
        if slug is None or not (slug["enable_path_mode"] or slug["enable_subdomain_mode"]):
            raise _not_ready("Claim a public address before publishing.")
        facts = await self._profiles.publication_facts(session, workspace_id)
        headline = _override_headline(bundle.get("copy_overrides"), facts.get("headline"))
        full_name = facts.get("full_name")
        if not isinstance(full_name, str) or not full_name.strip() or not headline:
            raise _not_ready("Add a name and headline before publishing.")
        next_number = await session.scalar(
            text(
                """
                SELECT COALESCE(MAX(version_number), 0) + 1
                FROM published_versions
                WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
                """
            ),
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )
        version_number = int(next_number or 1)
        published_at = _iso(datetime.now(UTC))
        version_id = uuid7()
        template = _mapping(bundle["template"])
        seo = _mapping(portfolio["seo_settings_jsonb"])
        urls = reachable_urls(
            platform_domain=self._settings.platform_domain,
            slug=str(slug["slug_normalized"]),
            path_enabled=bool(slug["enable_path_mode"]),
            subdomain_enabled=bool(slug["enable_subdomain_mode"]),
            canonical_mode=str(portfolio["canonical_url_mode"]),
        )
        media_ids = _media_ids(facts.get("avatar_media_id"), seo.get("og_image_media_id"))
        pins = await self._media.pin_publish_assets(
            session,
            workspace_id=workspace_id,
            published_version_id=version_id,
            media_ids=media_ids,
        )
        if copied_payload is None:
            slot_schema = template.get("slot_schema")
            supported = None
            if isinstance(slot_schema, Mapping):
                raw_slots = slot_schema.get("supported_slots")
                supported = raw_slots if isinstance(raw_slots, list) else None
            payload = build_snapshot(
                portfolio_id=str(portfolio_id),
                version_number=version_number,
                published_at=published_at,
                template={
                    "template_id": template["template_id"],
                    "template_version_id": str(portfolio["pinned_template_version_id"]),
                    "semver": template["semver"],
                    "renderer_key": template["renderer_key"],
                    "supported_slots": supported,
                },
                theme_tokens=_mapping(portfolio["theme_tokens_jsonb"]),
                seo_settings=seo,
                canonical_url_mode=str(urls["canonical_url_mode"]),
                facts=facts,
                sections=_rows(bundle.get("sections")),
                selections=_rows(bundle.get("item_selections")),
                overrides=_rows(bundle.get("copy_overrides")),
                media_by_id={str(pin["media_asset_id"]): pin for pin in pins},
                suggestion_rows=[],
            )
            encoded = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
            checksum = hashlib.sha256(encoded.encode()).hexdigest()
            template_id = str(template["template_id"])
            template_version_id = str(portfolio["pinned_template_version_id"])
            semver = str(template["semver"])
            renderer = str(template["renderer_key"])
        else:
            payload = dict(copied_payload)
            checksum_row = await session.scalar(
                text(
                    """
                    SELECT content_checksum_sha256 FROM published_versions
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": rollback_source_id},
            )
            checksum = str(checksum_row).strip()
            template_block = _mapping(copied_payload.get("template"))
            template_id = str(template_block["template_id"])
            template_version_id = str(template_block["template_version_id"])
            semver = str(template_block["semver"])
            renderer = str(template_block["renderer_key"])
        await session.execute(
            text(
                """
                INSERT INTO published_versions (
                    id, workspace_id, portfolio_id, version_number, template_id,
                    template_version_id, semver_string, renderer_key,
                    snapshot_schema_version, snapshot_payload_jsonb,
                    content_checksum_sha256, rollback_source_version_id,
                    published_by_user_id, published_at
                ) VALUES (
                    :id, :workspace_id, :portfolio_id, :version_number, :template_id,
                    :template_version_id, :semver, :renderer,
                    1, CAST(:payload AS jsonb),
                    :checksum, :rollback_source,
                    :user_id, :published_at
                )
                """
            ),
            {
                "id": version_id,
                "workspace_id": workspace_id,
                "portfolio_id": portfolio_id,
                "version_number": version_number,
                "template_id": template_id,
                "template_version_id": template_version_id,
                "semver": semver,
                "renderer": renderer,
                "payload": json.dumps(payload),
                "checksum": checksum,
                "rollback_source": rollback_source_id,
                "user_id": user_id,
                "published_at": datetime.now(UTC),
            },
        )
        portfolio_version = await self._portfolios.apply_publish_state(
            session,
            workspace_id=workspace_id,
            portfolio_id=portfolio_id,
            expected_version=expected_version,
            visibility_mode="PUBLISHED_PUBLIC",
            active_published_version_id=version_id,
            touch_published_at=True,
        )
        dispatch = await self._stage_outbox(
            session,
            workspace_id,
            portfolio_id,
            reason="PORTFOLIO_PUBLISHED",
            slugs=[str(slug["slug_normalized"])],
        )
        metadata: dict[str, object] = {"schema_version": 1}
        if release_note:
            metadata["release_note"] = release_note
        await self._audit.append(
            session,
            actor_user_id=user_id,
            actor_role="WS_OWNER",
            workspace_id=workspace_id,
            action_key="portfolio.rolled_back" if rollback_source_id else "portfolio.published",
            target_entity_type="published_version",
            target_entity_id=str(version_id),
            correlation_id=correlation_id,
            metadata_json=json.dumps(metadata),
        )
        body = {
            "published_version": {
                "id": str(version_id),
                "portfolio_id": str(portfolio_id),
                "version_number": version_number,
                "template_id": template_id,
                "template_version_id": template_version_id,
                "semver_string": semver,
                "renderer_key": renderer,
                "content_checksum_sha256": checksum,
                "rollback_source_version_id": None
                if rollback_source_id is None
                else str(rollback_source_id),
                "published_at": published_at,
            },
            "portfolio_version": portfolio_version,
            "visibility_mode": "PUBLISHED_PUBLIC",
            "reachable_urls": {
                "canonical_url": urls["canonical_url"],
                "path_url": urls["path_url"],
                "subdomain_url": urls["subdomain_url"],
                "custom_domain_url": None,
            },
        }
        return body, dispatch

    async def _resolve_slug(
        self,
        session: AsyncSession,
        *,
        mode: str,
        raw_slug: str,
        if_none_match: str | None,
    ) -> tuple[int, dict[str, object] | None, dict[str, str]]:
        normalized = normalize_slug(raw_slug)
        if slug_format_reason(normalized) is not None:
            raise _not_public()
        row = await self._one(
            session,
            """
            SELECT * FROM slug_reservations
            WHERE slug_normalized = :slug AND status IN ('ACTIVE', 'COOLDOWN_REDIRECT')
            """,
            {"slug": normalized},
        )
        if row is None:
            raise _not_public()
        if row["status"] == "COOLDOWN_REDIRECT":
            target = row["redirect_to_slug"]
            if not isinstance(target, str):
                raise _not_public()
            target_row = await self._one(
                session,
                """
                SELECT * FROM slug_reservations
                WHERE slug_normalized = :slug AND status = 'ACTIVE'
                """,
                {"slug": target},
            )
            if target_row is None:
                raise _not_public()
            url = redirect_url(
                platform_domain=self._settings.platform_domain,
                slug=target,
                path_enabled=bool(target_row["enable_path_mode"]),
                subdomain_enabled=bool(target_row["enable_subdomain_mode"]),
                canonical_mode="PATH" if mode == "PATH" else "SUBDOMAIN",
            )
            if url is None:
                raise _not_public()
            return (
                200,
                {
                    "resolution_outcome": "REDIRECT",
                    "http_redirect_status": 308,
                    "redirect_target_url": url,
                },
                {"Cache-Control": "public, max-age=60", "Vary": "Accept-Encoding"},
            )
        if mode == "PATH" and row["enable_path_mode"] is not True:
            raise _not_public()
        if mode == "SUBDOMAIN" and row["enable_subdomain_mode"] is not True:
            raise _not_public()
        if row["portfolio_id"] is None:
            raise _not_public()
        return await self._resolved_version(
            session,
            portfolio_id=_uuid(row["portfolio_id"]),
            slug=normalized,
            hostname=None,
            mode=mode,
            if_none_match=if_none_match,
        )

    async def _resolve_host(
        self,
        session: AsyncSession,
        *,
        hostname: str,
        if_none_match: str | None,
    ) -> tuple[int, dict[str, object] | None, dict[str, str]]:
        host = hostname.strip().lower().rstrip(".")
        row = await self._one(
            session,
            """
            SELECT * FROM custom_domains
            WHERE hostname_normalized = :hostname
            """,
            {"hostname": host},
        )
        if row is None:
            raise _not_public()
        if row["domain_role"] == "APEX_REDIRECT":
            primary = await self._one(
                session,
                """
                SELECT hostname_normalized FROM custom_domains
                WHERE portfolio_id = :portfolio_id
                  AND domain_role = 'PRIMARY_WWW'
                  AND status IN ('ACTIVE', 'DEGRADED')
                """,
                {"portfolio_id": row["portfolio_id"]},
            )
            if primary is None:
                raise _not_public()
            return (
                200,
                {
                    "resolution_outcome": "REDIRECT",
                    "http_redirect_status": 308,
                    "redirect_target_url": f"https://{primary['hostname_normalized']}",
                },
                {"Cache-Control": "public, max-age=60", "Vary": "Accept-Encoding"},
            )
        return await self._resolved_version(
            session,
            portfolio_id=_uuid(row["portfolio_id"]),
            slug=None,
            hostname=host,
            mode="CUSTOM_DOMAIN",
            if_none_match=if_none_match,
        )

    async def _resolved_version(
        self,
        session: AsyncSession,
        *,
        portfolio_id: UUID,
        slug: str | None,
        hostname: str | None,
        mode: str,
        if_none_match: str | None,
    ) -> tuple[int, dict[str, object] | None, dict[str, str]]:
        row = await self._one(
            session,
            """
            SELECT * FROM published_versions
            WHERE portfolio_id = :portfolio_id
            """,
            {"portfolio_id": portfolio_id},
        )
        if row is None:
            raise _not_public()
        checksum = str(row["content_checksum_sha256"]).strip()
        tags = [f"site:{portfolio_id}"]
        if slug:
            tags.append(f"slug:{slug}")
        if hostname:
            tags.append(f"host:{hostname}")
        headers = {
            "ETag": f'"sha256:{checksum}"',
            "Cache-Control": _CACHE_CONTROL,
            "Vary": "Accept-Encoding",
            "X-Cache-Tags": ",".join(tags),
        }
        if _etag_matches(if_none_match, checksum):
            return 304, None, headers
        snapshot = row["snapshot_payload_jsonb"]
        if isinstance(snapshot, str):
            loaded = json.loads(snapshot)
            snapshot = loaded if isinstance(loaded, dict) else {}
        canonical = None
        if isinstance(snapshot, Mapping):
            seo = snapshot.get("seo")
            if isinstance(seo, Mapping) and isinstance(seo.get("canonical_url"), str):
                canonical = seo["canonical_url"]
        if canonical is None and slug:
            urls = reachable_urls(
                platform_domain=self._settings.platform_domain,
                slug=slug,
                path_enabled=mode != "SUBDOMAIN",
                subdomain_enabled=mode != "PATH",
                canonical_mode=mode if mode in {"PATH", "SUBDOMAIN"} else "PATH",
            )
            canonical = urls["canonical_url"]
        if canonical is None and hostname:
            canonical = f"https://{hostname}"
        robots = "index, follow"
        if isinstance(snapshot, Mapping):
            seo = snapshot.get("seo")
            if isinstance(seo, Mapping) and seo.get("robots_index") is False:
                robots = "noindex, nofollow"
        body = {
            "resolution_outcome": "RESOLVED",
            "portfolio_id": str(portfolio_id),
            "published_version_id": str(row["id"]),
            "renderer_key": row["renderer_key"],
            "semver_string": row["semver_string"],
            "canonical_url": canonical,
            "robots_directive": robots,
            "site_beacon_token": _beacon(
                self._settings.session_secret,
                str(portfolio_id),
                str(row["id"]),
                mode,
            ),
            "snapshot": snapshot,
        }
        return 200, body, headers

    async def _stage_outbox(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        reason: str,
        slugs: list[str],
    ) -> dict[str, object]:
        prefix = cache_key_prefix(self._settings.app_env)
        keys = [f"{prefix}pub:idx:{portfolio_id}"]
        tags = [f"site:{portfolio_id}"]
        for slug in slugs:
            keys.append(f"{prefix}pub:slug:{slug}")
            tags.append(f"slug:{slug}")
        outbox_id = uuid7()
        payload = {"schema_version": 1, "cache_tags": tags, "redis_keys": keys, "reason": reason}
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
                "reason": reason,
                "payload": json.dumps(payload),
            },
        )
        return {
            "outbox_id": str(outbox_id),
            "redis_keys": keys,
        }

    async def _dispatch(
        self, user_id: UUID, workspace_id: UUID, dispatch: dict[str, object]
    ) -> None:
        keys = dispatch.get("redis_keys")
        if isinstance(keys, list) and keys:
            try:
                await self._redis.delete(*[item for item in keys if isinstance(item, str)])
            except Exception:
                _logger.warning("publishing.cache_delete_failed")
        outbox_id = str(dispatch["outbox_id"])
        try:
            await self._queue.enqueue(
                "invalidate_edge_caches", outbox_id, str(workspace_id), str(user_id)
            )
        except Exception:
            _logger.warning("publishing.enqueue_failed", outbox_id=outbox_id)
            return
        async with self._tenant(user_id, workspace_id) as session:
            await session.execute(
                text(
                    """
                    UPDATE publishing_cache_outbox
                    SET status = 'ENQUEUED', updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id AND status = 'PENDING'
                    """
                ),
                {"workspace_id": workspace_id, "id": outbox_id},
            )

    def _urls_for(self, slug: Mapping[str, object]) -> dict[str, str | None]:
        urls = reachable_urls(
            platform_domain=self._settings.platform_domain,
            slug=str(slug["slug_normalized"]) if slug.get("status") == "ACTIVE" else None,
            path_enabled=bool(slug.get("enable_path_mode")),
            subdomain_enabled=bool(slug.get("enable_subdomain_mode")),
            canonical_mode="PATH",
        )
        canonical = urls["canonical_url"]
        path_url = urls["path_url"]
        subdomain_url = urls["subdomain_url"]
        return {
            "canonical_url": canonical if isinstance(canonical, str) else None,
            "path_url": path_url if isinstance(path_url, str) else None,
            "subdomain_url": subdomain_url if isinstance(subdomain_url, str) else None,
            "custom_domain_url": None,
        }

    async def _set_modes(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        slug_id: UUID,
        *,
        path: bool,
        subdomain: bool,
        expected_version: int,
    ) -> Mapping[str, object]:
        result = await session.execute(
            text(
                """
                UPDATE slug_reservations
                SET enable_path_mode = :path_mode,
                    enable_subdomain_mode = :subdomain_mode,
                    version = version + 1,
                    updated_at = now()
                WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                RETURNING *
                """
            ),
            {
                "path_mode": path,
                "subdomain_mode": subdomain,
                "workspace_id": workspace_id,
                "id": slug_id,
                "version": expected_version,
            },
        )
        row = result.mappings().one_or_none()
        if row is None:
            raise _conflict()
        return dict(row)

    async def _reserved(
        self, session: AsyncSession, slug: str, *, path: bool, subdomain: bool
    ) -> bool:
        scopes = ["reservation_scope = 'BOTH'"]
        if path:
            scopes.append("reservation_scope = 'PATH_ONLY'")
        if subdomain:
            scopes.append("reservation_scope = 'SUBDOMAIN_ONLY'")
        found = await session.scalar(
            text(
                f"""
                SELECT 1 FROM system_reserved_handles
                WHERE handle_normalized = :slug
                  AND ({" OR ".join(scopes)})
                """
            ),
            {"slug": slug},
        )
        return found is not None

    async def _slug_taken(self, session: AsyncSession, slug: str) -> bool:
        taken = await session.scalar(
            text("SELECT publishing_slug_unavailable(:slug)"),
            {"slug": slug},
        )
        return taken is True

    async def _active_slug(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> Mapping[str, object] | None:
        return await self._one(
            session,
            """
            SELECT * FROM slug_reservations
            WHERE workspace_id = :workspace_id
              AND portfolio_id = :portfolio_id
              AND status = 'ACTIVE'
            ORDER BY created_at DESC
            LIMIT 1
            """,
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )

    async def _slug_by_id(
        self, session: AsyncSession, workspace_id: UUID, slug_id: UUID
    ) -> Mapping[str, object]:
        row = await self._one(
            session,
            "SELECT * FROM slug_reservations WHERE workspace_id = :workspace_id AND id = :id",
            {"workspace_id": workspace_id, "id": slug_id},
        )
        if row is None:
            raise _missing_slug()
        return row

    async def _require_portfolio(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> None:
        found = await session.scalar(
            text("SELECT 1 FROM portfolios WHERE workspace_id = :workspace_id AND id = :id"),
            {"workspace_id": workspace_id, "id": portfolio_id},
        )
        if found is None:
            raise _missing_portfolio()

    async def _version(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        portfolio_id: UUID,
        version_number: int,
    ) -> Mapping[str, object]:
        row = await self._one(
            session,
            """
            SELECT * FROM published_versions
            WHERE workspace_id = :workspace_id
              AND portfolio_id = :portfolio_id
              AND version_number = :version_number
            """,
            {
                "workspace_id": workspace_id,
                "portfolio_id": portfolio_id,
                "version_number": version_number,
            },
        )
        if row is None:
            raise _missing_version()
        return row

    async def _allow(self, user_id: UUID, workspace_id: UUID, permission: str) -> None:
        role = await self._roles.active_role(user_id, workspace_id)
        if role is None:
            raise Problem(
                404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found."
            )
        if not self._allows(role, permission):
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "You cannot change publishing for this workspace.",
                meta={"required_permission": permission},
            )

    def _require_verified(self, email_verified: bool) -> None:
        if not email_verified:
            raise Problem(
                403,
                "AUTH_EMAIL_UNVERIFIED",
                "Email is not verified",
                "Verify your email before publishing.",
            )

    def _reject_suspended(self, visibility: str) -> None:
        if visibility == "SUSPENDED_MODERATION":
            raise Problem(
                403,
                "PORTFOLIO_SUSPENDED_MODERATION",
                "Portfolio suspended",
                "This portfolio cannot be published.",
            )

    def _require_mode(self, path: bool, subdomain: bool) -> None:
        if not path and not subdomain:
            raise _not_ready("Turn on a path or subdomain address before publishing.")

    @asynccontextmanager
    async def _tenant(
        self, user_id: UUID, workspace_id: UUID
    ) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            yield session

    @asynccontextmanager
    async def _public_read(self) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            await session.execute(
                text(
                    "SELECT set_config('app.rls_mode', 'PUBLIC_RESOLVER', true), "
                    "set_config('app.current_workspace_id', '', true), "
                    "set_config('app.current_user_id', '', true)"
                )
            )
            yield session

    async def _rows(
        self, session: AsyncSession, sql: str, params: dict[str, object]
    ) -> list[Mapping[str, object]]:
        result = await session.execute(text(sql), params)
        return [dict(row) for row in result.mappings().all()]

    async def _one(
        self, session: AsyncSession, sql: str, params: dict[str, object]
    ) -> dict[str, object] | None:
        result = await session.execute(text(sql), params)
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return dict(row)


def _override_headline(overrides: object, fallback: object) -> str:
    rows = overrides if isinstance(overrides, list) else []
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        if row.get("target_entity_type") != "PROFILE" or row.get("field_key") != "headline":
            continue
        if row.get("target_entity_id") not in {None, ""}:
            continue
        payload = row.get("override_payload")
        plain = payload.get("plain_text") if isinstance(payload, Mapping) else None
        if isinstance(plain, str) and plain.strip():
            return plain.strip()
    if isinstance(fallback, str) and fallback.strip():
        return fallback.strip()
    return ""


def _media_ids(avatar: object, og_image: object) -> list[UUID]:
    found: list[UUID] = []
    for value in (avatar, og_image):
        if isinstance(value, UUID):
            found.append(value)
        elif isinstance(value, str) and value:
            try:
                found.append(UUID(value))
            except ValueError:
                continue
    return found


def _rows(value: object) -> list[Mapping[str, object]]:
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, Mapping)]


def _mapping(value: object) -> dict[str, object]:
    if isinstance(value, Mapping):
        return dict(value)
    return {}


def _slug_view(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "id": str(row["id"]),
        "portfolio_id": None if row["portfolio_id"] is None else str(row["portfolio_id"]),
        "slug_normalized": row["slug_normalized"],
        "enable_path_mode": row["enable_path_mode"],
        "enable_subdomain_mode": row["enable_subdomain_mode"],
        "status": row["status"],
        "redirect_to_slug": row["redirect_to_slug"],
        "cooldown_until": _optional_iso(row["cooldown_until"]),
        "version": row["version"],
    }


def _version_view(
    row: Mapping[str, object], *, include_snapshot: bool = False
) -> dict[str, object]:
    body = {
        "id": str(row["id"]),
        "portfolio_id": str(row["portfolio_id"]),
        "version_number": row["version_number"],
        "template_id": str(row["template_id"]),
        "template_version_id": str(row["template_version_id"]),
        "semver_string": row["semver_string"],
        "renderer_key": row["renderer_key"],
        "content_checksum_sha256": str(row["content_checksum_sha256"]).strip(),
        "rollback_source_version_id": None
        if row["rollback_source_version_id"] is None
        else str(row["rollback_source_version_id"]),
        "published_at": _optional_iso(row["published_at"]),
    }
    if include_snapshot:
        body["snapshot"] = row["snapshot_payload_jsonb"]
    return body


def _beacon(secret: str, portfolio_id: str, version_id: str, mode: str) -> str:
    exp = int(datetime.now(UTC).timestamp()) + 3600
    payload = f"v1.{portfolio_id}.{version_id}.{mode}.{exp}"
    key = (secret or "local-beacon").encode("utf-8")
    signature = hmac.new(key, payload.encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return f"{payload}.{signature}"


def _etag_matches(header: str | None, checksum: str) -> bool:
    if not header:
        return False
    token = header.strip()
    if token.startswith("W/"):
        token = token[2:].strip()
    token = token.strip('"')
    return token in {checksum, f"sha256:{checksum}"}


def _alternatives(slug: str) -> list[str]:
    found: list[str] = []
    for suffix in ("-profile", "-studio-portfolio"):
        candidate = f"{slug}{suffix}"[:40].strip("-")
        if slug_format_reason(candidate) is None:
            found.append(candidate)
    return found


def _optional_iso(value: object) -> object:
    if isinstance(value, datetime):
        return _iso(value)
    return value


def _iso(value: datetime | object) -> str:
    if not isinstance(value, datetime):
        return ""
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _uuid(value: object) -> UUID:
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def _as_int(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return int(str(value))


def _invalid_slug() -> Problem:
    return Problem(
        422,
        "VALIDATION_ERROR",
        "Validation failed",
        "Use lowercase letters, digits, and single hyphens, between 3 and 40 characters.",
    )


def _reserved_slug() -> Problem:
    return Problem(
        409,
        "SLUG_UNAVAILABLE_OR_RESERVED",
        "Address reserved",
        "This address is reserved.",
    )


def _taken_slug() -> Problem:
    return Problem(
        409,
        "SLUG_UNAVAILABLE_OR_RESERVED",
        "Address unavailable",
        "That address is not available.",
    )


def _not_ready(detail: str) -> Problem:
    return Problem(422, "PUBLISH_READINESS_FAILED", "Publish is not ready", detail)


def _not_public() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Not found", "This page is not available."
    )


def _tls_denied() -> Problem:
    return Problem(403, "FORBIDDEN", "Forbidden", "TLS is not allowed for this host.")


def _missing_slug() -> Problem:
    return Problem(404, "RESOURCE_NOT_FOUND", "Not found", "This portfolio has no public address.")


def _missing_portfolio() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Not found", "That portfolio was not found in this workspace."
    )


def _missing_version() -> Problem:
    return Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That published version was not found.")


def _conflict() -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "Reload this draft and try again.",
    )
