"""Fixed-window rate limiting.

In-memory by default (correct for a single process). When REDIS_URL is set the
counter lives in Redis so several API workers share the same budget.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict

from app.core.config import settings
from app.core.errors import RateLimitError


class InMemoryRateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.time()
        with self._lock:
            bucket = [t for t in self._hits[key] if now - t < self.window]
            if len(bucket) >= self.limit:
                retry = int(self.window - (now - bucket[0])) + 1
                raise RateLimitError(f"جرب تاني بعد {retry} ثانية")
            bucket.append(now)
            self._hits[key] = bucket

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class RedisRateLimiter:
    def __init__(self, url: str, limit: int, window_seconds: int = 60) -> None:
        import redis  # imported lazily so Redis stays optional

        self.client = redis.Redis.from_url(url, decode_responses=True)
        self.limit = limit
        self.window = window_seconds

    def check(self, key: str) -> None:
        bucket = f"rl:{key}:{int(time.time()) // self.window}"
        try:
            count = self.client.incr(bucket)
            if count == 1:
                self.client.expire(bucket, self.window + 1)
        except Exception:  # Redis down must not take the API down
            return
        if count > self.limit:
            raise RateLimitError("عدد الطلبات كبير، جرب بعد شوية")

    def reset(self) -> None:
        try:
            for k in self.client.scan_iter("rl:*"):
                self.client.delete(k)
        except Exception:
            pass


def build_limiter() -> InMemoryRateLimiter | RedisRateLimiter:
    limit = settings.rate_limit_per_minute
    if settings.redis_url:
        try:
            return RedisRateLimiter(settings.redis_url, limit)
        except Exception:
            return InMemoryRateLimiter(limit)
    return InMemoryRateLimiter(limit)


limiter = build_limiter()
