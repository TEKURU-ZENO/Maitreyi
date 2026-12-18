from collections import defaultdict, deque
import threading
import time

from fastapi import HTTPException, status


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter & brute-force lockout tracker."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._failed_logins: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._failed_logins.clear()

    def check_rate_limit(self, bucket: str, key: str, max_requests: int, window_seconds: float) -> None:
        now = time.monotonic()
        composite = f"{bucket}:{key}"
        with self._lock:
            q = self._hits[composite]
            cutoff = now - window_seconds
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded for {bucket}. Please retry shortly.",
                )
            q.append(now)

    def assert_not_locked_out(
        self,
        identifier: str,
        max_failures: int = 6,
        lockout_window_seconds: float = 300.0,
    ) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._failed_logins[identifier]
            cutoff = now - lockout_window_seconds
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_failures:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Account temporarily locked due to repeated failed login attempts.",
                )

    def record_failed_login(self, identifier: str) -> None:
        with self._lock:
            self._failed_logins[identifier].append(time.monotonic())

    def clear_failed_logins(self, identifier: str) -> None:
        with self._lock:
            self._failed_logins.pop(identifier, None)


rate_limiter = SlidingWindowRateLimiter()
