"""Draft portfolio commands. Publishing stays in M4."""

import json
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any, Protocol
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.problems import Problem
from app.core.rls import apply_tenant
from app.core.tokens import uuid7
from app.modules.audit.application.service import AuditLogWriter
from app.modules.portfolio.domain.switching import may_create_portfolio, plan_template_switch
from app.modules.profile.application.commands import ProfileService

_DEFAULT_SEO = {
    "schema_version": 1,
    "meta_title": None,
    "meta_description": None,
    "og_image_media_id": None,
    "robots_index": True,
    "include_person_json_ld": True,
}


class RoleLookup(Protocol):
    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None: ...


class EntitlementPort(Protocol):
    async def check(self, capability_key: str, used: int = 0) -> bool: ...


class MediaGate(Protocol):
    async def require_asset(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        media_id: UUID,
        purpose: str,
    ) -> None: ...


class PermissionCheck(Protocol):
    def __call__(self, role: str | None, permission: str) -> bool: ...


class RichTextSanitizer(Protocol):
    def __call__(self, value: object, *, max_bytes: int, max_chars: int) -> dict[str, object]: ...


class ThemeTokensPort(Protocol):
    def validate(
        self, payload: dict[str, object], schema: dict[str, object]
    ) -> dict[str, object]: ...

    def merge(
        self,
        current: dict[str, object],
        defaults: dict[str, object],
        schema: dict[str, object],
        *,
        preserve: bool,
    ) -> dict[str, object]: ...


