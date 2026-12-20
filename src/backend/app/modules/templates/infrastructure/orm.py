"""First-party template catalog tables. Admin publish stays in M7."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base

_KINDS = "'PORTFOLIO', 'RESUME'"
_PERSONAS = (
    "'STUDENT_FRESHER', 'DEVELOPER', 'DESIGNER', 'PROFESSIONAL_EXECUTIVE', "
    "'FREELANCER_AGENCY', 'CONSULTANT', 'FOUNDER', 'MINIMAL_GENERAL'"
)
_STATUSES = "'DRAFT', 'ACTIVE', 'DEPRECATED', 'ARCHIVED'"


def _json_object(column: str, limit: int, name: str) -> CheckConstraint:
    return CheckConstraint(
        f"jsonb_typeof({column}) = 'object' AND octet_length(({column})::text) <= {limit}",
        name=name,
    )


class Template(Base):
    __tablename__ = "templates"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_templates_slug"),
        CheckConstraint(f"template_kind IN ({_KINDS})", name="ck_templates_kind"),
        CheckConstraint(f"persona_category IN ({_PERSONAS})", name="ck_templates_persona"),
        CheckConstraint(f"status IN ({_STATUSES})", name="ck_templates_status"),
        CheckConstraint("version >= 1", name="ck_templates_version"),
    )

    id: Mapped[UUID] = uuid_pk()
    slug: Mapped[str] = mapped_column(String(64))
    template_kind: Mapped[str] = mapped_column(String(24))
    display_name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(500))
    persona_category: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'DRAFT'"))
    latest_version_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(
            "template_versions.id",
            ondelete="SET NULL",
            deferrable=True,
            initially="DEFERRED",
            use_alter=True,
            name="fk_templates_latest_version",
        )
    )
    org_owner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL")
    )
    is_premium_tier_candidate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    preview_thumbnail_url: Mapped[str | None] = mapped_column(String(512))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()


class TemplateVersion(Base):
    __tablename__ = "template_versions"
    __table_args__ = (
        UniqueConstraint(
            "template_id",
            "major_version",
            "minor_version",
            "patch_version",
            name="uq_template_versions_parts",
        ),
        UniqueConstraint("template_id", "semver", name="uq_template_versions_semver"),
        CheckConstraint(
            "major_version >= 1 AND minor_version >= 0 AND patch_version >= 0",
            name="ck_template_versions_semver_parts",
        ),
        _json_object("slot_schema_jsonb", 65536, "ck_template_versions_slot_schema"),
        _json_object("theme_token_schema_jsonb", 65536, "ck_template_versions_theme_schema"),
        _json_object("default_tokens_jsonb", 65536, "ck_template_versions_default_tokens"),
    )

    id: Mapped[UUID] = uuid_pk()
    template_id: Mapped[UUID] = mapped_column(ForeignKey("templates.id", ondelete="RESTRICT"))
    major_version: Mapped[int] = mapped_column(SmallInteger)
    minor_version: Mapped[int] = mapped_column(SmallInteger)
    patch_version: Mapped[int] = mapped_column(SmallInteger)
    semver: Mapped[str] = mapped_column(String(32))
    renderer_key: Mapped[str] = mapped_column(String(80))
    slot_schema_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    theme_token_schema_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    default_tokens_jsonb: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    published_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
