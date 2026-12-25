"""Redis-backed fixed-window rate limiting."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis

from repomind_core.config import Settings, get_settings


class RateLimiter:
    def __init__(self, redis: Redis, limit: int, window_seconds: int, scope: str) -> None:
        self.redis = redis
        self.limit = limit
        self.window_seconds = window_seconds
        self.scope = scope

    async def check(self, identifier: str) -> None:
        key = f"ratelimit:{self.scope}:{identifier}"
        count = await self.redis.incr(key)
        if count == 1:
            await self.redis.expire(key, self.window_seconds)
        if count > self.limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Try again later.",
            )


def rate_limit_dependency(limit: int, window_seconds: int, scope: str) -> Any:
    async def dependency(
        request: Request, settings: Annotated[Settings, Depends(get_settings)]
    ) -> None:
        if settings.environment == "test":
            return
        redis: Redis = request.app.state.redis
        limiter = RateLimiter(redis, limit, window_seconds, scope)
        identifier = request.client.host if request.client else "unknown"
        await limiter.check(identifier)

    return dependency
