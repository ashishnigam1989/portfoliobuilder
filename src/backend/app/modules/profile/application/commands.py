"""Profile collection commands. Section tables stay inside this workspace."""

import json
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from uuid import UUID

import structlog
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.problems import Problem
from app.core.rls import apply_tenant
from app.core.tokens import sha256_hex, uuid7
from app.modules.audit.application.service import AuditLogWriter
from app.modules.profile.application.catalog import (
    COLLECTIONS,
    PRESENCE_TABLES,
    CollectionSpec,
    FieldSpec,
)
from app.modules.profile.application.service import ProfileShellService
from app.modules.profile.domain.completeness import completeness, summary_present
from app.modules.profile.domain.dates import DateRangeRejected, validate_year_month_range
from app.modules.profile.domain.documents import (
    DocumentRejected,
    NarrativeRejected,
    validate_contact,
    validate_links,
    validate_location,
)

_logger = structlog.get_logger("profile")
_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
_YM = re.compile(r"^[0-9]{4}-(0[1-9]|1[0-2])$")
_CAREER = frozenset(
    {
        "STUDENT",
        "FRESHER",
        "WORKING_PROFESSIONAL",
        "DEVELOPER",
        "DESIGNER",
        "FREELANCER",
        "CONSULTANT",
        "FOUNDER",
        "OTHER",
    }
)
_SLOT_SOURCES: tuple[tuple[str, str, str, str], ...] = (
    ("EXPERIENCE", "profile_experiences", "role_title", "EXPERIENCE"),
    ("PROJECTS", "profile_projects", "title", "PROJECT"),
    ("SKILLS", "profile_skills", "name", "SKILL"),
    ("EDUCATION", "profile_educations", "institution_name", "EDUCATION"),
    ("CERTIFICATIONS", "profile_certifications", "name", "CERTIFICATION"),
    ("PUBLICATIONS", "profile_publications", "title", "PUBLICATION"),
    ("ACHIEVEMENTS", "profile_achievements", "title", "ACHIEVEMENT"),
    ("SERVICES", "profile_services", "service_title", "SERVICE"),
    ("TESTIMONIALS", "profile_testimonials", "quote_text", "TESTIMONIAL"),
    ("CUSTOM", "profile_custom_sections", "section_title", "CUSTOM_SECTION"),
)
_PROMOTABLE: dict[tuple[str, str], tuple[str, str, bool]] = {
    ("PROFILE", "headline"): ("professional_profiles", "headline", False),
    ("PROFILE", "summary"): ("professional_profiles", "summary_ast", True),
}
_PROMOTABLE.update(
    {
        (entity_type, column): (table, column, False)
        for _slot, table, column, entity_type in _SLOT_SOURCES
    }
)

_IMPORT_WARNING = {
    "schema_version": 1,
    "warnings": [
        {
            "code": "EXTRACTION_DISABLED",
            "message": "Automatic extraction is not enabled. Commit only facts you confirm.",
        }
    ],
}


class RoleLookup(Protocol):
    async def active_role(self, user_id: UUID, workspace_id: UUID) -> str | None: ...


class MediaGate(Protocol):
    async def require_asset(
        self,
        session: AsyncSession,
        *,
        workspace_id: UUID,
        media_id: UUID,
        purpose: str,
    ) -> None: ...


class JobQueue(Protocol):
    async def enqueue(self, name: str, *args: str) -> None: ...


class NarrativeSanitizer(Protocol):
    def __call__(self, value: object, *, max_bytes: int, max_chars: int) -> dict[str, object]: ...


