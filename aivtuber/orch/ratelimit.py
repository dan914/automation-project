from __future__ import annotations

import time


class TokenBucket:
    """Simple token bucket rate limiter (tokens per second)."""

    def __init__(self, rate_per_sec: float, capacity: float | None = None) -> None:
        self.rate = max(0.0001, float(rate_per_sec))
        self.capacity = float(capacity) if capacity else self.rate
        self.tokens = self.capacity
        self.last = time.monotonic()

    def refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self.last
        self.last = now
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)

    def acquire(self, tokens: float = 1.0) -> float:
        """Consume tokens, returning the already-slept time if we had to wait."""
        self.refill()
        if self.tokens >= tokens:
            self.tokens -= tokens
            return 0.0

        deficit = tokens - self.tokens
        wait = deficit / self.rate
        time.sleep(wait)
        self.tokens = 0.0
        self.last = time.monotonic()
        return wait
