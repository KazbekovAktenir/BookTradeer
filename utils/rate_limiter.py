import time
from collections import deque
from threading import Lock


class RateLimiter:
    """Simple synchronous sliding-window rate limiter."""

    def __init__(self, max_calls=8, period=1.0):
        if max_calls <= 0:
            raise ValueError("max_calls must be positive")
        if period <= 0:
            raise ValueError("period must be positive")

        self.max_calls = max_calls
        self.period = period
        self._calls = deque()
        self._lock = Lock()

    def wait(self):
        """Block until the next request is allowed."""
        with self._lock:
            now = time.monotonic()
            self._drop_expired(now)

            if len(self._calls) >= self.max_calls:
                sleep_for = self.period - (now - self._calls[0])
                if sleep_for > 0:
                    time.sleep(sleep_for)
                now = time.monotonic()
                self._drop_expired(now)

            self._calls.append(now)

    def _drop_expired(self, now):
        while self._calls and now - self._calls[0] >= self.period:
            self._calls.popleft()
