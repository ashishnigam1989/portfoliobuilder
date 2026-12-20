"""Apply an approved suggestion onto a portfolio copy override."""

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.problems import Problem
from app.core.tokens import sha256_hex, uuid7
from app.modules.profile.application.ai_text import read_profile_field

_ENTITY = {"PROFILE_ROOT": "PROFILE", "EXPERIENCE": "EXPERIENCE", "PROJECT": "PROJECT"}


async def read_override(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
) -> dict[str, object]:
    await _portfolio(session, workspace_id, target["target_parent_id"])
    profile_target = await _profile_target(session, workspace_id, target)
    canonical = await read_profile_field(session, workspace_id, profile_target)
    existing = await _existing(session, workspace_id, target)
    if existing is None:
        view = dict(canonical)
        view["version"] = 0
        return view
    payload = existing["override_payload_jsonb"]
    if not isinstance(payload, dict):
        payload = {}
    kind = str(canonical["value_kind"])
    if kind == "HIGHLIGHT_LIST":
        lines = payload.get("highlight_texts")
        texts = [str(item) for item in lines] if isinstance(lines, list) else []
        source = "\n".join(texts) if texts else str(canonical["text"])
    else:
        plain = payload.get("plain_text")
        source = plain if isinstance(plain, str) and plain.strip() else str(canonical["text"])
    return {
        "version": _as_int(existing["version"]),
        "value_kind": kind,
        "text": source,
        "anchors": canonical["anchors"],
        "highlights": canonical["highlights"],
        "field_label": canonical["field_label"],
        "sha256": sha256_hex(source),
    }


async def apply_override(
    session: AsyncSession,
    workspace_id: UUID,
    target: dict[str, object],
    payload: dict[str, object],
    expected_version: int,
) -> int:
    await _portfolio(session, workspace_id, target["target_parent_id"])
    profile_target = await _profile_target(session, workspace_id, target)
    canonical = await read_profile_field(session, workspace_id, profile_target)
    stored = _stored(payload, canonical)
    stored["canonical_source_sha256"] = sha256_hex(str(canonical["text"]))
    profile_version = await session.scalar(
        text(
            """
            SELECT version FROM professional_profiles
            WHERE workspace_id = :workspace_id AND is_primary = true
            """
        ),
        {"workspace_id": workspace_id},
    )
    existing = await _existing(session, workspace_id, target)
    if existing is None:
        if expected_version != 0:
            raise _conflict(0)
        await session.execute(
            text(
                """
                INSERT INTO portfolio_copy_overrides (
                    id, workspace_id, portfolio_id, target_entity_type, target_entity_id,
                    field_key, override_payload_jsonb, based_on_profile_version
                ) VALUES (
                    :id, :workspace_id, :portfolio_id, :target_entity_type, :target_entity_id,
                    :field_key, CAST(:payload AS jsonb), :profile_version
                )
                """
            ),
            _params(workspace_id, target, stored, profile_version, new_id=uuid7()),
        )
        return 1
    current_version = _as_int(existing["version"])
    if current_version != expected_version:
        raise _conflict(current_version)
    version = await session.scalar(
        text(
            """
            UPDATE portfolio_copy_overrides
            SET override_payload_jsonb = CAST(:payload AS jsonb),
                based_on_profile_version = :profile_version,
                version = version + 1,
                updated_at = now()
            WHERE workspace_id = :workspace_id AND id = :id AND version = :expected
            RETURNING version
            """
        ),
        {
            "payload": json.dumps(stored),
            "profile_version": profile_version,
            "workspace_id": workspace_id,
            "id": existing["id"],
            "expected": expected_version,
        },
    )
    if not isinstance(version, int):
        raise _conflict(expected_version)
    return version


async def _profile_target(
    session: AsyncSession, workspace_id: UUID, target: dict[str, object]
) -> dict[str, object]:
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
        raise Problem(404, "RESOURCE_NOT_FOUND", "Profile not found", "Profile was not found.")
    copied = dict(target)
    copied["target_parent_id"] = profile_id
    if str(target["target_entity_type"]) == "PROFILE_ROOT":
        copied["target_entity_id"] = profile_id
    return copied


