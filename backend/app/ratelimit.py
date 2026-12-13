# Per-visitor rate limit kept in memory (fine for one small server; it resets when the server restarts).
# Protects the free AI quota: one visitor cannot use up the daily allowance for everybody.
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request

MAX_TRACKED_VISITORS = 5000  # memory guard


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, request: Request) -> None:
        """FastAPI dependency: raises 429 when this visitor has used up their requests for the time window."""
        visitor = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > MAX_TRACKED_VISITORS:  # forget visitors whose window has passed
                for key in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    del self._hits[key]
            hits = self._hits[visitor]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                wait = int(self.window - (now - hits[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail=f"You have reached the limit of {self.limit} reports per hour. Try again in {wait // 60 + 1} minutes.",
                    headers={"Retry-After": str(wait)},
                )
            hits.append(now)