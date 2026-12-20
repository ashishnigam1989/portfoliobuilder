"""Profile request bodies. Unknown fields are rejected."""

from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field

from app.core.schemas import StrictRequestModel

_YM = r"^[0-9]{4}-(0[1-9]|1[0-2])$"
Engagement = Literal[
    "FULL_TIME",
    "PART_TIME",
    "INTERNSHIP",
    "FREELANCE",
    "CONSULTING",
    "FOUNDER_VENTURE",
    "VOLUNTEER",
    "APPRENTICESHIP",
]
ProjectCategory = Literal[
    "SOFTWARE",
    "DESIGN_CASE_STUDY",
    "ACADEMIC_CAPSTONE",
    "RESEARCH",
    "CLIENT_ENGAGEMENT",
    "BUSINESS_CASE",
    "CREATIVE_WORK",
    "OTHER",
]
PublicationType = Literal[
    "JOURNAL_PAPER",
    "CONFERENCE_PAPER",
    "BOOK_OR_CHAPTER",
    "PATENT",
    "WHITEPAPER",
    "ARTICLE",
    "THESIS",
    "OTHER",
]
AchievementCategory = Literal[
    "AWARD",
    "SPEAKING",
    "COMPETITION",
    "SCHOLARSHIP",
    "LEADERSHIP",
    "COMMUNITY",
    "VENTURE_MILESTONE",
    "OTHER",
]
Layout = Literal["LIST", "CARDS", "TIMELINE", "RICHTEXT"]
Platform = Literal[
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
]
Proficiency = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED", "EXPERT"]
CareerStage = Literal[
    "STUDENT",
    "FRESHER",
    "WORKING_PROFESSIONAL",
    "DEVELOPER",
    "DESIGNER",
    "FREELANCER",
    "CONSULTANT",
    "FOUNDER",
    "OTHER",
]


