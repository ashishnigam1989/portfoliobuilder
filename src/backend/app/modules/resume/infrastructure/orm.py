"""Resume drafts, immutable versions, and private export artifacts."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CHAR, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_FORMAT = text(
    '\'{"schema_version": 1, "page_size": "A4", "margin_preset": "NORMAL", '
    '"font_scale": "MEDIUM"}\'::jsonb'
)
_HIGHLIGHTS = text('\'{"schema_version": 1, "highlight_ids": []}\'::jsonb')
_SLOTS = (
    "'SUMMARY', 'EXPERIENCE', 'PROJECTS', 'SKILLS', 'EDUCATION', 'CERTIFICATIONS', "
    "'PUBLICATIONS', 'ACHIEVEMENTS', 'CUSTOM'"
)
_FORMATS = "'PDF', 'DOCX'"
_STATUSES = "'QUEUED', 'RENDERING', 'READY', 'FAILED', 'EXPIRED'"


def _json_object(column: str, limit: int, name: str) -> CheckConstraint:
    return CheckConstraint(
        f"jsonb_typeof({column}) = 'object' AND octet_length(({column})::text) <= {limit}",
        name=name,
    )


class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_resumes_workspace_id"),
        CheckConstraint("version >= 1", name="ck_resumes_version"),
        CheckConstraint("latest_version_number >= 0", name="ck_resumes_latest_version"),
        CheckConstraint(
            "target_job_description_text IS NULL "
            "OR char_length(target_job_description_text) <= 12000",
            name="ck_resumes_job_description",
        ),
        CheckConstraint(
            "(formatting_tokens_jsonb->>'page_size') IN ('A4', 'LETTER')",
            name="ck_resumes_page_size",
        ),
        _json_object("formatting_tokens_jsonb", 16384, "ck_resumes_formatting"),
        ForeignKeyConstraint(
            ["workspace_id", "profile_id"],
            ["professional_profiles.workspace_id", "professional_profiles.id"],
            ondelete="RESTRICT",
            name="fk_resumes_profile",
        ),
        Index(
            "ix_resumes_ws_list",
            "workspace_id",
            text("updated_at DESC"),
            text("id DESC"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    profile_id: Mapped[UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(140))
    target_role_title: Mapped[str | None] = mapped_column(String(140))
    target_company_or_domain: Mapped[str | None] = mapped_column(String(140))
    target_job_description_text: Mapped[str | None] = mapped_column(Text())
    template_id: Mapped[UUID] = mapped_column(ForeignKey("templates.id", ondelete="RESTRICT"))
    pinned_template_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("template_versions.id", ondelete="RESTRICT")
    )
    formatting_tokens_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_FORMAT
    )
    latest_version_number: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ResumeSectionConfig(Base):
    __tablename__ = "resume_section_configs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_resume_section_configs_workspace_id"),
        UniqueConstraint(
            "resume_id",
            "section_slot_key",
            "custom_section_id",
            name="uq_resume_section_slot",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(f"section_slot_key IN ({_SLOTS})", name="ck_resume_sections_slot"),
        CheckConstraint("version >= 1", name="ck_resume_sections_version"),
        ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            ondelete="CASCADE",
            name="fk_resume_sections_resume",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    resume_id: Mapped[UUID] = mapped_column()
    section_slot_key: Mapped[str] = mapped_column(String(40))
    custom_section_id: Mapped[UUID | None] = mapped_column()
    display_heading_override: Mapped[str | None] = mapped_column(String(80))
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ResumeItemSelection(Base):
    __tablename__ = "resume_item_selections"
    __table_args__ = (
        UniqueConstraint(
            "section_config_id",
            "source_entity_type",
            "source_entity_id",
            name="uq_resume_item_source",
        ),
        _json_object("selected_highlight_ids_jsonb", 16384, "ck_resume_items_highlights"),
        ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            ondelete="CASCADE",
            name="fk_resume_items_resume",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "section_config_id"],
            ["resume_section_configs.workspace_id", "resume_section_configs.id"],
            ondelete="CASCADE",
            name="fk_resume_items_section",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    resume_id: Mapped[UUID] = mapped_column()
    section_config_id: Mapped[UUID] = mapped_column()
    source_entity_type: Mapped[str] = mapped_column(String(40))
    source_entity_id: Mapped[UUID] = mapped_column()
    selected_highlight_ids_jsonb: Mapped[dict[str, object]] = mapped_column(
        JSONB, nullable=False, server_default=_HIGHLIGHTS
    )
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    created_at: Mapped[datetime] = created_at_column()


class ResumeCopyOverride(Base):
    __tablename__ = "resume_copy_overrides"
    __table_args__ = (
        UniqueConstraint(
            "resume_id",
            "target_entity_type",
            "target_entity_id",
            "field_key",
            name="uq_resume_copy_override",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint("version >= 1", name="ck_resume_overrides_version"),
        _json_object("override_payload_jsonb", 16384, "ck_resume_overrides_payload"),
        ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            ondelete="CASCADE",
            name="fk_resume_overrides_resume",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    resume_id: Mapped[UUID] = mapped_column()
    target_entity_type: Mapped[str] = mapped_column(String(40))
    target_entity_id: Mapped[UUID | None] = mapped_column()
    field_key: Mapped[str] = mapped_column(String(64))
    override_payload_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    based_on_profile_version: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class ResumeVersion(Base):
    __tablename__ = "resume_versions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_resume_versions_workspace_id"),
        UniqueConstraint("resume_id", "version_number", name="uq_resume_versions_number"),
        CheckConstraint("version_number >= 1", name="ck_resume_versions_number"),
        CheckConstraint("snapshot_schema_version = 1", name="ck_resume_versions_schema"),
        _json_object("snapshot_payload_jsonb", 262144, "ck_resume_versions_payload"),
        ForeignKeyConstraint(
            ["workspace_id", "resume_id"],
            ["resumes.workspace_id", "resumes.id"],
            ondelete="CASCADE",
            name="fk_resume_versions_resume",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    resume_id: Mapped[UUID] = mapped_column()
    version_number: Mapped[int] = mapped_column(Integer)
    version_label: Mapped[str] = mapped_column(String(140))
    template_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("template_versions.id", ondelete="RESTRICT")
    )
    snapshot_schema_version: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("1")
    )
    snapshot_payload_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    content_checksum_sha256: Mapped[str] = mapped_column(CHAR(64))
    created_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = created_at_column()


class ResumeExportArtifact(Base):
    __tablename__ = "resume_export_artifacts"
    __table_args__ = (
        UniqueConstraint(
            "resume_version_id", "export_format", name="uq_resume_export_version_format"
        ),
        CheckConstraint(f"export_format IN ({_FORMATS})", name="ck_resume_exports_format"),
        CheckConstraint(f"status IN ({_STATUSES})", name="ck_resume_exports_status"),
        CheckConstraint("version >= 1", name="ck_resume_exports_version"),
        ForeignKeyConstraint(
            ["workspace_id", "resume_version_id"],
            ["resume_versions.workspace_id", "resume_versions.id"],
            ondelete="CASCADE",
            name="fk_resume_exports_version",
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column()
    resume_version_id: Mapped[UUID] = mapped_column()
    export_format: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'QUEUED'"))
    private_s3_key: Mapped[str | None] = mapped_column(Text())
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger())
    checksum_sha256: Mapped[str | None] = mapped_column(CHAR(64))
    renderer_version: Mapped[str | None] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = updated_at_column()