class ProfileService:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        roles: RoleLookup,
        media: MediaGate,
        audit: AuditLogWriter,
        queue: JobQueue,
        rich_text: NarrativeSanitizer,
        shell: ProfileShellService | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._roles = roles
        self._media = media
        self._audit = audit
        self._queue = queue
        self._rich_text = rich_text
        self._shell = shell or ProfileShellService()

    async def get_aggregate(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            profile = await self._profile_row(session, workspace_id)
            profile_id = UUID(str(profile["id"]))
            experiences = await self._collection_rows(
                session, COLLECTIONS["experiences"], workspace_id, profile_id
            )
            projects = await self._collection_rows(
                session, COLLECTIONS["projects"], workspace_id, profile_id
            )
            sections = await self._collection_rows(
                session, COLLECTIONS["custom-sections"], workspace_id, profile_id
            )
            await self._attach_children(
                session,
                experiences,
                workspace_id,
                profile_id,
                owner_table="profile_experiences",
                child_table="profile_experience_highlights",
                owner_fk="experience_id",
                attr="highlights",
            )
            await self._attach_skill_ids(
                session,
                experiences,
                workspace_id,
                profile_id,
                "profile_experiences",
                "profile_experience_skills",
                "experience_id",
            )
            await self._attach_children(
                session,
                projects,
                workspace_id,
                profile_id,
                owner_table="profile_projects",
                child_table="profile_project_highlights",
                owner_fk="project_id",
                attr="highlights",
            )
            await self._attach_skill_ids(
                session,
                projects,
                workspace_id,
                profile_id,
                "profile_projects",
                "profile_project_skills",
                "project_id",
            )
            await self._attach_children(
                session,
                projects,
                workspace_id,
                profile_id,
                owner_table="profile_projects",
                child_table="profile_project_media",
                owner_fk="project_id",
                attr="media",
            )
            await self._attach_children(
                session,
                sections,
                workspace_id,
                profile_id,
                owner_table="profile_custom_sections",
                child_table="profile_custom_section_items",
                owner_fk="custom_section_id",
                attr="items",
            )
            return {
                "profile": profile,
                "experiences": experiences,
                "educations": await self._collection_rows(
                    session, COLLECTIONS["educations"], workspace_id, profile_id
                ),
                "skills": await self._collection_rows(
                    session, COLLECTIONS["skills"], workspace_id, profile_id
                ),
                "projects": projects,
                "certifications": await self._collection_rows(
                    session, COLLECTIONS["certifications"], workspace_id, profile_id
                ),
                "publications": await self._collection_rows(
                    session, COLLECTIONS["publications"], workspace_id, profile_id
                ),
                "achievements": await self._collection_rows(
                    session, COLLECTIONS["achievements"], workspace_id, profile_id
                ),
                "services": await self._collection_rows(
                    session, COLLECTIONS["services"], workspace_id, profile_id
                ),
                "testimonials": await self._collection_rows(
                    session, COLLECTIONS["testimonials"], workspace_id, profile_id
                ),
                "custom_sections": sections,
                "social_links": await self._collection_rows(
                    session, COLLECTIONS["social-links"], workspace_id, profile_id
                ),
            }

    async def update_root(
        self,
        user_id: UUID,
        workspace_id: UUID,
        payload: dict[str, object],
        version: int,
        correlation_id: UUID,
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        async with self._tenant(user_id, workspace_id) as session:
            profile_id = await self._require_profile_id(session, workspace_id)
            current = await self._mapping(
                session,
                """
                SELECT * FROM professional_profiles
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": profile_id},
            )
            if current is None:
                raise _missing_item()
            if _as_int(current["version"]) != version:
                raise _conflict()
            values = await self._root_values(session, workspace_id, payload)
            assignments = ", ".join(
                f"{_sql_name(key)} = {self._expr(key, value)}" for key, value in values.items()
            )
            params: dict[str, object] = {
                "workspace_id": workspace_id,
                "id": profile_id,
                "version": version,
            }
            params.update({key: _param(value) for key, value in values.items()})
            updated = await self._mapping(
                session,
                f"""
                UPDATE professional_profiles
                SET {assignments}, version = version + 1, updated_at = now()
                WHERE workspace_id = :workspace_id AND id = :id AND version = :version
                RETURNING *
                """,
                params,
            )
            if updated is None:
                raise _conflict()
            await self._write_score(session, workspace_id, profile_id, bump=False)
            await self._audit.append(
                session,
                actor_user_id=user_id,
                actor_role="WS_OWNER",
                workspace_id=workspace_id,
                action_key="profile.updated",
                target_entity_type="professional_profile",
                target_entity_id=str(profile_id),
                correlation_id=correlation_id,
            )
            refreshed = await self._profile_row(session, workspace_id)
            return refreshed

    async def list_profiles(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            rows = await session.execute(
                text(
                    """
                    SELECT id, is_primary, full_name, headline, completeness_score, version
                    FROM professional_profiles
                    WHERE workspace_id = :workspace_id
                    ORDER BY is_primary DESC, created_at ASC
                    """
                ),
                {"workspace_id": workspace_id},
            )
            return {"items": [_public(row) for row in rows.mappings()]}

    async def create_additional(self, user_id: UUID, workspace_id: UUID) -> None:
        await self._owner(user_id, workspace_id, write=True)
        if not self._settings.additional_profiles_enabled:
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Additional profiles are not enabled",
                "This workspace keeps a single primary profile.",
                meta={"open_question": "OQ-WS-03"},
            )
        async with self._tenant(user_id, workspace_id) as session:
            source = await self._profile_row(session, workspace_id)
            await session.execute(
                text(
                    """
                    INSERT INTO professional_profiles (
                        id, workspace_id, is_primary, full_name, career_stage, version
                    ) VALUES (
                        :id, :workspace_id, false, :full_name, :career_stage, 1
                    )
                    """
                ),
                {
                    "id": uuid7(),
                    "workspace_id": workspace_id,
                    "full_name": source["full_name"],
                    "career_stage": source.get("career_stage"),
                },
            )

    async def get_completeness(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            profile_id = await self._require_profile_id(session, workspace_id)
            score, breakdown, version = await self._write_score(
                session, workspace_id, profile_id, bump=False
            )
            return {
                "completeness_score": score,
                "completeness_breakdown_jsonb": breakdown,
                "profile_version": version,
            }

    async def dashboard_summary(self, user_id: UUID, workspace_id: UUID) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            profile = await self._profile_row(session, workspace_id)
            profile_id = UUID(str(profile["id"]))
            score, breakdown, _version = await self._write_score(
                session, workspace_id, profile_id, bump=False
            )
            actions: list[dict[str, object]] = []
            sections = breakdown.get("sections")
            if isinstance(sections, list):
                for section in sections:
                    if (
                        not isinstance(section, dict)
                        or section.get("present")
                        or not section.get("hint")
                    ):
                        continue
                    key = str(section.get("key"))
                    actions.append(
                        {
                            "action_code": f"ADD_{key.upper()}",
                            "section_key": key,
                            "label": section.get("hint"),
                        }
                    )
                    if len(actions) == 3:
                        break
            return {
                "profile_id": str(profile["id"]),
                "full_name": profile["full_name"],
                "headline": profile["headline"],
                "career_stage": profile["career_stage"],
                "completeness_score": score,
                "next_recommended_actions": actions,
                "updated_at": profile["updated_at"],
            }

    async def slot_items(self, session: AsyncSession, workspace_id: UUID) -> dict[str, object]:
        profile = await self._profile_row(session, workspace_id)
        profile_id = UUID(str(profile["id"]))
        slots: dict[str, list[dict[str, object]]] = {}
        for slot, table, column, entity_type in _SLOT_SOURCES:
            rows = (
                (
                    await session.execute(
                        text(
                            f"""
                            SELECT id, {_sql_name(column)} AS label, sort_order
                            FROM {_sql_name(table)}
                            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
                            ORDER BY sort_order, id
                            """
                        ),
                        {"workspace_id": workspace_id, "profile_id": profile_id},
                    )
                )
                .mappings()
                .all()
            )
            slots[slot] = [
                {
                    "id": str(row["id"]),
                    "label": row["label"],
                    "entity_type": entity_type,
                    "sort_order": row["sort_order"],
                }
                for row in rows
            ]
        return {"profile": profile, "slots": slots}

    async def publication_facts(
        self, session: AsyncSession, workspace_id: UUID
    ) -> dict[str, object]:
        """Privacy-filtered facts for a published snapshot. Private contact stays null."""

        bundled = await self.slot_items(session, workspace_id)
        profile = bundled["profile"]
        if not isinstance(profile, Mapping):
            raise _missing_item()
        contact_raw = profile.get("contact_preferences_jsonb")
        contact = contact_raw if isinstance(contact_raw, Mapping) else {}
        location_raw = profile.get("location_jsonb")
        location = location_raw if isinstance(location_raw, Mapping) else {}
        location_label = None
        if location.get("show_publicly_default") is True:
            pieces = (
                location.get("city"),
                location.get("region"),
                location.get("country_code"),
            )
            parts = [part for part in pieces if isinstance(part, str) and part.strip()]
            location_label = ", ".join(parts) if parts else None
        profile_id = profile["id"]
        links = (
            (
                await session.execute(
                    text(
                        """
                        SELECT platform, display_label, url
                        FROM profile_social_links
                        WHERE workspace_id = :workspace_id AND profile_id = :profile_id
                        ORDER BY sort_order, id
                        """
                    ),
                    {"workspace_id": workspace_id, "profile_id": profile_id},
                )
            )
            .mappings()
            .all()
        )
        labels: dict[str, str] = {}
        slots = bundled["slots"]
        if isinstance(slots, Mapping):
            for rows in slots.values():
                if not isinstance(rows, list):
                    continue
                for item in rows:
                    if not isinstance(item, Mapping):
                        continue
                    label = item.get("label")
                    key = f"{item['entity_type']}:{item['id']}"
                    labels[key] = label if isinstance(label, str) else ""
        avatar = profile.get("avatar_media_id")
        show_email = contact.get("show_public_email_on_web") is True
        show_phone = contact.get("show_phone_on_web") is True
        public_email = contact.get("public_email") if show_email else None
        phone = contact.get("phone_e164_or_local") if show_phone else None
        return {
            "full_name": profile.get("full_name"),
            "headline": profile.get("headline"),
            "summary_ast": profile.get("summary_ast"),
            "location_label": location_label,
            "avatar_media_id": None if avatar is None else str(avatar),
            "contact": {
                "public_email": public_email if isinstance(public_email, str) else None,
                "phone": phone if isinstance(phone, str) else None,
                "availability_status": contact.get("availability_status"),
                "cta_label": contact.get("cta_label"),
                "cta_url": contact.get("cta_url"),
            },
            "social_links": [
                {
                    "platform": row["platform"],
                    "label": row["display_label"] or row["platform"],
                    "url": row["url"],
                }
                for row in links
            ],
            "labels": labels,
        }

    async def resume_source_facts(
        self, session: AsyncSession, workspace_id: UUID
    ) -> dict[str, object]:
        """Canonical facts a resume snapshot may freeze. Callers already set the tenant."""

        profile = await self._profile_row(session, workspace_id)
        profile_id = UUID(str(profile["id"]))
        contact_raw = profile.get("contact_preferences_jsonb")
        contact = contact_raw if isinstance(contact_raw, Mapping) else {}
        email = contact.get("public_email")
        phone = contact.get("phone_e164_or_local")
        include_phone = contact.get("include_phone_on_resume") is not False
        params = {"workspace_id": workspace_id, "profile_id": profile_id}
        experiences = await self._fact_rows(
            session,
            """
            SELECT id, role_title, organization_name, location_label,
                   start_year_month, end_year_month, is_current
            FROM profile_experiences
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        experience_highlights = await self._fact_rows(
            session,
            """
            SELECT id, experience_id, highlight_text
            FROM profile_experience_highlights
            WHERE workspace_id = :workspace_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id},
        )
        projects = await self._fact_rows(
            session,
            """
            SELECT id, title, role_or_contribution, start_year_month, end_year_month
            FROM profile_projects
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        project_highlights = await self._fact_rows(
            session,
            """
            SELECT id, project_id, highlight_text
            FROM profile_project_highlights
            WHERE workspace_id = :workspace_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id},
        )
        skills = await self._fact_rows(
            session,
            """
            SELECT id, name, category
            FROM profile_skills
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        educations = await self._fact_rows(
            session,
            """
            SELECT id, institution_name, credential_type, field_of_study,
                   start_year_month, end_year_month
            FROM profile_educations
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        certifications = await self._fact_rows(
            session,
            """
            SELECT id, name, issuing_organization, issue_year_month
            FROM profile_certifications
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        publications = await self._fact_rows(
            session,
            """
            SELECT id, title, publisher_or_venue, published_year_month
            FROM profile_publications
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        achievements = await self._fact_rows(
            session,
            """
            SELECT id, title, issuer_or_venue, achieved_year_month
            FROM profile_achievements
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        custom_sections = await self._fact_rows(
            session,
            """
            SELECT id, section_title
            FROM profile_custom_sections
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        custom_items = await self._fact_rows(
            session,
            """
            SELECT id, custom_section_id, item_title, item_subtitle
            FROM profile_custom_section_items
            WHERE workspace_id = :workspace_id
            ORDER BY sort_order, id
            """,
            {"workspace_id": workspace_id},
        )
        links = await self._fact_rows(
            session,
            """
            SELECT platform, display_label, url
            FROM profile_social_links
            WHERE workspace_id = :workspace_id AND profile_id = :profile_id
            ORDER BY sort_order, id
            """,
            params,
        )
        return {
            "profile_id": str(profile_id),
            "profile_version": _as_int(profile["version"]),
            "full_name": profile.get("full_name"),
            "headline": profile.get("headline") or "",
            "summary_text": _plain_document(profile.get("summary_ast")),
            "email": email if isinstance(email, str) else None,
            "phone": phone if include_phone and isinstance(phone, str) else None,
            "location_label": _location_label(profile.get("location_jsonb")),
            "links": [
                {
                    "platform": row["platform"],
                    "label": row["display_label"] or row["platform"],
                    "url": row["url"],
                }
                for row in links
            ],
            "experiences": [_experience_fact(row, experience_highlights) for row in experiences],
            "projects": [_project_fact(row, project_highlights) for row in projects],
            "skills": [
                {
                    "id": str(row["id"]),
                    "name": row["name"],
                    "category": row["category"],
                    "entity_type": "SKILL",
                }
                for row in skills
            ],
            "educations": [_education_fact(row) for row in educations],
            "certifications": [
                {
                    "id": str(row["id"]),
                    "name": row["name"],
                    "title": row["name"],
                    "detail": row["issuing_organization"],
                    "dates": row["issue_year_month"] or "",
                    "entity_type": "CERTIFICATION",
                }
                for row in certifications
            ],
            "publications": [
                {
                    "id": str(row["id"]),
                    "title": row["title"],
                    "detail": row["publisher_or_venue"] or "",
                    "dates": row["published_year_month"] or "",
                    "entity_type": "PUBLICATION",
                }
                for row in publications
            ],
            "achievements": [
                {
                    "id": str(row["id"]),
                    "title": row["title"],
                    "detail": row["issuer_or_venue"] or "",
                    "dates": row["achieved_year_month"] or "",
                    "entity_type": "ACHIEVEMENT",
                }
                for row in achievements
            ],
            "custom_sections": [_custom_fact(row, custom_items) for row in custom_sections],
        }

    async def _fact_rows(
        self, session: AsyncSession, statement: str, params: Mapping[str, object]
    ) -> list[dict[str, object]]:
        result = await session.execute(text(statement), params)
        return [{str(key): value for key, value in row.items()} for row in result.mappings()]

    async def read_canonical(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        *,
        target_entity_type: str,
        target_entity_id: UUID | None,
        field_key: str,
    ) -> dict[str, object]:
        spec = _PROMOTABLE.get((target_entity_type, field_key))
        if spec is None:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "That field cannot be overridden or promoted.",
            )
        table, column, is_document = spec
        profile = await self._profile_row(session, workspace_id)
        profile_id = UUID(str(profile["id"]))
        if target_entity_type == "PROFILE":
            raw = profile["summary_ast"] if is_document else profile["headline"]
        else:
            if target_entity_id is None:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "That override needs a profile item id.",
                )
            found = await self._mapping(
                session,
                f"""
                SELECT {_sql_name(column)} AS value
                FROM {_sql_name(table)}
                WHERE workspace_id = :workspace_id AND profile_id = :profile_id AND id = :id
                """,
                {
                    "workspace_id": workspace_id,
                    "profile_id": profile_id,
                    "id": target_entity_id,
                },
            )
            if found is None:
                raise _missing_item()
            raw = found["value"]
        rendered = _canonical_text(raw, document=is_document)
        return {
            "text": rendered,
            "sha256": sha256_hex(rendered),
            "profile_version": _as_int(profile["version"]),
            "raw": raw if raw is not None else "",
        }

    async def apply_promoted_field(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        workspace_id: UUID,
        target_entity_type: str,
        target_entity_id: UUID | None,
        field_key: str,
        plain_text: str | None,
        rich_text_ast: dict[str, object] | None,
        correlation_id: UUID,
    ) -> dict[str, object]:
        spec = _PROMOTABLE.get((target_entity_type, field_key))
        if spec is None:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "That field cannot be promoted.",
            )
        table, column, is_document = spec
        profile = await self._profile_row(session, workspace_id)
        profile_id = UUID(str(profile["id"]))
        if is_document:
            if rich_text_ast is None:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Summary text is required."
                )
            stored: object = self._rich_text(rich_text_ast, max_bytes=32768, max_chars=8000)
            rendered = _canonical_text(stored, document=True)
        else:
            if plain_text is None or not plain_text.strip():
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Promoted text is required."
                )
            stored = plain_text.strip()
            if len(stored) > 240:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Promoted text is too long."
                )
            rendered = stored
        if target_entity_type == "PROFILE":
            target_id = profile_id
            where = "workspace_id = :workspace_id AND id = :id AND is_primary = true"
        else:
            if target_entity_id is None:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "That promotion needs a profile item id.",
                )
            target_id = target_entity_id
            where = "workspace_id = :workspace_id AND profile_id = :profile_id AND id = :id"
        expression = "CAST(:stored AS jsonb)" if is_document else ":stored"
        updated = await session.execute(
            text(
                f"""
                UPDATE {_sql_name(table)}
                SET {_sql_name(column)} = {expression},
                    version = version + 1,
                    updated_at = now()
                WHERE {where}
                """
            ),
            {
                "stored": json.dumps(stored) if is_document else stored,
                "workspace_id": workspace_id,
                "profile_id": profile_id,
                "id": target_id,
            },
        )
        if updated.rowcount != 1:  # type: ignore[attr-defined]
            raise _missing_item()
        if target_entity_type == "PROFILE":
            await self._write_score(session, workspace_id, profile_id, bump=False)
        await self._audit.append(
            session,
            actor_user_id=user_id,
            actor_role="WS_OWNER",
            workspace_id=workspace_id,
            action_key="profile.promoted_from_portfolio",
            target_entity_type=target_entity_type.lower(),
            target_entity_id=str(target_id),
            correlation_id=correlation_id,
        )
        fresh = await self.read_canonical(
            session,
            workspace_id,
            target_entity_type=target_entity_type,
            target_entity_id=None if target_entity_type == "PROFILE" else target_id,
            field_key=field_key,
        )
        fresh["promoted_text"] = rendered
        return fresh

    async def list_items(
        self, user_id: UUID, workspace_id: UUID, key: str, parent_id: UUID | None = None
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=False)
        spec = _spec(key)
        async with self._tenant(user_id, workspace_id) as session:
            profile_id = await self._require_profile_id(session, workspace_id)
            parent = await self._parent(session, spec, workspace_id, profile_id, parent_id)
            return {
                "items": await self._collection_rows(session, spec, workspace_id, parent),
            }

    async def create_item(
        self,
        user_id: UUID,
        workspace_id: UUID,
        key: str,
        payload: dict[str, object],
        *,
        parent_id: UUID | None = None,
        highlights: list[str] | None = None,
        skill_ids: list[UUID] | None = None,
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        spec = _spec(key)
        try:
            async with self._tenant(user_id, workspace_id) as session:
                profile_id = await self._require_profile_id(session, workspace_id)
                parent = await self._parent(session, spec, workspace_id, profile_id, parent_id)
                item, profile_version = await self._insert(
                    session,
                    spec,
                    workspace_id,
                    profile_id,
                    parent,
                    payload,
                    highlights=highlights,
                    skill_ids=skill_ids,
                )
                return {"item": item, "profile_version": profile_version}
        except IntegrityError as exc:
            raise _translate(exc) from exc

    async def update_item(
        self,
        user_id: UUID,
        workspace_id: UUID,
        key: str,
        item_id: UUID,
        payload: dict[str, object],
        version: int,
        *,
        parent_id: UUID | None = None,
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        spec = _spec(key)
        try:
            async with self._tenant(user_id, workspace_id) as session:
                profile_id = await self._require_profile_id(session, workspace_id)
                parent = await self._parent(session, spec, workspace_id, profile_id, parent_id)
                current = await self._one_item(session, spec, workspace_id, parent, item_id)
                if current is None:
                    raise _missing_item()
                if _as_int(current["version"]) != version:
                    raise _conflict()
                merged = dict(current)
                merged.update(payload)
                values = await self._values(session, workspace_id, spec, payload)
                self._dates(spec, merged)
                if not values:
                    raise Problem(
                        422, "VALIDATION_ERROR", "Validation failed", "No fields were provided."
                    )
                assignments = ", ".join(
                    f"{_sql_name(name)} = {self._expr(name, value)}"
                    for name, value in values.items()
                )
                params: dict[str, object] = {
                    "workspace_id": workspace_id,
                    "id": item_id,
                    "parent": parent,
                    "version": version,
                }
                params.update({name: _param(value) for name, value in values.items()})
                if spec.normalize_name and "name" in values:
                    assignments += ", name_normalized = :name_normalized"
                    params["name_normalized"] = str(values["name"]).casefold().strip()
                updated = await self._mapping(
                    session,
                    f"""
                    UPDATE {_sql_name(spec.table)}
                    SET {assignments}, version = version + 1, updated_at = now()
                    WHERE workspace_id = :workspace_id
                      AND {_sql_name(spec.parent_column)} = :parent
                      AND id = :id AND version = :version
                    RETURNING *
                    """,
                    params,
                )
                if updated is None:
                    raise _conflict()
                profile_version = await self._touch(session, workspace_id, profile_id)
                return {"item": updated, "profile_version": profile_version}
        except IntegrityError as exc:
            raise _translate(exc) from exc

    async def delete_item(
        self,
        user_id: UUID,
        workspace_id: UUID,
        key: str,
        item_id: UUID,
        *,
        parent_id: UUID | None = None,
    ) -> None:
        await self._owner(user_id, workspace_id, write=True)
        spec = _spec(key)
        async with self._tenant(user_id, workspace_id) as session:
            profile_id = await self._require_profile_id(session, workspace_id)
            parent = await self._parent(session, spec, workspace_id, profile_id, parent_id)
            deleted = await session.scalar(
                text(
                    f"""
                    DELETE FROM {_sql_name(spec.table)}
                    WHERE workspace_id = :workspace_id
                      AND {_sql_name(spec.parent_column)} = :parent
                      AND id = :id
                    RETURNING id
                    """
                ),
                {"workspace_id": workspace_id, "parent": parent, "id": item_id},
            )
            if deleted is None:
                raise _missing_item()
            await self._touch(session, workspace_id, profile_id)

    async def reorder(
        self,
        user_id: UUID,
        workspace_id: UUID,
        key: str,
        ordered_ids: list[UUID],
        *,
        parent_id: UUID | None = None,
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        spec = _spec(key)
        async with self._tenant(user_id, workspace_id) as session:
            profile_id = await self._require_profile_id(session, workspace_id)
            parent = await self._parent(session, spec, workspace_id, profile_id, parent_id)
            rows = await session.execute(
                text(
                    f"""
                    SELECT id FROM {_sql_name(spec.table)}
                    WHERE workspace_id = :workspace_id AND {_sql_name(spec.parent_column)} = :parent
                    """
                ),
                {"workspace_id": workspace_id, "parent": parent},
            )
            current = [row[0] for row in rows]
            if len(ordered_ids) != len(current) or set(ordered_ids) != set(current):
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Reorder must include every item in this collection once.",
                )
            for index, item_id in enumerate(ordered_ids, start=1):
                await session.execute(
                    text(
                        f"""
                        UPDATE {_sql_name(spec.table)}
                        SET sort_order = :sort_order, version = version + 1, updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id
                        """
                    ),
                    {"sort_order": index * 1000, "workspace_id": workspace_id, "id": item_id},
                )
            profile_version = await self._touch(session, workspace_id, profile_id)
            return {"updated_count": len(ordered_ids), "profile_version": profile_version}

    async def replace_skill_links(
        self,
        user_id: UUID,
        workspace_id: UUID,
        *,
        owner_key: str,
        owner_id: UUID,
        skill_ids: list[UUID],
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        table = (
            "profile_experience_skills" if owner_key == "experiences" else "profile_project_skills"
        )
        column = "experience_id" if owner_key == "experiences" else "project_id"
        owner = COLLECTIONS[owner_key]
        if len(skill_ids) != len(set(skill_ids)):
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Skill ids must be unique.")
        try:
            async with self._tenant(user_id, workspace_id) as session:
                profile_id = await self._require_profile_id(session, workspace_id)
                await self._owned_row(session, owner.table, workspace_id, profile_id, owner_id)
                await self._skills_belong(session, workspace_id, profile_id, skill_ids)
                await session.execute(
                    text(
                        f"""
                        DELETE FROM {table}
                        WHERE workspace_id = :workspace_id AND {column} = :owner_id
                        """
                    ),
                    {"workspace_id": workspace_id, "owner_id": owner_id},
                )
                for index, skill_id in enumerate(skill_ids, start=1):
                    await session.execute(
                        text(
                            f"""
                            INSERT INTO {table} (workspace_id, {column}, skill_id, sort_order)
                            VALUES (:workspace_id, :owner_id, :skill_id, :sort_order)
                            """
                        ),
                        {
                            "workspace_id": workspace_id,
                            "owner_id": owner_id,
                            "skill_id": skill_id,
                            "sort_order": index * 1000,
                        },
                    )
                profile_version = await self._touch(session, workspace_id, profile_id)
                return {
                    "skill_ids": [str(item) for item in skill_ids],
                    "profile_version": profile_version,
                }
        except IntegrityError as exc:
            raise _translate(exc) from exc

    async def replace_project_media(
        self,
        user_id: UUID,
        workspace_id: UUID,
        project_id: UUID,
        items: list[dict[str, object]],
    ) -> dict[str, object]:
        await self._owner(user_id, workspace_id, write=True)
        if len(items) > 10:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "A project can show at most 10 visuals.",
            )
        try:
            async with self._tenant(user_id, workspace_id) as session:
                profile_id = await self._require_profile_id(session, workspace_id)
                await self._owned_row(
                    session, "profile_projects", workspace_id, profile_id, project_id
                )
                await session.execute(
                    text(
                        """
                        DELETE FROM profile_project_media
                        WHERE workspace_id = :workspace_id AND project_id = :project_id
                        """
                    ),
                    {"workspace_id": workspace_id, "project_id": project_id},
                )
                stored: list[dict[str, object]] = []
                for index, item in enumerate(items, start=1):
                    media_id = _uuid(item.get("media_asset_id"), "media_asset_id")
                    await self._media.require_asset(
                        session,
                        workspace_id=workspace_id,
                        media_id=media_id,
                        purpose="PROJECT_VISUAL",
                    )
                    caption = item.get("caption")
                    if caption is not None and (not isinstance(caption, str) or len(caption) > 200):
                        raise Problem(
                            422, "VALIDATION_ERROR", "Validation failed", "Caption is too long."
                        )
                    await session.execute(
                        text(
                            """
                            INSERT INTO profile_project_media (
                                workspace_id, project_id, media_asset_id, caption, sort_order
                            ) VALUES (
                                :workspace_id, :project_id, :media_asset_id, :caption, :sort_order
                            )
                            """
                        ),
                        {
                            "workspace_id": workspace_id,
                            "project_id": project_id,
                            "media_asset_id": media_id,
                            "caption": caption,
                            "sort_order": index * 1000,
                        },
                    )
                    stored.append(
                        {
                            "media_asset_id": str(media_id),
                            "caption": caption,
                            "sort_order": index * 1000,
                        }
                    )
                profile_version = await self._touch(session, workspace_id, profile_id)
                return {"items": stored, "profile_version": profile_version}
        except IntegrityError as exc:
            raise _translate(exc) from exc

    async def create_import(
        self, user_id: UUID, workspace_id: UUID, source_media_id: UUID
    ) -> dict[str, object]:
        self._require_import_flag()
        await self._owner(user_id, workspace_id, write=True)
        async with self._tenant(user_id, workspace_id) as session:
            profile_id = await self._require_profile_id(session, workspace_id)
            await self._media.require_asset(
                session,
                workspace_id=workspace_id,
                media_id=source_media_id,
                purpose="RESUME_IMPORT_DOC",
            )
            staging_id = uuid7()
            expires_at = datetime.now(UTC) + timedelta(days=self._settings.profile_import_ttl_days)
            await session.execute(
                text(
                    """
                    INSERT INTO profile_import_stagings (
                        id, workspace_id, profile_id, source_media_id, import_source_type,
                        status, extracted_payload_jsonb, ambiguity_warnings_jsonb, expires_at
                    ) VALUES (
                        :id, :workspace_id, :profile_id, :source_media_id, 'RESUME_PDF_MEDIA',
                        'QUEUED', CAST(:payload AS jsonb), CAST(:warnings AS jsonb), :expires_at
                    )
                    """
                ),
                {
                    "id": staging_id,
                    "workspace_id": workspace_id,
                    "profile_id": profile_id,
                    "source_media_id": source_media_id,
                    "payload": json.dumps({"schema_version": 1, "sections": {}}),
                    "warnings": json.dumps({"schema_version": 1, "warnings": []}),
                    "expires_at": expires_at,
                },
            )
        await self._enqueue(
            "parse_staged_resume_import", str(workspace_id), str(staging_id), str(user_id)
        )
        return {"staging_id": str(staging_id), "status": "QUEUED"}

    async def parse_import(self, workspace_id: UUID, staging_id: UUID, user_id: UUID) -> None:
        """Move a staged import to review. This never inserts profile collection rows."""

        async with self._tenant(user_id, workspace_id) as session:
            status = await session.scalar(
                text(
                    """
                    SELECT status FROM profile_import_stagings
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {"workspace_id": workspace_id, "id": staging_id},
            )
            if status not in {"QUEUED", "PARSING"}:
                return
            await session.execute(
                text(
                    """
                    UPDATE profile_import_stagings
                    SET status = 'PENDING_USER_REVIEW',
                        ambiguity_warnings_jsonb = CAST(:warnings AS jsonb),
                        updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                    """
                ),
                {
                    "warnings": json.dumps(_IMPORT_WARNING),
                    "workspace_id": workspace_id,
                    "id": staging_id,
                },
            )

    async def get_import(
        self, user_id: UUID, workspace_id: UUID, staging_id: UUID
    ) -> dict[str, object]:
        self._require_import_flag()
        await self._owner(user_id, workspace_id, write=False)
        async with self._tenant(user_id, workspace_id) as session:
            row = await self._mapping(
                session,
                """
                SELECT * FROM profile_import_stagings
                WHERE workspace_id = :workspace_id AND id = :id
                """,
                {"workspace_id": workspace_id, "id": staging_id},
            )
            if row is None:
                raise _missing_item()
            return row

    async def curate_import(
        self,
        user_id: UUID,
        workspace_id: UUID,
        staging_id: UUID,
        payload: dict[str, object],
    ) -> dict[str, object]:
        self._require_import_flag()
        await self._owner(user_id, workspace_id, write=True)
        if payload.get("schema_version") != 1 or len(json.dumps(payload)) > 65536:
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "Staged payload is not valid."
            )
        async with self._tenant(user_id, workspace_id) as session:
            updated = await self._mapping(
                session,
                """
                UPDATE profile_import_stagings
                SET extracted_payload_jsonb = CAST(:payload AS jsonb), updated_at = now()
                WHERE workspace_id = :workspace_id AND id = :id AND status = 'PENDING_USER_REVIEW'
                RETURNING *
                """,
                {
                    "payload": json.dumps(payload),
                    "workspace_id": workspace_id,
                    "id": staging_id,
                },
            )
            if updated is None:
                raise _missing_item()
            return updated

    async def commit_import(
        self,
        user_id: UUID,
        workspace_id: UUID,
        staging_id: UUID,
        sections: dict[str, list[dict[str, object]]],
        correlation_id: UUID,
    ) -> dict[str, object]:
        self._require_import_flag()
        await self._owner(user_id, workspace_id, write=True)
        counts: dict[str, int] = {}
        try:
            async with self._tenant(user_id, workspace_id) as session:
                profile_id = await self._require_profile_id(session, workspace_id)
                status = await session.scalar(
                    text(
                        """
                        SELECT status FROM profile_import_stagings
                        WHERE workspace_id = :workspace_id AND id = :id
                        """
                    ),
                    {"workspace_id": workspace_id, "id": staging_id},
                )
                if status != "PENDING_USER_REVIEW":
                    raise Problem(
                        409,
                        "VALIDATION_ERROR",
                        "Import is not waiting for review",
                        "Commit is only available while the import is pending review.",
                    )
                for key, items in sections.items():
                    spec = COLLECTIONS.get(key)
                    if spec is None or spec.owner_table is not None:
                        raise Problem(
                            422, "VALIDATION_ERROR", "Validation failed", "Unknown import section."
                        )
                    for item in items:
                        highlights = _string_list(item.pop("highlights", None))
                        raw_skills = item.pop("skill_ids", None)
                        skill_ids = _uuid_list(raw_skills) if raw_skills is not None else None
                        await self._insert(
                            session,
                            spec,
                            workspace_id,
                            profile_id,
                            profile_id,
                            item,
                            highlights=highlights,
                            skill_ids=skill_ids,
                            touch=False,
                        )
                    counts[key] = len(items)
                marked = await session.scalar(
                    text(
                        """
                        UPDATE profile_import_stagings
                        SET status = 'COMMITTED',
                            committed_by_user_id = :user_id,
                            committed_at = now(),
                            updated_at = now()
                        WHERE workspace_id = :workspace_id AND id = :id
                          AND status = 'PENDING_USER_REVIEW'
                        RETURNING id
                        """
                    ),
                    {"user_id": user_id, "workspace_id": workspace_id, "id": staging_id},
                )
                if marked is None:
                    raise _missing_item()
                score, _breakdown, profile_version = await self._write_score(
                    session, workspace_id, profile_id, bump=True
                )
                await self._audit.append(
                    session,
                    actor_user_id=user_id,
                    actor_role="WS_OWNER",
                    workspace_id=workspace_id,
                    action_key="profile.import.committed",
                    target_entity_type="profile_import_staging",
                    target_entity_id=str(staging_id),
                    correlation_id=correlation_id,
                )
                return {
                    "committed_counts": counts,
                    "updated_completeness_score": score,
                    "profile_version": profile_version,
                }
        except IntegrityError as exc:
            raise _translate(exc) from exc

    async def discard_import(self, user_id: UUID, workspace_id: UUID, staging_id: UUID) -> None:
        self._require_import_flag()
        await self._owner(user_id, workspace_id, write=True)
        async with self._tenant(user_id, workspace_id) as session:
            updated = await session.scalar(
                text(
                    """
                    UPDATE profile_import_stagings
                    SET status = 'DISCARDED', updated_at = now()
                    WHERE workspace_id = :workspace_id AND id = :id
                      AND status IN ('QUEUED', 'PARSING', 'PENDING_USER_REVIEW', 'FAILED')
                    RETURNING id
                    """
                ),
                {"workspace_id": workspace_id, "id": staging_id},
            )
            if updated is None:
                raise _missing_item()

    async def _insert(
        self,
        session: AsyncSession,
        spec: CollectionSpec,
        workspace_id: UUID,
        profile_id: UUID,
        parent: UUID,
        payload: dict[str, object],
        *,
        highlights: list[str] | None,
        skill_ids: list[UUID] | None,
        touch: bool = True,
    ) -> tuple[dict[str, object], int]:
        if spec.table.endswith("_highlights"):
            count = await session.scalar(
                text(
                    f"""
                    SELECT count(*) FROM {_sql_name(spec.table)}
                    WHERE workspace_id = :workspace_id AND {_sql_name(spec.parent_column)} = :parent
                    """
                ),
                {"workspace_id": workspace_id, "parent": parent},
            )
            if int(count or 0) >= 20:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "An item can have at most 20 highlights.",
                )
        values = await self._values(session, workspace_id, spec, payload, require_all=True)
        self._dates(spec, values)
        if spec.normalize_name and isinstance(values.get("name"), str):
            values["name_normalized"] = str(values["name"]).casefold().strip()
        sort_order = await session.scalar(
            text(
                f"""
                SELECT COALESCE(MAX(sort_order), 0) + 1000 FROM {_sql_name(spec.table)}
                WHERE workspace_id = :workspace_id AND {_sql_name(spec.parent_column)} = :parent
                """
            ),
            {"workspace_id": workspace_id, "parent": parent},
        )
        item_id = uuid7()
        columns = ["id", "workspace_id", spec.parent_column, "sort_order", *values]
        expressions = [":id", ":workspace_id", ":parent", ":sort_order"]
        params: dict[str, object] = {
            "id": item_id,
            "workspace_id": workspace_id,
            "parent": parent,
            "sort_order": int(sort_order or 1000),
        }
        for name, value in values.items():
            expressions.append(self._expr(name, value))
            params[name] = _param(value)
        inserted = await self._mapping(
            session,
            f"""
            INSERT INTO {_sql_name(spec.table)} (
                {", ".join(_sql_name(column) for column in columns)}
            )
            VALUES ({", ".join(expressions)})
            RETURNING *
            """,
            params,
        )
        if inserted is None:
            raise _missing_item()
        if highlights and spec.key not in {"experiences", "projects"}:
            raise Problem(
                422,
                "VALIDATION_ERROR",
                "Validation failed",
                "This section does not take highlights.",
            )
        if skill_ids and spec.key not in {"experiences", "projects"}:
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "This section does not take skills."
            )
        if highlights:
            if len(highlights) > 20:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "An item can have at most 20 highlights.",
                )
            highlight_key = (
                "experience-highlights" if spec.key == "experiences" else "project-highlights"
            )
            highlight_spec = COLLECTIONS[highlight_key]
            for line in highlights:
                await self._insert(
                    session,
                    highlight_spec,
                    workspace_id,
                    profile_id,
                    item_id,
                    {"highlight_text": line},
                    highlights=None,
                    skill_ids=None,
                    touch=False,
                )
        if skill_ids:
            await self._skills_belong(session, workspace_id, profile_id, skill_ids)
            table = (
                "profile_experience_skills"
                if spec.key == "experiences"
                else "profile_project_skills"
            )
            column = "experience_id" if spec.key == "experiences" else "project_id"
            for index, skill_id in enumerate(skill_ids, start=1):
                await session.execute(
                    text(
                        f"""
                        INSERT INTO {table} (workspace_id, {column}, skill_id, sort_order)
                        VALUES (:workspace_id, :owner_id, :skill_id, :sort_order)
                        """
                    ),
                    {
                        "workspace_id": workspace_id,
                        "owner_id": item_id,
                        "skill_id": skill_id,
                        "sort_order": index * 1000,
                    },
                )
        profile_version = await self._touch(session, workspace_id, profile_id) if touch else 0
        return inserted, profile_version

    async def _values(
        self,
        session: AsyncSession,
        workspace_id: UUID,
        spec: CollectionSpec,
        payload: dict[str, object],
        *,
        require_all: bool = False,
    ) -> dict[str, object]:
        known = {field.name: field for field in spec.fields}
        unknown = set(payload) - set(known)
        if unknown:
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Unknown profile field.")
        if require_all:
            missing = [
                field.name for field in spec.fields if field.required and field.name not in payload
            ]
            if missing:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "A required field is missing."
                )
        values: dict[str, object] = {}
        for name, raw in payload.items():
            if raw is None and not known[name].required:
                values[name] = None
                continue
            values[name] = await self._coerce(session, workspace_id, known[name], raw)
        return values

    async def _coerce(
        self, session: AsyncSession, workspace_id: UUID, field: FieldSpec, raw: object
    ) -> object:
        if field.kind == "text":
            if not isinstance(raw, str) or not raw.strip() or len(raw.strip()) > field.max_length:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", f"{field.name} is not valid."
                )
            return raw.strip()
        if field.kind == "enum":
            if not isinstance(raw, str) or raw not in field.choices:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", f"{field.name} is not valid."
                )
            return raw
        if field.kind == "ym":
            if not isinstance(raw, str) or _YM.fullmatch(raw) is None:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", f"{field.name} must be YYYY-MM."
                )
            return raw
        if field.kind == "bool":
            if not isinstance(raw, bool):
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    f"{field.name} must be true or false.",
                )
            return raw
        if field.kind == "rich":
            try:
                return self._rich_text(raw, max_bytes=field.rich_bytes, max_chars=field.rich_chars)
            except NarrativeRejected as exc:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Rich text contains a disallowed node, event handler, or URL.",
                ) from exc
        if field.kind == "url":
            if (
                not isinstance(raw, str)
                or len(raw) > field.max_length
                or not raw.startswith(("https://", "http://"))
            ):
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    f"{field.name} must be an http(s) URL.",
                )
            return raw
        if field.kind == "number":
            if (
                isinstance(raw, bool)
                or not isinstance(raw, int | float)
                or not 0 <= float(raw) <= 80
            ):
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", f"{field.name} is not valid."
                )
            return float(raw)
        if field.kind == "links":
            try:
                return validate_links(raw)
            except DocumentRejected as exc:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Project links are not valid."
                ) from exc
        if field.kind == "media":
            media_id = _uuid(raw, field.name)
            await self._media.require_asset(
                session, workspace_id=workspace_id, media_id=media_id, purpose=field.media_purpose
            )
            return media_id
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Unsupported field.")

    def _dates(self, spec: CollectionSpec, values: Mapping[str, object]) -> None:
        if spec.date_start is not None and spec.date_end is not None:
            try:
                validate_year_month_range(
                    _optional_str(values.get(spec.date_start)),
                    _optional_str(values.get(spec.date_end)),
                    is_current=bool(values.get("is_current")),
                    start_required=spec.start_required,
                )
            except DateRangeRejected as exc:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "The start month must be on or before the end month.",
                ) from exc
        if spec.month_pair is not None:
            start_name, end_name = spec.month_pair
            start = _optional_str(values.get(start_name))
            end = _optional_str(values.get(end_name))
            if start is not None and end is not None and start > end:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "The start month must be on or before the end month.",
                )

    async def _root_values(
        self, session: AsyncSession, workspace_id: UUID, payload: dict[str, object]
    ) -> dict[str, object]:
        allowed = {
            "full_name",
            "headline",
            "career_stage",
            "summary_ast",
            "location_jsonb",
            "contact_preferences_jsonb",
            "avatar_media_id",
        }
        if set(payload) - allowed or not payload:
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Unknown profile field.")
        values: dict[str, object] = {}
        if "full_name" in payload:
            name = payload["full_name"]
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "full_name is not valid."
                )
            values["full_name"] = name.strip()
        if "headline" in payload:
            headline = payload["headline"]
            if headline is not None and (not isinstance(headline, str) or len(headline) > 180):
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "headline is not valid."
                )
            values["headline"] = headline.strip() if isinstance(headline, str) else None
        if "career_stage" in payload:
            stage = payload["career_stage"]
            if stage is not None and stage not in _CAREER:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "career_stage is not valid."
                )
            values["career_stage"] = stage
        if "summary_ast" in payload:
            try:
                values["summary_ast"] = self._rich_text(
                    payload["summary_ast"], max_bytes=32768, max_chars=3000
                )
            except NarrativeRejected as exc:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Rich text contains a disallowed node, event handler, or URL.",
                ) from exc
        if "location_jsonb" in payload:
            try:
                values["location_jsonb"] = validate_location(payload["location_jsonb"])
            except DocumentRejected as exc:
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Location is not valid."
                ) from exc
        if "contact_preferences_jsonb" in payload:
            try:
                values["contact_preferences_jsonb"] = validate_contact(
                    payload["contact_preferences_jsonb"]
                )
            except DocumentRejected as exc:
                raise Problem(
                    422,
                    "VALIDATION_ERROR",
                    "Validation failed",
                    "Contact preferences are not valid.",
                ) from exc
        if "avatar_media_id" in payload:
            raw = payload["avatar_media_id"]
            if raw is None:
                values["avatar_media_id"] = None
            else:
                media_id = _uuid(raw, "avatar_media_id")
                await self._media.require_asset(
                    session, workspace_id=workspace_id, media_id=media_id, purpose="AVATAR"
                )
                values["avatar_media_id"] = media_id
        return values

    async def _owner(self, user_id: UUID, workspace_id: UUID, *, write: bool) -> None:
        role = await self._roles.active_role(user_id, workspace_id)
        if role is None:
            raise _missing_workspace()
        if role != "WS_OWNER":
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Permission denied",
                "You cannot change this profile." if write else "You cannot read this profile.",
                meta={"required_permission": "profile:write" if write else "profile:read"},
            )

    def _require_import_flag(self) -> None:
        if not self._settings.profile_import_enabled:
            raise Problem(
                403,
                "INSUFFICIENT_ROLE_PERMISSION",
                "Import is not enabled",
                "Reviewed profile import is not enabled.",
                meta={"open_question": "OQ-PROF-02"},
            )

    @asynccontextmanager
    async def _tenant(self, user_id: UUID, workspace_id: UUID) -> AsyncIterator[AsyncSession]:
        async with self._session_factory() as session, session.begin():
            await apply_tenant(session, workspace_id, user_id)
            yield session

    async def _require_profile_id(self, session: AsyncSession, workspace_id: UUID) -> UUID:
        profile_id = await self._shell.primary_profile_id(session, workspace_id)
        if profile_id is None:
            raise _missing_item()
        return profile_id

    async def _profile_row(self, session: AsyncSession, workspace_id: UUID) -> dict[str, object]:
        row = await self._mapping(
            session,
            """
            SELECT * FROM professional_profiles
            WHERE workspace_id = :workspace_id AND is_primary = true
            """,
            {"workspace_id": workspace_id},
        )
        if row is None:
            raise _missing_item()
        return row

    async def _parent(
        self,
        session: AsyncSession,
        spec: CollectionSpec,
        workspace_id: UUID,
        profile_id: UUID,
        explicit: UUID | None,
    ) -> UUID:
        if spec.owner_table is None:
            return profile_id
        if explicit is None:
            raise _missing_item()
        found = await session.scalar(
            text(
                f"""
                SELECT id FROM {_sql_name(spec.owner_table)}
                WHERE workspace_id = :workspace_id AND id = :id AND profile_id = :profile_id
                """
            ),
            {"workspace_id": workspace_id, "id": explicit, "profile_id": profile_id},
        )
        if found is None:
            raise _missing_item()
        return explicit

    async def _collection_rows(
        self, session: AsyncSession, spec: CollectionSpec, workspace_id: UUID, parent: UUID
    ) -> list[dict[str, object]]:
        rows = await session.execute(
            text(
                f"""
                SELECT * FROM {_sql_name(spec.table)}
                WHERE workspace_id = :workspace_id AND {_sql_name(spec.parent_column)} = :parent
                ORDER BY sort_order ASC, id ASC
                """
            ),
            {"workspace_id": workspace_id, "parent": parent},
        )
        return [_public(row) for row in rows.mappings()]

    async def _one_item(
        self,
        session: AsyncSession,
        spec: CollectionSpec,
        workspace_id: UUID,
        parent: UUID,
        item_id: UUID,
    ) -> dict[str, object] | None:
        return await self._mapping(
            session,
            f"""
            SELECT * FROM {_sql_name(spec.table)}
            WHERE workspace_id = :workspace_id
              AND {_sql_name(spec.parent_column)} = :parent
              AND id = :id
            """,
            {"workspace_id": workspace_id, "parent": parent, "id": item_id},
        )

    async def _attach_children(
        self,
        session: AsyncSession,
        parents: list[dict[str, object]],
        workspace_id: UUID,
        profile_id: UUID,
        *,
        owner_table: str,
        child_table: str,
        owner_fk: str,
        attr: str,
    ) -> None:
        rows = await session.execute(
            text(
                f"""
                SELECT child.* FROM {_sql_name(child_table)} AS child
                JOIN {_sql_name(owner_table)} AS owner
                  ON owner.workspace_id = child.workspace_id
                 AND owner.id = child.{_sql_name(owner_fk)}
                WHERE owner.workspace_id = :workspace_id AND owner.profile_id = :profile_id
                ORDER BY child.sort_order ASC, child.{_order_column(child_table)} ASC
                """
            ),
            {"workspace_id": workspace_id, "profile_id": profile_id},
        )
        grouped: dict[str, list[dict[str, object]]] = {}
        for row in rows.mappings():
            public = _public(row)
            parent_key = str(public[owner_fk])
            grouped.setdefault(parent_key, []).append(public)
        for parent in parents:
            parent[attr] = grouped.get(str(parent["id"]), [])

    async def _attach_skill_ids(
        self,
        session: AsyncSession,
        parents: list[dict[str, object]],
        workspace_id: UUID,
        profile_id: UUID,
        owner_table: str,
        link_table: str,
        owner_fk: str,
    ) -> None:
        rows = await session.execute(
            text(
                f"""
                SELECT link.{_sql_name(owner_fk)} AS owner_id, link.skill_id
                FROM {_sql_name(link_table)} AS link
                JOIN {_sql_name(owner_table)} AS owner
                  ON owner.workspace_id = link.workspace_id
                 AND owner.id = link.{_sql_name(owner_fk)}
                WHERE owner.workspace_id = :workspace_id AND owner.profile_id = :profile_id
                ORDER BY link.sort_order ASC
                """
            ),
            {"workspace_id": workspace_id, "profile_id": profile_id},
        )
        grouped: dict[str, list[str]] = {}
        for row in rows.mappings():
            grouped.setdefault(str(row["owner_id"]), []).append(str(row["skill_id"]))
        for parent in parents:
            parent["skill_ids"] = grouped.get(str(parent["id"]), [])

    async def _owned_row(
        self,
        session: AsyncSession,
        table: str,
        workspace_id: UUID,
        profile_id: UUID,
        item_id: UUID,
    ) -> None:
        found = await session.scalar(
            text(
                f"""
                SELECT id FROM {_sql_name(table)}
                WHERE workspace_id = :workspace_id AND profile_id = :profile_id AND id = :id
                """
            ),
            {"workspace_id": workspace_id, "profile_id": profile_id, "id": item_id},
        )
        if found is None:
            raise _missing_item()

    async def _skills_belong(
        self, session: AsyncSession, workspace_id: UUID, profile_id: UUID, skill_ids: list[UUID]
    ) -> None:
        if not skill_ids:
            return
        rows = await session.execute(
            text(
                """
                SELECT id FROM profile_skills
                WHERE workspace_id = :workspace_id AND profile_id = :profile_id
                """
            ),
            {"workspace_id": workspace_id, "profile_id": profile_id},
        )
        owned = {row[0] for row in rows}
        if any(skill_id not in owned for skill_id in skill_ids):
            raise Problem(
                422,
                "CROSS_WORKSPACE_REFERENCE_INVALID",
                "Invalid reference",
                "That skill is not in this workspace.",
            )

    async def _write_score(
        self, session: AsyncSession, workspace_id: UUID, profile_id: UUID, *, bump: bool
    ) -> tuple[int, dict[str, object], int]:
        present, stage = await self._presence(session, workspace_id, profile_id)
        score, breakdown = completeness(present, stage)
        bump_sql = ", version = version + 1" if bump else ""
        version = await session.scalar(
            text(
                f"""
                UPDATE professional_profiles
                SET completeness_score = :score,
                    completeness_breakdown_jsonb = CAST(:breakdown AS jsonb),
                    updated_at = now()
                    {bump_sql}
                WHERE workspace_id = :workspace_id AND id = :id
                RETURNING version
                """
            ),
            {
                "score": score,
                "breakdown": json.dumps(breakdown),
                "workspace_id": workspace_id,
                "id": profile_id,
            },
        )
        return score, breakdown, int(version or 1)

    async def _touch(self, session: AsyncSession, workspace_id: UUID, profile_id: UUID) -> int:
        _score, _breakdown, version = await self._write_score(
            session, workspace_id, profile_id, bump=True
        )
        return version

    async def _presence(
        self, session: AsyncSession, workspace_id: UUID, profile_id: UUID
    ) -> tuple[dict[str, bool], str | None]:
        row = await self._mapping(
            session,
            """
            SELECT headline, summary_ast, career_stage
            FROM professional_profiles
            WHERE workspace_id = :workspace_id AND id = :id
            """,
            {"workspace_id": workspace_id, "id": profile_id},
        )
        if row is None:
            raise _missing_item()
        present = {
            "headline": isinstance(row.get("headline"), str) and bool(str(row["headline"]).strip()),
            "summary": summary_present(row.get("summary_ast")),
        }
        for key, table in PRESENCE_TABLES.items():
            count = await session.scalar(
                text(
                    f"""
                    SELECT count(*) FROM {_sql_name(table)}
                    WHERE workspace_id = :workspace_id AND profile_id = :profile_id
                    """
                ),
                {"workspace_id": workspace_id, "profile_id": profile_id},
            )
            present[key] = int(count or 0) > 0
        stage = row.get("career_stage")
        return present, stage if isinstance(stage, str) else None

    async def _mapping(
        self, session: AsyncSession, sql: str, params: dict[str, object]
    ) -> dict[str, object] | None:
        result = await session.execute(text(sql), params)
        row = result.mappings().one_or_none()
        if row is None:
            return None
        return _public(row)

    def _expr(self, name: str, value: object) -> str:
        if isinstance(value, dict):
            return f"CAST(:{_sql_name(name)} AS jsonb)"
        return f":{_sql_name(name)}"

    async def _enqueue(self, name: str, *args: str) -> None:
        try:
            await self._queue.enqueue(name, *args)
        except Exception:
            _logger.warning("profile.enqueue_failed", job=name)


