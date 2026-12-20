"""Location, contact, and project-link JSON objects (DOC-P4-04 Sec. 3.2)."""

import re

_COUNTRY = re.compile(r"^[A-Z]{2}$")
_HTTP = re.compile(r"^https?://")
_MAIL = re.compile(r"^mailto:", re.IGNORECASE)
_REMOTE = frozenset({"REMOTE", "HYBRID", "ONSITE", "FLEXIBLE"})
_AVAILABILITY = frozenset(
    {"OPEN_TO_OPPORTUNITIES", "AVAILABLE_FOR_PROJECTS", "SELECTIVE", "NOT_LOOKING"}
)
_LINK_TYPES = frozenset(
    {"LIVE_DEMO", "SOURCE_REPO", "CASE_STUDY_DOC", "VIDEO_DEMO", "PUBLICATION", "OTHER"}
)


class DocumentRejected(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class NarrativeRejected(Exception):
    """Raised by the injected rich-text sanitizer. Profile does not import cms."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def validate_location(value: object) -> dict[str, object]:
    raw = _object(
        value,
        {
            "schema_version",
            "city",
            "region",
            "country_code",
            "remote_preference",
            "show_publicly_default",
        },
    )
    if raw.get("schema_version") != 1:
        raise DocumentRejected("schema_version")
    city = _optional_text(raw, "city", 80)
    region = _optional_text(raw, "region", 80)
    country = raw.get("country_code")
    if country is not None and (
        not isinstance(country, str) or _COUNTRY.fullmatch(country) is None
    ):
        raise DocumentRejected("country_code")
    remote = raw.get("remote_preference")
    if remote is not None and remote not in _REMOTE:
        raise DocumentRejected("remote_preference")
    show = raw.get("show_publicly_default", True)
    if not isinstance(show, bool):
        raise DocumentRejected("show_publicly_default")
    return {
        "schema_version": 1,
        "city": city,
        "region": region,
        "country_code": country,
        "remote_preference": remote,
        "show_publicly_default": show,
    }


def validate_contact(value: object) -> dict[str, object]:
    allowed = {
        "schema_version",
        "public_email",
        "show_public_email_on_web",
        "phone_e164_or_local",
        "show_phone_on_web",
        "include_phone_on_resume",
        "availability_status",
        "cta_label",
        "cta_url",
    }
    raw = _object(value, allowed)
    if raw.get("schema_version") != 1:
        raise DocumentRejected("schema_version")
    availability = raw.get("availability_status")
    if availability is not None and availability not in _AVAILABILITY:
        raise DocumentRejected("availability_status")
    cta_url = _optional_text(raw, "cta_url", 512)
    if cta_url is not None and _HTTP.match(cta_url) is None and _MAIL.match(cta_url) is None:
        raise DocumentRejected("cta_url")
    return {
        "schema_version": 1,
        "public_email": _optional_text(raw, "public_email", 320),
        "show_public_email_on_web": _bool(raw, "show_public_email_on_web", False),
        "phone_e164_or_local": _optional_text(raw, "phone_e164_or_local", 32),
        "show_phone_on_web": _bool(raw, "show_phone_on_web", False),
        "include_phone_on_resume": _bool(raw, "include_phone_on_resume", True),
        "availability_status": availability,
        "cta_label": _optional_text(raw, "cta_label", 40),
        "cta_url": cta_url,
    }


def validate_links(value: object) -> dict[str, object]:
    raw = _object(value, {"schema_version", "items"})
    if raw.get("schema_version") != 1:
        raise DocumentRejected("schema_version")
    items = raw.get("items", [])
    if not isinstance(items, list) or len(items) > 8:
        raise DocumentRejected("items")
    cleaned: list[dict[str, object]] = []
    for item in items:
        if not isinstance(item, dict) or set(item) - {"link_type", "label", "url"}:
            raise DocumentRejected("link")
        link_type = item.get("link_type")
        label = item.get("label")
        url = item.get("url")
        if link_type not in _LINK_TYPES or not isinstance(label, str) or not 1 <= len(label) <= 60:
            raise DocumentRejected("link")
        if not isinstance(url, str) or len(url) > 512 or _HTTP.match(url) is None:
            raise DocumentRejected("link_url")
        cleaned.append({"link_type": link_type, "label": label, "url": url})
    return {"schema_version": 1, "items": cleaned}


def _object(value: object, allowed: set[str]) -> dict[str, object]:
    if not isinstance(value, dict) or set(value) - allowed:
        raise DocumentRejected("shape")
    return value


def _optional_text(raw: dict[str, object], key: str, limit: int) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > limit:
        raise DocumentRejected(key)
    stripped = value.strip()
    return stripped or None


def _bool(raw: dict[str, object], key: str, default: bool) -> bool:
    value = raw.get(key, default)
    if not isinstance(value, bool):
        raise DocumentRejected(key)
    return value
