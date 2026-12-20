"""Redis sorted-set sliding window for auth routes."""

import time
from uuid import uuid4

from redis.asyncio import Redis

from app.core.problems import Problem
from app.core.redis_keys import cache_key_prefix


async def enforce_rate_limit(
    redis: Redis,
    *,
    app_env: str,
    bucket: str,
    limit: int,
    window_seconds: int,
) -> None:
    now = time.time()
    key = f"{cache_key_prefix(app_env)}rl:{bucket}"
    await redis.zremrangebyscore(key, 0, now - window_seconds)
    count = int(await redis.zcard(key))
    if count >= limit:
        raise Problem(
            429,
            "RATE_LIMIT_EXCEEDED",
            "Too many requests",
            "Try again later.",
            headers={"Retry-After": str(window_seconds)},
        )
    await redis.zadd(key, {f"{now}:{uuid4()}": now})
    await redis.expire(key, window_seconds)
