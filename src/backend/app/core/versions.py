"""If-Match / version precondition parsing (DOC-P5-01)."""

from app.core.problems import Problem


def required_version(if_match: str | None, body_version: int | None) -> int:
    header_version: int | None = None
    if if_match is not None:
        token = if_match.strip()
        if token.startswith("W/"):
            token = token[2:].strip()
        token = token.strip('"')
        if len(token) < 2 or token[0] != "v" or not token[1:].isdigit():
            raise Problem(
                428,
                "PRECONDITION_VERSION_REQUIRED",
                "Version required",
                'Send If-Match: "vN" or a version field.',
            )
        header_version = int(token[1:])
    if header_version is None and body_version is None:
        raise Problem(
            428,
            "PRECONDITION_VERSION_REQUIRED",
            "Version required",
            'Send If-Match: "vN" or a version field.',
        )
    if header_version is not None and body_version is not None and header_version != body_version:
        raise Problem(
            409,
            "CONCURRENCY_VERSION_MISMATCH",
            "Version conflict",
            "The version in If-Match does not match the version in the body.",
        )
    resolved = header_version if header_version is not None else body_version
    if resolved is None:
        raise Problem(
            428,
            "PRECONDITION_VERSION_REQUIRED",
            "Version required",
            'Send If-Match: "vN" or a version field.',
        )
    return resolved
