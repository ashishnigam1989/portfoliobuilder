"""Canonical profile tables. The shell row is M1. Section tables are M2."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_JSON = text("'{\"schema_version\": 1}'::jsonb")
_DOC = text('\'{"schema_version": 1, "type": "doc", "content": []}\'::jsonb')
_LINKS = text('\'{"schema_version": 1, "items": []}\'::jsonb')
_WARNINGS = text('\'{"schema_version": 1, "warnings": []}\'::jsonb')
_STAGES = (
    "'STUDENT', 'FRESHER', 'WORKING_PROFESSIONAL', 'DEVELOPER', 'DESIGNER', "
    "'FREELANCER', 'CONSULTANT', 'FOUNDER', 'OTHER'"
)
_YM = "^[0-9]{4}-(0[1-9]|1[0-2])$"


def _doc_check(column: str, limit: int, name: str) -> CheckConstraint:
    return CheckConstraint(
        f"jsonb_typeof({column}) = 'object' AND ({column} ->> 'schema_version') = '1' "
        f"AND ({column} ->> 'type') = 'doc' AND octet_length(({column})::text) <= {limit}",
        name=name,
    )


def _ym_check(column: str, name: str) -> CheckConstraint:
    return CheckConstraint(f"{column} IS NULL OR {column} ~ '{_YM}'", name=name)


def _range_check(start: str, end: str, name: str) -> CheckConstraint:
    return CheckConstraint(
        f"(is_current = true AND {end} IS NULL) OR "
        f"(is_current = false AND ({end} IS NULL OR {start} IS NULL OR {end} >= {start}))",
        name=name,
    )


def _url_check(column: str, name: str, *, required: bool = False) -> CheckConstraint:
    pattern = f"{column} ~ '^https?://'"
    expression = pattern if required else f"{column} IS NULL OR {pattern}"
    return CheckConstraint(expression, name=name)


def _profile_fk(name: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["workspace_id", "profile_id"],
        ["professional_profiles.workspace_id", "professional_profiles.id"],
        ondelete="CASCADE",
        name=name,
    )


def _media_fk(column: str, name: str, ondelete: str) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["workspace_id", column],
        ["media_assets.workspace_id", "media_assets.id"],
        ondelete=ondelete,
        name=name,
    )


def _ordered(table: str, parent: str) -> Index:
    return Index(
        f"ix_{table}_ordered",
        "workspace_id",
        parent,
        text("sort_order ASC"),
        text("id ASC"),
    )


class ProfessionalProfile(Base):
    """Primary profile shell. ``avatar_media_id`` references ``media_assets`` from M2."""

    __tablename__ = "professional_profiles"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_professional_profiles_workspace_id"),
        CheckConstraint("version >= 1", name="ck_professional_profiles_version"),
        CheckConstraint(
            "char_length(btrim(full_name)) BETWEEN 1 AND 120",
            name="ck_professional_profiles_full_name",
        ),
        CheckConstraint(
            f"career_stage IS NULL OR career_stage IN ({_STAGES})",
            name="ck_professional_profiles_career_stage",
        ),
        CheckConstraint(
            "completeness_score BETWEEN 0 AND 100",
            name="ck_professional_profiles_completeness_score",
        ),
        _doc_check("summary_ast", 32768, "ck_professional_profiles_summary_ast"),
        _media_fk(
            "avatar_media_id",
            "fk_professional_profiles_avatar_media",
            "SET NULL (avatar_media_id)",
        ),
        Index(
            "uq_professional_profiles_primary",
            "workspace_id",
            unique=True,
            postgresql_where=text("is_primary = true"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    is_primary: Mapped[bool] = mapped_column(nullable=False, server_default=text("true"))
    full_name: Mapped[str] = mapped_column(String(120))
    headline: Mapped[str | None] = mapped_column(String(180))
    career_stage: Mapped[str | None] = mapped_column(String(32))
    summary_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    location_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    contact_preferences_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    avatar_media_id: Mapped[UUID | None] = mapped_column()
    completeness_score: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("0")
    )
    completeness_breakdown_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileExperience(Base):
    __tablename__ = "profile_experiences"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_experiences_workspace_id"),
        _profile_fk("fk_profile_experiences_profile"),
        CheckConstraint(
            "engagement_type IN ('FULL_TIME', 'PART_TIME', 'INTERNSHIP', 'FREELANCE', "
            "'CONSULTING', 'FOUNDER_VENTURE', 'VOLUNTEER', 'APPRENTICESHIP')",
            name="ck_profile_experiences_engagement_type",
        ),
        CheckConstraint("version >= 1", name="ck_profile_experiences_version"),
        _ym_check("start_year_month", "ck_profile_experiences_start_ym"),
        _ym_check("end_year_month", "ck_profile_experiences_end_ym"),
        _range_check("start_year_month", "end_year_month", "ck_profile_experiences_range"),
        _url_check("organization_url", "ck_profile_experiences_organization_url"),
        _doc_check("summary_ast", 32768, "ck_profile_experiences_summary_ast"),
        _ordered("profile_experiences", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    engagement_type: Mapped[str] = mapped_column(String(32))
    role_title: Mapped[str] = mapped_column(String(140))
    organization_name: Mapped[str] = mapped_column(String(160))
    organization_url: Mapped[str | None] = mapped_column(String(512))
    location_label: Mapped[str | None] = mapped_column(String(120))
    start_year_month: Mapped[str] = mapped_column(CHAR(7))
    end_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    is_current: Mapped[bool] = mapped_column(nullable=False, server_default=text("false"))
    summary_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileExperienceHighlight(Base):
    __tablename__ = "profile_experience_highlights"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "id", name="uq_profile_experience_highlights_workspace_id"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "experience_id"],
            ["profile_experiences.workspace_id", "profile_experiences.id"],
            ondelete="CASCADE",
            name="fk_profile_experience_highlights_experience",
        ),
        CheckConstraint(
            "char_length(btrim(highlight_text)) BETWEEN 1 AND 400",
            name="ck_profile_experience_highlights_text",
        ),
        CheckConstraint("version >= 1", name="ck_profile_experience_highlights_version"),
        Index(
            "ix_exp_highlights_ordered",
            "workspace_id",
            "experience_id",
            text("sort_order ASC"),
            text("id ASC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    experience_id: Mapped[UUID] = mapped_column()
    highlight_text: Mapped[str] = mapped_column(String(400))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileEducation(Base):
    __tablename__ = "profile_educations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_educations_workspace_id"),
        _profile_fk("fk_profile_educations_profile"),
        CheckConstraint("version >= 1", name="ck_profile_educations_version"),
        _ym_check("start_year_month", "ck_profile_educations_start_ym"),
        _ym_check("end_year_month", "ck_profile_educations_end_ym"),
        _range_check("start_year_month", "end_year_month", "ck_profile_educations_range"),
        _doc_check("coursework_ast", 32768, "ck_profile_educations_coursework_ast"),
        _ordered("profile_educations", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    institution_name: Mapped[str] = mapped_column(String(160))
    credential_type: Mapped[str] = mapped_column(String(140))
    field_of_study: Mapped[str | None] = mapped_column(String(140))
    start_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    end_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    is_current: Mapped[bool] = mapped_column(nullable=False, server_default=text("false"))
    grade_or_honors: Mapped[str | None] = mapped_column(String(80))
    coursework_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileSkill(Base):
    __tablename__ = "profile_skills"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_skills_workspace_id"),
        UniqueConstraint("profile_id", "name_normalized", name="uq_profile_skills_name"),
        _profile_fk("fk_profile_skills_profile"),
        CheckConstraint(
            "proficiency_level IS NULL OR proficiency_level IN "
            "('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'EXPERT')",
            name="ck_profile_skills_proficiency",
        ),
        CheckConstraint(
            "years_experience IS NULL OR (years_experience >= 0 AND years_experience <= 80)",
            name="ck_profile_skills_years",
        ),
        CheckConstraint("version >= 1", name="ck_profile_skills_version"),
        _ordered("profile_skills", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    name: Mapped[str] = mapped_column(String(80))
    name_normalized: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=text("'GENERAL'")
    )
    proficiency_level: Mapped[str | None] = mapped_column(String(24))
    years_experience: Mapped[float | None] = mapped_column(Numeric(4, 1))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileExperienceSkill(Base):
    __tablename__ = "profile_experience_skills"
    __table_args__ = (
        PrimaryKeyConstraint("workspace_id", "experience_id", "skill_id"),
        ForeignKeyConstraint(
            ["workspace_id", "experience_id"],
            ["profile_experiences.workspace_id", "profile_experiences.id"],
            ondelete="CASCADE",
            name="fk_profile_experience_skills_experience",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "skill_id"],
            ["profile_skills.workspace_id", "profile_skills.id"],
            ondelete="CASCADE",
            name="fk_profile_experience_skills_skill",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column()
    experience_id: Mapped[UUID] = mapped_column()
    skill_id: Mapped[UUID] = mapped_column()
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))


class ProfileProject(Base):
    __tablename__ = "profile_projects"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_projects_workspace_id"),
        _profile_fk("fk_profile_projects_profile"),
        CheckConstraint(
            "project_category IN ('SOFTWARE', 'DESIGN_CASE_STUDY', 'ACADEMIC_CAPSTONE', "
            "'RESEARCH', 'CLIENT_ENGAGEMENT', 'BUSINESS_CASE', 'CREATIVE_WORK', 'OTHER')",
            name="ck_profile_projects_category",
        ),
        CheckConstraint("version >= 1", name="ck_profile_projects_version"),
        _ym_check("start_year_month", "ck_profile_projects_start_ym"),
        _ym_check("end_year_month", "ck_profile_projects_end_ym"),
        _range_check("start_year_month", "end_year_month", "ck_profile_projects_range"),
        _doc_check("summary_ast", 32768, "ck_profile_projects_summary_ast"),
        _doc_check("case_study_ast", 65536, "ck_profile_projects_case_study_ast"),
        _ordered("profile_projects", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(160))
    project_category: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'OTHER'")
    )
    role_or_contribution: Mapped[str | None] = mapped_column(String(140))
    client_or_context: Mapped[str | None] = mapped_column(String(160))
    start_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    end_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    is_current: Mapped[bool] = mapped_column(nullable=False, server_default=text("false"))
    summary_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    case_study_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    links_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_LINKS
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileProjectHighlight(Base):
    __tablename__ = "profile_project_highlights"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_project_highlights_workspace_id"),
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["profile_projects.workspace_id", "profile_projects.id"],
            ondelete="CASCADE",
            name="fk_profile_project_highlights_project",
        ),
        CheckConstraint(
            "char_length(btrim(highlight_text)) BETWEEN 1 AND 400",
            name="ck_profile_project_highlights_text",
        ),
        CheckConstraint("version >= 1", name="ck_profile_project_highlights_version"),
        Index(
            "ix_project_highlights_ordered",
            "workspace_id",
            "project_id",
            text("sort_order ASC"),
            text("id ASC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    project_id: Mapped[UUID] = mapped_column()
    highlight_text: Mapped[str] = mapped_column(String(400))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileProjectSkill(Base):
    __tablename__ = "profile_project_skills"
    __table_args__ = (
        PrimaryKeyConstraint("workspace_id", "project_id", "skill_id"),
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["profile_projects.workspace_id", "profile_projects.id"],
            ondelete="CASCADE",
            name="fk_profile_project_skills_project",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "skill_id"],
            ["profile_skills.workspace_id", "profile_skills.id"],
            ondelete="CASCADE",
            name="fk_profile_project_skills_skill",
        ),
    )

    workspace_id: Mapped[UUID] = mapped_column()
    project_id: Mapped[UUID] = mapped_column()
    skill_id: Mapped[UUID] = mapped_column()
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))


class ProfileProjectMedia(Base):
    __tablename__ = "profile_project_media"
    __table_args__ = (
        PrimaryKeyConstraint("workspace_id", "project_id", "media_asset_id"),
        ForeignKeyConstraint(
            ["workspace_id", "project_id"],
            ["profile_projects.workspace_id", "profile_projects.id"],
            ondelete="CASCADE",
            name="fk_profile_project_media_project",
        ),
        _media_fk("media_asset_id", "fk_profile_project_media_asset", "CASCADE"),
    )

    workspace_id: Mapped[UUID] = mapped_column()
    project_id: Mapped[UUID] = mapped_column()
    media_asset_id: Mapped[UUID] = mapped_column()
    caption: Mapped[str | None] = mapped_column(String(200))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))


class ProfileCertification(Base):
    __tablename__ = "profile_certifications"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_certifications_workspace_id"),
        _profile_fk("fk_profile_certifications_profile"),
        _media_fk(
            "badge_media_id",
            "fk_profile_certifications_badge_media",
            "SET NULL (badge_media_id)",
        ),
        CheckConstraint(
            "expiration_year_month IS NULL OR issue_year_month IS NULL "
            "OR expiration_year_month >= issue_year_month",
            name="ck_profile_certifications_range",
        ),
        _ym_check("issue_year_month", "ck_profile_certifications_issue_ym"),
        _ym_check("expiration_year_month", "ck_profile_certifications_expiration_ym"),
        _url_check("credential_url", "ck_profile_certifications_credential_url"),
        CheckConstraint("version >= 1", name="ck_profile_certifications_version"),
        _ordered("profile_certifications", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    name: Mapped[str] = mapped_column(String(160))
    issuing_organization: Mapped[str] = mapped_column(String(160))
    issue_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    expiration_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    credential_id: Mapped[str | None] = mapped_column(String(120))
    credential_url: Mapped[str | None] = mapped_column(String(512))
    badge_media_id: Mapped[UUID | None] = mapped_column()
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfilePublication(Base):
    __tablename__ = "profile_publications"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_publications_workspace_id"),
        _profile_fk("fk_profile_publications_profile"),
        CheckConstraint(
            "publication_type IN ('JOURNAL_PAPER', 'CONFERENCE_PAPER', 'BOOK_OR_CHAPTER', "
            "'PATENT', 'WHITEPAPER', 'ARTICLE', 'THESIS', 'OTHER')",
            name="ck_profile_publications_type",
        ),
        _ym_check("published_year_month", "ck_profile_publications_published_ym"),
        _url_check("publication_url", "ck_profile_publications_url"),
        _doc_check("summary_ast", 32768, "ck_profile_publications_summary_ast"),
        CheckConstraint("version >= 1", name="ck_profile_publications_version"),
        _ordered("profile_publications", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(240))
    publication_type: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default=text("'ARTICLE'")
    )
    publisher_or_venue: Mapped[str | None] = mapped_column(String(160))
    published_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    co_authors: Mapped[str | None] = mapped_column(String(300))
    doi_or_identifier: Mapped[str | None] = mapped_column(String(120))
    publication_url: Mapped[str | None] = mapped_column(String(512))
    summary_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileAchievement(Base):
    __tablename__ = "profile_achievements"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_achievements_workspace_id"),
        _profile_fk("fk_profile_achievements_profile"),
        CheckConstraint(
            "category IN ('AWARD', 'SPEAKING', 'COMPETITION', 'SCHOLARSHIP', 'LEADERSHIP', "
            "'COMMUNITY', 'VENTURE_MILESTONE', 'OTHER')",
            name="ck_profile_achievements_category",
        ),
        _ym_check("achieved_year_month", "ck_profile_achievements_achieved_ym"),
        _url_check("reference_url", "ck_profile_achievements_reference_url"),
        _doc_check("description_ast", 32768, "ck_profile_achievements_description_ast"),
        CheckConstraint("version >= 1", name="ck_profile_achievements_version"),
        _ordered("profile_achievements", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(32))
    issuer_or_venue: Mapped[str | None] = mapped_column(String(160))
    achieved_year_month: Mapped[str | None] = mapped_column(CHAR(7))
    description_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    reference_url: Mapped[str | None] = mapped_column(String(512))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileServiceOffer(Base):
    __tablename__ = "profile_services"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_services_workspace_id"),
        _profile_fk("fk_profile_services_profile"),
        _url_check("cta_url", "ck_profile_services_cta_url"),
        _doc_check("description_ast", 32768, "ck_profile_services_description_ast"),
        CheckConstraint("version >= 1", name="ck_profile_services_version"),
        _ordered("profile_services", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    service_title: Mapped[str] = mapped_column(String(140))
    delivery_format: Mapped[str | None] = mapped_column(String(64))
    engagement_scope_summary: Mapped[str | None] = mapped_column(String(240))
    description_ast: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_DOC
    )
    cta_label: Mapped[str | None] = mapped_column(String(60))
    cta_url: Mapped[str | None] = mapped_column(String(512))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileTestimonial(Base):
    __tablename__ = "profile_testimonials"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_testimonials_workspace_id"),
        _profile_fk("fk_profile_testimonials_profile"),
        _media_fk(
            "avatar_media_id",
            "fk_profile_testimonials_avatar_media",
            "SET NULL (avatar_media_id)",
        ),
        CheckConstraint(
            "char_length(btrim(quote_text)) BETWEEN 1 AND 1000",
            name="ck_profile_testimonials_quote",
        ),
        _url_check("source_url", "ck_profile_testimonials_source_url"),
        CheckConstraint("version >= 1", name="ck_profile_testimonials_version"),
        _ordered("profile_testimonials", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    author_name: Mapped[str] = mapped_column(String(120))
    author_title_or_company: Mapped[str | None] = mapped_column(String(160))
    relationship_context: Mapped[str | None] = mapped_column(String(120))
    quote_text: Mapped[str] = mapped_column(String(1000))
    source_url: Mapped[str | None] = mapped_column(String(512))
    avatar_media_id: Mapped[UUID | None] = mapped_column()
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileCustomSection(Base):
    __tablename__ = "profile_custom_sections"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_custom_sections_workspace_id"),
        _profile_fk("fk_profile_custom_sections_profile"),
        CheckConstraint(
            "section_layout_hint IN ('LIST', 'CARDS', 'TIMELINE', 'RICHTEXT')",
            name="ck_profile_custom_sections_layout",
        ),
        CheckConstraint("version >= 1", name="ck_profile_custom_sections_version"),
        _ordered("profile_custom_sections", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    section_title: Mapped[str] = mapped_column(String(100))
    section_layout_hint: Mapped[str] = mapped_column(
        String(24), nullable=False, server_default=text("'LIST'")
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileCustomSectionItem(Base):
    __tablename__ = "profile_custom_section_items"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_custom_section_items_workspace_id"),
        ForeignKeyConstraint(
            ["workspace_id", "custom_section_id"],
            ["profile_custom_sections.workspace_id", "profile_custom_sections.id"],
            ondelete="CASCADE",
            name="fk_profile_custom_section_items_section",
        ),
        _url_check("item_url", "ck_profile_custom_section_items_url"),
        _doc_check("body_ast", 32768, "ck_profile_custom_section_items_body_ast"),
        CheckConstraint("version >= 1", name="ck_profile_custom_section_items_version"),
        Index(
            "ix_profile_custom_section_items_ordered",
            "workspace_id",
            "custom_section_id",
            text("sort_order ASC"),
            text("id ASC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    custom_section_id: Mapped[UUID] = mapped_column()
    item_title: Mapped[str] = mapped_column(String(160))
    item_subtitle: Mapped[str | None] = mapped_column(String(160))
    date_label: Mapped[str | None] = mapped_column(String(60))
    item_url: Mapped[str | None] = mapped_column(String(512))
    body_ast: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, server_default=_DOC)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileSocialLink(Base):
    __tablename__ = "profile_social_links"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_profile_social_links_workspace_id"),
        _profile_fk("fk_profile_social_links_profile"),
        CheckConstraint(
            "platform IN ('LINKEDIN', 'GITHUB', 'BEHANCE', 'DRIBBBLE', 'MEDIUM', 'SUBSTACK', "
            "'YOUTUBE', 'GOOGLE_SCHOLAR', 'KAGGLE', 'X', 'CUSTOM_WEBSITE', 'OTHER')",
            name="ck_profile_social_links_platform",
        ),
        _url_check("url", "ck_profile_social_links_url", required=True),
        CheckConstraint("version >= 1", name="ck_profile_social_links_version"),
        _ordered("profile_social_links", "profile_id"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    platform: Mapped[str] = mapped_column(String(32))
    display_label: Mapped[str | None] = mapped_column(String(80))
    url: Mapped[str] = mapped_column(String(512))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ProfileImportStaging(Base):
    __tablename__ = "profile_import_stagings"
    __table_args__ = (
        _profile_fk("fk_profile_import_stagings_profile"),
        _media_fk(
            "source_media_id",
            "fk_profile_import_stagings_media",
            "SET NULL (source_media_id)",
        ),
        CheckConstraint(
            "import_source_type IN ('RESUME_PDF_MEDIA')",
            name="ck_profile_import_stagings_source",
        ),
        CheckConstraint(
            "status IN ('QUEUED', 'PARSING', 'PENDING_USER_REVIEW', 'COMMITTED', "
            "'DISCARDED', 'FAILED')",
            name="ck_profile_import_stagings_status",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    profile_id: Mapped[UUID] = mapped_column()
    source_media_id: Mapped[UUID | None] = mapped_column()
    import_source_type: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(32), nullable=False, server_default=text("'QUEUED'"))
    extracted_payload_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_JSON
    )
    ambiguity_warnings_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_WARNINGS
    )
    committed_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
