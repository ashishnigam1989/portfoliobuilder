"""Primary profile shell. Section tables arrive in M2 (STY-M1-03)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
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
_STAGES = (
    "'STUDENT', 'FRESHER', 'WORKING_PROFESSIONAL', 'DEVELOPER', 'DESIGNER', "
    "'FREELANCER', 'CONSULTANT', 'FOUNDER', 'OTHER'"
)


class ProfessionalProfile(Base):
    """Empty primary profile created with the personal workspace.

    ``avatar_media_id`` has no foreign key until ``media_assets`` exists in M2.
    """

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
        Index(
            "uq_professional_profiles_primary",
            "workspace_id",
            unique=True,
            postgresql_where=text("is_primary = true"),
        ),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(nullable=False, server_default=text("true"))
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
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
