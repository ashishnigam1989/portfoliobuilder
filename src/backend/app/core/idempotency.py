"""Idempotency-Key replay stored in Redis. Payload hashes never include secrets."""

import json
import re
from typing import Any, cast

from redis.asyncio import Redis

from app.core.problems import Problem
from app.core.redis_keys import cache_key_prefix

_KEY = re.compile(r"^[\x21-\x7e]{16,128}$")


def require_idempotency_key(value: str | None) -> str:
    if value is None or _KEY.fullmatch(value) is None:
        raise Problem(
            400,
            "IDEMPOTENCY_KEY_REQUIRED",
            "Idempotency key required",
            "Send an Idempotency-Key header of 16 to 128 ASCII characters.",
        )
    return value


async def start_idempotent(
    redis: Redis,
    *,
    app_env: str,
    scope: str,
    key: str,
    payload_hash: str,
) -> dict[str, Any] | None:
    redis_key = f"{cache_key_prefix(app_env)}idem:{scope}:{key}"
    existing = await redis.get(redis_key)
    if existing:
        saved = cast(dict[str, Any], json.loads(existing))
        if saved.get("hash") != payload_hash:
            raise Problem(
                422,
                "IDEMPOTENCY_PAYLOAD_MISMATCH",
                "Idempotency key reused",
                "This Idempotency-Key was already used with a different request.",
            )
        if saved.get("state") == "inflight":
            raise Problem(
                409,
                "IDEMPOTENCY_KEY_IN_FLIGHT",
                "Request in progress",
                "Retry this Idempotency-Key shortly.",
                headers={"Retry-After": "2"},
            )
        return saved
    await redis.set(
        redis_key,
        json.dumps({"state": "inflight", "hash": payload_hash}),
        ex=86_400,
    )
    return None


async def finish_idempotent(
    redis: Redis,
    *,
    app_env: str,
    scope: str,
    key: str,
    payload_hash: str,
    status: int,
    body: dict[str, Any],
) -> None:
    redis_key = f"{cache_key_prefix(app_env)}idem:{scope}:{key}"
    await redis.set(
        redis_key,
        json.dumps({"state": "done", "hash": payload_hash, "status": status, "body": body}),
        ex=86_400,
    )
