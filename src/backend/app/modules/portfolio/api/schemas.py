"""Portfolio draft request bodies."""

from typing import Literal
from uuid import UUID

from pydantic import Field

from app.core.schemas import StrictRequestModel


class PortfolioCreate(StrictRequestModel):
    title: str = Field(min_length=1, max_length=140)
    template_version_id: UUID


class ThemeTokensBody(StrictRequestModel):
    schema_version: Literal[1] = 1
    palette_preset_id: str = Field(max_length=40)
    accent_hex: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    heading_font_id: str = Field(max_length=40)
    body_font_id: str = Field(max_length=40)
    density: Literal["COMPACT", "COMFORTABLE", "SPACIOUS"] = "COMFORTABLE"
    color_mode: Literal["LIGHT", "DARK", "SYSTEM"] = "SYSTEM"


class SeoSettingsBody(StrictRequestModel):
    schema_version: Literal[1] = 1
    meta_title: str | None = Field(default=None, max_length=70)
    meta_description: str | None = Field(default=None, max_length=160)
    og_image_media_id: UUID | None = None
    robots_index: bool = True
    include_person_json_ld: bool = True


class PortfolioPatch(StrictRequestModel):
    version: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=140)
    theme_tokens: ThemeTokensBody | None = None
    seo_settings: SeoSettingsBody | None = None
    canonical_url_mode: Literal["PATH", "SUBDOMAIN", "CUSTOM_DOMAIN"] | None = None


class SwitchTemplateBody(StrictRequestModel):
    version: int | None = None
    target_template_id: UUID
    preserve_compatible_theme_tokens: bool = True


class SectionWrite(StrictRequestModel):
    id: UUID
    is_visible: bool
    sort_order: int = Field(ge=0, le=10000)
    display_title_override: str | None = Field(default=None, max_length=100)
    layout_variant: str | None = Field(default=None, max_length=40)


class SectionsBody(StrictRequestModel):
    version: int | None = None
    sections: list[SectionWrite] = Field(min_length=1)


class ItemWrite(StrictRequestModel):
    source_entity_type: str = Field(min_length=1, max_length=40)
    source_entity_id: UUID
    is_visible: bool = True
    is_featured: bool = False
    sort_order: int = Field(default=0, ge=0, le=10000)


class ItemsBody(StrictRequestModel):
    items: list[ItemWrite]


class CopyPayload(StrictRequestModel):
    schema_version: Literal[1] = 1
    value_kind: Literal["PLAIN_TEXT", "RICH_TEXT_AST", "HIGHLIGHT_LIST"]
    plain_text: str | None = Field(default=None, max_length=400)
    rich_text_ast: dict[str, object] | None = None
    highlight_texts: list[str] | None = Field(default=None, max_length=20)
    canonical_source_sha256: str = Field(min_length=64, max_length=64)


class CopyOverrideBody(StrictRequestModel):
    target_entity_type: str = Field(min_length=1, max_length=40)
    target_entity_id: UUID | None = None
    field_key: str = Field(min_length=1, max_length=64)
    override_payload: CopyPayload
