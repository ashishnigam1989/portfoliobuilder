"""Resume HTTP request bodies."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from app.core.schemas import StrictRequestModel


class FormattingTokens(StrictRequestModel):
    schema_version: Literal[1] = 1
    page_size: Literal["A4", "LETTER"] = "A4"
    margin_preset: Literal["COMPACT", "NORMAL", "GENEROUS"] = "NORMAL"
    font_scale: Literal["SMALL", "MEDIUM", "LARGE"] = "MEDIUM"


class ResumeCreate(StrictRequestModel):
    target_role_title: str = Field(min_length=1, max_length=140)
    title: str | None = Field(default=None, min_length=1, max_length=140)
    template_version_id: UUID | None = None


class ResumePatch(StrictRequestModel):
    version: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=140)
    target_role_title: str | None = Field(default=None, min_length=1, max_length=140)
    target_company_or_domain: str | None = Field(default=None, max_length=140)
    target_job_description_text: str | None = Field(default=None, max_length=12000)
    formatting_tokens: FormattingTokens | None = None


class SwitchLayoutBody(StrictRequestModel):
    version: int | None = None
    target_template_id: UUID


class SectionWrite(StrictRequestModel):
    id: UUID
    is_visible: bool
    sort_order: int = Field(ge=0, le=10000)
    display_heading_override: str | None = Field(default=None, max_length=80)


class SectionsBody(StrictRequestModel):
    version: int | None = None
    sections: list[SectionWrite] = Field(min_length=1)


class ItemWrite(StrictRequestModel):
    source_entity_type: str = Field(min_length=1, max_length=40)
    source_entity_id: UUID
    is_visible: bool = True
    sort_order: int = Field(default=0, ge=0, le=10000)
    selected_highlight_ids: list[UUID] = Field(default_factory=list, max_length=20)


class ItemsBody(StrictRequestModel):
    items: list[ItemWrite]


class CopyPayload(StrictRequestModel):
    schema_version: Literal[1] = 1
    value_kind: Literal["PLAIN_TEXT", "RICH_TEXT_AST"]
    plain_text: str | None = Field(default=None, max_length=4000)
    rich_text_ast: dict[str, object] | None = None
    canonical_source_sha256: str = Field(min_length=64, max_length=64)


class CopyOverrideBody(StrictRequestModel):
    target_entity_type: str = Field(min_length=1, max_length=40)
    target_entity_id: UUID | None = None
    field_key: str = Field(min_length=1, max_length=64)
    override_payload: CopyPayload


class VersionCreate(StrictRequestModel):
    version_label: str = Field(min_length=1, max_length=140)
    auto_enqueue_export_formats: list[Literal["PDF", "DOCX"]] = Field(default_factory=list)


class ExportCreate(StrictRequestModel):
    export_format: Literal["PDF", "DOCX"]
