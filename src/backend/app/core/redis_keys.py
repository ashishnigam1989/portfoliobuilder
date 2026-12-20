"""Application cache key prefix (DOC-P4-05).

Redis DB 0 holds ephemeral cache. DB 1 holds the ARQ queue. M0 writes neither.
"""


def cache_key_prefix(app_env: str) -> str:
    return f"pb:{app_env}:v1:"