class PortfolioService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        roles: RoleLookup,
        entitlements: EntitlementPort,
        profiles: ProfileService,
        media: MediaGate,
        audit: AuditLogWriter,
        allows: PermissionCheck,
        rich_text: RichTextSanitizer,
        themes: ThemeTokensPort,
    ) -> None:
        self._session_factory = session_factory
        self._roles = roles
        self._entitlements = entitlements
        self._profiles = profiles
        self._media = media
        self._audit = audit
        self._allows = allows
        self._rich_text = rich_text
        self._themes = themes

    async def list_portfolios(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        async with self._tenant(user_id, workspace_id) as session:
            rows = await self._rows(
                session,
                """
                SELECT portfolios.*, templates.slug AS template_slug,
                       templates.display_name AS template_display_name,
                       versions.semver, versions.renderer_key
                FROM portfolios
                JOIN templates ON templates.id = portfolios.template_id
                JOIN template_versions AS versions
                  ON versions.id = portfolios.pinned_template_version_id
                WHERE portfolios.workspace_id = :workspace_id
                ORDER BY portfolios.updated_at DESC, portfolios.id DESC
                """,
                {"workspace_id": workspace_id},
            )
        return {"items": [_summary(row) for row in rows]}

    async def create(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        title: str,
        template_version_id: UUID,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        async with self._tenant(user_id, workspace_id) as session:
            used = await session.scalar(
                text("SELECT count(*) FROM portfolios WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            allowed = await self._entitlements.check("MAX_PORTFOLIOS", used=int(used or 0))
            if not may_create_portfolio(allowed):
                raise Problem(
                    403,
                    "ENTITLEMENT_LIMIT_REACHED",
                    "Portfolio limit reached",
                    "This workspace cannot add another portfolio.",
                    meta={"capability_key": "MAX_PORTFOLIOS"},
                )
            template = await self._template_version(session, template_version_id)
            if template["template_kind"] != "PORTFOLIO":
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Choose a portfolio template. Resume layouts are a later milestone.",
                )
            sources = await self._profiles.slot_items(session, workspace_id)
            profile = _dict(sources["profile"])
            portfolio_id = uuid7()
            tokens = template["default_tokens_jsonb"]
            await session.execute(
                text(
                    """
                    INSERT INTO portfolios (
                        id, workspace_id, profile_id, title, template_id,
                        pinned_template_version_id, theme_tokens_jsonb, seo_settings_jsonb
                    ) VALUES (
                        :id, :workspace_id, :profile_id, :title, :template_id,
                        :version_id, CAST(:tokens AS jsonb), CAST(:seo AS jsonb)
                    )
                    """
                ),
                {
                    "id": portfolio_id,
                    "workspace_id": workspace_id,
                    "profile_id": profile["id"],
                    "title": title,
                    "template_id": template["template_id"],
                    "version_id": template["template_version_id"],
                    "tokens": json.dumps(tokens),
                    "seo": json.dumps(_DEFAULT_SEO),
                },
            )
            await self._seed_sections(
                session,
                workspace_id,
                portfolio_id,
                _string_list(template["slot_schema_jsonb"], "supported_slots"),
                _dict(sources["slots"]),
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.created",
                target_entity_type="portfolio",
                target_entity_id=str(portfolio_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, portfolio_id)

    async def get_draft(
        self, user_id: UUID, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        async with self._tenant(user_id, workspace_id) as session:
            return await self._draft(session, workspace_id, portfolio_id)

    async def update_settings(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        payload: dict[str, object],
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._portfolio(session, workspace_id, portfolio_id)
            self._expect_version(current, version)
            template = await self._template_version(
                session, _uuid(current["pinned_template_version_id"])
            )
            assignments: list[str] = []
            params: dict[str, object] = {
                "workspace_id": workspace_id,
                "id": portfolio_id,
                "version": version,
            }
            if "title" in payload and payload["title"] is not None:
                assignments.append("title = :title")
                params["title"] = payload["title"]
            if "canonical_url_mode" in payload and payload["canonical_url_mode"] is not None:
                assignments.append("canonical_url_mode = :canonical_url_mode")
                params["canonical_url_mode"] = payload["canonical_url_mode"]
            if "theme_tokens" in payload and isinstance(payload["theme_tokens"], dict):
                tokens = self._themes.validate(
                    payload["theme_tokens"], _dict(template["theme_token_schema_jsonb"])
                )
                assignments.append("theme_tokens_jsonb = CAST(:theme_tokens AS jsonb)")
                params["theme_tokens"] = json.dumps(tokens)
            if "seo_settings" in payload and isinstance(payload["seo_settings"], dict):
                seo = dict(payload["seo_settings"])
                media_id = seo.get("og_image_media_id")
                if isinstance(media_id, UUID):
                    await self._media.require_asset(
                        session,
                        workspace_id=workspace_id,
                        media_id=media_id,
                        purpose="OG_IMAGE",
                    )
                    seo["og_image_media_id"] = str(media_id)
                assignments.append("seo_settings_jsonb = CAST(:seo_settings AS jsonb)")
                params["seo_settings"] = json.dumps(seo)
            if not assignments:
                return await self._draft(session, workspace_id, portfolio_id)
            _changed(
                await session.execute(
                    text(
                        f"""
                        UPDATE portfolios
                        SET {", ".join(assignments)}, version = version + 1, updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                        """
                    ),
                    params,
                )
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.updated",
                target_entity_type="portfolio",
                target_entity_id=str(portfolio_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, portfolio_id)

    async def delete(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        correlation_id: UUID,
    ) -> None:
        await self._allow(user_id, workspace_id, "portfolio:publish")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._portfolio(session, workspace_id, portfolio_id)
            if current["visibility_mode"] == "PUBLISHED_PUBLIC":
                raise Problem(
                    409,
                    "CONCURRENCY_VERSION_MISMATCH",
                    "Published portfolio",
                    "Unpublish this portfolio before deleting it.",
                )
            _changed(
                await session.execute(
                    text(
                        """
                        DELETE FROM portfolios
                        WHERE workspace_id = :workspace_id AND id = :id
                        """
                    ),
                    {"workspace_id": workspace_id, "id": portfolio_id},
                )
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.deleted",
                target_entity_type="portfolio",
                target_entity_id=str(portfolio_id),
                correlation_id=correlation_id,
            )

    async def switch_template(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        *,
        version: int,
        target_template_id: UUID,
        preserve_compatible_theme_tokens: bool,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._portfolio(session, workspace_id, portfolio_id)
            self._expect_version(current, version)
            target = await self._latest_portfolio_template(session, target_template_id)
            sections = await self._section_rows(session, workspace_id, portfolio_id)
            item_count = int(
                await session.scalar(
                    text(
                        """
                        SELECT count(*) FROM portfolio_item_selections
                        WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
                        """
                    ),
                    {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
                )
                or 0
            )
            override_count = int(
                await session.scalar(
                    text(
                        """
                        SELECT count(*) FROM portfolio_copy_overrides
                        WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
                        """
                    ),
                    {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
                )
                or 0
            )
            slot_schema = _dict(target["slot_schema_jsonb"])
            target_slots = _string_list(slot_schema, "supported_slots")
            plan = plan_template_switch(
                current_slots=[str(row["section_slot_key"]) for row in sections],
                target_slots=target_slots,
                template_name=str(target["display_name"]),
                item_selection_count=item_count,
                copy_override_count=override_count,
            )
            tokens = self._themes.merge(
                _dict(current["theme_tokens_jsonb"]),
                _dict(target["default_tokens_jsonb"]),
                _dict(target["theme_token_schema_jsonb"]),
                preserve=preserve_compatible_theme_tokens,
            )
            previous = current["pinned_template_version_id"]
            _changed(
                await session.execute(
                    text(
                        """
                        UPDATE portfolios
                        SET template_id = :template_id,
                            pinned_template_version_id = :version_id,
                            theme_tokens_jsonb = CAST(:tokens AS jsonb),
                            version = version + 1,
                            updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                        """
                    ),
                    {
                        "template_id": target["template_id"],
                        "version_id": target["template_version_id"],
                        "tokens": json.dumps(tokens),
                        "workspace_id": workspace_id,
                        "id": portfolio_id,
                        "version": version,
                    },
                )
            )
            variants = slot_schema.get("layout_variants_by_slot")
            variant_map = variants if isinstance(variants, dict) else {}
            present = {str(row["section_slot_key"]) for row in sections}
            for row in sections:
                slot = str(row["section_slot_key"])
                if slot not in target_slots:
                    continue
                allowed = variant_map.get(slot)
                current_variant = row["layout_variant"]
                if isinstance(allowed, list) and current_variant not in allowed:
                    await session.execute(
                        text(
                            """
                            UPDATE portfolio_section_configs
                            SET layout_variant = NULL, updated_at = now()
                            WHERE workspace_id = :workspace_id AND id = :id
                            """
                        ),
                        {"workspace_id": workspace_id, "id": row["id"]},
                    )
            for offset, slot in enumerate(plan["slots_to_add"]):
                if slot in present:
                    continue
                await session.execute(
                    text(
                        """
                        INSERT INTO portfolio_section_configs (
                            id, workspace_id, portfolio_id, section_slot_key, sort_order
                        ) VALUES (
                            :id, :workspace_id, :portfolio_id, :slot, :sort_order
                        )
                        """
                    ),
                    {
                        "id": uuid7(),
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "slot": slot,
                        "sort_order": len(sections) + offset,
                    },
                )
            refreshed = await self._portfolio(session, workspace_id, portfolio_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.template_switched",
                target_entity_type="portfolio",
                target_entity_id=str(portfolio_id),
                correlation_id=correlation_id,
            )
            return {
                "portfolio_id": str(portfolio_id),
                "version": refreshed["version"],
                "previous_template_version_id": str(previous),
                "pinned_template_version_id": str(target["template_version_id"]),
                "remapped_section_count": plan["remapped_section_count"],
                "preserved_item_selections_count": plan["preserved_item_selections_count"],
                "preserved_copy_overrides_count": plan["preserved_copy_overrides_count"],
                "unmapped_slot_warnings": plan["unmapped_slot_warnings"],
                "live_published_version_untouched": True,
            }

    async def put_sections(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        sections: list[dict[str, object]],
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._portfolio(session, workspace_id, portfolio_id)
            self._expect_version(current, version)
            template = await self._template_version(
                session, _uuid(current["pinned_template_version_id"])
            )
            existing = await self._section_rows(session, workspace_id, portfolio_id)
            existing_ids = {str(row["id"]) for row in existing}
            incoming_ids = {str(item["id"]) for item in sections}
            if existing_ids != incoming_ids:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Send every section, including ones this template does not render.",
                )
            by_id = {str(row["id"]): row for row in existing}
            variants = _dict(template["slot_schema_jsonb"]).get("layout_variants_by_slot")
            variant_map = variants if isinstance(variants, dict) else {}
            supported = set(_string_list(_dict(template["slot_schema_jsonb"]), "supported_slots"))
            for item in sections:
                row = by_id[str(item["id"])]
                slot = str(row["section_slot_key"])
                layout = item.get("layout_variant")
                if layout is not None and slot in supported:
                    allowed = variant_map.get(slot)
                    if isinstance(allowed, list) and layout not in allowed:
                        raise Problem(
                            422,
                            "VALIDATION_ERROR",
                            "Validation failed",
                            "That layout variant is not in the template schema.",
                        )
                await session.execute(
                    text(
                        """
                        UPDATE portfolio_section_configs
                        SET is_visible = :is_visible,
                            sort_order = :sort_order,
                            display_title_override = :display_title_override,
                            layout_variant = :layout_variant,
                            version = version + 1,
                            updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id
                        """
                    ),
                    {
                        "is_visible": item["is_visible"],
                        "sort_order": item["sort_order"],
                        "display_title_override": item.get("display_title_override"),
                        "layout_variant": layout,
                        "workspace_id": workspace_id,
                        "id": item["id"],
                    },
                )
            _changed(
                await session.execute(
                    text(
                        """
                        UPDATE portfolios
                        SET version = version + 1, updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                        """
                    ),
                    {"workspace_id": workspace_id, "id": portfolio_id, "version": version},
                )
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.sections_updated",
                target_entity_type="portfolio",
                target_entity_id=str(portfolio_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, portfolio_id)

    async def put_items(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        section_id: UUID,
        items: list[dict[str, object]],
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        async with self._tenant(user_id, workspace_id) as session:
            await self._portfolio(session, workspace_id, portfolio_id)
            section = await self._section(session, workspace_id, portfolio_id, section_id)
            sources = await self._profiles.slot_items(session, workspace_id)
            allowed = {
                (str(item["entity_type"]), str(item["id"]))
                for rows in _dict(sources["slots"]).values()
                if isinstance(rows, list)
                for item in rows
                if isinstance(item, dict)
            }
            for item in items:
                key = (str(item["source_entity_type"]), str(item["source_entity_id"]))
                if key not in allowed:
                    raise Problem(
                        422,
                        "VALIDATION_ERROR",
                        "Validation failed",
                        "That profile item is not in this workspace.",
                    )
            existing = await self._rows(
                session,
                """
                SELECT * FROM portfolio_item_selections
                WHERE workspace_id = :workspace_id AND section_config_id = :section_id
                """,
                {"workspace_id": workspace_id, "section_id": section_id},
            )
            by_source = {
                (str(row["source_entity_type"]), str(row["source_entity_id"])): row
                for row in existing
            }
            seen: set[tuple[str, str]] = set()
            for item in items:
                key = (str(item["source_entity_type"]), str(item["source_entity_id"]))
                seen.add(key)
                current_row = by_source.get(key)
                if current_row is None:
                    await session.execute(
                        text(
                            """
                            INSERT INTO portfolio_item_selections (
                                id, workspace_id, portfolio_id, section_config_id,
                                source_entity_type, source_entity_id, is_visible,
                                is_featured, sort_order
                            ) VALUES (
                                :id, :workspace_id, :portfolio_id, :section_id,
                                :source_entity_type, :source_entity_id, :is_visible,
                                :is_featured, :sort_order
                            )
                            """
                        ),
                        {
                            "id": uuid7(),
                            "workspace_id": workspace_id,
                            "portfolio_id": portfolio_id,
                            "section_id": section["id"],
                            "source_entity_type": item["source_entity_type"],
                            "source_entity_id": item["source_entity_id"],
                            "is_visible": item["is_visible"],
                            "is_featured": item["is_featured"],
                            "sort_order": item["sort_order"],
                        },
                    )
                else:
                    await session.execute(
                        text(
                            """
                            UPDATE portfolio_item_selections
                            SET is_visible = :is_visible,
                                is_featured = :is_featured,
                                sort_order = :sort_order
                            WHERE workspace_id = :workspace_id AND id = :id
                            """
                        ),
                        {
                            "is_visible": item["is_visible"],
                            "is_featured": item["is_featured"],
                            "sort_order": item["sort_order"],
                            "workspace_id": workspace_id,
                            "id": current_row["id"],
                        },
                    )
            for key, row in by_source.items():
                if key in seen:
                    continue
                await session.execute(
                    text(
                        """
                        DELETE FROM portfolio_item_selections
                        WHERE workspace_id = :workspace_id AND id = :id
                        """
                    ),
                    {"workspace_id": workspace_id, "id": row["id"]},
                )
            return await self._draft(session, workspace_id, portfolio_id)

    async def list_overrides(
        self, user_id: UUID, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        async with self._tenant(user_id, workspace_id) as session:
            await self._portfolio(session, workspace_id, portfolio_id)
            rows = await self._rows(
                session,
                """
                SELECT * FROM portfolio_copy_overrides
                WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
                ORDER BY field_key, id
                """,
                {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
            )
            return {
                "items": [await self._override_view(session, workspace_id, row) for row in rows]
            }

    async def upsert_override(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        body: dict[str, object],
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        payload = _dict(body["override_payload"])
        entity_type = str(body["target_entity_type"])
        field_key = str(body["field_key"])
        entity_id = body.get("target_entity_id")
        target_id = entity_id if isinstance(entity_id, UUID) else None
        stored = await self._stored_override(payload)
        async with self._tenant(user_id, workspace_id) as session:
            await self._portfolio(session, workspace_id, portfolio_id)
            canonical = await self._profiles.read_canonical(
                session,
                workspace_id,
                target_entity_type=entity_type,
                target_entity_id=target_id,
                field_key=field_key,
            )
            stored["canonical_source_sha256"] = canonical["sha256"]
            existing = await self._mapping(
                session,
                """
                SELECT id FROM portfolio_copy_overrides
                WHERE workspace_id = :workspace_id
                  AND portfolio_id = :portfolio_id
                  AND target_entity_type = :target_entity_type
                  AND target_entity_id IS NOT DISTINCT FROM :target_entity_id
                  AND field_key = :field_key
                """,
                {
                    "workspace_id": workspace_id,
                    "portfolio_id": portfolio_id,
                    "target_entity_type": entity_type,
                    "target_entity_id": target_id,
                    "field_key": field_key,
                },
            )
            if existing is None:
                override_id = uuid7()
                await session.execute(
                    text(
                        """
                        INSERT INTO portfolio_copy_overrides (
                            id, workspace_id, portfolio_id, target_entity_type,
                            target_entity_id, field_key, override_payload_jsonb,
                            based_on_profile_version
                        ) VALUES (
                            :id, :workspace_id, :portfolio_id, :target_entity_type,
                            :target_entity_id, :field_key, CAST(:payload AS jsonb),
                            :profile_version
                        )
                        """
                    ),
                    {
                        "id": override_id,
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "target_entity_type": entity_type,
                        "target_entity_id": target_id,
                        "field_key": field_key,
                        "payload": json.dumps(stored),
                        "profile_version": canonical["profile_version"],
                    },
                )
            else:
                override_id = _uuid(existing["id"])
                await session.execute(
                    text(
                        """
                        UPDATE portfolio_copy_overrides
                        SET override_payload_jsonb = CAST(:payload AS jsonb),
                            based_on_profile_version = :profile_version,
                            version = version + 1,
                            updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id
                        """
                    ),
                    {
                        "payload": json.dumps(stored),
                        "profile_version": canonical["profile_version"],
                        "workspace_id": workspace_id,
                        "id": override_id,
                    },
                )
            headline_before = await self._profiles.read_canonical(
                session,
                workspace_id,
                target_entity_type="PROFILE",
                target_entity_id=None,
                field_key="headline",
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="portfolio.override_saved",
                target_entity_type="portfolio_copy_override",
                target_entity_id=str(override_id),
                correlation_id=correlation_id,
            )
            saved = await self._mapping(
                session,
                """
                SELECT * FROM portfolio_copy_overrides
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": override_id},
            )
            if saved is None:
                raise _missing_portfolio()
            view = await self._override_view(session, workspace_id, saved)
            view["profile_headline_unchanged"] = headline_before["text"]
            return view

    async def delete_override(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        override_id: UUID,
    ) -> None:
        await self._allow(user_id, workspace_id, "portfolio:write_draft")
        async with self._tenant(user_id, workspace_id) as session:
            result = await session.execute(
                text(
                    """
                    DELETE FROM portfolio_copy_overrides
                    WHERE workspace_id = :workspace_id
                      AND portfolio_id = :portfolio_id
                      AND id = :id
                    """
                ),
                {
                    "workspace_id": workspace_id,
                    "portfolio_id": portfolio_id,
                    "id": override_id,
                },
            )
            if not isinstance(result, CursorResult) or result.rowcount != 1:
                raise _missing_portfolio()

    async def promote_override(
        self,
        user_id: UUID,
        workspace_id: UUID,
        portfolio_id: UUID,
        override_id: UUID,
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "profile:write")
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._mapping(
                session,
                """
                SELECT * FROM portfolio_copy_overrides
                WHERE workspace_id = :workspace_id
                  AND portfolio_id = :portfolio_id
                  AND id = :id
                """,
                {
                    "workspace_id": workspace_id,
                    "portfolio_id": portfolio_id,
                    "id": override_id,
                },
            )
            if row is None:
                raise _missing_portfolio()
            if _as_int(row["version"]) != version:
                raise _conflict()
            payload = _dict(row["override_payload_jsonb"])
            target_id = row["target_entity_id"]
            plain = payload.get("plain_text")
            rich = payload.get("rich_text_ast")
            plain_text = plain if isinstance(plain, str) else None
            rich_text = (
                {str(key): item for key, item in rich.items()} if isinstance(rich, dict) else None
            )
            promoted = await self._profiles.apply_promoted_field(
                session,
                user_id=user_id,
                workspace_id=workspace_id,
                target_entity_type=str(row["target_entity_type"]),
                target_entity_id=target_id if isinstance(target_id, UUID) else None,
                field_key=str(row["field_key"]),
                plain_text=plain_text,
                rich_text_ast=rich_text,
                correlation_id=correlation_id,
            )
            await session.execute(
                text(
                    """
                    DELETE FROM portfolio_copy_overrides
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": override_id},
            )
            return {
                "portfolio_id": str(portfolio_id),
                "promoted": True,
                "field_key": row["field_key"],
                "canonical_text": promoted["text"],
                "profile_version": promoted["profile_version"],
            }

    async def summarize(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        listed = await self.list_portfolios(user_id, workspace_id)
        items = listed["items"]
        rows = items if isinstance(items, list) else []
        published = [
            row
            for row in rows
            if isinstance(row, dict) and row.get("visibility_mode") == "PUBLISHED_PUBLIC"
        ]
        return {
            "total_count": len(rows),
            "published_count": len(published),
            "items": rows,
        }

    async def build_preview(
        self, user_id: UUID, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "portfolio:read_draft")
        async with self._tenant(user_id, workspace_id) as session:
            draft = await self._draft(session, workspace_id, portfolio_id)
            portfolio = _dict(draft["portfolio"])
            template = _dict(draft["template"])
            slot_schema = _dict(template["slot_schema"])
            supported = _string_list(slot_schema, "supported_slots")
            sources = await self._profiles.slot_items(session, workspace_id)
            profile = _dict(sources["profile"])
            labels = {
                (str(item["entity_type"]), str(item["id"])): item.get("label")
                for rows in _dict(sources["slots"]).values()
                if isinstance(rows, list)
                for item in rows
                if isinstance(item, dict)
            }
            overrides = draft["copy_overrides"]
            override_rows = overrides if isinstance(overrides, list) else []
            headline = _override_text(override_rows, "PROFILE", None, "headline")
            if headline is None:
                raw_headline = profile.get("headline")
                headline = raw_headline if isinstance(raw_headline, str) else ""
            sections_out: list[dict[str, object]] = []
            sections = draft["sections"]
            selections = draft["item_selections"]
            section_rows = sections if isinstance(sections, list) else []
            selection_rows = selections if isinstance(selections, list) else []
            for section in section_rows:
                if not isinstance(section, dict):
                    continue
                slot = str(section["section_slot_key"])
                if slot not in supported or section.get("is_visible") is not True:
                    continue
                title = section.get("display_title_override") or slot.replace("_", " ").title()
                items: list[dict[str, object]] = []
                for selection in selection_rows:
                    if not isinstance(selection, dict):
                        continue
                    if str(selection["section_config_id"]) != str(section["id"]):
                        continue
                    if selection.get("is_visible") is not True:
                        continue
                    key = (
                        str(selection["source_entity_type"]),
                        str(selection["source_entity_id"]),
                    )
                    label = _override_text(
                        override_rows,
                        key[0],
                        selection["source_entity_id"]
                        if isinstance(selection["source_entity_id"], str)
                        else None,
                        "label",
                    )
                    items.append(
                        {
                            "source_entity_id": key[1],
                            "label": label if label is not None else labels.get(key, ""),
                            "is_featured": selection["is_featured"],
                            "sort_order": selection["sort_order"],
                        }
                    )
                items.sort(
                    key=lambda item: (
                        int(item["sort_order"]) if isinstance(item["sort_order"], int) else 0
                    )
                )
                sections_out.append(
                    {
                        "slot_key": slot,
                        "title": title,
                        "layout_variant": section.get("layout_variant"),
                        "items": items,
                    }
                )
            return {
                "label": "Draft preview",
                "portfolio_id": str(portfolio_id),
                "renderer_key": template["renderer_key"],
                "theme_tokens": portfolio["theme_tokens_jsonb"],
                "identity": {
                    "full_name": profile.get("full_name"),
                    "headline": headline,
                },
                "sections": sections_out,
                "live_url": None,
            }

    async def load_publish_bundle(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        """Draft projection for the publishing module. The caller already authorized it."""

        return await self._draft(session, workspace_id, portfolio_id)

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
    ) -> int:
        pin = (
            "active_published_version_id = :active_id"
            if active_published_version_id is not None
            else "active_published_version_id = NULL"
        )
        published = "last_published_at = now()," if touch_published_at else ""
        result = await session.execute(
            text(
                f"""
                UPDATE portfolios
                SET visibility_mode = :visibility_mode,
                    {pin},
                    {published}
                    version = version + 1,
                    updated_at = now()
                WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                RETURNING version
                """
            ),
            {
                "visibility_mode": visibility_mode,
                "active_id": active_published_version_id,
                "workspace_id": workspace_id,
                "id": portfolio_id,
                "version": expected_version,
            },
        )
        version = result.scalar()
        if version is None:
            raise _conflict()
        return int(version)

    async def _seed_sections(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        portfolio_id: UUID,
        slots: list[str],
        sources: dict[str, object],
    ) -> None:
        for index, slot in enumerate(slots):
            section_id = uuid7()
            await session.execute(
                text(
                    """
                    INSERT INTO portfolio_section_configs (
                        id, workspace_id, portfolio_id, section_slot_key, sort_order
                    ) VALUES (
                        :id, :workspace_id, :portfolio_id, :slot, :sort_order
                    )
                    """
                ),
                {
                    "id": section_id,
                    "workspace_id": workspace_id,
                    "portfolio_id": portfolio_id,
                    "slot": slot,
                    "sort_order": index,
                },
            )
            rows = sources.get(slot)
            if not isinstance(rows, list):
                continue
            for item in rows:
                if not isinstance(item, dict):
                    continue
                await session.execute(
                    text(
                        """
                        INSERT INTO portfolio_item_selections (
                            id, workspace_id, portfolio_id, section_config_id,
                            source_entity_type, source_entity_id, sort_order
                        ) VALUES (
                            :id, :workspace_id, :portfolio_id, :section_id,
                            :entity_type, :entity_id, :sort_order
                        )
                        """
                    ),
                    {
                        "id": uuid7(),
                        "workspace_id": workspace_id,
                        "portfolio_id": portfolio_id,
                        "section_id": section_id,
                        "entity_type": item["entity_type"],
                        "entity_id": item["id"],
                        "sort_order": item["sort_order"],
                    },
                )

    async def _draft(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        portfolio = await self._portfolio(session, workspace_id, portfolio_id)
        template = await self._template_version(
            session, _uuid(portfolio["pinned_template_version_id"])
        )
        sections = await self._section_rows(session, workspace_id, portfolio_id)
        items = await self._rows(
            session,
            """
            SELECT * FROM portfolio_item_selections
            WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )
        overrides = await self._rows(
            session,
            """
            SELECT * FROM portfolio_copy_overrides
            WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
            ORDER BY field_key, id
            """,
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )
        versions = await self._rows(
            session,
            """
            SELECT semver FROM template_versions
            WHERE template_id = :template_id
            ORDER BY major_version DESC, minor_version DESC, patch_version DESC
            """,
            {"template_id": template["template_id"]},
        )
        newer = None
        if versions and str(versions[0]["semver"]) != str(template["semver"]):
            newer = versions[0]["semver"]
        return {
            "portfolio": portfolio,
            "template": {
                "template_id": str(template["template_id"]),
                "slug": template["slug"],
                "display_name": template["display_name"],
                "semver": template["semver"],
                "renderer_key": template["renderer_key"],
                "slot_schema": template["slot_schema_jsonb"],
                "theme_token_schema": template["theme_token_schema_jsonb"],
                "newer_semver": newer,
            },
            "sections": sections,
            "item_selections": items,
            "copy_overrides": [
                await self._override_view(session, workspace_id, row) for row in overrides
            ],
        }

    async def _override_view(
        self, session: AsyncSession, workspace_id: UUID, row: Mapping[str, object]
    ) -> dict[str, object]:
        target_id = row["target_entity_id"]
        canonical = await self._profiles.read_canonical(
            session,
            workspace_id,
            target_entity_type=str(row["target_entity_type"]),
            target_entity_id=target_id if isinstance(target_id, UUID) else None,
            field_key=str(row["field_key"]),
        )
        payload = _dict(row["override_payload_jsonb"])
        return {
            "id": str(row["id"]),
            "portfolio_id": str(row["portfolio_id"]),
            "target_entity_type": row["target_entity_type"],
            "target_entity_id": None if target_id is None else str(target_id),
            "field_key": row["field_key"],
            "override_payload": payload,
            "based_on_profile_version": row["based_on_profile_version"],
            "version": row["version"],
            "canonical_text": canonical["text"],
            "profile_changed_since_override": payload.get("canonical_source_sha256")
            != canonical["sha256"],
        }

    async def _stored_override(self, payload: dict[str, object]) -> dict[str, object]:
        kind = payload.get("value_kind")
        stored = {
            "schema_version": 1,
            "value_kind": kind,
            "plain_text": payload.get("plain_text"),
            "rich_text_ast": None,
            "highlight_texts": payload.get("highlight_texts"),
            "canonical_source_sha256": "0" * 64,
        }
        if kind == "RICH_TEXT_AST":
            stored["rich_text_ast"] = self._rich_text(
                payload.get("rich_text_ast"), max_bytes=32768, max_chars=8000
            )
            stored["plain_text"] = None
            stored["highlight_texts"] = None
        elif kind == "HIGHLIGHT_LIST":
            highlights = payload.get("highlight_texts")
            if not isinstance(highlights, list) or not all(
                isinstance(item, str) for item in highlights
            ):
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text."
                )
            stored["highlight_texts"] = highlights
            stored["plain_text"] = None
        elif kind == "PLAIN_TEXT":
            if not isinstance(payload.get("plain_text"), str):
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Override text is required."
                )
        else:
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "Unknown override value kind."
            )
        return stored

    async def _allow(self, user_id: UUID, workspace_id: UUID, permission: str) -> str:
        role = await self._roles.active_role(user_id, workspace_id)
        if role is None:
            raise _missing_workspace()
        if not self._allows(role, permission):
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "You cannot perform that portfolio action.",
                meta={"required_permission": permission},
            )
        return role

    @asynccontextmanager
    async def _tenant(self, user_id: UUID, workspace_id: UUID) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            yield session

    async def _portfolio(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT * FROM portfolios
            WHERE workspace_id = :workspace_id AND id = :id
            """,
            {"workspace_id": workspace_id, "id": portfolio_id},
        )
        if row is None:
            raise _missing_portfolio()
        return row

    async def _section(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        portfolio_id: UUID,
        section_id: UUID,
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT * FROM portfolio_section_configs
            WHERE workspace_id = :workspace_id
              AND portfolio_id = :portfolio_id
              AND id = :id
            """,
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id, "id": section_id},
        )
        if row is None:
            raise _missing_portfolio()
        return row

    async def _section_rows(
        self, session: AsyncSession, workspace_id: UUID, portfolio_id: UUID
    ) -> list[dict[str, object]]:
        return await self._rows(
            session,
            """
            SELECT * FROM portfolio_section_configs
            WHERE workspace_id = :workspace_id AND portfolio_id = :portfolio_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id, "portfolio_id": portfolio_id},
        )

    async def _template_version(self, session: AsyncSession, version_id: UUID) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                   templates.display_name, templates.status,
                   versions.id AS template_version_id, versions.semver, versions.renderer_key,
                   versions.slot_schema_jsonb, versions.theme_token_schema_jsonb,
                   versions.default_tokens_jsonb
            FROM template_versions AS versions
            JOIN templates ON templates.id = versions.template_id
            WHERE versions.id = :version_id
              AND templates.status = 'ACTIVE'
              AND templates.org_owner_id IS NULL
            """,
            {"version_id": version_id},
        )
        if row is None:
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "That template version is not active."
            )
        return row

    async def _latest_portfolio_template(
        self, session: AsyncSession, template_id: UUID
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                   templates.display_name,
                   versions.id AS template_version_id, versions.semver, versions.renderer_key,
                   versions.slot_schema_jsonb, versions.theme_token_schema_jsonb,
                   versions.default_tokens_jsonb
            FROM templates
            JOIN template_versions AS versions ON versions.id = templates.latest_version_id
            WHERE templates.id = :template_id
              AND templates.template_kind = 'PORTFOLIO'
              AND templates.status = 'ACTIVE'
              AND templates.org_owner_id IS NULL
            """,
            {"template_id": template_id},
        )
        if row is None:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "That portfolio template is not active.",
            )
        return row

    async def _mapping(
        self, session: AsyncSession, sql: str, params: dict[str, object]
    ) -> dict[str, object] | None:
        row = (await session.execute(text(sql), params)).mappings().one_or_none()
        if row is None:
            return None
        return _public(row)

    async def _rows(
        self, session: AsyncSession, sql: str, params: dict[str, object]
    ) -> list[dict[str, object]]:
        rows = (await session.execute(text(sql), params)).mappings().all()
        return [_public(row) for row in rows]

    def _expect_version(self, row: Mapping[str, object], version: int) -> None:
        if _as_int(row["version"]) != version:
            raise _conflict()


def _summary(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "id": row["id"],
        "title": row["title"],
        "visibility_mode": row["visibility_mode"],
        "template_id": row["template_id"],
        "template_slug": row["template_slug"],
        "template_display_name": row["template_display_name"],
        "semver": row["semver"],
        "pinned_template_version_id": row["pinned_template_version_id"],
        "active_slug": None,
        "primary_live_url": None,
        "custom_domain_status": None,
        "has_unpublished_draft_changes": False,
        "last_published_at": row["last_published_at"],
        "version": row["version"],
        "updated_at": row["updated_at"],
    }


def _override_text(
    rows: list[object],
    entity_type: str,
    entity_id: str | None,
    field_key: str,
) -> str | None:
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("target_entity_type") != entity_type or row.get("field_key") != field_key:
            continue
        if (row.get("target_entity_id") or None) != entity_id:
            continue
        payload = row.get("override_payload")
        if isinstance(payload, dict) and isinstance(payload.get("plain_text"), str):
            return str(payload["plain_text"])
    return None


def _string_list(value: object, key: str) -> list[str]:
    if not isinstance(value, dict):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Template schema is invalid.")
    raw = value.get(key)
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Template slots are invalid.")
    return [str(item) for item in raw]


def _dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Expected an object.")
    return {str(key): item for key, item in value.items()}


def _public(row: Mapping[Any, Any]) -> dict[str, object]:
    payload: dict[str, object] = {}
    for key, value in row.items():
        formatted = getattr(value, "strftime", None)
        if callable(formatted) and not isinstance(value, str):
            rendered = formatted("%Y-%m-%dT%H:%M:%SZ")
            payload[str(key)] = rendered if isinstance(rendered, str) else str(rendered)
        elif isinstance(value, UUID):
            payload[str(key)] = str(value)
        else:
            payload[str(key)] = value
    return payload


def _uuid(value: object) -> UUID:
    if isinstance(value, UUID):
        return value
    if isinstance(value, str):
        return UUID(value)
    raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Expected a UUID.")


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise _conflict()
    return value


def _changed(result: object) -> None:
    if not isinstance(result, CursorResult) or result.rowcount != 1:
        raise _conflict()


def _missing_workspace() -> Problem:
    return Problem(404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found.")


def _missing_portfolio() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Not found", "That portfolio was not found in this workspace."
    )


def _conflict() -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "Reload this draft and try again.",
    )
