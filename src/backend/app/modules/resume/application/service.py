"""Role-targeted resumes, immutable versions, and private PDF export."""

import hashlib
import hmac
import json
from collections.abc import AsyncIterator, Mapping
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
from app.modules.audit.application.service import AuditLogWriter
from app.modules.profile.application.commands import ProfileService
from app.modules.resume.domain.formats import ExportFormatRejected, assert_export_format
from app.modules.resume.domain.layout import may_create_resume, plan_layout_switch
from app.modules.resume.domain.pdf import render_resume_pdf, renderer_version
from app.modules.resume.domain.snapshot import assemble_snapshot, snapshot_checksum

_logger = structlog.get_logger("resume")
_SLOT_ENTITY = {
    "EXPERIENCE": ("experiences", "EXPERIENCE"),
    "PROJECTS": ("projects", "PROJECT"),
    "SKILLS": ("skills", "SKILL"),
    "EDUCATION": ("educations", "EDUCATION"),
    "CERTIFICATIONS": ("certifications", "CERTIFICATION"),
    "PUBLICATIONS": ("publications", "PUBLICATION"),
    "ACHIEVEMENTS": ("achievements", "ACHIEVEMENT"),
    "CUSTOM": ("custom_sections", "CUSTOM_SECTION"),
}


class RoleLookup(Protocol):
    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None: ...


class EntitlementPort(Protocol):
    async def check(self, capability_key: str, used: int = 0) -> bool: ...


class PermissionCheck(Protocol):
    def __call__(self, role: str | None, permission: str) -> bool: ...


class JobQueue(Protocol):
    async def enqueue(self, name: str, *args: str, job_id: str | None = None) -> None: ...


