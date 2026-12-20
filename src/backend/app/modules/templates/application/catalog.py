"""Starter catalog data from DOC-P4-06 Sec. 4.

The row count is seed data. It does not close OQ-TPL-01 or OQ-RES-02.
"""

import json
import uuid
from typing import TypedDict

CATALOG_NOTE = (
    "This starter catalog is reference data. "
    "The number of templates does not close the open template-count question."
)

_THEME_SCHEMA: dict[str, object] = {
    "schema_version": 1,
    "allowed_palettes": ["slate-indigo", "zinc-emerald", "stone-amber"],
    "allowed_heading_fonts": ["inter", "jetbrains-mono", "fraunces"],
    "allowed_body_fonts": ["inter", "source-sans"],
    "min_contrast_ratio": 4.5,
    "palette_backgrounds": {
        "slate-indigo": "#F8FAFC",
        "zinc-emerald": "#FAFAFA",
        "stone-amber": "#FAFAF9",
    },
}

_DESIGNER_THEME: dict[str, object] = {
    **_THEME_SCHEMA,
    "allowed_heading_fonts": ["inter", "fraunces"],
}

_DEFAULT_TOKENS: dict[str, object] = {
    "schema_version": 1,
    "palette_preset_id": "slate-indigo",
    "accent_hex": "#3B5BDB",
    "heading_font_id": "inter",
    "body_font_id": "inter",
    "density": "COMFORTABLE",
    "color_mode": "SYSTEM",
}

_CORE_SLOTS = [
    "HERO",
    "SUMMARY",
    "EXPERIENCE",
    "PROJECTS",
    "SKILLS",
    "EDUCATION",
    "CERTIFICATIONS",
    "PUBLICATIONS",
    "ACHIEVEMENTS",
    "CUSTOM",
    "CONTACT",
]
_SHOWCASE_SLOTS = [*_CORE_SLOTS[:9], "SERVICES", "TESTIMONIALS", "CUSTOM", "CONTACT"]
_VARIANTS = {
    "PROJECTS": ["GRID_CARDS", "CASE_STUDY_LIST"],
    "EXPERIENCE": ["TIMELINE", "COMPACT"],
}


class CatalogTemplate(TypedDict):
    template_id: str
    version_id: str
    slug: str
    template_kind: str
    display_name: str
    description: str
    persona_category: str
    renderer_key: str
    slot_schema: dict[str, object]
    theme_token_schema: dict[str, object]
    default_tokens: dict[str, object]


