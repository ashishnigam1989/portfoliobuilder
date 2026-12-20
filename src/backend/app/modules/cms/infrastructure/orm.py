"""Review comment table. Writes stay denied while OQ-WS-04 is open."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.columns import created_at_column, updated_at_column, uuid_pk, version_column
from app.core.db import Base


class CmsReviewComment(Base):
    __tablename__ = "cms_review_comments"
    __table_args__ = (
        CheckConstraint(
            "target_presentation_type IN ('PROFILE', 'PORTFOLIO', 'RESUME')",
            name="ck_cms_comments_target",
        ),
        CheckConstraint(
            "status IN ('OPEN', 'RESOLVED', 'ARCHIVED')",
            name="ck_cms_comments_status",
        ),
        CheckConstraint("version >= 1", name="ck_cms_comments_version"),
    )

    id: Mapped[UUID] = uuid_pk()
    workspace_id: Mapped[UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    target_presentation_type: Mapped[str] = mapped_column(String(24))
    target_presentation_id: Mapped[UUID] = mapped_column()
    section_slot_key: Mapped[str | None] = mapped_column(String(40))
    author_user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    comment_text: Mapped[str] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'OPEN'"))
    version: Mapped[int] = version_column()
    created_at: Mapped[datetime] = created_at_column()
    updated_at: Mapped[datetime] = updated_at_column()
