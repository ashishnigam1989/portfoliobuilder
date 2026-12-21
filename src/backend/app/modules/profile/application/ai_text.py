"""Read and apply approved AI text on canonical profile fields."""

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.problems import Problem
from app.core.tokens import sha256_hex


def plain_document(value: object) -> str:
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


def _doc(value: str, *, limit: int) -> dict[str, object]:
    if not value.strip() or len(value) > limit:
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "That text is not valid.")
    return {
        "schema_version": 1,
        "type": "doc",
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": value}]}],
    }


async def _one(
    session: AsyncSession, sql: str, params: dict[str, object]
) -> dict[str, object] | None:
    result = await session.execute(text(sql), params)
    row = result.mappings().one_or_none()
    return dict(row) if row is not None else None


async def _rows(
    session: AsyncSession, sql: str, params: dict[str, object]
) -> list[dict[str, object]]:
    result = await session.execute(text(sql), params)
    return [dict(row) for row in result.mappings()]


def _as_int(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Version is not valid.")


def _view(
    *,
    version: int,
    value_kind: str,
    source_text: str,
    anchors: dict[str, str],
    highlights: list[dict[str, str]],
    field_label: str,
) -> dict[str, object]:
    return {
        "version": version,
        "value_kind": value_kind,
        "text": source_text,
        "anchors": anchors,
        "highlights": highlights,
        "field_label": field_label,
        "sha256": sha256_hex(source_text),
    }


async def _profile(session: AsyncSession, workspace_id: UUID) -> dict[str, object]:
    row = await _one(
        session,
        """
        SELECT id, version, headline, summary_ast
        FROM professional_profiles
        WHERE workspace_id = :workspace_id AND is_primary = true
        """,
        {"workspace_id": workspace_id},
    )
    if row is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "Profile not found", "Profile was not found.")
    return row


def _same(left: object, right: object) -> bool:
    return str(left) == str(right)


async def read_profile_field(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
) -> dict[str, object]:
    profile = await _profile(session, workspace_id)
    if not _same(profile["id"], target["target_parent_id"]):
        raise Problem(404, "RESOURCE_NOT_FOUND", "Profile not found", "Profile was not found.")
    entity = str(target["target_entity_type"])
    field = str(target["target_field_key"])
    if entity == "PROFILE_ROOT" and field == "headline":
        if not _same(profile["id"], target["target_entity_id"]):
            raise Problem(404, "RESOURCE_NOT_FOUND", "Profile not found", "Profile was not found.")
        headline = profile["headline"] if isinstance(profile["headline"], str) else ""
        return _view(
            version=_as_int(profile["version"]),
            value_kind="PLAIN_TEXT",
            source_text=headline,
            anchors={},
            highlights=[],
            field_label="headline",
        )
    if entity == "PROFILE_ROOT" and field == "summary":
        if not _same(profile["id"], target["target_entity_id"]):
            raise Problem(404, "RESOURCE_NOT_FOUND", "Profile not found", "Profile was not found.")
        return _view(
            version=_as_int(profile["version"]),
            value_kind="PLAIN_TEXT",
            source_text=plain_document(profile["summary_ast"]),
            anchors={},
            highlights=[],
            field_label="summary",
        )
    if entity == "EXPERIENCE" and field == "highlights":
        return await _experience(session, workspace_id, profile, target)
    if entity == "PROJECT" and field == "description":
        return await _project(session, workspace_id, profile, target)
    raise Problem(
        422, "VALIDATION_ERROR", "Validation failed", "That field cannot take a suggestion."
    )


async def _experience(
    session: AsyncSession,
    workspace_id: UUID,
    profile: dict[str, object],
    target: dict[str, object],
) -> dict[str, object]:
    row = await _one(
        session,
        """
        SELECT id, version, role_title, organization_name, start_year_month, end_year_month
        FROM profile_experiences
        WHERE workspace_id = :workspace_id AND profile_id = :profile_id AND id = :id
        """,
        {
            "workspace_id": workspace_id,
            "profile_id": profile["id"],
            "id": target["target_entity_id"],
        },
    )
    if row is None:
        raise Problem(
            404, "RESOURCE_NOT_FOUND", "Experience not found", "Experience was not found."
        )
    bullets = await _rows(
        session,
        """
        SELECT id, highlight_text
        FROM profile_experience_highlights
        WHERE workspace_id = :workspace_id AND experience_id = :experience_id
        ORDER BY sort_order, id
        """,
        {"workspace_id": workspace_id, "experience_id": row["id"]},
    )
    highlights = [
        {"highlight_id": str(item["id"]), "text": str(item["highlight_text"])} for item in bullets
    ]
    anchors = {
        key: str(row[key])
        for key in ("role_title", "organization_name", "start_year_month", "end_year_month")
        if isinstance(row.get(key), str) and str(row[key]).strip()
    }
    return _view(
        version=_as_int(row["version"]),
        value_kind="HIGHLIGHT_LIST",
        source_text="\n".join(item["text"] for item in highlights),
        anchors=anchors,
        highlights=highlights,
        field_label="bullets",
    )


