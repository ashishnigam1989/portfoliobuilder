"""Immutable PublishedPortfolioSnapshotV1. Suggestion rows never enter the payload."""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SnapshotTemplate(_Strict):
    template_id: str
    template_version_id: str
    semver: str
    renderer_key: str
    theme_tokens: dict[str, object]


class SnapshotSeo(_Strict):
    meta_title: str | None = None
    meta_description: str | None = None
    og_public_cdn_url: str | None = None
    robots_index: bool = True
    canonical_url_mode: Literal["PATH", "SUBDOMAIN", "CUSTOM_DOMAIN"]
    include_person_json_ld: bool = True


class SnapshotContact(_Strict):
    public_email: str | None = None
    phone: str | None = None
    availability_status: str | None = None
    cta_label: str | None = None
    cta_url: str | None = None


class SnapshotSocialLink(_Strict):
    platform: str
    label: str
    url: str


class SnapshotIdentity(_Strict):
    full_name: str
    headline: str
    avatar_public_cdn_url: str | None = None
    location_label: str | None = None
    contact: SnapshotContact
    social_links: list[SnapshotSocialLink]


class SnapshotItem(_Strict):
    source_entity_id: str
    label: str
    is_featured: bool
    sort_order: int


class SnapshotSection(_Strict):
    slot_key: str
    title: str
    layout_variant: str | None = None
    summary_ast: dict[str, object] | None = None
    items: list[SnapshotItem] = Field(default_factory=list)


class SnapshotMedia(_Strict):
    media_asset_id: str
    public_s3_key: str
    sha256: str


class PublishedPortfolioSnapshotV1(_Strict):
    schema_version: Literal[1] = 1
    portfolio_id: str
    version_number: int
    published_at: str
    template: SnapshotTemplate
    seo: SnapshotSeo
    identity: SnapshotIdentity
    sections: list[SnapshotSection]
    public_media_manifest: list[SnapshotMedia]


