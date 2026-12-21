"""Normalize a reserved handle. The database lower-case check is the final guard."""

import re

_HANDLE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


def normalize_handle(raw: str) -> str | None:
    handle = raw.strip().lower()
    if not handle or "--" in handle or _HANDLE.fullmatch(handle) is None:
        return None
    return handle