class ProfilePatch(StrictRequestModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    headline: str | None = Field(default=None, max_length=180)
    career_stage: CareerStage | None = None
    summary_ast: dict[str, object] | None = None
    location_jsonb: dict[str, object] | None = None
    contact_preferences_jsonb: dict[str, object] | None = None
    avatar_media_id: UUID | None = None
    version: int | None = None


class ReorderBody(StrictRequestModel):
    ordered_ids: list[UUID] = Field(max_length=500)


class ExperienceCreate(StrictRequestModel):
    engagement_type: Engagement
    role_title: str = Field(min_length=1, max_length=140)
    organization_name: str = Field(min_length=1, max_length=160)
    organization_url: str | None = Field(default=None, max_length=512)
    location_label: str | None = Field(default=None, max_length=120)
    start_year_month: str = Field(pattern=_YM)
    end_year_month: str | None = Field(default=None, pattern=_YM)
    is_current: bool = False
    summary_ast: dict[str, object] | None = None
    highlights: list[str] | None = None
    skill_ids: list[UUID] | None = None


class ExperiencePatch(StrictRequestModel):
    engagement_type: Engagement | None = None
    role_title: str | None = Field(default=None, min_length=1, max_length=140)
    organization_name: str | None = Field(default=None, min_length=1, max_length=160)
    organization_url: str | None = Field(default=None, max_length=512)
    location_label: str | None = Field(default=None, max_length=120)
    start_year_month: str | None = Field(default=None, pattern=_YM)
    end_year_month: str | None = Field(default=None, pattern=_YM)
    is_current: bool | None = None
    summary_ast: dict[str, object] | None = None
    version: int | None = None


class HighlightCreate(StrictRequestModel):
    highlight_text: str = Field(min_length=1, max_length=400)


class HighlightPatch(StrictRequestModel):
    highlight_text: str | None = Field(default=None, min_length=1, max_length=400)
    version: int | None = None


class SkillLinkBody(StrictRequestModel):
    skill_ids: list[UUID] = Field(max_length=50)


class EducationCreate(StrictRequestModel):
    institution_name: str = Field(min_length=1, max_length=160)
    credential_type: str = Field(min_length=1, max_length=140)
    field_of_study: str | None = Field(default=None, max_length=140)
    start_year_month: str | None = Field(default=None, pattern=_YM)
    end_year_month: str | None = Field(default=None, pattern=_YM)
    is_current: bool = False
    grade_or_honors: str | None = Field(default=None, max_length=80)
    coursework_ast: dict[str, object] | None = None


class EducationPatch(StrictRequestModel):
    institution_name: str | None = Field(default=None, min_length=1, max_length=160)
    credential_type: str | None = Field(default=None, min_length=1, max_length=140)
    field_of_study: str | None = Field(default=None, max_length=140)
    start_year_month: str | None = Field(default=None, pattern=_YM)
    end_year_month: str | None = Field(default=None, pattern=_YM)
    is_current: bool | None = None
    grade_or_honors: str | None = Field(default=None, max_length=80)
    coursework_ast: dict[str, object] | None = None
    version: int | None = None


class SkillCreate(StrictRequestModel):
    name: str = Field(min_length=1, max_length=80)
    category: str | None = Field(default=None, max_length=64)
    proficiency_level: Proficiency | None = None
    years_experience: float | None = Field(default=None, ge=0, le=80)


class SkillPatch(StrictRequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = Field(default=None, max_length=64)
    proficiency_level: Proficiency | None = None
    years_experience: float | None = Field(default=None, ge=0, le=80)
    version: int | None = None


class ProjectCreate(StrictRequestModel):
    title: str = Field(min_length=1, max_length=160)
    project_category: ProjectCategory | None = None
    role_or_contribution: str | None = Field(default=None, max_length=140)
    client_or_context: str | None = Field(default=None, max_length=160)
    start_year_month: str | None = Field(default=None, pattern=_YM)
    end_year_month: str | None = Field(default=None, pattern=_YM)
    is_current: bool = False
    summary_ast: dict[str, object] | None = None
    case_study_ast: dict[str, object] | None = None
    links_jsonb: dict[str, object] | None = None
    highlights: list[str] | None = None
    skill_ids: list[UUID] | None = None


class ProjectPatch(StrictRequestModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    project_category: ProjectCategory | None = None
    role_or_contribution: str | None = Field(default=None, max_length=140)
    client_or_context: str | None = Field(default=None, max_length=160)
    start_year_month: str | None = Field(default=None, pattern=_YM)
    end_year_month: str | None = Field(default=None, pattern=_YM)
    is_current: bool | None = None
    summary_ast: dict[str, object] | None = None
    case_study_ast: dict[str, object] | None = None
    links_jsonb: dict[str, object] | None = None
    version: int | None = None


class ProjectMediaItem(StrictRequestModel):
    media_asset_id: UUID
    caption: str | None = Field(default=None, max_length=200)


class ProjectMediaBody(StrictRequestModel):
    items: list[ProjectMediaItem] = Field(max_length=10)


class CertificationCreate(StrictRequestModel):
    name: str = Field(min_length=1, max_length=160)
    issuing_organization: str = Field(min_length=1, max_length=160)
    issue_year_month: str | None = Field(default=None, pattern=_YM)
    expiration_year_month: str | None = Field(default=None, pattern=_YM)
    credential_id: str | None = Field(default=None, max_length=120)
    credential_url: str | None = Field(default=None, max_length=512)
    badge_media_id: UUID | None = None


class CertificationPatch(StrictRequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    issuing_organization: str | None = Field(default=None, min_length=1, max_length=160)
    issue_year_month: str | None = Field(default=None, pattern=_YM)
    expiration_year_month: str | None = Field(default=None, pattern=_YM)
    credential_id: str | None = Field(default=None, max_length=120)
    credential_url: str | None = Field(default=None, max_length=512)
    badge_media_id: UUID | None = None
    version: int | None = None


class PublicationCreate(StrictRequestModel):
    title: str = Field(min_length=1, max_length=240)
    publication_type: PublicationType | None = None
    publisher_or_venue: str | None = Field(default=None, max_length=160)
    published_year_month: str | None = Field(default=None, pattern=_YM)
    co_authors: str | None = Field(default=None, max_length=300)
    doi_or_identifier: str | None = Field(default=None, max_length=120)
    publication_url: str | None = Field(default=None, max_length=512)
    summary_ast: dict[str, object] | None = None


class PublicationPatch(StrictRequestModel):
    title: str | None = Field(default=None, min_length=1, max_length=240)
    publication_type: PublicationType | None = None
    publisher_or_venue: str | None = Field(default=None, max_length=160)
    published_year_month: str | None = Field(default=None, pattern=_YM)
    co_authors: str | None = Field(default=None, max_length=300)
    doi_or_identifier: str | None = Field(default=None, max_length=120)
    publication_url: str | None = Field(default=None, max_length=512)
    summary_ast: dict[str, object] | None = None
    version: int | None = None


class AchievementCreate(StrictRequestModel):
    title: str = Field(min_length=1, max_length=160)
    category: AchievementCategory
    issuer_or_venue: str | None = Field(default=None, max_length=160)
    achieved_year_month: str | None = Field(default=None, pattern=_YM)
    description_ast: dict[str, object] | None = None
    reference_url: str | None = Field(default=None, max_length=512)


class AchievementPatch(StrictRequestModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: AchievementCategory | None = None
    issuer_or_venue: str | None = Field(default=None, max_length=160)
    achieved_year_month: str | None = Field(default=None, pattern=_YM)
    description_ast: dict[str, object] | None = None
    reference_url: str | None = Field(default=None, max_length=512)
    version: int | None = None


class ServiceCreate(StrictRequestModel):
    service_title: str = Field(min_length=1, max_length=140)
    delivery_format: str | None = Field(default=None, max_length=64)
    engagement_scope_summary: str | None = Field(default=None, max_length=240)
    description_ast: dict[str, object] | None = None
    cta_label: str | None = Field(default=None, max_length=60)
    cta_url: str | None = Field(default=None, max_length=512)


class ServicePatch(StrictRequestModel):
    service_title: str | None = Field(default=None, min_length=1, max_length=140)
    delivery_format: str | None = Field(default=None, max_length=64)
    engagement_scope_summary: str | None = Field(default=None, max_length=240)
    description_ast: dict[str, object] | None = None
    cta_label: str | None = Field(default=None, max_length=60)
    cta_url: str | None = Field(default=None, max_length=512)
    version: int | None = None


class TestimonialCreate(StrictRequestModel):
    author_name: str = Field(min_length=1, max_length=120)
    author_title_or_company: str | None = Field(default=None, max_length=160)
    relationship_context: str | None = Field(default=None, max_length=120)
    quote_text: str = Field(min_length=1, max_length=1000)
    source_url: str | None = Field(default=None, max_length=512)
    avatar_media_id: UUID | None = None


class TestimonialPatch(StrictRequestModel):
    author_name: str | None = Field(default=None, min_length=1, max_length=120)
    author_title_or_company: str | None = Field(default=None, max_length=160)
    relationship_context: str | None = Field(default=None, max_length=120)
    quote_text: str | None = Field(default=None, min_length=1, max_length=1000)
    source_url: str | None = Field(default=None, max_length=512)
    avatar_media_id: UUID | None = None
    version: int | None = None


class CustomSectionCreate(StrictRequestModel):
    section_title: str = Field(min_length=1, max_length=100)
    section_layout_hint: Layout | None = None


class CustomSectionPatch(StrictRequestModel):
    section_title: str | None = Field(default=None, min_length=1, max_length=100)
    section_layout_hint: Layout | None = None
    version: int | None = None


class CustomItemCreate(StrictRequestModel):
    item_title: str = Field(min_length=1, max_length=160)
    item_subtitle: str | None = Field(default=None, max_length=160)
    date_label: str | None = Field(default=None, max_length=60)
    item_url: str | None = Field(default=None, max_length=512)
    body_ast: dict[str, object] | None = None


class CustomItemPatch(StrictRequestModel):
    item_title: str | None = Field(default=None, min_length=1, max_length=160)
    item_subtitle: str | None = Field(default=None, max_length=160)
    date_label: str | None = Field(default=None, max_length=60)
    item_url: str | None = Field(default=None, max_length=512)
    body_ast: dict[str, object] | None = None
    version: int | None = None


class SocialLinkCreate(StrictRequestModel):
    platform: Platform
    display_label: str | None = Field(default=None, max_length=80)
    url: str = Field(min_length=8, max_length=512)


class SocialLinkPatch(StrictRequestModel):
    platform: Platform | None = None
    display_label: str | None = Field(default=None, max_length=80)
    url: str | None = Field(default=None, max_length=512)
    version: int | None = None


class ImportCreate(StrictRequestModel):
    import_source_type: Literal["RESUME_PDF_MEDIA"]
    source_media_id: UUID


class ImportCurate(StrictRequestModel):
    extracted_payload_jsonb: dict[str, object]


class ImportCommit(StrictRequestModel):
    merge_strategy: Literal["APPEND_NEW"]
    experiences: list[ExperienceCreate] = Field(default_factory=list)
    educations: list[EducationCreate] = Field(default_factory=list)
    skills: list[SkillCreate] = Field(default_factory=list)
    projects: list[ProjectCreate] = Field(default_factory=list)
    certifications: list[CertificationCreate] = Field(default_factory=list)
    publications: list[PublicationCreate] = Field(default_factory=list)
    achievements: list[AchievementCreate] = Field(default_factory=list)
    services: list[ServiceCreate] = Field(default_factory=list)
    testimonials: list[TestimonialCreate] = Field(default_factory=list)
    custom_sections: list[CustomSectionCreate] = Field(
        default_factory=list, alias="custom-sections"
    )
    social_links: list[SocialLinkCreate] = Field(default_factory=list, alias="social-links")

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
        populate_by_name=True,
    )
