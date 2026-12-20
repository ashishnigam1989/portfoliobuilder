"""Workspace slug candidates. The database unique index is the final guard."""

import re


def slug_candidates(full_name: str) -> list[str]:
    base = re.sub(r"[^a-z0-9]+", "-", full_name.lower()).strip("-")
    base = re.sub(r"-{2,}", "-", base)[:40].strip("-")
    if len(base) < 3:
        base = f"{base}user"[:12]
    candidates = [f"{base}-ws"]
    candidates.extend(f"{base}-ws-{index}" for index in range(2, 30))
    cleaned: list[str] = []
    for candidate in candidates:
        slug = candidate[:63].strip("-")
        if len(slug) >= 3 and slug not in cleaned:
            cleaned.append(slug)
    return cleaned


def workspace_display_name(full_name: str) -> str:
    label = f"{full_name}'s Workspace"
    return label[:120]
