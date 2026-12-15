"""Bounded sliding-window storage for process-local rate limits."""

from collections import deque
from threading import Lock
from time import monotonic


class InProcessRateLimiter:
    """Single-process sliding window; deployment remains one Uvicorn worker/replica."""

    MAX_KEYS = 10_000

    def __init__(self) -> None:
        self._lock = Lock()
        self._events: dict[tuple[str, str], deque[float]] = {}

    def check(self, scope: str, user_id: str, limit: int, window_seconds: int) -> int | None:
        """Return retry seconds when over limit, otherwise record this request."""
        now = monotonic()
        key = (scope, user_id)
        with self._lock:
            events = self._events.get(key)
            if events is None:
                if len(self._events) >= self.MAX_KEYS:
                    oldest_key = min(self._events, key=lambda item: self._events[item][-1] if self._events[item] else 0)
                    self._events.pop(oldest_key, None)
                events = deque()
                self._events[key] = events
            cutoff = now - window_seconds
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                return max(1, int(window_seconds - (now - events[0])))
            events.append(now)
            return None
