"""Redacted single-line JSON logs (DOC-P3-06 Sec. 5.2). No third-party APM."""

from __future__ import annotations

import logging
import re
from collections.abc import MutableMapping
from typing import Any

import structlog

from app.core.config import Settings

EventDict = MutableMapping[str, Any]

_SENSITIVE_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "authorization",
    "cookie",
    "email",
    "phone",
)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_ASSIGNMENT_RE = re.compile(
    r"(?i)\b(password|token|secret|authorization|cookie|x-csrf-token|"
    r"stripe-signature|x-razorpay-signature)\b\s*[:=]\s*([^\s,;]+)"
)
_AMZ_RE = re.compile(r"(?i)(X-Amz-Signature=)[^&\s]+")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]+")
_PHONE_RE = re.compile(r"\+\d{8,15}")


def _key_is_sensitive(key: str) -> bool:
    normalized = key.lower().replace("_", "-")
    return any(fragment in normalized for fragment in _SENSITIVE_FRAGMENTS)


def scrub_text(value: str) -> str:
    scrubbed = _AMZ_RE.sub(r"\1[redacted]", value)
    scrubbed = _BEARER_RE.sub("Bearer [redacted]", scrubbed)
    scrubbed = _ASSIGNMENT_RE.sub(lambda match: f"{match.group(1)}=[redacted]", scrubbed)
    scrubbed = _EMAIL_RE.sub("[redacted-email]", scrubbed)
    return _PHONE_RE.sub("[redacted-phone]", scrubbed)


def redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if _key_is_sensitive(str(key)):
                redacted[str(key)] = "[redacted]"
            else:
                redacted[str(key)] = redact_value(item)
        return redacted
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, str):
        return scrub_text(value)
    return value


def redact_event(_logger: Any, _method: str, event_dict: EventDict) -> EventDict:
    redacted = redact_value(dict(event_dict))
    if isinstance(redacted, dict):
        return redacted
    return event_dict


def configure_logging(settings: Settings) -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True, key="timestamp"),
            _bind_service(settings),
            redact_event,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


def _bind_service(settings: Settings) -> Any:
    def processor(_logger: Any, _method: str, event_dict: EventDict) -> EventDict:
        event_dict.setdefault("service", settings.otel_service_name)
        event_dict.setdefault("env", settings.app_env)
        return event_dict

    return processor