def _plain_document(value: object) -> str:
    parts: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            text_value = node.get("text")
            if isinstance(text_value, str):
                parts.append(text_value)
            content = node.get("content")
            if isinstance(content, list):
                for child in content:
                    walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(value)
    return " ".join(part.strip() for part in parts if part.strip())


def _location_label(value: object) -> str | None:
    if not isinstance(value, Mapping):
        return None
    parts = [
        part
        for part in (value.get("city"), value.get("region"), value.get("country_code"))
        if isinstance(part, str) and part.strip()
    ]
    return ", ".join(parts) if parts else None


def _experience_fact(
    row: Mapping[str, object], highlights: list[dict[str, object]]
) -> dict[str, object]:
    chosen = [
        {"id": str(item["id"]), "text": str(item["highlight_text"])}
        for item in highlights
        if str(item["experience_id"]) == str(row["id"])
    ]
    end = "Present" if row.get("is_current") is True else _optional_text(row.get("end_year_month"))
    start = _optional_text(row.get("start_year_month"))
    dates = f"{start} - {end}".strip(" -") if start or end else ""
    location = row.get("location_label")
    return {
        "id": str(row["id"]),
        "role_title": row.get("role_title") or "",
        "organization_name": row.get("organization_name") or "",
        "detail": location if isinstance(location, str) else "",
        "dates": dates,
        "highlights": chosen,
        "entity_type": "EXPERIENCE",
    }


