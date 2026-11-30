"""Small in-process rate limiter (NFR: 429 with a retry hint)."""

from __future__ import annotations

import os
import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, limit: int | None = None, window: float = 60.0) -> None:
        self.limit = limit or int(os.getenv("RATE_LIMIT_PER_MIN", "300"))
        self.window = window
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True


limiter = RateLimiter()
