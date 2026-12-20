"""Publishing request bodies."""

from pydantic import Field

from app.core.schemas import StrictRequestModel


class PublishBody(StrictRequestModel):
    version: int | None = None
    release_note: str | None = Field(default=None, max_length=200)


class UnpublishBody(StrictRequestModel):
    version: int | None = None


class RollbackBody(StrictRequestModel):
    version: int | None = None
    source_version_number: int = Field(ge=1)


class SlugClaimBody(StrictRequestModel):
    slug: str = Field(min_length=1, max_length=40)
    enable_path_mode: bool = True
    enable_subdomain_mode: bool = True


class SlugModesBody(StrictRequestModel):
    version: int | None = None
    enable_path_mode: bool
    enable_subdomain_mode: bool