def _project_fact(
    row: Mapping[str, object], highlights: list[dict[str, object]]
) -> dict[str, object]:
    chosen = [
        {"id": str(item["id"]), "text": str(item["highlight_text"])}
        for item in highlights
        if str(item["project_id"]) == str(row["id"])
    ]
    start = _optional_text(row.get("start_year_month"))
    end = _optional_text(row.get("end_year_month"))
    role = row.get("role_or_contribution")
    return {
        "id": str(row["id"]),
        "title": row.get("title") or "",
        "detail": role if isinstance(role, str) else "",
        "dates": f"{start} - {end}".strip(" -") if start or end else "",
        "highlights": chosen,
        "entity_type": "PROJECT",
    }


def _education_fact(row: Mapping[str, object]) -> dict[str, object]:
    field = row.get("field_of_study")
    credential = row.get("credential_type")
    detail = " ".join(
        part
        for part in (
            credential if isinstance(credential, str) else "",
            field if isinstance(field, str) else "",
        )
        if part
    )
    start = _optional_text(row.get("start_year_month"))
    end = _optional_text(row.get("end_year_month"))
    return {
        "id": str(row["id"]),
        "institution_name": row.get("institution_name") or "",
        "title": row.get("credential_type") or "",
        "detail": detail,
        "dates": f"{start} - {end}".strip(" -") if start or end else "",
        "entity_type": "EDUCATION",
    }


