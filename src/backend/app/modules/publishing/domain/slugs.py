"""Slug shape for Mode A and Mode B. Database checks stay the source of the pattern."""

import re

_SLUG = re.compile(r"^[a-z0-9]([a-z0-9-]{1,38}[a-z0-9])?$")


def normalize_slug(raw: str) -> str:
    return raw.strip().lower()


def slug_format_reason(normalized: str) -> str | None:
    """Return INVALID_FORMAT when the handle cannot be claimed.

    The screen spec shows a minimum length of 3. The database pattern also
    rejects a doubled hyphen and a two-character handle.
    """

    if len(normalized) < 3 or "--" in normalized or _SLUG.fullmatch(normalized) is None:
        return "INVALID_FORMAT"
    return None
