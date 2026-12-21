"""Admin request bodies. Unknown fields are rejected."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from app.core.schemas import StrictRequestModel

ReasonCategory = Literal[
    "PHISHING",
    "MALWARE",
    "IMPERSONATION",
    "ILLEGAL_CONTENT",
    "SPAM",
    "OTHER",
]
ModerationAction = Literal["SUSPEND_PORTFOLIO", "DISMISS", "RESTORE_PORTFOLIO"]
ReservationScope = Literal["BOTH", "PATH_ONLY", "SUBDOMAIN_ONLY"]
TemplateKind = Literal["PORTFOLIO", "RESUME"]
TemplateStatus = Literal["ACTIVE", "DEPRECATED", "ARCHIVED"]
PersonaCategory = Literal[
    "STUDENT_FRESHER",
    "DEVELOPER",
    "DESIGNER",
    "PROFESSIONAL_EXECUTIVE",
    "FREELANCER_AGENCY",
    "CONSULTANT",
    "FOUNDER",
    "MINIMAL_GENERAL",
]


class AbuseReportRequest(StrictRequestModel):
    reported_url: str = Field(min_length=8, max_length=500)
    reason_category: ReasonCategory
    reporter_notes: str | None = Field(default=None, max_length=1000)


class ModerationActionRequest(StrictRequestModel):
    version: int = Field(ge=1)
    action: ModerationAction
    resolution_justification: str = Field(min_length=10, max_length=1000)


class ReservedHandleCreate(StrictRequestModel):
    handle: str = Field(min_length=2, max_length=63)
    reservation_scope: ReservationScope = "BOTH"
    category: str = Field(min_length=2, max_length=32)
    reason: str = Field(min_length=3, max_length=200)


class TemplateCreateRequest(StrictRequestModel):
    slug: str = Field(min_length=3, max_length=64)
    template_kind: TemplateKind
    display_name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=500)
    persona_category: PersonaCategory


class TemplateVersionRequest(StrictRequestModel):
    semver: str = Field(min_length=5, max_length=32)
    source_template_version_id: UUID


class TemplateStatusRequest(StrictRequestModel):
    version: int = Field(ge=1)
    status: TemplateStatus