def _custom_fact(row: Mapping[str, object], items: list[dict[str, object]]) -> dict[str, object]:
    lines = []
    for item in items:
        if str(item["custom_section_id"]) != str(row["id"]):
            continue
        title = item.get("item_title")
        subtitle = item.get("item_subtitle")
        text_value = title if isinstance(title, str) else ""
        if isinstance(subtitle, str) and subtitle:
            text_value = f"{text_value} - {subtitle}" if text_value else subtitle
        if text_value:
            lines.append(text_value)
    return {
        "id": str(row["id"]),
        "title": row.get("section_title") or "",
        "detail": "; ".join(lines),
        "entity_type": "CUSTOM_SECTION",
    }


def _optional_text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _canonical_text(raw: object, *, document: bool) -> str:
    if document or isinstance(raw, dict):
        return json.dumps(raw, sort_keys=True, separators=(",", ":"))
    if raw is None:
        return ""
    return str(raw)


def _spec(key: str) -> CollectionSpec:
    spec = COLLECTIONS.get(key)
    if spec is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That collection was not found.")
    return spec


def _sql_name(name: str) -> str:
    if _IDENT.fullmatch(name) is None:
        raise RuntimeError("unsafe identifier")
    return name


def _param(value: object) -> object:
    if isinstance(value, dict):
        return json.dumps(value)
    return value


