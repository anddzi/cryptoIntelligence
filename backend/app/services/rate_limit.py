"""Redis fixed-window rate-limit primitive.

Phase 1 ships the helper + tests; Phase 2 provider adapters and the Phase 8
AI hourly-call cap consume it (thin wrappers over this plus provider_usage
sums — no new machinery later).
"""

from __future__ import annotations

from pydantic import BaseModel
from redis.asyncio import Redis


class RateLimitResult(BaseModel):
    count: int
    limit: int
    limited: bool
    remaining: int
    window_seconds: int


async def increment_and_check(
    redis_client: Redis,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> RateLimitResult:
    full_key = f"ratelimit:{key}"
    count = await redis_client.incr(full_key)
    if count == 1:
        await redis_client.expire(full_key, window_seconds)
    return RateLimitResult(
        count=count,
        limit=limit,
        limited=count > limit,
        remaining=max(limit - count, 0),
        window_seconds=window_seconds,
    )
