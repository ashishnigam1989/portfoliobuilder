"""Read-only template catalog. Mutations stay with admin publish in M7."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.problems import Problem
from app.modules.templates.application.catalog import CATALOG_NOTE


class TemplateCatalogService:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def list_catalog(
        self,
        *,
        template_kind: str | None,
        persona_category: str | None,
    ) -> dict[str, object]:
        clauses = ["templates.status = 'ACTIVE'", "templates.org_owner_id IS NULL"]
        params: dict[str, object] = {}
        if template_kind:
            clauses.append("templates.template_kind = :template_kind")
            params["template_kind"] = template_kind
        if persona_category:
            clauses.append("templates.persona_category = :persona_category")
            params["persona_category"] = persona_category
        where = " AND ".join(clauses)
        async with self._session_factory() as session, session.begin():
            rows = (
                (
                    await session.execute(
                        text(
                            f"""
                            SELECT templates.id, templates.slug, templates.template_kind,
                                   templates.display_name, templates.description,
                                   templates.persona_category, templates.status,
                                   templates.is_premium_tier_candidate,
                                   versions.id AS template_version_id, versions.semver,
                                   versions.renderer_key
                            FROM templates
                            JOIN template_versions AS versions
                              ON versions.id = templates.latest_version_id
                            WHERE {where}
                            ORDER BY templates.template_kind, templates.slug
                            """
                        ),
                        params,
                    )
                )
                .mappings()
                .all()
            )
        return {
            "catalog_note": CATALOG_NOTE,
            "items": [_card(row) for row in rows],
        }

    async def get_detail(self, slug_or_id: str) -> dict[str, object]:
        async with self._session_factory() as session, session.begin():
            row = await _version_row(session, slug_or_id, None)
        if row is None:
            raise _missing()
        return _detail(row)

    async def list_versions(self, slug_or_id: str) -> dict[str, object]:
        template_id = await self._template_id(slug_or_id)
        async with self._session_factory() as session, session.begin():
            rows = (
                (
                    await session.execute(
                        text(
                            """
                            SELECT id, semver, renderer_key, published_at
                            FROM template_versions
                            WHERE template_id = :template_id
                            ORDER BY major_version, minor_version, patch_version
                            """
                        ),
                        {"template_id": template_id},
                    )
                )
                .mappings()
                .all()
            )
        return {
            "template_id": str(template_id),
            "items": [
                {
                    "template_version_id": str(row["id"]),
                    "semver": row["semver"],
                    "renderer_key": row["renderer_key"],
                    "published_at": _time(row["published_at"]),
                }
                for row in rows
            ],
        }

    async def get_version(self, slug_or_id: str, semver: str) -> dict[str, object]:
        async with self._session_factory() as session, session.begin():
            row = await _version_row(session, slug_or_id, semver)
        if row is None:
            raise _missing()
        return _detail(row)

    async def _template_id(self, slug_or_id: str) -> UUID:
        async with self._session_factory() as session, session.begin():
            row = await _template_identity(session, slug_or_id)
        if row is None:
            raise _missing()
        value = row["id"]
        if not isinstance(value, UUID):
            raise _missing()
        return value


def _missing() -> Problem:
    return Problem(404, "RESOURCE_NOT_FOUND", "Not found", "That template was not found.")


async def _template_identity(session: AsyncSession, slug_or_id: str) -> Mapping[Any, Any] | None:
    parsed = _maybe_uuid(slug_or_id)
    if parsed is not None:
        result = await session.execute(
            text(
                """
                SELECT id FROM templates
                WHERE id = :template_id AND status = 'ACTIVE' AND org_owner_id IS NULL
                """
            ),
            {"template_id": parsed},
        )
    else:
        result = await session.execute(
            text(
                """
                SELECT id FROM templates
                WHERE slug = :slug AND status = 'ACTIVE' AND org_owner_id IS NULL
                """
            ),
            {"slug": slug_or_id},
        )
    return result.mappings().one_or_none()


async def _version_row(
    session: AsyncSession, slug_or_id: str, semver: str | None
) -> dict[str, object] | None:
    identity = await _template_identity(session, slug_or_id)
    if identity is None:
        return None
    template_id = identity["id"]
    if semver is None:
        sql = """
            SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                   templates.display_name, templates.description, templates.persona_category,
                   templates.status, templates.is_premium_tier_candidate,
                   versions.id AS template_version_id, versions.semver, versions.renderer_key,
                   versions.slot_schema_jsonb, versions.theme_token_schema_jsonb,
                   versions.default_tokens_jsonb, versions.published_at
            FROM templates
            JOIN template_versions AS versions ON versions.id = templates.latest_version_id
            WHERE templates.id = :template_id
        """
        params: dict[str, object] = {"template_id": template_id}
    else:
        sql = """
            SELECT templates.id AS template_id, templates.slug, templates.template_kind,
                   templates.display_name, templates.description, templates.persona_category,
                   templates.status, templates.is_premium_tier_candidate,
                   versions.id AS template_version_id, versions.semver, versions.renderer_key,
                   versions.slot_schema_jsonb, versions.theme_token_schema_jsonb,
                   versions.default_tokens_jsonb, versions.published_at
            FROM templates
            JOIN template_versions AS versions ON versions.template_id = templates.id
            WHERE templates.id = :template_id AND versions.semver = :semver
        """
        params = {"template_id": template_id, "semver": semver}
    row = (await session.execute(text(sql), params)).mappings().one_or_none()
    if row is None:
        return None
    return dict(row)


def _card(row: Mapping[Any, Any]) -> dict[str, object]:
    data = dict(row)
    return {
        "template_id": str(data["id"]),
        "slug": data["slug"],
        "template_kind": data["template_kind"],
        "display_name": data["display_name"],
        "description": data["description"],
        "persona_category": data["persona_category"],
        "status": data["status"],
        "is_premium_tier_candidate": data["is_premium_tier_candidate"],
        "latest_version": {
            "template_version_id": str(data["template_version_id"]),
            "semver": data["semver"],
            "renderer_key": data["renderer_key"],
        },
    }


def _detail(row: dict[str, object]) -> dict[str, object]:
    return {
        "template_id": str(row["template_id"]),
        "slug": row["slug"],
        "template_kind": row["template_kind"],
        "display_name": row["display_name"],
        "description": row["description"],
        "persona_category": row["persona_category"],
        "status": row["status"],
        "is_premium_tier_candidate": row["is_premium_tier_candidate"],
        "catalog_note": CATALOG_NOTE,
        "version": {
            "template_version_id": str(row["template_version_id"]),
            "semver": row["semver"],
            "renderer_key": row["renderer_key"],
            "slot_schema": row["slot_schema_jsonb"],
            "theme_token_schema": row["theme_token_schema_jsonb"],
            "default_tokens": row["default_tokens_jsonb"],
            "published_at": _time(row["published_at"]),
        },
    }


def _maybe_uuid(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


def _time(value: object) -> str | None:
    if value is None:
        return None
    formatted = getattr(value, "strftime", None)
    if callable(formatted):
        rendered = formatted("%Y-%m-%dT%H:%M:%SZ")
        return rendered if isinstance(rendered, str) else str(rendered)
    return str(value)
