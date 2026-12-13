from collections import defaultdict, deque
from dataclasses import dataclass
import threading
import time
import uuid

try:
    import redis
except ImportError:  # pragma: no cover - optional if redis client absent
    redis = None  # type: ignore[assignment]


@dataclass(frozen=True)
class RateLimitResult:
    """Decision returned by the sliding-window rate limiter."""

    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class SlidingWindowRateLimiter:
    """Sliding-window rate limiter backed by Redis ZSET or an in-memory deque."""

    def __init__(self, limit: int = 15, window_seconds: int = 60, redis_url: str = "memory://") -> None:
        self.limit = max(1, limit)
        self.window_seconds = max(1, window_seconds)
        self._lock = threading.Lock()
        self._windows: dict[str, deque[float]] = defaultdict(deque)
        self._redis_client = self._connect_redis(redis_url)

    @staticmethod
    def _connect_redis(redis_url: str):
        """Return a Redis client if configured and reachable, otherwise None."""
        if not redis_url or redis_url.startswith("memory://") or redis is None:
            return None
        try:
            client = redis.Redis.from_url(redis_url, decode_responses=True, socket_connect_timeout=1)
            client.ping()
            return client
        except Exception:
            return None

    def check_and_consume(self, key: str) -> RateLimitResult:
        """Record a request under `key` if capacity remains in the active window."""
        if self._redis_client is not None:
            try:
                return self._check_redis(key)
            except Exception:
                # Fall back to local sliding window rather than blocking submissions on transient Redis loss.
                pass
        return self._check_memory(key)

    def _check_memory(self, key: str) -> RateLimitResult:
        """Thread-safe in-memory sliding window check."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._windows[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1, int(bucket[0] + self.window_seconds - now) + 1)
                return RateLimitResult(
                    allowed=False,
                    limit=self.limit,
                    remaining=0,
                    retry_after_seconds=retry_after,
                )
            bucket.append(now)
            remaining = max(0, self.limit - len(bucket))
            return RateLimitResult(
                allowed=True,
                limit=self.limit,
                remaining=remaining,
                retry_after_seconds=0,
            )

    def _check_redis(self, key: str) -> RateLimitResult:
        """Redis sorted-set sliding window check across distributed API workers."""
        now = time.time()
        cutoff = now - self.window_seconds
        namespaced = f"ratelimit:{key}"
        member = f"{now}:{uuid.uuid4().hex[:8]}"

        pipe = self._redis_client.pipeline()
        pipe.zremrangebyscore(namespaced, 0, cutoff)
        pipe.zcard(namespaced)
        _, current_count = pipe.execute()

        if int(current_count) >= self.limit:
            oldest = self._redis_client.zrange(namespaced, 0, 0, withscores=True)
            retry_after = self.window_seconds
            if oldest:
                retry_after = max(1, int(oldest[0][1] + self.window_seconds - now) + 1)
            return RateLimitResult(
                allowed=False,
                limit=self.limit,
                remaining=0,
                retry_after_seconds=retry_after,
            )

        pipe2 = self._redis_client.pipeline()
        pipe2.zadd(namespaced, {member: now})
        pipe2.expire(namespaced, self.window_seconds + 5)
        pipe2.execute()

        return RateLimitResult(
            allowed=True,
            limit=self.limit,
            remaining=max(0, self.limit - int(current_count) - 1),
            retry_after_seconds=0,
        )

    def reset(self) -> None:
        """Clear in-memory buckets (primarily for deterministic tests)."""
        with self._lock:
            self._windows.clear()
