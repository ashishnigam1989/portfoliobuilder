"""Server-owned column catalog for the 18 profile collections. Names are not client input."""

from dataclasses import dataclass

_ENGAGEMENT = (
    "FULL_TIME",
    "PART_TIME",
    "INTERNSHIP",
    "FREELANCE",
    "CONSULTING",
    "FOUNDER_VENTURE",
    "VOLUNTEER",
    "APPRENTICESHIP",
)
_PROJECT = (
    "SOFTWARE",
    "DESIGN_CASE_STUDY",
    "ACADEMIC_CAPSTONE",
    "RESEARCH",
    "CLIENT_ENGAGEMENT",
    "BUSINESS_CASE",
    "CREATIVE_WORK",
    "OTHER",
)
_PUBLICATION = (
    "JOURNAL_PAPER",
    "CONFERENCE_PAPER",
    "BOOK_OR_CHAPTER",
    "PATENT",
    "WHITEPAPER",
    "ARTICLE",
    "THESIS",
    "OTHER",
)
_ACHIEVEMENT = (
    "AWARD",
    "SPEAKING",
    "COMPETITION",
    "SCHOLARSHIP",
    "LEADERSHIP",
    "COMMUNITY",
    "VENTURE_MILESTONE",
    "OTHER",
)
_PLATFORM = (
    "LINKEDIN",
    "GITHUB",
    "BEHANCE",
    "DRIBBBLE",
    "MEDIUM",
    "SUBSTACK",
    "YOUTUBE",
    "GOOGLE_SCHOLAR",
    "KAGGLE",
    "X",
    "CUSTOM_WEBSITE",
    "OTHER",
)
_PROFICIENCY = ("BEGINNER", "INTERMEDIATE", "ADVANCED", "EXPERT")
_LAYOUT = ("LIST", "CARDS", "TIMELINE", "RICHTEXT")


@dataclass(frozen=True, slots=True)
class FieldSpec:
    name: str
    kind: str
    required: bool = False
    choices: tuple[str, ...] = ()
    max_length: int = 0
    rich_bytes: int = 32768
    rich_chars: int = 1500
    media_purpose: str = ""


@dataclass(frozen=True, slots=True)
class CollectionSpec:
    key: str
    table: str
    parent_column: str
    fields: tuple[FieldSpec, ...]
    date_start: str | None = None
    date_end: str | None = None
    start_required: bool = False
    normalize_name: bool = False
    owner_table: str | None = None
    month_pair: tuple[str, str] | None = None


def _text(name: str, limit: int, *, required: bool = False) -> FieldSpec:
    return FieldSpec(name, "text", required=required, max_length=limit)


def _enum(name: str, choices: tuple[str, ...], *, required: bool = False) -> FieldSpec:
    return FieldSpec(name, "enum", required=required, choices=choices)


def _rich(name: str, *, chars: int = 1500, limit: int = 32768) -> FieldSpec:
    return FieldSpec(name, "rich", rich_bytes=limit, rich_chars=chars)


def _url(name: str, *, required: bool = False) -> FieldSpec:
    return FieldSpec(name, "url", required=required, max_length=512)


def _ym(name: str, *, required: bool = False) -> FieldSpec:
    return FieldSpec(name, "ym", required=required)


def _media(name: str, purpose: str) -> FieldSpec:
    return FieldSpec(name, "media", media_purpose=purpose)


