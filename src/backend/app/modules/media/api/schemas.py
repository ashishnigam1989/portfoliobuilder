"""Media request bodies."""

from typing import Literal

from pydantic import Field

from app.core.schemas import StrictRequestModel

Purpose = Literal[
    "AVATAR",
    "PROJECT_VISUAL",
    "CERT_BADGE",
    "OG_IMAGE",
    "TESTIMONIAL_AVATAR",
    "RESUME_IMPORT_DOC",
]


class UploadIntentBody(StrictRequestModel):
    purpose: Purpose
    original_filename: str = Field(min_length=1, max_length=255)
    declared_mime_type: str = Field(min_length=1, max_length=80)
    size_bytes: int = Field(ge=1, le=20971520)