def _public(row: Any) -> dict[str, object]:
    payload: dict[str, object] = {}
    for key, value in row.items():
        if isinstance(value, UUID):
            payload[key] = str(value)
        elif isinstance(value, datetime):
            payload[key] = value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        elif (
            isinstance(value, int | str | bool)
            or value is None
            or isinstance(value, float | dict | list)
        ):
            payload[key] = value
        elif hasattr(value, "as_tuple"):
            payload[key] = float(value)
        else:
            payload[key] = str(value)
    return payload


def _as_int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int | str):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Version is not valid.")
    return int(value)


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _uuid(value: object, field: str) -> UUID:
    if isinstance(value, UUID):
        return value
    if isinstance(value, str):
        try:
            return UUID(value)
        except ValueError:
            pass
    raise Problem(422, "VALIDATION_ERROR", "Validation failed", f"{field} must be a UUID.")


def _string_list(value: object) -> list[str] | None:
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text.")
    return [str(item) for item in value]


def _uuid_list(value: object) -> list[UUID]:
    if not isinstance(value, list):
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "skill_ids must be a list.")
    return [_uuid(item, "skill_ids") for item in value]


def _order_column(table: str) -> str:
    if table == "profile_project_media":
        return "media_asset_id"
    return "id"


def _missing_workspace() -> Problem:
    return Problem(404, "WORKSPACE_NOT_FOUND", "Workspace not found", "Workspace was not found.")


def _missing_item() -> Problem:
    return Problem(
        404, "RESOURCE_NOT_FOUND", "Not found", "That item was not found in this workspace."
    )


def _conflict() -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "The item changed. Reload it and try again.",
    )


def _translate(exc: IntegrityError) -> Problem:
    detail = str(getattr(exc, "orig", exc)).lower()
    if "name_normalized" in detail or "uq_profile_skills_name" in detail:
        return Problem(
            409,
            "VALIDATION_ERROR",
            "Validation failed",
            "That skill name is already on this profile.",
        )
    if "foreign key" in detail or "23503" in detail:
        return Problem(
            422,
            "CROSS_WORKSPACE_REFERENCE_INVALID",
            "Invalid reference",
            "That reference is not in this workspace.",
        )
    return Problem(
        422, "VALIDATION_ERROR", "Validation failed", "The profile item could not be saved."
    )
