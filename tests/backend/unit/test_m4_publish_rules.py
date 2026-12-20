"""Pure publish rules: snapshots ignore suggestions, and slug shape stays strict."""

from app.modules.publishing.domain.slugs import normalize_slug, slug_format_reason
from app.modules.publishing.domain.snapshot import build_snapshot


def _template() -> dict[str, object]:
    return {
        "template_id": "template",
        "template_version_id": "version",
        "semver": "1.0.0",
        "renderer_key": "portfolio/developer-minimal@v1",
        "supported_slots": ["SUMMARY", "EXPERIENCE"],
    }


def test_snapshot_drops_pending_suggestion_text_and_private_contact() -> None:
    snapshot = build_snapshot(
        portfolio_id="portfolio",
        version_number=1,
        published_at="2026-12-20T00:00:00Z",
        template=_template(),
        theme_tokens={"schema_version": 1, "accent_hex": "#112233"},
        seo_settings={"schema_version": 1, "robots_index": False, "include_person_json_ld": True},
        canonical_url_mode="PATH",
        facts={
            "full_name": "Aarav Shah",
            "headline": "Engineer",
            "summary_ast": {"schema_version": 1, "type": "doc", "content": []},
            "location_label": None,
            "avatar_media_id": None,
            "contact": {
                "public_email": None,
                "phone": None,
                "availability_status": None,
                "cta_label": None,
                "cta_url": None,
            },
            "social_links": [],
            "labels": {"EXPERIENCE:exp-1": "Engineer at Real Co"},
        },
        sections=[
            {
                "id": "summary",
                "section_slot_key": "SUMMARY",
                "is_visible": True,
                "display_title_override": None,
                "layout_variant": None,
            },
            {
                "id": "experience",
                "section_slot_key": "EXPERIENCE",
                "is_visible": True,
                "display_title_override": "Work",
                "layout_variant": None,
            },
        ],
        selections=[
            {
                "section_config_id": "experience",
                "source_entity_type": "EXPERIENCE",
                "source_entity_id": "exp-1",
                "is_visible": True,
                "is_featured": False,
                "sort_order": 0,
            }
        ],
        overrides=[],
        media_by_id={},
        suggestion_rows=[
            {
                "status": "PENDING_REVIEW",
                "suggested_text": "Invented employer at Fabricated Labs with 99% growth",
            }
        ],
    )
    rendered = str(snapshot)
    assert "Fabricated Labs" not in rendered
    assert "99%" not in rendered
    assert snapshot["identity"]["contact"]["public_email"] is None
    assert snapshot["identity"]["headline"] == "Engineer"
    assert snapshot["seo"]["robots_index"] is False
    assert snapshot["sections"][1]["items"][0]["label"] == "Engineer at Real Co"


def test_slug_rules_reject_short_reserved_shapes() -> None:
    assert slug_format_reason(normalize_slug("Ab")) == "INVALID_FORMAT"
    assert slug_format_reason(normalize_slug("bad--slug")) == "INVALID_FORMAT"
    assert slug_format_reason(normalize_slug("Aarav-Shah")) is None
    assert normalize_slug("Aarav-Shah") == "aarav-shah"