COLLECTIONS: dict[str, CollectionSpec] = {
    spec.key: spec
    for spec in (
        CollectionSpec(
            "experiences",
            "profile_experiences",
            "profile_id",
            (
                _enum("engagement_type", _ENGAGEMENT, required=True),
                _text("role_title", 140, required=True),
                _text("organization_name", 160, required=True),
                _url("organization_url"),
                _text("location_label", 120),
                _ym("start_year_month", required=True),
                _ym("end_year_month"),
                FieldSpec("is_current", "bool"),
                _rich("summary_ast"),
            ),
            date_start="start_year_month",
            date_end="end_year_month",
            start_required=True,
        ),
        CollectionSpec(
            "experience-highlights",
            "profile_experience_highlights",
            "experience_id",
            (_text("highlight_text", 400, required=True),),
            owner_table="profile_experiences",
        ),
        CollectionSpec(
            "educations",
            "profile_educations",
            "profile_id",
            (
                _text("institution_name", 160, required=True),
                _text("credential_type", 140, required=True),
                _text("field_of_study", 140),
                _ym("start_year_month"),
                _ym("end_year_month"),
                FieldSpec("is_current", "bool"),
                _text("grade_or_honors", 80),
                _rich("coursework_ast"),
            ),
            date_start="start_year_month",
            date_end="end_year_month",
        ),
        CollectionSpec(
            "skills",
            "profile_skills",
            "profile_id",
            (
                _text("name", 80, required=True),
                _text("category", 64),
                _enum("proficiency_level", _PROFICIENCY),
                FieldSpec("years_experience", "number"),
            ),
            normalize_name=True,
        ),
        CollectionSpec(
            "projects",
            "profile_projects",
            "profile_id",
            (
                _text("title", 160, required=True),
                _enum("project_category", _PROJECT),
                _text("role_or_contribution", 140),
                _text("client_or_context", 160),
                _ym("start_year_month"),
                _ym("end_year_month"),
                FieldSpec("is_current", "bool"),
                _rich("summary_ast"),
                _rich("case_study_ast", chars=16000, limit=65536),
                FieldSpec("links_jsonb", "links"),
            ),
            date_start="start_year_month",
            date_end="end_year_month",
        ),
        CollectionSpec(
            "project-highlights",
            "profile_project_highlights",
            "project_id",
            (_text("highlight_text", 400, required=True),),
            owner_table="profile_projects",
        ),
        CollectionSpec(
            "certifications",
            "profile_certifications",
            "profile_id",
            (
                _text("name", 160, required=True),
                _text("issuing_organization", 160, required=True),
                _ym("issue_year_month"),
                _ym("expiration_year_month"),
                _text("credential_id", 120),
                _url("credential_url"),
                _media("badge_media_id", "CERT_BADGE"),
            ),
            month_pair=("issue_year_month", "expiration_year_month"),
        ),
        CollectionSpec(
            "publications",
            "profile_publications",
            "profile_id",
            (
                _text("title", 240, required=True),
                _enum("publication_type", _PUBLICATION),
                _text("publisher_or_venue", 160),
                _ym("published_year_month"),
                _text("co_authors", 300),
                _text("doi_or_identifier", 120),
                _url("publication_url"),
                _rich("summary_ast"),
            ),
        ),
        CollectionSpec(
            "achievements",
            "profile_achievements",
            "profile_id",
            (
                _text("title", 160, required=True),
                _enum("category", _ACHIEVEMENT, required=True),
                _text("issuer_or_venue", 160),
                _ym("achieved_year_month"),
                _rich("description_ast"),
                _url("reference_url"),
            ),
        ),
        CollectionSpec(
            "services",
            "profile_services",
            "profile_id",
            (
                _text("service_title", 140, required=True),
                _text("delivery_format", 64),
                _text("engagement_scope_summary", 240),
                _rich("description_ast"),
                _text("cta_label", 60),
                _url("cta_url"),
            ),
        ),
        CollectionSpec(
            "testimonials",
            "profile_testimonials",
            "profile_id",
            (
                _text("author_name", 120, required=True),
                _text("author_title_or_company", 160),
                _text("relationship_context", 120),
                _text("quote_text", 1000, required=True),
                _url("source_url"),
                _media("avatar_media_id", "TESTIMONIAL_AVATAR"),
            ),
        ),
        CollectionSpec(
            "custom-sections",
            "profile_custom_sections",
            "profile_id",
            (
                _text("section_title", 100, required=True),
                _enum("section_layout_hint", _LAYOUT),
            ),
        ),
        CollectionSpec(
            "custom-items",
            "profile_custom_section_items",
            "custom_section_id",
            (
                _text("item_title", 160, required=True),
                _text("item_subtitle", 160),
                _text("date_label", 60),
                _url("item_url"),
                _rich("body_ast"),
            ),
            owner_table="profile_custom_sections",
        ),
        CollectionSpec(
            "social-links",
            "profile_social_links",
            "profile_id",
            (
                _enum("platform", _PLATFORM, required=True),
                _text("display_label", 80),
                _url("url", required=True),
            ),
        ),
    )
}

TOP_LEVEL = (
    "experiences",
    "educations",
    "skills",
    "projects",
    "certifications",
    "publications",
    "achievements",
    "services",
    "testimonials",
    "custom-sections",
    "social-links",
)

PRESENCE_TABLES: dict[str, str] = {
    "experiences": "profile_experiences",
    "educations": "profile_educations",
    "skills": "profile_skills",
    "projects": "profile_projects",
    "certifications": "profile_certifications",
    "publications": "profile_publications",
    "achievements": "profile_achievements",
    "services": "profile_services",
    "testimonials": "profile_testimonials",
    "custom_sections": "profile_custom_sections",
    "social_links": "profile_social_links",
}
