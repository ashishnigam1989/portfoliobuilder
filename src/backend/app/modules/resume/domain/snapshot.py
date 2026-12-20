"""ResumeSnapshotV1 assembly. The stored payload is the frozen document."""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

_HEADINGS = {
    "SUMMARY": "Summary",
    "EXPERIENCE": "Experience",
    "PROJECTS": "Projects",
    "SKILLS": "Skills",
    "EDUCATION": "Education",
    "CERTIFICATIONS": "Certifications",
    "PUBLICATIONS": "Publications",
    "ACHIEVEMENTS": "Achievements",
    "CUSTOM": "Additional",
}
_FACTS_KEY = {
    "EXPERIENCE": "experiences",
    "PROJECTS": "projects",
    "SKILLS": "skills",
    "EDUCATION": "educations",
    "CERTIFICATIONS": "certifications",
    "PUBLICATIONS": "publications",
    "ACHIEVEMENTS": "achievements",
    "CUSTOM": "custom_sections",
}


def assemble_snapshot(
    *,
    resume_id: str,
    version_number: int,
    version_label: str,
    target_role_title: str | None,
    template: Mapping[str, object],
    formatting_tokens: Mapping[str, object],
    sections: Sequence[Mapping[str, object]],
    selections: Sequence[Mapping[str, object]],
    overrides: Sequence[Mapping[str, object]],
    facts: Mapping[str, object],
) -> dict[str, object]:
    headline = _override_text(overrides, "PROFILE", None, "headline")
    if headline is None:
        headline = _text(facts.get("headline"))
    summary = _override_text(overrides, "PROFILE", None, "summary")
    if summary is None:
        summary = _text(facts.get("summary_text"))
    ordered = sorted(sections, key=lambda row: _int(row.get("sort_order")))
    rendered: list[dict[str, object]] = []
    for section in ordered:
        slot = str(section.get("section_slot_key") or "")
        heading = _text(section.get("display_heading_override")) or _HEADINGS.get(
            slot, slot.title()
        )
        items = [
            row for row in selections if str(row.get("section_config_id")) == str(section.get("id"))
        ]
        items.sort(key=lambda row: _int(row.get("sort_order")))
        rendered.append(
            {
                "slot_key": slot,
                "title": heading,
                "is_visible": section.get("is_visible") is not False,
                "sort_order": _int(section.get("sort_order")),
                "text": summary if slot == "SUMMARY" else "",
                "groups": _skill_groups(items, facts, overrides) if slot == "SKILLS" else [],
                "items": [] if slot == "SUMMARY" else _items(slot, items, facts, overrides),
            }
        )
    return {
        "schema_version": 1,
        "resume_id": resume_id,
        "version_number": version_number,
        "version_label": version_label,
        "target_role_title": target_role_title,
        "layout": {
            "template_id": str(template["template_id"]),
            "template_version_id": str(template["template_version_id"]),
            "renderer_key": str(template["renderer_key"]),
            "semver": str(template["semver"]),
            "formatting_tokens": {
                "schema_version": 1,
                "page_size": str(formatting_tokens.get("page_size") or "A4"),
                "margin_preset": str(formatting_tokens.get("margin_preset") or "NORMAL"),
                "font_scale": str(formatting_tokens.get("font_scale") or "MEDIUM"),
            },
        },
        "header": {
            "full_name": _text(facts.get("full_name")),
            "headline": headline,
            "email": _text(facts.get("email")) or None,
            "phone": _text(facts.get("phone")) or None,
            "location_label": _text(facts.get("location_label")) or None,
            "links": _links(facts.get("links")),
        },
        "sections": rendered,
        "copy_overrides": [_override_record(row) for row in overrides],
    }