def _stored(payload: dict[str, object], canonical: dict[str, object]) -> dict[str, object]:
    kind = str(canonical["value_kind"])
    stored: dict[str, object] = {
        "schema_version": 1,
        "value_kind": kind,
        "plain_text": None,
        "rich_text_ast": None,
        "highlight_texts": None,
    }
    if kind == "HIGHLIGHT_LIST":
        items = payload.get("highlights")
        if not isinstance(items, list) or not items:
            raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text.")
        lines: list[str] = []
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                raise Problem(
                    422, "VALIDATION_ERROR", "Validation failed", "Highlights must be text."
                )
            lines.append(str(item["text"]).strip())
        stored["highlight_texts"] = lines
        return stored
    value = payload.get("text")
    if not isinstance(value, str) or not value.strip():
        raise Problem(422, "VALIDATION_ERROR", "Validation failed", "That text is not valid.")
    if kind == "PLAIN_TEXT" and canonical["field_label"] == "summary":
        stored["value_kind"] = "RICH_TEXT_AST"
        stored["rich_text_ast"] = {
            "schema_version": 1,
            "type": "doc",
            "content": [
                {"type": "paragraph", "content": [{"type": "text", "text": value.strip()}]}
            ],
        }
        return stored
    stored["plain_text"] = value.strip()
    return stored


async def _portfolio(session: AsyncSession, workspace_id: UUID, portfolio_id: object) -> None:
    found = await session.scalar(
        text(
            """
            SELECT id FROM portfolios
            WHERE workspace_id = :workspace_id AND id = :id
            """
        ),
        {"workspace_id": workspace_id, "id": portfolio_id},
    )
    if found is None:
        raise Problem(404, "RESOURCE_NOT_FOUND", "Portfolio not found", "Portfolio was not found.")


async def _existing(
    session: AsyncSession, workspace_id: UUID, target: dict[str, object]
) -> dict[str, object] | None:
    entity = _ENTITY.get(str(target["target_entity_type"]))
    entity_id = None if entity == "PROFILE" else target["target_entity_id"]
    result = await session.execute(
        text(
            """
            SELECT id, version, override_payload_jsonb
            FROM portfolio_copy_overrides
            WHERE workspace_id = :workspace_id
              AND portfolio_id = :portfolio_id
              AND target_entity_type = :target_entity_type
              AND target_entity_id IS NOT DISTINCT FROM :target_entity_id
              AND field_key = :field_key
            """
        ),
        {
            "workspace_id": workspace_id,
            "portfolio_id": target["target_parent_id"],
            "target_entity_type": entity,
            "target_entity_id": entity_id,
            "field_key": target["target_field_key"],
        },
    )
    row = result.mappings().one_or_none()
    return dict(row) if row is not None else None


def _params(
    workspace_id: UUID,
    target: dict[str, object],
    stored: dict[str, object],
    profile_version: object,
    *,
    new_id: UUID,
) -> dict[str, object]:
    entity = _ENTITY[str(target["target_entity_type"])]
    return {
        "id": new_id,
        "workspace_id": workspace_id,
        "portfolio_id": target["target_parent_id"],
        "target_entity_type": entity,
        "target_entity_id": None if entity == "PROFILE" else target["target_entity_id"],
        "field_key": target["target_field_key"],
        "payload": json.dumps(stored),
        "profile_version": profile_version,
    }


def _as_int(value: object) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    raise Problem(422, "VALIDATION_ERROR", "Validation failed", "Version is not valid.")


def _conflict(current: int) -> Problem:
    return Problem(
        409,
        "CONCURRENCY_VERSION_MISMATCH",
        "Version conflict",
        "This field changed while you were reviewing. Reload the current text, then decide again.",
        meta={"current_version": current},
    )