async def _project(
    session: AsyncSession,
    workspace_id: UUID,
    profile: dict[str, object],
    target: dict[str, object],
) -> dict[str, object]:
    row = await _one(
        session,
        """
        SELECT id, version, title, summary_ast
        FROM profile_projects
        WHERE workspace_id = :workspace_id AND profile_id = :profile_id AND id = :id
        """,
        {
            "workspace_id": workspace_id,
            "profile_id": profile["id"],
            "id": target["target_entity_id"],
        },
    )
    if row is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "Project not found", "Project was not found.")
    title = str(row["title"]) if isinstance(row["title"], str) else ""
    return _view(
        version=_as_int(row["version"]),
        value_kind="PLAIN_TEXT",
        source_text=plain_document(row["summary_ast"]),
        anchors={"title": title} if title else {},
        highlights=[],
        field_label="project description",
    )


async def apply_profile_field(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
    payload: dict[str, object],
    expected_version: int,
) -> int:
    current = await read_profile_field(session, workspace_id, target)
    current_version = _as_int(current["version"])
    if current_version != expected_version:
        raise _conflict(current_version)
    entity = str(target["target_entity_type"])
    field = str(target["target_field_key"])
    if entity == "PROFILE_ROOT" and field == "headline":
        return await _apply_headline(session, workspace_id, target, payload, expected_version)
    if entity == "PROFILE_ROOT" and field == "summary":
        return await _apply_summary(session, workspace_id, target, payload, expected_version)
    if entity == "EXPERIENCE" and field == "highlights":
        return await _apply_highlights(session, workspace_id, target, payload, expected_version)
    if entity == "PROJECT" and field == "description":
        return await _apply_project(session, workspace_id, target, payload, expected_version)
    raise Problem(
        422, "VALIDATION_ERROR", "Validation failed", "That field cannot take a suggestion."
    )


def _plain(payload: dict[str, object], *, limit: int) -> str:
    value = payload.get("text")
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "That text is not valid.")
    return value.strip()


async def _apply_headline(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
    payload: dict[str, object],
    expected_version: int,
) -> int:
    written = _plain(payload, limit=180)
    version = await session.scalar(
        text(
            """
            UPDATE professional_profiles
            SET headline = :headline, version = version + 1, updated_at = now()
            WHERE workspace_id = :workspace_id AND id = :id AND version = :expected
            RETURNING version
            """
        ),
        {
            "headline": written,
            "workspace_id": workspace_id,
            "id": target["target_entity_id"],
            "expected": expected_version,
        },
    )
    if not isinstance(version, int):
        raise _conflict(expected_version)
    return version


async def _apply_summary(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
    payload: dict[str, object],
    expected_version: int,
) -> int:
    document = _doc(_plain(payload, limit=3000), limit=3000)
    version = await session.scalar(
        text(
            """
            UPDATE professional_profiles
            SET summary_ast = CAST(:document AS jsonb),
                version = version + 1,
                updated_at = now()
            WHERE workspace_id = :workspace_id AND id = :id AND version = :expected
            RETURNING version
            """
        ),
        {
            "document": json.dumps(document),
            "workspace_id": workspace_id,
            "id": target["target_entity_id"],
            "expected": expected_version,
        },
    )
    if not isinstance(version, int):
        raise _conflict(expected_version)
    return version


async def _apply_highlights(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
    payload: dict[str, object],
    expected_version: int,
) -> int:
    items = payload.get("highlights")
    if not isinstance(items, list) or not items:
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text.")
    version = await session.scalar(
        text(
            """
            UPDATE profile_experiences
            SET version = version + 1, updated_at = now()
            WHERE workspace_id = :workspace_id AND id = :id AND version = :expected
            RETURNING version
            """
        ),
        {
            "workspace_id": workspace_id,
            "id": target["target_entity_id"],
            "expected": expected_version,
        },
    )
    if not isinstance(version, int):
        raise _conflict(expected_version)
    for item in items:
        if not isinstance(item, dict):
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text.")
        line = item.get("text")
        if not isinstance(line, str) or not line.strip() or len(line.strip()) > 400:
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text.")
        updated = await session.execute(
            text(
                """
                UPDATE profile_experience_highlights
                SET highlight_text = :highlight_text, version = version + 1, updated_at = now()
                WHERE workspace_id = :workspace_id
                  AND experience_id = :experience_id
                  AND id = :id
                """
            ),
            {
                "highlight_text": line.strip(),
                "workspace_id": workspace_id,
                "experience_id": target["target_entity_id"],
                "id": item.get("highlight_id"),
            },
        )
        if updated.rowcount != 1:  # type: ignore[attr-defined]
            raise Problem(
                422, "VALIDATION_ERROR", "Validation failed", "A highlight id does not match."
            )
    return version


async def _apply_project(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
    payload: dict[str, object],
    expected_version: int,
) -> int:
    document = _doc(_plain(payload, limit=3000), limit=3000)
    version = await session.scalar(
        text(
            """
            UPDATE profile_projects
            SET summary_ast = CAST(:document AS jsonb),
                version = version + 1,
                updated_at = now()
            WHERE workspace_id = :workspace_id AND id = :id AND version = :expected
            RETURNING version
            """
        ),
        {
            "document": json.dumps(document),
            "workspace_id": workspace_id,
            "id": target["target_entity_id"],
            "expected": expected_version,
        },
    )
    if not isinstance(version, int):
        raise _conflict(expected_version)
    return version


def _conflict(current: int) -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "This field changed while you were reviewing. Reload the current text, then decide again.",
        meta={"current_version": current},
    )