def content_checksum(payload: Mapping[str, object]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _text(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _override_plain(
    overrides: Sequence[Mapping[str, object]],
    entity_type: str,
    entity_id: str | None,
    field_key: str,
) -> str | None:
    for row in overrides:
        if str(row.get("target_entity_type")) != entity_type:
            continue
        if str(row.get("field_key")) != field_key:
            continue
        target = row.get("target_entity_id")
        target_text = None if target is None else str(target)
        if target_text != entity_id:
            continue
        payload = row.get("override_payload")
        if not isinstance(payload, Mapping):
            nested = row.get("override_payload_jsonb")
            payload = nested if isinstance(nested, Mapping) else {}
        plain = payload.get("plain_text")
        if isinstance(plain, str) and plain.strip():
            return plain.strip()
    return None


def _discard_suggestions(suggestion_rows: Sequence[Mapping[str, object]] | None) -> None:
    """Read suggestion rows so callers can pass them, then drop every field.

    M6 adds the approval gate. This milestone never copies suggestion text,
    including PENDING_REVIEW rows, into the frozen snapshot.
    """

    if not suggestion_rows:
        return
    for row in suggestion_rows:
        _ = row.get("suggested_text")
        _ = row.get("status")


def build_snapshot(
    *,
    portfolio_id: str,
    version_number: int,
    published_at: str,
    template: Mapping[str, object],
    theme_tokens: Mapping[str, object],
    seo_settings: Mapping[str, object],
    canonical_url_mode: str,
    facts: Mapping[str, object],
    sections: Sequence[Mapping[str, object]],
    selections: Sequence[Mapping[str, object]],
    overrides: Sequence[Mapping[str, object]],
    media_by_id: Mapping[str, Mapping[str, object]],
    suggestion_rows: Sequence[Mapping[str, object]] | None = None,
) -> dict[str, object]:
    _discard_suggestions(suggestion_rows)
    labels = facts.get("labels")
    label_map = labels if isinstance(labels, Mapping) else {}
    headline = _override_plain(overrides, "PROFILE", None, "headline")
    if headline is None:
        headline = _text(facts.get("headline")) or ""
    contact = facts.get("contact")
    contact_map = contact if isinstance(contact, Mapping) else {}
    social = facts.get("social_links")
    social_rows = social if isinstance(social, list) else []
    avatar_id = facts.get("avatar_media_id")
    avatar_key = str(avatar_id) if avatar_id else ""
    avatar = media_by_id.get(avatar_key)
    og_id = seo_settings.get("og_image_media_id")
    og = media_by_id.get(str(og_id)) if og_id else None
    mode = _canonical_mode(canonical_url_mode)
    built_sections: list[SnapshotSection] = []
    supported = template.get("supported_slots")
    allowed = set(supported) if isinstance(supported, list) else None
    for section in sections:
        if section.get("is_visible") is not True:
            continue
        slot = str(section.get("section_slot_key"))
        if allowed is not None and slot not in allowed:
            continue
        title_override = _text(section.get("display_title_override"))
        title = title_override or slot.replace("_", " ").title()
        items: list[SnapshotItem] = []
        if slot == "SUMMARY":
            summary = facts.get("summary_ast")
            summary_ast = summary if isinstance(summary, dict) else None
        else:
            summary_ast = None
        for selection in selections:
            if str(selection.get("section_config_id")) != str(section.get("id")):
                continue
            if selection.get("is_visible") is not True:
                continue
            entity_type = str(selection.get("source_entity_type"))
            entity_id = str(selection.get("source_entity_id"))
            overridden = _override_plain(overrides, entity_type, entity_id, "label")
            if overridden is None:
                overridden = _override_plain(
                    overrides, entity_type, entity_id, _label_field(entity_type)
                )
            stored = label_map.get(f"{entity_type}:{entity_id}")
            label = overridden or (stored if isinstance(stored, str) else "")
            sort_order = selection.get("sort_order")
            items.append(
                SnapshotItem(
                    source_entity_id=entity_id,
                    label=label,
                    is_featured=bool(selection.get("is_featured")),
                    sort_order=sort_order if isinstance(sort_order, int) else 0,
                )
            )
        items.sort(key=lambda item: item.sort_order)
        built_sections.append(
            SnapshotSection(
                slot_key=slot,
                title=title,
                layout_variant=_text(section.get("layout_variant")),
                summary_ast=summary_ast,
                items=items,
            )
        )
    manifest = [
        SnapshotMedia(
            media_asset_id=str(row["media_asset_id"]),
            public_s3_key=str(row["public_s3_key"]),
            sha256=str(row["sha256"]),
        )
        for row in media_by_id.values()
    ]
    social_models = []
    for row in social_rows:
        if not isinstance(row, Mapping):
            continue
        url = _text(row.get("url"))
        platform = _text(row.get("platform"))
        if url is None or platform is None:
            continue
        label = _text(row.get("label")) or platform
        social_models.append(SnapshotSocialLink(platform=platform, label=label, url=url))
    robots = seo_settings.get("robots_index")
    include_ld = seo_settings.get("include_person_json_ld")
    snapshot = PublishedPortfolioSnapshotV1(
        portfolio_id=portfolio_id,
        version_number=version_number,
        published_at=published_at,
        template=SnapshotTemplate(
            template_id=str(template["template_id"]),
            template_version_id=str(template["template_version_id"]),
            semver=str(template["semver"]),
            renderer_key=str(template["renderer_key"]),
            theme_tokens=dict(theme_tokens),
        ),
        seo=SnapshotSeo(
            meta_title=_text(seo_settings.get("meta_title")),
            meta_description=_text(seo_settings.get("meta_description")),
            og_public_cdn_url=str(og["public_cdn_url"]) if og else None,
            robots_index=True if robots is None else bool(robots),
            canonical_url_mode=mode,
            include_person_json_ld=True if include_ld is None else bool(include_ld),
        ),
        identity=SnapshotIdentity(
            full_name=_text(facts.get("full_name")) or "",
            headline=headline,
            avatar_public_cdn_url=str(avatar["public_cdn_url"]) if avatar else None,
            location_label=_text(facts.get("location_label")),
            contact=SnapshotContact(
                public_email=_text(contact_map.get("public_email")),
                phone=_text(contact_map.get("phone")),
                availability_status=_text(contact_map.get("availability_status")),
                cta_label=_text(contact_map.get("cta_label")),
                cta_url=_text(contact_map.get("cta_url")),
            ),
            social_links=social_models,
        ),
        sections=built_sections,
        public_media_manifest=manifest,
    )
    dumped = snapshot.model_dump(mode="json")
    return dumped


def _canonical_mode(value: str) -> Literal["PATH", "SUBDOMAIN", "CUSTOM_DOMAIN"]:
    if value == "SUBDOMAIN":
        return "SUBDOMAIN"
    if value == "CUSTOM_DOMAIN":
        return "CUSTOM_DOMAIN"
    return "PATH"


def _label_field(entity_type: str) -> str:
    return {
        "EXPERIENCE": "role_title",
        "PROJECT": "title",
        "SKILL": "name",
        "EDUCATION": "institution_name",
        "CERTIFICATION": "name",
        "PUBLICATION": "title",
        "ACHIEVEMENT": "title",
        "SERVICE": "service_title",
        "TESTIMONIAL": "quote_text",
        "CUSTOM_SECTION": "section_title",
    }.get(entity_type, "label")
