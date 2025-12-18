from __future__ import annotations

from dataclasses import dataclass
from threading import Lock

from cachetools import TTLCache
from fastapi import HTTPException, Request, status

from app.core.config import settings


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    remaining: int
    reset_in_seconds: int


class FixedWindowRateLimiter:
    def __init__(self, *, limit: int, window_seconds: int, max_keys: int = 100_000) -> None:
        self._limit = limit
        self._window_seconds = window_seconds
        self._lock = Lock()
        self._cache: TTLCache[str, int] = TTLCache(maxsize=max_keys, ttl=window_seconds)

    def hit(self, key: str) -> RateLimitResult:
        with self._lock:
            current = self._cache.get(key, 0) + 1
            self._cache[key] = current
            remaining = max(self._limit - current, 0)
            return RateLimitResult(
                allowed=current <= self._limit,
                remaining=remaining,
                reset_in_seconds=self._window_seconds,
            )


comments_rate_limiter = FixedWindowRateLimiter(
    limit=settings.COMMENTS_RATE_LIMIT_LIMIT,
    window_seconds=settings.COMMENTS_RATE_LIMIT_WINDOW_SECONDS,
)


def _client_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


def enforce_comment_rate_limit(request: Request, *, user_id: str) -> None:
    key = f"comments:{user_id}:{_client_ip(request)}"
    result = comments_rate_limiter.hit(key)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(result.reset_in_seconds)},
        )