def _stable_id(name: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://portfoliobuilder.local/templates/{name}"))


def _slot_schema(slots: list[str], kind: str) -> dict[str, object]:
    return {
        "schema_version": 1,
        "supported_slots": slots,
        "layout_variants_by_slot": _VARIANTS if kind == "PORTFOLIO" else {},
        "sample_fixture": {
            "schema_version": 1,
            "full_name": "Sample Person",
            "headline": "Sample headline for this layout",
        },
    }


def starter_catalog() -> list[CatalogTemplate]:
    specs: list[tuple[str, str, str, str, str, list[str], dict[str, object]]] = [
        (
            "student-launchpad",
            "PORTFOLIO",
            "Student Launchpad",
            "STUDENT_FRESHER",
            "A starter layout for students and recent graduates.",
            _CORE_SLOTS,
            _THEME_SCHEMA,
        ),
        (
            "developer-minimal",
            "PORTFOLIO",
            "Developer Minimal",
            "DEVELOPER",
            "A compact layout for software developers.",
            _CORE_SLOTS,
            _THEME_SCHEMA,
        ),
        (
            "designer-case-study",
            "PORTFOLIO",
            "Designer Case Study",
            "DESIGNER",
            "A case-study layout for designers.",
            _CORE_SLOTS,
            _DESIGNER_THEME,
        ),
        (
            "executive-consultant",
            "PORTFOLIO",
            "Executive Consultant",
            "PROFESSIONAL_EXECUTIVE",
            "A layout for executives and consultants.",
            _SHOWCASE_SLOTS,
            _THEME_SCHEMA,
        ),
        (
            "freelancer-showcase",
            "PORTFOLIO",
            "Freelancer Showcase",
            "FREELANCER_AGENCY",
            "A layout that includes services and testimonials.",
            _SHOWCASE_SLOTS,
            _THEME_SCHEMA,
        ),
        (
            "general-modern",
            "PORTFOLIO",
            "General Modern",
            "MINIMAL_GENERAL",
            "A general layout for any profession.",
            _SHOWCASE_SLOTS,
            _THEME_SCHEMA,
        ),
        (
            "ats-classic-single-column",
            "RESUME",
            "ATS Classic",
            "MINIMAL_GENERAL",
            "A single-column resume layout. Resume drafting is a later milestone.",
            ["SUMMARY", "EXPERIENCE", "EDUCATION", "SKILLS"],
            _THEME_SCHEMA,
        ),
        (
            "ats-modern-compact",
            "RESUME",
            "ATS Modern Compact",
            "DEVELOPER",
            "A compact resume layout. Resume drafting is a later milestone.",
            ["SUMMARY", "EXPERIENCE", "PROJECTS", "SKILLS", "EDUCATION"],
            _THEME_SCHEMA,
        ),
        (
            "ats-academic-cv",
            "RESUME",
            "ATS Academic CV",
            "STUDENT_FRESHER",
            "An academic resume layout. Resume drafting is a later milestone.",
            ["SUMMARY", "EDUCATION", "PUBLICATIONS", "EXPERIENCE"],
            _THEME_SCHEMA,
        ),
    ]
    rows: list[CatalogTemplate] = []
    for slug, kind, name, persona, description, slots, theme in specs:
        rows.append(
            {
                "template_id": _stable_id(slug),
                "version_id": _stable_id(f"{slug}@1.0.0"),
                "slug": slug,
                "template_kind": kind,
                "display_name": name,
                "description": description,
                "persona_category": persona,
                "renderer_key": f"{kind.lower()}/{slug}@v1",
                "slot_schema": _slot_schema(slots, kind),
                "theme_token_schema": theme,
                "default_tokens": dict(_DEFAULT_TOKENS),
            }
        )
    return rows


def seed_statements() -> list[tuple[str, dict[str, object]]]:
    """Idempotent INSERT statements. Running them twice keeps one row per slug."""

    statements: list[tuple[str, dict[str, object]]] = []
    for row in starter_catalog():
        statements.append(
            (
                """
                INSERT INTO templates (
                    id, slug, template_kind, display_name, description, persona_category,
                    status, is_premium_tier_candidate, version
                ) VALUES (
                    :template_id, :slug, :template_kind, :display_name, :description,
                    :persona_category, 'ACTIVE', false, 1
                )
                ON CONFLICT (slug) DO UPDATE SET
                    template_kind = EXCLUDED.template_kind,
                    display_name = EXCLUDED.display_name,
                    description = EXCLUDED.description,
                    persona_category = EXCLUDED.persona_category,
                    status = 'ACTIVE',
                    updated_at = now()
                """,
                {
                    "template_id": row["template_id"],
                    "slug": row["slug"],
                    "template_kind": row["template_kind"],
                    "display_name": row["display_name"],
                    "description": row["description"],
                    "persona_category": row["persona_category"],
                },
            )
        )
        statements.append(
            (
                """
                INSERT INTO template_versions (
                    id, template_id, major_version, minor_version, patch_version, semver,
                    renderer_key, slot_schema_jsonb, theme_token_schema_jsonb,
                    default_tokens_jsonb
                ) VALUES (
                    :version_id, :template_id, 1, 0, 0, '1.0.0',
                    :renderer_key, CAST(:slot_schema AS jsonb),
                    CAST(:theme_schema AS jsonb), CAST(:default_tokens AS jsonb)
                )
                ON CONFLICT (template_id, semver) DO UPDATE SET
                    renderer_key = EXCLUDED.renderer_key,
                    slot_schema_jsonb = EXCLUDED.slot_schema_jsonb,
                    theme_token_schema_jsonb = EXCLUDED.theme_token_schema_jsonb,
                    default_tokens_jsonb = EXCLUDED.default_tokens_jsonb
                """,
                {
                    "version_id": row["version_id"],
                    "template_id": row["template_id"],
                    "renderer_key": row["renderer_key"],
                    "slot_schema": json.dumps(row["slot_schema"]),
                    "theme_schema": json.dumps(row["theme_token_schema"]),
                    "default_tokens": json.dumps(row["default_tokens"]),
                },
            )
        )
        statements.append(
            (
                """
                UPDATE templates
                SET latest_version_id = :version_id, updated_at = now()
                WHERE id = :template_id
                """,
                {"version_id": row["version_id"], "template_id": row["template_id"]},
            )
        )
    return statements
