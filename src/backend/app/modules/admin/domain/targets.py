"""Classify a public abuse URL into a slug or a custom hostname.

Manual moderation only. This module does not score, scan, or auto-suspend.
"""

from urllib.parse import urlparse


def classify_reported_url(reported_url: str, platform_domain: str) -> tuple[str, str] | None:
    parsed = urlparse(reported_url.strip())
    if parsed.scheme not in {"http", "https"} or parsed.hostname is None:
        return None
    host = parsed.hostname.lower().rstrip(".")
    platform = platform_domain.strip().lower().rstrip(".")
    if not platform or not host:
        return None
    if host == platform or host == f"www.{platform}":
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) != 1:
            return None
        return ("SLUG", parts[0].lower())
    suffix = f".{platform}"
    if host.endswith(suffix):
        label = host[: -len(suffix)]
        if not label or "." in label:
            return None
        return ("SLUG", label)
    return ("HOST", host)