class ResumeService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        roles: RoleLookup,
        entitlements: EntitlementPort,
        profiles: ProfileService,
        audit: AuditLogWriter,
        allows: PermissionCheck,
        queue: JobQueue,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._roles = roles
        self._entitlements = entitlements
        self._profiles = profiles
        self._audit = audit
        self._allows = allows
        self._queue = queue

    async def list_resumes(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            rows = await self._rows(
                session,
                """
                SELECT resumes.id, resumes.title, resumes.target_role_title,
                       resumes.latest_version_number, resumes.updated_at,
                       templates.display_name AS template_display_name,
                       versions.semver,
                       latest.version_label AS latest_version_label
                FROM resumes
                JOIN templates ON templates.id = resumes.template_id
                JOIN template_versions AS versions
                  ON versions.id = resumes.pinned_template_version_id
                LEFT JOIN resume_versions AS latest
                  ON latest.resume_id = resumes.id
                 AND latest.version_number = resumes.latest_version_number
                WHERE resumes.workspace_id = :workspace_id
                ORDER BY resumes.updated_at DESC, resumes.id DESC
                """,
                {"workspace_id": workspace_id},
            )
        return {"items": [_list_card(row) for row in rows]}

    async def summarize(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        listed = await self.list_resumes(user_id, workspace_id)
        items = listed["items"]
        rows = items if isinstance(items, list) else []
        recent = [row for row in rows if isinstance(row, dict)][:5]
        return {"total_count": len(rows), "recent_items": recent}

    async def create(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        title: str | None,
        target_role_title: str,
        template_version_id: UUID | None,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            used = await session.scalar(
                text("SELECT count(*) FROM resumes WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            allowed = await self._entitlements.check("MAX_RESUMES", used=int(used or 0))
            if not may_create_resume(allowed):
                raise Problem(
                    403,
                    "ENTITLEMENT_LIMIT_REACHED",
                    "Resume limit reached",
                    "This workspace cannot add another resume.",
                    meta={"capability_key": "MAX_RESUMES"},
                )
            template = await self._template(
                session,
                template_version_id,
                slug=None if template_version_id else "ats-classic-single-column",
            )
            if template["template_kind"] != "RESUME":
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Choose a resume layout.",
                )
            profile_id = await session.scalar(
                text(
                    """
                    SELECT id FROM professional_profiles
                    WHERE workspace_id = :workspace_id AND is_primary = true
                    """
                ),
                {"workspace_id": workspace_id},
            )
            if profile_id is None:
                raise _missing_resume()
            resume_id = uuid7()
            facts = await self._profiles.resume_source_facts(session, workspace_id)
            await session.execute(
                text(
                    """
                    INSERT INTO resumes (
                        id, workspace_id, profile_id, title, target_role_title,
                        template_id, pinned_template_version_id
                    ) VALUES (
                        :id, :workspace_id, :profile_id, :title, :target_role_title,
                        :template_id, :template_version_id
                    )
                    """
                ),
                {
                    "id": resume_id,
                    "workspace_id": workspace_id,
                    "profile_id": profile_id,
                    "title": title or target_role_title,
                    "target_role_title": target_role_title,
                    "template_id": template["template_id"],
                    "template_version_id": template["template_version_id"],
                },
            )
            await self._seed_sections(
                session,
                workspace_id,
                resume_id,
                _string_list(template["slot_schema_jsonb"], "supported_slots"),
                facts,
            )
            role = await self._roles.active_role(user_id, workspace_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.created",
                target_entity_type="resume",
                target_entity_id=str(resume_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, resume_id)

    async def get(self, user_id: UUID, workspace_id: UUID, resume_id: UUID) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            return await self._draft(session, workspace_id, resume_id)

    async def update(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        changes: dict[str, object],
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._resume(session, workspace_id, resume_id)
            if _int(current["version"]) != version:
                raise _conflict()
            assignments = ["version = version + 1", "updated_at = now()"]
            params: dict[str, object] = {
                "workspace_id": workspace_id,
                "id": resume_id,
                "version": version,
            }
            for column in (
                "title",
                "target_role_title",
                "target_company_or_domain",
                "target_job_description_text",
            ):
                if column in changes:
                    assignments.append(f"{column} = :{column}")
                    params[column] = changes[column]
            if "formatting_tokens" in changes and isinstance(changes["formatting_tokens"], dict):
                assignments.append("formatting_tokens_jsonb = CAST(:formatting AS jsonb)")
                params["formatting"] = json.dumps(changes["formatting_tokens"])
            await session.execute(
                text(
                    f"""
                    UPDATE resumes SET {", ".join(assignments)}
                    WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                    """
                ),
                params,
            )
            role = await self._roles.active_role(user_id, workspace_id)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.updated",
                target_entity_type="resume",
                target_entity_id=str(resume_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, resume_id)

    async def delete(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID, correlation_id: UUID
    ) -> None:
        role = await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            await self._resume(session, workspace_id, resume_id)
            keys = await self._rows(
                session,
                """
                SELECT artifacts.private_s3_key
                FROM resume_export_artifacts AS artifacts
                JOIN resume_versions AS versions ON versions.id = artifacts.resume_version_id
                WHERE artifacts.workspace_id = :workspace_id AND versions.resume_id = :resume_id
                """,
                {"workspace_id": workspace_id, "resume_id": resume_id},
            )
            await session.execute(
                text("DELETE FROM resumes WHERE workspace_id = :workspace_id AND id = :id"),
                {"workspace_id": workspace_id, "id": resume_id},
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.deleted",
                target_entity_type="resume",
                target_entity_id=str(resume_id),
                correlation_id=correlation_id,
            )
        for row in keys:
            key = row.get("private_s3_key")
            if isinstance(key, str) and key:
                path = self._path(key)
                if path.is_file():
                    path.unlink()

    async def switch_layout(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        *,
        version: int,
        target_template_id: UUID,
        correlation_id: UUID,
    ) -> dict[str, object]:
        role = await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._resume(session, workspace_id, resume_id)
            if _int(current["version"]) != version:
                raise _conflict()
            target = await self._template_by_id(session, target_template_id)
            if target["template_kind"] != "RESUME":
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Choose a resume layout.",
                )
            sections = await self._section_rows(session, workspace_id, resume_id)
            item_count = await session.scalar(
                text(
                    """
                    SELECT count(*) FROM resume_item_selections
                    WHERE workspace_id = :workspace_id AND resume_id = :resume_id
                    """
                ),
                {"workspace_id": workspace_id, "resume_id": resume_id},
            )
            override_count = await session.scalar(
                text(
                    """
                    SELECT count(*) FROM resume_copy_overrides
                    WHERE workspace_id = :workspace_id AND resume_id = :resume_id
                    """
                ),
                {"workspace_id": workspace_id, "resume_id": resume_id},
            )
            plan = plan_layout_switch(
                current_slots=[str(row["section_slot_key"]) for row in sections],
                target_slots=_string_list(target["slot_schema_jsonb"], "supported_slots"),
                template_name=str(target["display_name"]),
                item_selection_count=int(item_count or 0),
                copy_override_count=int(override_count or 0),
            )
            await session.execute(
                text(
                    """
                    UPDATE resumes
                    SET template_id = :template_id,
                        pinned_template_version_id = :template_version_id,
                        version = version + 1,
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                    """
                ),
                {
                    "template_id": target["template_id"],
                    "template_version_id": target["template_version_id"],
                    "workspace_id": workspace_id,
                    "id": resume_id,
                    "version": version,
                },
            )
            existing = {str(row["section_slot_key"]) for row in sections}
            sort_base = max((_int(row["sort_order"]) for row in sections), default=-1) + 1
            for offset, slot in enumerate(plan["slots_to_add"]):
                if slot in existing:
                    continue
                await session.execute(
                    text(
                        """
                        INSERT INTO resume_section_configs (
                            id, workspace_id, resume_id, section_slot_key, sort_order
                        ) VALUES (
                            :id, :workspace_id, :resume_id, :slot, :sort_order
                        )
                        """
                    ),
                    {
                        "id": uuid7(),
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "slot": slot,
                        "sort_order": sort_base + offset,
                    },
                )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.layout_switched",
                target_entity_type="resume",
                target_entity_id=str(resume_id),
                correlation_id=correlation_id,
            )
            refreshed = await self._resume(session, workspace_id, resume_id)
            return {
                "resume_id": str(resume_id),
                "version": refreshed["version"],
                "remapped_section_count": plan["remapped_section_count"],
                "preserved_item_selections_count": plan["preserved_item_selections_count"],
                "preserved_copy_overrides_count": plan["preserved_copy_overrides_count"],
                "unmapped_slot_warnings": plan["unmapped_slot_warnings"],
            }

    async def put_sections(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        sections: list[dict[str, object]],
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        role = await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._resume(session, workspace_id, resume_id)
            if _int(current["version"]) != version:
                raise _conflict()
            for section in sections:
                result = await session.execute(
                    text(
                        """
                        UPDATE resume_section_configs
                        SET is_visible = :is_visible,
                            sort_order = :sort_order,
                            display_heading_override = :heading,
                            version = version + 1,
                            updated_at = now()
                        WHERE workspace_id = :workspace_id
                          AND resume_id = :resume_id
                          AND id = :id
                        """
                    ),
                    {
                        "is_visible": section["is_visible"],
                        "sort_order": section["sort_order"],
                        "heading": section.get("display_heading_override"),
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "id": section["id"],
                    },
                )
                if result.rowcount != 1:  # type: ignore[attr-defined]
                    raise _missing_resume()
            await session.execute(
                text(
                    """
                    UPDATE resumes
                    SET version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                    """
                ),
                {"workspace_id": workspace_id, "id": resume_id, "version": version},
            )
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.sections_updated",
                target_entity_type="resume",
                target_entity_id=str(resume_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, resume_id)

    async def put_items(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        section_id: UUID,
        items: list[dict[str, object]],
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            await self._resume(session, workspace_id, resume_id)
            section = await self._section(session, workspace_id, resume_id, section_id)
            facts = await self._profiles.resume_source_facts(session, workspace_id)
            slot = str(section["section_slot_key"])
            if slot == "SUMMARY" and items:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "The summary section does not take profile items.",
                )
            catalog = _entity_index(facts, slot)
            await session.execute(
                text(
                    """
                    DELETE FROM resume_item_selections
                    WHERE workspace_id = :workspace_id AND section_config_id = :section_id
                    """
                ),
                {"workspace_id": workspace_id, "section_id": section_id},
            )
            for index, item in enumerate(items):
                entity_type = str(item["source_entity_type"])
                entity_id = str(item["source_entity_id"])
                entity = catalog.get(entity_id)
                expected = _SLOT_ENTITY.get(slot, (None, None))[1]
                if entity is None or entity_type != expected:
                    raise Problem(
                        422,
                        "VALIDATION_ERROR",
                        "Validation failed",
                        "That profile item is not in this section.",
                    )
                highlight_ids = [str(value) for value in _list(item.get("selected_highlight_ids"))]
                known = {
                    str(row.get("id"))
                    for row in _list(entity.get("highlights"))
                    if isinstance(row, Mapping)
                }
                if any(value not in known for value in highlight_ids):
                    raise Problem(
                        422,
                        "VALIDATION_ERROR",
                        "Validation failed",
                        "Choose highlights that belong to the selected item.",
                    )
                await session.execute(
                    text(
                        """
                        INSERT INTO resume_item_selections (
                            id, workspace_id, resume_id, section_config_id,
                            source_entity_type, source_entity_id,
                            selected_highlight_ids_jsonb, is_visible, sort_order
                        ) VALUES (
                            :id, :workspace_id, :resume_id, :section_id,
                            :entity_type, :entity_id, CAST(:highlights AS jsonb),
                            :is_visible, :sort_order
                        )
                        """
                    ),
                    {
                        "id": uuid7(),
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "section_id": section_id,
                        "entity_type": entity_type,
                        "entity_id": entity_id,
                        "highlights": json.dumps(
                            {"schema_version": 1, "highlight_ids": highlight_ids}
                        ),
                        "is_visible": item.get("is_visible", True),
                        "sort_order": item.get("sort_order", index),
                    },
                )
            return await self._draft(session, workspace_id, resume_id)

    async def list_overrides(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            await self._resume(session, workspace_id, resume_id)
            rows = await self._override_rows(session, workspace_id, resume_id)
        return {"items": rows}

    async def upsert_override(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        body: dict[str, object],
        correlation_id: UUID,
    ) -> dict[str, object]:
        role = await self._allow(user_id, workspace_id, "resume:write")
        payload = body.get("override_payload")
        if not isinstance(payload, dict):
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "Override text is required."
            )
        entity_type = str(body["target_entity_type"])
        field_key = str(body["field_key"])
        target_id = body.get("target_entity_id")
        entity_id = target_id if isinstance(target_id, UUID) else None
        async with self._tenant(user_id, workspace_id) as session:
            await self._resume(session, workspace_id, resume_id)
            canonical = await self._profiles.read_canonical(
                session,
                workspace_id,
                target_entity_type=entity_type,
                target_entity_id=entity_id,
                field_key=field_key,
            )
            stored = dict(payload)
            stored["canonical_source_sha256"] = canonical["sha256"]
            existing = await self._mapping(
                session,
                """
                SELECT id FROM resume_copy_overrides
                WHERE workspace_id = :workspace_id
                  AND resume_id = :resume_id
                  AND target_entity_type = :target_entity_type
                  AND target_entity_id IS NOT DISTINCT FROM :target_entity_id
                  AND field_key = :field_key
                """,
                {
                    "workspace_id": workspace_id,
                    "resume_id": resume_id,
                    "target_entity_type": entity_type,
                    "target_entity_id": entity_id,
                    "field_key": field_key,
                },
            )
            if existing is None:
                override_id = uuid7()
                await session.execute(
                    text(
                        """
                        INSERT INTO resume_copy_overrides (
                            id, workspace_id, resume_id, target_entity_type, target_entity_id,
                            field_key, override_payload_jsonb, based_on_profile_version
                        ) VALUES (
                            :id, :workspace_id, :resume_id, :target_entity_type, :target_entity_id,
                            :field_key, CAST(:payload AS jsonb), :profile_version
                        )
                        """
                    ),
                    {
                        "id": override_id,
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "target_entity_type": entity_type,
                        "target_entity_id": entity_id,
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
                        UPDATE resume_copy_overrides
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
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.override_saved",
                target_entity_type="resume_copy_override",
                target_entity_id=str(override_id),
                correlation_id=correlation_id,
            )
            row = await self._mapping(
                session,
                """
                SELECT * FROM resume_copy_overrides
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": override_id},
            )
        if row is None:
            raise _missing_resume()
        return _override_view(row)

    async def delete_override(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID, override_id: UUID
    ) -> None:
        await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            result = await session.execute(
                text(
                    """
                    DELETE FROM resume_copy_overrides
                    WHERE workspace_id = :workspace_id AND resume_id = :resume_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "resume_id": resume_id, "id": override_id},
            )
            if result.rowcount != 1:  # type: ignore[attr-defined]
                raise _missing_resume()

    async def promote_override(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        override_id: UUID,
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "profile:write")
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._mapping(
                session,
                """
                SELECT * FROM resume_copy_overrides
                WHERE workspace_id = :workspace_id AND resume_id = :resume_id AND id = :id
                """,
                {"workspace_id": workspace_id, "resume_id": resume_id, "id": override_id},
            )
            if row is None:
                raise _missing_resume()
            if _int(row["version"]) != version:
                raise _conflict()
            payload = _dict(row["override_payload_jsonb"])
            target_id = row["target_entity_id"]
            plain = payload.get("plain_text")
            rich = payload.get("rich_text_ast")
            promoted = await self._profiles.apply_promoted_field(
                session,
                user_id=user_id,
                workspace_id=workspace_id,
                target_entity_type=str(row["target_entity_type"]),
                target_entity_id=target_id if isinstance(target_id, UUID) else None,
                field_key=str(row["field_key"]),
                plain_text=plain if isinstance(plain, str) else None,
                rich_text_ast=rich if isinstance(rich, dict) else None,
                correlation_id=correlation_id,
            )
            await session.execute(
                text(
                    """
                    DELETE FROM resume_copy_overrides
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": override_id},
            )
            return {
                "resume_id": str(resume_id),
                "promoted": True,
                "field_key": row["field_key"],
                "canonical_text": promoted["text"],
                "profile_version": promoted["profile_version"],
            }

    async def preview(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            draft = await self._draft(session, workspace_id, resume_id)
            resume = _dict(draft["resume"])
            template = _dict(draft["template"])
            facts = await self._profiles.resume_source_facts(session, workspace_id)
            overrides = await self._override_rows_raw(session, workspace_id, resume_id)
            payload = assemble_snapshot(
                resume_id=str(resume_id),
                version_number=0,
                version_label="Draft",
                target_role_title=_optional_str(resume.get("target_role_title")),
                template=template,
                formatting_tokens=_dict(resume["formatting_tokens_jsonb"]),
                sections=_mappings(draft["sections"]),
                selections=_mappings(draft["item_selections"]),
                overrides=overrides,
                facts=facts,
            )
        payload["label"] = "Draft resume"
        payload.pop("copy_overrides", None)
        return payload

    async def create_version(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        *,
        version_label: str,
        export_formats: list[str],
        correlation_id: UUID,
    ) -> dict[str, object]:
        role = await self._allow(user_id, workspace_id, "resume:write")
        enabled = self._settings.enabled_resume_export_formats_set()
        formats = [_require_format(item, enabled) for item in export_formats]
        queued: list[tuple[UUID, str]] = []
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._resume(session, workspace_id, resume_id)
            template = await self._template(session, _uuid(current["pinned_template_version_id"]))
            facts = await self._profiles.resume_source_facts(session, workspace_id)
            sections = await self._section_rows(session, workspace_id, resume_id)
            selections = await self._selection_rows(session, workspace_id, resume_id)
            overrides = await self._override_rows_raw(session, workspace_id, resume_id)
            number = _int(current["latest_version_number"]) + 1
            payload = assemble_snapshot(
                resume_id=str(resume_id),
                version_number=number,
                version_label=version_label,
                target_role_title=_optional_str(current.get("target_role_title")),
                template=template,
                formatting_tokens=_dict(current["formatting_tokens_jsonb"]),
                sections=sections,
                selections=selections,
                overrides=overrides,
                facts=facts,
            )
            version_id = uuid7()
            await session.execute(
                text(
                    """
                    INSERT INTO resume_versions (
                        id, workspace_id, resume_id, version_number, version_label,
                        template_version_id, snapshot_payload_jsonb, content_checksum_sha256,
                        created_by_user_id
                    ) VALUES (
                        :id, :workspace_id, :resume_id, :version_number, :version_label,
                        :template_version_id, CAST(:payload AS jsonb), :checksum, :user_id
                    )
                    """
                ),
                {
                    "id": version_id,
                    "workspace_id": workspace_id,
                    "resume_id": resume_id,
                    "version_number": number,
                    "version_label": version_label,
                    "template_version_id": current["pinned_template_version_id"],
                    "payload": json.dumps(payload),
                    "checksum": snapshot_checksum(payload),
                    "user_id": user_id,
                },
            )
            await session.execute(
                text(
                    """
                    UPDATE resumes
                    SET latest_version_number = :number, version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"number": number, "workspace_id": workspace_id, "id": resume_id},
            )
            for export_format in formats:
                export_id = uuid7()
                await self._queue_row(
                    session, workspace_id, version_id, export_id, export_format, reset=False
                )
                queued.append((export_id, export_format))
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.version_saved",
                target_entity_type="resume_version",
                target_entity_id=str(version_id),
                correlation_id=correlation_id,
            )
            body = await self._version_body(session, workspace_id, resume_id, version_id)
        for export_id, export_format in queued:
            await self._enqueue(workspace_id, export_id, user_id, version_id, export_format)
        return body

    async def list_versions(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            await self._resume(session, workspace_id, resume_id)
            rows = await self._rows(
                session,
                """
                SELECT versions.id, versions.version_number, versions.version_label,
                       versions.created_at, template_versions.semver,
                       templates.display_name AS layout_name
                FROM resume_versions AS versions
                JOIN template_versions ON template_versions.id = versions.template_version_id
                JOIN templates ON templates.id = template_versions.template_id
                WHERE versions.workspace_id = :workspace_id AND versions.resume_id = :resume_id
                ORDER BY versions.version_number DESC
                """,
                {"workspace_id": workspace_id, "resume_id": resume_id},
            )
            items = []
            for row in rows:
                exports = await self._export_rows(session, workspace_id, _uuid(row["id"]))
                items.append({**_public(row), "exports": exports})
        return {
            "items": items,
            "page_info": {"limit": 50, "has_next_page": False, "next_cursor": None},
        }

    async def get_version(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID, version_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            return await self._version_body(session, workspace_id, resume_id, version_id)

    async def restore(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        version_id: UUID,
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        role = await self._allow(user_id, workspace_id, "resume:write")
        async with self._tenant(user_id, workspace_id) as session:
            current = await self._resume(session, workspace_id, resume_id)
            if _int(current["version"]) != version:
                raise _conflict()
            saved = await self._version_row(session, workspace_id, resume_id, version_id)
            snapshot = _dict(saved["snapshot_payload_jsonb"])
            before = snapshot_checksum(snapshot)
            if before != str(saved["content_checksum_sha256"]).strip():
                raise Problem(
                    409,
                    "RESUME_VERSION_IMMUTABLE",
                    "Saved version is unreadable",
                    "That saved version could not be restored.",
                )
            layout = _dict(snapshot.get("layout"))
            template_version_id = _uuid(layout.get("template_version_id"))
            template = await self._template(session, template_version_id)
            await session.execute(
                text(
                    """
                    DELETE FROM resume_section_configs
                    WHERE workspace_id = :workspace_id AND resume_id = :resume_id
                    """
                ),
                {"workspace_id": workspace_id, "resume_id": resume_id},
            )
            await session.execute(
                text(
                    """
                    DELETE FROM resume_copy_overrides
                    WHERE workspace_id = :workspace_id AND resume_id = :resume_id
                    """
                ),
                {"workspace_id": workspace_id, "resume_id": resume_id},
            )
            for section in _list(snapshot.get("sections")):
                if not isinstance(section, Mapping):
                    continue
                section_id = uuid7()
                await session.execute(
                    text(
                        """
                        INSERT INTO resume_section_configs (
                            id, workspace_id, resume_id, section_slot_key,
                            display_heading_override, is_visible, sort_order
                        ) VALUES (
                            :id, :workspace_id, :resume_id, :slot, :heading, :visible, :sort_order
                        )
                        """
                    ),
                    {
                        "id": section_id,
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "slot": section.get("slot_key"),
                        "heading": section.get("title"),
                        "visible": section.get("is_visible") is not False,
                        "sort_order": _int(section.get("sort_order")),
                    },
                )
                for item in _list(section.get("items")):
                    if not isinstance(item, Mapping):
                        continue
                    await session.execute(
                        text(
                            """
                            INSERT INTO resume_item_selections (
                                id, workspace_id, resume_id, section_config_id,
                                source_entity_type, source_entity_id,
                                selected_highlight_ids_jsonb, is_visible, sort_order
                            ) VALUES (
                                :id, :workspace_id, :resume_id, :section_id,
                                :entity_type, :entity_id, CAST(:highlights AS jsonb),
                                :visible, :sort_order
                            )
                            """
                        ),
                        {
                            "id": uuid7(),
                            "workspace_id": workspace_id,
                            "resume_id": resume_id,
                            "section_id": section_id,
                            "entity_type": item.get("source_entity_type"),
                            "entity_id": item.get("source_entity_id"),
                            "highlights": json.dumps(
                                {
                                    "schema_version": 1,
                                    "highlight_ids": [
                                        str(value)
                                        for value in _list(item.get("selected_highlight_ids"))
                                    ],
                                }
                            ),
                            "visible": item.get("is_visible") is not False,
                            "sort_order": _int(item.get("sort_order")),
                        },
                    )
            for override in _list(snapshot.get("copy_overrides")):
                if not isinstance(override, Mapping):
                    continue
                target = override.get("target_entity_id")
                await session.execute(
                    text(
                        """
                        INSERT INTO resume_copy_overrides (
                            id, workspace_id, resume_id, target_entity_type, target_entity_id,
                            field_key, override_payload_jsonb, based_on_profile_version
                        ) VALUES (
                            :id, :workspace_id, :resume_id, :entity_type, :entity_id,
                            :field_key, CAST(:payload AS jsonb), :profile_version
                        )
                        """
                    ),
                    {
                        "id": uuid7(),
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "entity_type": override.get("target_entity_type"),
                        "entity_id": None if target in {None, ""} else target,
                        "field_key": override.get("field_key"),
                        "payload": json.dumps(_dict(override.get("override_payload"))),
                        "profile_version": _int(override.get("based_on_profile_version")) or 1,
                    },
                )
            tokens = _dict(layout.get("formatting_tokens"))
            role_title = snapshot.get("target_role_title")
            await session.execute(
                text(
                    """
                    UPDATE resumes
                    SET template_id = :template_id,
                        pinned_template_version_id = :template_version_id,
                        formatting_tokens_jsonb = CAST(:formatting AS jsonb),
                        target_role_title = :target_role_title,
                        version = version + 1,
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                    """
                ),
                {
                    "template_id": template["template_id"],
                    "template_version_id": template["template_version_id"],
                    "formatting": json.dumps(tokens),
                    "target_role_title": role_title if isinstance(role_title, str) else None,
                    "workspace_id": workspace_id,
                    "id": resume_id,
                    "version": version,
                },
            )
            unchanged = await self._version_row(session, workspace_id, resume_id, version_id)
            if (
                str(unchanged["content_checksum_sha256"]).strip()
                != str(saved["content_checksum_sha256"]).strip()
            ):
                raise _conflict()
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role=role,
                workspace_id=workspace_id,
                action_key="resume.version_restored",
                target_entity_type="resume_version",
                target_entity_id=str(version_id),
                correlation_id=correlation_id,
            )
            return await self._draft(session, workspace_id, resume_id)

    async def request_export(
        self,
        user_id: UUID,
        workspace_id: UUID,
        resume_id: UUID,
        version_id: UUID,
        export_format: str,
    ) -> tuple[int, dict[str, object]]:
        await self._allow(user_id, workspace_id, "resume:write")
        normalized = _require_format(
            export_format, self._settings.enabled_resume_export_formats_set()
        )
        async with self._tenant(user_id, workspace_id) as session:
            await self._resume(session, workspace_id, resume_id)
            saved = await self._version_row(session, workspace_id, resume_id, version_id)
            existing = await self._mapping(
                session,
                """
                SELECT * FROM resume_export_artifacts
                WHERE workspace_id = :workspace_id
                  AND resume_version_id = :version_id
                  AND export_format = :export_format
                """,
                {
                    "workspace_id": workspace_id,
                    "version_id": version_id,
                    "export_format": normalized,
                },
            )
            if existing is not None and existing["status"] == "READY":
                key = existing.get("private_s3_key")
                if isinstance(key, str) and self._path(key).is_file():
                    return 200, _export_view(existing)
            export_id = uuid7() if existing is None else _uuid(existing["id"])
            await self._queue_row(
                session,
                workspace_id,
                _uuid(saved["id"]),
                export_id,
                normalized,
                reset=existing is not None,
            )
            view = await self._mapping(
                session,
                """
                SELECT * FROM resume_export_artifacts
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": export_id},
            )
        await self._enqueue(workspace_id, export_id, user_id, version_id, normalized)
        if view is None:
            raise _missing_resume()
        return 202, _export_view(view)

    async def export_status(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID, version_id: UUID, export_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            await self._version_row(session, workspace_id, resume_id, version_id)
            row = await self._export(session, workspace_id, version_id, export_id)
        return _export_view(row)

    async def download_descriptor(
        self, user_id: UUID, workspace_id: UUID, resume_id: UUID, version_id: UUID, export_id: UUID
    ) -> dict[str, object]:
        await self._allow(user_id, workspace_id, "resume:read")
        async with self._tenant(user_id, workspace_id) as session:
            await self._version_row(session, workspace_id, resume_id, version_id)
            row = await self._export(session, workspace_id, version_id, export_id)
        if row["status"] != "READY":
            raise Problem(
                409,
                "EXPORT_NOT_READY",
                "Export is not ready",
                "The PDF is not ready to download.",
            )
        expires = int((datetime.now(UTC) + timedelta(seconds=60)).timestamp())
        signature = self._sign(export_id, expires)
        url = (
            f"/api/v1/workspaces/{workspace_id}/resumes/{resume_id}"
            f"/versions/{version_id}/exports/{export_id}/content?exp={expires}&sig={signature}"
        )
        return {
            "export_id": str(export_id),
            "resume_version_id": str(version_id),
            "export_format": row["export_format"],
            "file_size_bytes": row["file_size_bytes"],
            "checksum_sha256": str(row["checksum_sha256"]).strip()
            if row["checksum_sha256"]
            else None,
            "download_url": url,
            "url_expires_at": datetime.fromtimestamp(expires, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    async def read_signed(
        self,
        workspace_id: UUID,
        resume_id: UUID,
        version_id: UUID,
        export_id: UUID,
        expires: int,
        signature: str,
    ) -> bytes:
        if expires < int(datetime.now(UTC).timestamp()) or not self._signature_ok(
            export_id, expires, signature
        ):
            raise _missing_resume()
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, export_id)
            row = await self._mapping(
                session,
                """
                SELECT artifacts.*
                FROM resume_export_artifacts AS artifacts
                JOIN resume_versions AS versions ON versions.id = artifacts.resume_version_id
                WHERE artifacts.workspace_id = :workspace_id
                  AND artifacts.id = :export_id
                  AND versions.resume_id = :resume_id
                  AND versions.id = :version_id
                """,
                {
                    "workspace_id": workspace_id,
                    "export_id": export_id,
                    "resume_id": resume_id,
                    "version_id": version_id,
                },
            )
        if (
            row is None
            or row["status"] != "READY"
            or not isinstance(row.get("private_s3_key"), str)
        ):
            raise _missing_resume()
        path = self._path(str(row["private_s3_key"]))
        if not path.is_file():
            raise _missing_resume()
        return path.read_bytes()

    async def render_queued_pdf(self, workspace_id: UUID, export_id: UUID, user_id: UUID) -> None:
        try:
            await self._render(workspace_id, export_id, user_id)
        except Exception:
            await self._mark_failed(workspace_id, export_id, user_id)
            raise

    async def _render(self, workspace_id: UUID, export_id: UUID, user_id: UUID) -> None:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            row = await self._mapping(
                session,
                """
                SELECT artifacts.*, versions.snapshot_payload_jsonb, versions.resume_id
                FROM resume_export_artifacts AS artifacts
                JOIN resume_versions AS versions
                  ON versions.workspace_id = artifacts.workspace_id
                 AND versions.id = artifacts.resume_version_id
                WHERE artifacts.workspace_id = :workspace_id AND artifacts.id = :id
                """,
                {"workspace_id": workspace_id, "id": export_id},
            )
            if row is None or row["export_format"] != "PDF":
                return
            key = row.get("private_s3_key")
            if row["status"] == "READY" and isinstance(key, str) and self._path(key).is_file():
                return
            snapshot = row["snapshot_payload_jsonb"]
            if not isinstance(snapshot, Mapping):
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "The saved version is empty."
                )
            payload = render_resume_pdf(snapshot)
            storage_key = (
                f"workspaces/{workspace_id}/resumes/{row['resume_id']}/"
                f"versions/{row['resume_version_id']}/{export_id}.pdf"
            )
            self._write(storage_key, payload)
            await session.execute(
                text(
                    """
                    UPDATE resume_export_artifacts
                    SET status = 'READY',
                        private_s3_key = :key,
                        file_size_bytes = :size,
                        checksum_sha256 = :checksum,
                        renderer_version = :renderer,
                        error_code = NULL,
                        completed_at = now(),
                        version = version + 1,
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {
                    "key": storage_key,
                    "size": len(payload),
                    "checksum": hashlib.sha256(payload).hexdigest(),
                    "renderer": renderer_version(),
                    "workspace_id": workspace_id,
                    "id": export_id,
                },
            )

    async def _mark_failed(self, workspace_id: UUID, export_id: UUID, user_id: UUID) -> None:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            await session.execute(
                text(
                    """
                    UPDATE resume_export_artifacts
                    SET status = 'FAILED', error_code = 'EXPORT_RENDER_FAILED',
                        version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id AND status <> 'READY'
                    """
                ),
                {"workspace_id": workspace_id, "id": export_id},
            )

    async def _queue_row(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        version_id: UUID,
        export_id: UUID,
        export_format: str,
        *,
        reset: bool,
    ) -> None:
        if reset:
            await session.execute(
                text(
                    """
                    UPDATE resume_export_artifacts
                    SET status = 'QUEUED', error_code = NULL, completed_at = NULL,
                        version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": export_id},
            )
            return
        await session.execute(
            text(
                """
                INSERT INTO resume_export_artifacts (
                    id, workspace_id, resume_version_id, export_format, status
                ) VALUES (
                    :id, :workspace_id, :version_id, :export_format, 'QUEUED'
                )
                """
            ),
            {
                "id": export_id,
                "workspace_id": workspace_id,
                "version_id": version_id,
                "export_format": export_format,
            },
        )

    async def _enqueue(
        self,
        workspace_id: UUID,
        export_id: UUID,
        user_id: UUID,
        version_id: UUID,
        export_format: str,
    ) -> None:
        if export_format != "PDF":
            return
        try:
            await self._queue.enqueue(
                "render_resume_export_pdf",
                str(workspace_id),
                str(export_id),
                str(user_id),
                job_id=f"exp:{version_id}:{export_format}",
            )
        except Exception:
            _logger.warning("resume.enqueue_failed", export_id=str(export_id))

    async def _seed_sections(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        resume_id: UUID,
        slots: list[str],
        facts: Mapping[str, object],
    ) -> None:
        for index, slot in enumerate(slots):
            section_id = uuid7()
            await session.execute(
                text(
                    """
                    INSERT INTO resume_section_configs (
                        id, workspace_id, resume_id, section_slot_key, sort_order
                    ) VALUES (
                        :id, :workspace_id, :resume_id, :slot, :sort_order
                    )
                    """
                ),
                {
                    "id": section_id,
                    "workspace_id": workspace_id,
                    "resume_id": resume_id,
                    "slot": slot,
                    "sort_order": index,
                },
            )
            for item_index, entity in enumerate(_entity_index(facts, slot).values()):
                highlights = [
                    str(row.get("id"))
                    for row in _list(entity.get("highlights"))
                    if isinstance(row, Mapping)
                ]
                await session.execute(
                    text(
                        """
                        INSERT INTO resume_item_selections (
                            id, workspace_id, resume_id, section_config_id,
                            source_entity_type, source_entity_id,
                            selected_highlight_ids_jsonb, sort_order
                        ) VALUES (
                            :id, :workspace_id, :resume_id, :section_id,
                            :entity_type, :entity_id, CAST(:highlights AS jsonb), :sort_order
                        )
                        """
                    ),
                    {
                        "id": uuid7(),
                        "workspace_id": workspace_id,
                        "resume_id": resume_id,
                        "section_id": section_id,
                        "entity_type": entity.get("entity_type"),
                        "entity_id": entity.get("id"),
                        "highlights": json.dumps(
                            {"schema_version": 1, "highlight_ids": highlights}
                        ),
                        "sort_order": item_index,
                    },
                )

    async def _draft(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID
    ) -> dict[str, object]:
        resume = await self._resume(session, workspace_id, resume_id)
        template = await self._template(session, _uuid(resume["pinned_template_version_id"]))
        sections = await self._section_rows(session, workspace_id, resume_id)
        selections = await self._selection_rows(session, workspace_id, resume_id)
        overrides = await self._override_rows(session, workspace_id, resume_id)
        facts = await self._profiles.resume_source_facts(session, workspace_id)
        latest = None
        if _int(resume["latest_version_number"]) > 0:
            latest_row = await self._mapping(
                session,
                """
                SELECT id, version_number, version_label, created_at
                FROM resume_versions
                WHERE workspace_id = :workspace_id
                  AND resume_id = :resume_id
                  AND version_number = :number
                """,
                {
                    "workspace_id": workspace_id,
                    "resume_id": resume_id,
                    "number": resume["latest_version_number"],
                },
            )
            latest = None if latest_row is None else _public(latest_row)
        return {
            "resume": _public(resume),
            "template": _template_view(template),
            "sections": [_public(row) for row in sections],
            "item_selections": [_public(row) for row in selections],
            "copy_overrides": overrides,
            "profile_items": _profile_catalog(facts),
            "enabled_export_formats": sorted(self._settings.enabled_resume_export_formats_set()),
            "latest_version": latest,
        }

    async def _version_body(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID, version_id: UUID
    ) -> dict[str, object]:
        row = await self._version_row(session, workspace_id, resume_id, version_id)
        exports = await self._export_rows(session, workspace_id, version_id)
        return {
            "id": str(row["id"]),
            "resume_id": str(resume_id),
            "version_number": row["version_number"],
            "version_label": row["version_label"],
            "template_version_id": str(row["template_version_id"]),
            "content_checksum_sha256": str(row["content_checksum_sha256"]).strip(),
            "created_at": _public(row)["created_at"],
            "snapshot": row["snapshot_payload_jsonb"],
            "exports": exports,
        }

    async def _version_row(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID, version_id: UUID
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT * FROM resume_versions
            WHERE workspace_id = :workspace_id AND resume_id = :resume_id AND id = :id
            """,
            {"workspace_id": workspace_id, "resume_id": resume_id, "id": version_id},
        )
        if row is None:
            raise Problem(
                422,
                "RESUME_VERSION_REQUIRED",
                "Save a version first",
                "Save a version before exporting or opening that history row.",
            )
        return row

    async def _export(
        self, session: AsyncSession, workspace_id: UUID, version_id: UUID, export_id: UUID
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT * FROM resume_export_artifacts
            WHERE workspace_id = :workspace_id AND resume_version_id = :version_id AND id = :id
            """,
            {"workspace_id": workspace_id, "version_id": version_id, "id": export_id},
        )
        if row is None:
            raise _missing_resume()
        return row

    async def _export_rows(
        self, session: AsyncSession, workspace_id: UUID, version_id: UUID
    ) -> list[dict[str, object]]:
        rows = await self._rows(
            session,
            """
            SELECT id, resume_version_id, export_format, status, file_size_bytes,
                   checksum_sha256, renderer_version, error_code, completed_at
            FROM resume_export_artifacts
            WHERE workspace_id = :workspace_id AND resume_version_id = :version_id
            ORDER BY export_format
            """,
            {"workspace_id": workspace_id, "version_id": version_id},
        )
        return [_export_view(row) for row in rows]

    async def _resume(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            "SELECT * FROM resumes WHERE workspace_id = :workspace_id AND id = :id",
            {"workspace_id": workspace_id, "id": resume_id},
        )
        if row is None:
            raise _missing_resume()
        return row

    async def _section(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID, section_id: UUID
    ) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT * FROM resume_section_configs
            WHERE workspace_id = :workspace_id AND resume_id = :resume_id AND id = :id
            """,
            {"workspace_id": workspace_id, "resume_id": resume_id, "id": section_id},
        )
        if row is None:
            raise _missing_resume()
        return row

    async def _section_rows(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID
    ) -> list[dict[str, object]]:
        return await self._rows(
            session,
            """
            SELECT * FROM resume_section_configs
            WHERE workspace_id = :workspace_id AND resume_id = :resume_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id, "resume_id": resume_id},
        )

    async def _selection_rows(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID
    ) -> list[dict[str, object]]:
        return await self._rows(
            session,
            """
            SELECT * FROM resume_item_selections
            WHERE workspace_id = :workspace_id AND resume_id = :resume_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id, "resume_id": resume_id},
        )

    async def _override_rows(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID
    ) -> list[dict[str, object]]:
        rows = await self._override_rows_raw(session, workspace_id, resume_id)
        return [_override_view(row) for row in rows]

    async def _override_rows_raw(
        self, session: AsyncSession, workspace_id: UUID, resume_id: UUID
    ) -> list[dict[str, object]]:
        return await self._rows(
            session,
            """
            SELECT * FROM resume_copy_overrides
            WHERE workspace_id = :workspace_id AND resume_id = :resume_id
            ORDER BY field_key, id
            """,
            {"workspace_id": workspace_id, "resume_id": resume_id},
        )

    async def _template(
        self, session: AsyncSession, version_id: UUID | None, slug: str | None = None
    ) -> dict[str, object]:
        if version_id is not None:
            row = await self._mapping(
                session,
                """
                SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                       templates.display_name, versions.id AS template_version_id,
                       versions.semver, versions.renderer_key, versions.slot_schema_jsonb
                FROM template_versions AS versions
                JOIN templates ON templates.id = versions.template_id
                WHERE versions.id = :id
                """,
                {"id": version_id},
            )
        else:
            row = await self._mapping(
                session,
                """
                SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                       templates.display_name, versions.id AS template_version_id,
                       versions.semver, versions.renderer_key, versions.slot_schema_jsonb
                FROM templates
                JOIN template_versions AS versions ON versions.id = templates.latest_version_id
                WHERE templates.slug = :slug AND templates.status = 'ACTIVE'
                """,
                {"slug": slug},
            )
        if row is None:
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "That resume layout was not found."
            )
        return row

    async def _template_by_id(self, session: AsyncSession, template_id: UUID) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                   templates.display_name, versions.id AS template_version_id,
                   versions.semver, versions.renderer_key, versions.slot_schema_jsonb
            FROM templates
            JOIN template_versions AS versions ON versions.id = templates.latest_version_id
            WHERE templates.id = :id AND templates.status = 'ACTIVE'
            """,
            {"id": template_id},
        )
        if row is None:
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "That resume layout was not found."
            )
        return row

    async def _allow(self, user_id: UUID, workspace_id: UUID, permission: str) -> str:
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
                "You cannot perform that resume action.",
                meta={"required_permission": permission},
            )
        return role

    @asynccontextmanager
    async def _tenant(self, user_id: UUID, workspace_id: UUID) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            yield session

    async def _rows(
        self, session: AsyncSession, statement: str, params: dict[str, object]
    ) -> list[dict[str, object]]:
        result = await session.execute(text(statement), params)
        rows = ({str(key): value for key, value in row.items()} for row in result.mappings())
        return [_public(row) for row in rows]

    async def _mapping(
        self, session: AsyncSession, statement: str, params: dict[str, object]
    ) -> dict[str, object] | None:
        result = await session.execute(text(statement), params)
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return {str(key): value for key, value in row.items()}

    def _sign(self, export_id: UUID, expires: int) -> str:
        secret = self._settings.session_secret.encode("utf-8")
        return hmac.new(secret, f"{export_id}.{expires}".encode(), hashlib.sha256).hexdigest()

    def _signature_ok(self, export_id: UUID, expires: int, signature: str) -> bool:
        if not signature:
            return False
        return secrets_match(signature, self._sign(export_id, expires))

    def _write(self, key: str, payload: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)

    def _path(self, key: str) -> Path:
        root = Path(self._settings.export_storage_dir).resolve()
        target = (root / key).resolve()
        if not target.is_relative_to(root):
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Storage key is not valid.")
        return target


def _require_format(export_format: str, enabled: frozenset[str]) -> str:
    try:
        return assert_export_format(export_format, enabled)
    except ExportFormatRejected as exc:
        if exc.code == "EXPORT_FORMAT_NOT_ENABLED":
            raise Problem(
                422,
                "EXPORT_FORMAT_NOT_ENABLED",
                "Export format is not enabled",
                "That export format is not enabled. PDF is the enabled format.",
            ) from exc
        raise Problem(
            422,
            "VALIDATION_ERROR",
            "Validation failed",
            "Choose a supported export format.",
        ) from exc


def _list_card(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "id": row["id"],
        "title": row["title"],
        "target_role_title": row["target_role_title"],
        "template_display_name": row["template_display_name"],
        "semver": row["semver"],
        "latest_version_number": row["latest_version_number"],
        "latest_version_label": row["latest_version_label"],
        "updated_at": row["updated_at"],
    }


def _template_view(row: Mapping[str, object]) -> dict[str, object]:
    return {
        "template_id": str(row["template_id"]),
        "template_version_id": str(row["template_version_id"]),
        "slug": row["slug"],
        "display_name": row["display_name"],
        "semver": row["semver"],
        "renderer_key": row["renderer_key"],
        "template_kind": row["template_kind"],
        "slot_schema_jsonb": row["slot_schema_jsonb"],
    }


def _export_view(row: Mapping[str, object]) -> dict[str, object]:
    public = _public(row)
    checksum = public.get("checksum_sha256")
    return {
        "id": public.get("id"),
        "resume_version_id": public.get("resume_version_id"),
        "export_format": public.get("export_format"),
        "status": public.get("status"),
        "file_size_bytes": public.get("file_size_bytes"),
        "checksum_sha256": checksum.strip() if isinstance(checksum, str) else checksum,
        "renderer_version": public.get("renderer_version"),
        "error_code": public.get("error_code"),
        "completed_at": public.get("completed_at"),
    }


def _override_view(row: Mapping[str, object]) -> dict[str, object]:
    public = _public(row)
    return {
        "id": public["id"],
        "target_entity_type": public["target_entity_type"],
        "target_entity_id": public["target_entity_id"],
        "field_key": public["field_key"],
        "override_payload": public["override_payload_jsonb"],
        "based_on_profile_version": public["based_on_profile_version"],
        "version": public["version"],
    }


def _profile_catalog(facts: Mapping[str, object]) -> dict[str, list[dict[str, object]]]:
    catalog: dict[str, list[dict[str, object]]] = {}
    for slot, (key, _entity_type) in _SLOT_ENTITY.items():
        rows = facts.get(key)
        items: list[dict[str, object]] = []
        if isinstance(rows, list):
            for row in rows:
                if not isinstance(row, Mapping):
                    continue
                label = (
                    row.get("role_title")
                    or row.get("title")
                    or row.get("name")
                    or row.get("institution_name")
                )
                highlights = [
                    {"id": str(item.get("id")), "text": item.get("text")}
                    for item in _list(row.get("highlights"))
                    if isinstance(item, Mapping)
                ]
                items.append(
                    {
                        "id": str(row.get("id")),
                        "label": label if isinstance(label, str) else "",
                        "entity_type": row.get("entity_type"),
                        "highlights": highlights,
                    }
                )
        catalog[slot] = items
    return catalog


def _entity_index(facts: Mapping[str, object], slot: str) -> dict[str, Mapping[str, object]]:
    spec = _SLOT_ENTITY.get(slot)
    if spec is None:
        return {}
    raw = facts.get(spec[0])
    found: dict[str, Mapping[str, object]] = {}
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, Mapping) and item.get("id") is not None:
                found[str(item["id"])] = item
    return found


def _string_list(value: object, key: str) -> list[str]:
    if not isinstance(value, Mapping):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Template schema is invalid.")
    raw = value.get(key)
    if not isinstance(raw, list) or not all(isinstance(item, str) for item in raw):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Template slots are invalid.")
    return [str(item) for item in raw]


def _mappings(value: object) -> list[Mapping[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, Mapping)]


def _list(value: object) -> list[object]:
    return value if isinstance(value, list) else []


def _dict(value: object) -> dict[str, object]:
    if not isinstance(value, Mapping):
        return {}
    return {str(key): item for key, item in value.items()}


def _public(row: Mapping[str, Any]) -> dict[str, object]:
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


def _int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return value


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _missing_resume() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Not found", "That resume was not found in this workspace."
    )


def _conflict() -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "Reload this draft and try again.",
    )