def snapshot_checksum(payload: Mapping[str, object]) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _items(
    slot: str,
    selections: list[Mapping[str, object]],
    facts: Mapping[str, object],
    overrides: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    catalog = _catalog(facts, slot)
    rendered: list[dict[str, object]] = []
    for selection in selections:
        entity_id = str(selection.get("source_entity_id"))
        entity = catalog.get(entity_id, {})
        entity_type = str(selection.get("source_entity_type") or "")
        highlights = _highlights(selection, entity)
        title = _override_text(overrides, entity_type, entity_id, "title") or _text(
            entity.get("title")
        )
        role = _override_text(overrides, entity_type, entity_id, "role_title") or _text(
            entity.get("role_title")
        )
        rendered.append(
            {
                "source_entity_type": entity_type,
                "source_entity_id": entity_id,
                "is_visible": selection.get("is_visible") is not False,
                "sort_order": _int(selection.get("sort_order")),
                "selected_highlight_ids": _highlight_ids(selection),
                "role_title": role,
                "title": title or _text(entity.get("name")),
                "name": _text(entity.get("name")),
                "organization_name": _text(entity.get("organization_name")),
                "institution_name": _text(entity.get("institution_name")),
                "detail": _text(entity.get("detail")),
                "dates": _text(entity.get("dates")),
                "highlights": highlights,
            }
        )
    return rendered


def _skill_groups(
    selections: list[Mapping[str, object]],
    facts: Mapping[str, object],
    overrides: Sequence[Mapping[str, object]],
) -> list[dict[str, object]]:
    catalog = _catalog(facts, "SKILLS")
    grouped: dict[str, list[str]] = {}
    for selection in selections:
        if selection.get("is_visible") is False:
            continue
        entity_id = str(selection.get("source_entity_id"))
        entity = catalog.get(entity_id, {})
        name = _override_text(overrides, "SKILL", entity_id, "name") or _text(entity.get("name"))
        if not name:
            continue
        category = _text(entity.get("category")) or "General"
        grouped.setdefault(category, []).append(name)
    return [{"category": category, "names": names} for category, names in grouped.items()]


def _highlights(selection: Mapping[str, object], entity: Mapping[str, object]) -> list[str]:
    available = entity.get("highlights")
    rows = available if isinstance(available, list) else []
    by_id = {
        str(row.get("id")): _text(row.get("text"))
        for row in rows
        if isinstance(row, Mapping) and _text(row.get("text"))
    }
    raw = selection.get("selected_highlight_ids_jsonb")
    payload = raw if isinstance(raw, Mapping) else {}
    ids = payload.get("highlight_ids")
    if not isinstance(ids, list):
        return [text for text in by_id.values() if text]
    return [by_id[str(item)] for item in ids if str(item) in by_id]


def _highlight_ids(selection: Mapping[str, object]) -> list[str]:
    raw = selection.get("selected_highlight_ids_jsonb")
    payload = raw if isinstance(raw, Mapping) else {}
    ids = payload.get("highlight_ids")
    if not isinstance(ids, list):
        return []
    return [str(item) for item in ids]


def _catalog(facts: Mapping[str, object], slot: str) -> dict[str, Mapping[str, object]]:
    key = _FACTS_KEY.get(slot)
    raw = facts.get(key) if key else None
    if not isinstance(raw, list):
        return {}
    found: dict[str, Mapping[str, object]] = {}
    for item in raw:
        if isinstance(item, Mapping) and item.get("id") is not None:
            found[str(item["id"])] = item
    return found


def _links(value: object) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    links: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, Mapping):
            continue
        url = _text(item.get("url"))
        if not url:
            continue
        links.append(
            {
                "platform": _text(item.get("platform")),
                "label": _text(item.get("label")) or url,
                "url": url,
            }
        )
    return links


def _override_record(row: Mapping[str, object]) -> dict[str, object]:
    target = row.get("target_entity_id")
    return {
        "target_entity_type": str(row.get("target_entity_type") or ""),
        "target_entity_id": None if target in {None, ""} else str(target),
        "field_key": str(row.get("field_key") or ""),
        "override_payload": _object(row.get("override_payload_jsonb")),
        "based_on_profile_version": _int(row.get("based_on_profile_version")),
    }


def _override_text(
    rows: Sequence[Mapping[str, object]],
    entity_type: str,
    entity_id: str | None,
    field_key: str,
) -> str | None:
    for row in rows:
        if (
            str(row.get("target_entity_type")) != entity_type
            or str(row.get("field_key")) != field_key
        ):
            continue
        target = row.get("target_entity_id")
        current = None if target in {None, ""} else str(target)
        if current != entity_id:
            continue
        payload = row.get("override_payload_jsonb")
        plain = payload.get("plain_text") if isinstance(payload, Mapping) else None
        if isinstance(plain, str):
            return plain
    return None


def _object(value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return {}
    return {str(key): item for key, item in value.items()}


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _int(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        return 0
    return value
