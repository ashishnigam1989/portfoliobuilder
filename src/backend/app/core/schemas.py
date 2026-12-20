"""Shared Pydantic bases (DOC-P5-01)."""

from pydantic import BaseModel, ConfigDict


class StrictRequestModel(BaseModel):
    """Reject unknown fields so clients cannot mass-assign server-owned columns."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_default=True,
    )
