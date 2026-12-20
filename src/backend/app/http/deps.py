"""Request dependencies shared by module routers. They do not import modules."""

from datetime import UTC, datetime, timedelta

from fastapi import Request

from app.core.principal import Principal
from app.core.problems import Problem
from app.core.tokens import secrets_match

_STEP_UP = timedelta(minutes=30)


def current_principal(request: Request) -> Principal:
    principal = getattr(request.state, "principal", None)
    if not isinstance(principal, Principal):
        raise Problem(
            401,
            "AUTH_SESSION_REQUIRED",
            "Authentication required",
            "Sign in to continue.",
        )
    return principal


def require_csrf(request: Request) -> Principal:
    principal = current_principal(request)
    settings = request.app.state.settings
    origin = request.headers.get("origin")
    if origin is not None and origin not in settings.origin_allowlist():
        raise Problem(
            403,
            "CSRF_TOKEN_INVALID",
            "CSRF check failed",
            "The request origin is not allowed.",
        )
    supplied = request.headers.get("x-csrf-token", "")
    if not secrets_match(supplied, principal.csrf_token):
        raise Problem(
            403,
            "CSRF_TOKEN_INVALID",
            "CSRF check failed",
            "Send the session CSRF token in X-CSRF-Token.",
        )
    return principal


def require_step_up(request: Request) -> Principal:
    principal = require_csrf(request)
    verified = principal.step_up_verified_at
    if verified is None or verified < datetime.now(UTC) - _STEP_UP:
        raise Problem(
            403,
            "AUTH_STEP_UP_REQUIRED",
            "Step-up required",
            "Confirm your password before this action.",
            meta={
                "max_age_seconds": 1800,
                "challenge_endpoint": "/api/v1/auth/step-up/verify",
            },
        )
    return principal


def client_ip_prefix(request: Request) -> str | None:
    host = request.client.host if request.client else None
    if host is None:
        return None
    if host.count(".") == 3:
        parts = host.split(".")
        return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
    if ":" in host:
        pieces = host.split(":")
        return ":".join(pieces[:3])
    return None


def user_agent_summary(request: Request) -> str | None:
    raw = request.headers.get("user-agent")
    if raw is None:
        return None
    cleaned = " ".join(raw.split())
    return cleaned[:160]
