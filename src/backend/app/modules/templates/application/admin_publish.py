"""Platform-admin template create, version publish, and status changes.

Deprecation updates ``templates.status`` only. It does not rewrite
``published_versions`` or a portfolio's pinned template version.
"""

import re
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.problems import Problem
from app.core.tokens import uuid7

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_PERSONAS = {
    "STUDENT_FRESHER",
    "DEVELOPER",
    "DESIGNER",
    "PROFESSIONAL_EXECUTIVE",
    "FREELANCER_AGENCY",
    "CONSULTANT",
    "FOUNDER",
    "MINIMAL_GENERAL",
}
_STATUSES = {"ACTIVE", "DEPRECATED", "ARCHIVED"}


async def list_for_admin(session: AsyncSession) -> list[dict[str, object]]:
    rows = (
        await session.execute(
            text(
                """
                SELECT id, slug, template_kind, display_name, status, version,
                       latest_version_id
                FROM templates
                WHERE org_owner_id IS NULL
                ORDER BY template_kind, slug
                """
            )
        )
    ).mappings().all()
    return [_template_row(row) for row in rows]


async def create_template(
    session: AsyncSession,
    *,
    slug: str,
    template_kind: str,
    display_name: str,
    description: str,
    persona_category: str,
) -> dict[str, object]:
    normalized = slug.strip().lower()
    if _SLUG.fullmatch(normalized) is None or not 3 <= len(normalized) <= 64:
        raise _invalid("slug")
    if template_kind not in {"PORTFOLIO", "RESUME"}:
        raise _invalid("template_kind")
    if persona_category not in _PERSONAS:
        raise _invalid("persona_category")
    if not display_name.strip() or len(display_name) > 120 or len(description) > 500:
        raise _invalid("display_name")
    template_id = uuid7()
    inserted = await session.execute(
        text(
            """
            INSERT INTO templates (
                id, slug, template_kind, display_name, description, persona_category,
                status, is_premium_tier_candidate, version
            ) VALUES (
                :id, :slug, :template_kind, :display_name, :description, :persona_category,
                'DRAFT', false, 1
            )
            ON CONFLICT (slug) DO NOTHING
            RETURNING id
            """
        ),
        {
            "id": template_id,
            "slug": normalized,
            "template_kind": template_kind,
            "display_name": display_name.strip(),
            "description": description.strip(),
            "persona_category": persona_category,
        },
    )
    if inserted.scalar_one_or_none() is None:
        raise Problem(
            409,
            "INVALID_STATE_TRANSITION",
            "Template slug exists",
            "That template slug is already registered.",
        )
    return {
        "id": str(template_id),
        "slug": normalized,
        "template_kind": template_kind,
        "display_name": display_name.strip(),
        "status": "DRAFT",
        "version": 1,
        "latest_version_id": None,
    }


async def publish_version(
    session: AsyncSession,
    *,
    template_id: UUID,
    semver: str,
    source_template_version_id: UUID,
    published_by_user_id: UUID,
) -> dict[str, object]:
    match = _SEMVER.fullmatch(semver.strip())
    if match is None or int(match.group(1)) < 1:
        raise _invalid("semver")
    version_id = uuid7()
    inserted = await session.execute(
        text(
            """
            INSERT INTO template_versions (
                id, template_id, major_version, minor_version, patch_version, semver,
                renderer_key, slot_schema_jsonb, theme_token_schema_jsonb,
                default_tokens_jsonb, published_by_user_id
            )
            SELECT :version_id, :template_id, :major, :minor, :patch, :semver,
                   source.renderer_key, source.slot_schema_jsonb,
                   source.theme_token_schema_jsonb, source.default_tokens_jsonb,
                   :published_by
            FROM template_versions AS source
            WHERE source.id = :source_id
            ON CONFLICT (template_id, semver) DO NOTHING
            RETURNING id
            """
        ),
        {
            "version_id": version_id,
            "template_id": template_id,
            "major": int(match.group(1)),
            "minor": int(match.group(2)),
            "patch": int(match.group(3)),
            "semver": semver.strip(),
            "published_by": published_by_user_id,
            "source_id": source_template_version_id,
        },
    )
    if inserted.scalar_one_or_none() is None:
        raise Problem(
            409,
            "INVALID_STATE_TRANSITION",
            "Template version not created",
            "The source version was not found, or that semver already exists.",
        )
    updated = await session.execute(
        text(
            """
            UPDATE templates
            SET latest_version_id = :version_id,
                status = CASE WHEN status = 'DRAFT' THEN 'ACTIVE' ELSE status END,
                version = version + 1,
                updated_at = now()
            WHERE id = :template_id
              AND org_owner_id IS NULL
            RETURNING id, slug, template_kind, display_name, status, version, latest_version_id
            """
        ),
        {"version_id": version_id, "template_id": template_id},
    )
    row = updated.mappings().one_or_none()
    if row is None:
        raise _missing()
    body = _template_row(row)
    body["published_semver"] = semver.strip()
    body["template_version_id"] = str(version_id)
    return body


async def update_status(
    session: AsyncSession,
    *,
    template_id: UUID,
    status: str,
    expected_version: int,
) -> dict[str, object]:
    if status not in _STATUSES:
        raise _invalid("status")
    # Status only. Published snapshot pins stay on template_versions.id.
    updated = await session.execute(
        text(
            """
            UPDATE templates
            SET status = :status,
                version = version + 1,
                updated_at = now()
            WHERE id = :template_id
              AND org_owner_id IS NULL
              AND version = :version
            RETURNING id, slug, template_kind, display_name, status, version, latest_version_id
            """
        ),
        {"status": status, "template_id": template_id, "version": expected_version},
    )
    row = updated.mappings().one_or_none()
    if row is None:
        exists = await session.scalar(
            text("SELECT 1 FROM templates WHERE id = :template_id"),
            {"template_id": template_id},
        )
        if exists is None:
            raise _missing()
        raise Problem(
            409,
            "CONCURRENCY_VERSION_MISMATCH",
            "Version conflict",
            "Reload the template and try again.",
        )
    return _template_row(row)


def _template_row(row: Any) -> dict[str, object]:
    latest = row.get("latest_version_id")
    return {
        "id": str(row["id"]),
        "slug": row["slug"],
        "template_kind": row["template_kind"],
        "display_name": row["display_name"],
        "status": row["status"],
        "version": int(row["version"]),
        "latest_version_id": None if latest is None else str(latest),
    }


def _missing() -> Problem:
    return Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That template was not found.")


def _invalid(field: str) -> Problem:
    return Problem(
        422,
        "VALIDATION_ERROR",
        "Request validation failed",
        "One or more request fields failed validation.",
        meta={"field": field},
    )
