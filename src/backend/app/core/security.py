"""Cookie and CSRF header names. Auth behavior is M1, not M0."""

SESSION_COOKIE_NAME = "__Host-pb_session"
CSRF_HEADER_NAME = "X-CSRF-Token"


def csrf_header(token: str) -> dict[str, str]:
    """Header a studio mutation will send. The token stays in tab memory (M1)."""

    return {CSRF_HEADER_NAME: token}
