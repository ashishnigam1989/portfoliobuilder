"""AI suggestion request bodies. Coaching notes are not an approve field."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field

from app.core.schemas import StrictRequestModel


class SuggestionCreate(StrictRequestModel):
    capability_key: str = Field(min_length=1, max_length=64)
    target_domain: Literal["PROFILE", "PORTFOLIO_OVERRIDE", "RESUME_OVERRIDE"]
    target_parent_id: UUID
    target_entity_type: Literal["PROFILE_ROOT", "EXPERIENCE", "PROJECT"]
    target_entity_id: UUID
    target_field_key: Literal["headline", "summary", "highlights", "description"]
    tone_preset: Literal[
        "CONCISE", "PROFESSIONAL", "ENTRY_LEVEL", "EXECUTIVE", "ACTION_ORIENTED"
    ] = "PROFESSIONAL"
    execution_mode: Literal["SYNC_WITH_FALLBACK", "ASYNC"] = "SYNC_WITH_FALLBACK"


class DecisionBody(StrictRequestModel):
    suggestion_version: int = Field(ge=1)
    target_expected_version: int = Field(ge=0)


class PlainEdit(StrictRequestModel):
    schema_version: Literal[1] = 1
    value_kind: Literal["PLAIN_TEXT"]
    text: str = Field(min_length=1, max_length=4000)


class HighlightEdit(StrictRequestModel):
    highlight_id: UUID
    text: str = Field(min_length=1, max_length=400)


class HighlightListEdit(StrictRequestModel):
    schema_version: Literal[1] = 1
    value_kind: Literal["HIGHLIGHT_LIST"]
    highlights: list[HighlightEdit] = Field(min_length=1, max_length=20)


class EditAndApproveBody(StrictRequestModel):
    suggestion_version: int = Field(ge=1)
    target_expected_version: int = Field(ge=0)
    edited_payload: Annotated[
        PlainEdit | HighlightListEdit, Field(discriminator="value_kind")
    ]


class RejectBody(StrictRequestModel):
    suggestion_version: int = Field(ge=1)
    rejection_reason: Literal["PREFER_ORIGINAL_VOICE", "NOT_ACCURATE", "OTHER"] | None = None
