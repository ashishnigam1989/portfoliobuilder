"""M3 rules that do not need Postgres: contrast, switch, and catalog copy."""

from pathlib import Path

from app.modules.portfolio.domain.switching import may_create_portfolio, plan_template_switch
from app.modules.templates.application.catalog import CATALOG_NOTE, starter_catalog
from app.modules.templates.application.tokens import ThemeRejected, validate_theme_tokens
from app.modules.templates.domain.contrast import contrast_ratio

_SCHEMA = {
    "schema_version": 1,
    "allowed_palettes": ["slate-indigo"],
    "allowed_heading_fonts": ["inter"],
    "allowed_body_fonts": ["inter"],
    "min_contrast_ratio": 4.5,
    "palette_backgrounds": {"slate-indigo": "#F8FAFC"},
}


def test_contrast_accepts_the_seed_accent_and_rejects_a_pale_one() -> None:
    assert contrast_ratio("#3B5BDB", "#F8FAFC") >= 4.5
    assert contrast_ratio("#F8FAFC", "#FFFFFF") < 4.5


def test_unknown_theme_key_is_rejected_before_save() -> None:
    payload = {
        "schema_version": 1,
        "palette_preset_id": "slate-indigo",
        "accent_hex": "#3B5BDB",
        "heading_font_id": "inter",
        "body_font_id": "inter",
        "density": "COMFORTABLE",
        "color_mode": "SYSTEM",
        "custom_css": "body{}",
    }
    try:
        validate_theme_tokens(payload, _SCHEMA)
    except ThemeRejected as exc:
        assert exc.code == "VALIDATION_ERROR"
    else:
        raise AssertionError("unknown token key was accepted")


def test_low_contrast_accent_is_a_contrast_failure() -> None:
    payload = {
        "schema_version": 1,
        "palette_preset_id": "slate-indigo",
        "accent_hex": "#F8FAFC",
        "heading_font_id": "inter",
        "body_font_id": "inter",
        "density": "COMFORTABLE",
        "color_mode": "SYSTEM",
    }
    try:
        validate_theme_tokens(payload, _SCHEMA)
    except ThemeRejected as exc:
        assert exc.code == "THEME_CONTRAST_VIOLATION"
    else:
        raise AssertionError("pale accent was accepted")


def test_switch_keeps_counts_and_warns_on_unknown_slots() -> None:
    plan = plan_template_switch(
        current_slots=["HERO", "SERVICES", "PROJECTS"],
        target_slots=["HERO", "PROJECTS"],
        template_name="Developer Minimal",
        item_selection_count=4,
        copy_override_count=2,
    )
    assert plan["remapped_section_count"] == 2
    assert plan["preserved_item_selections_count"] == 4
    assert plan["preserved_copy_overrides_count"] == 2
    assert plan["slots_to_add"] == []
    assert plan["unmapped_slot_warnings"][0]["section_slot_key"] == "SERVICES"
    assert "profile entries remain saved" in plan["unmapped_slot_warnings"][0]["message"]


def test_portfolio_creation_follows_the_entitlement_port() -> None:
    assert may_create_portfolio(True) is True
    assert may_create_portfolio(False) is False
    source = (
        Path(__file__).resolve().parents[3]
        / "src/backend/app/modules/portfolio/application/service.py"
    )
    text = source.read_text()
    assert "MAX_PORTFOLIOS" in text
    assert "integer_value" not in text


def test_seed_catalog_does_not_close_the_count_questions() -> None:
    note = CATALOG_NOTE.lower()
    assert "does not close" in note
    assert "final" not in note
    slugs = {row["slug"] for row in starter_catalog()}
    assert "developer-minimal" in slugs
    assert "freelancer-showcase" in slugs
    assert "ats-classic-single-column" in slugs
    for row in starter_catalog():
        assert "html" not in row["slot_schema"]
        assert "<" not in row["description"]
