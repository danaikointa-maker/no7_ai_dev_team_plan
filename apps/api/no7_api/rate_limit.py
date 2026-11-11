"""Bounded, in-process failure limiter.

This is a first, single-process control: it slows repeated authentication failures without
pretending to be a distributed rate limiter. Keys and counters are bounded so an attacker
cannot grow memory by cycling identities. A shared Redis-backed limiter is required before
running more than one API process.
"""

import time
from collections import OrderedDict
from collections.abc import Callable

DEFAULT_MAX_FAILURES = 20
DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_MAX_KEYS = 10_000


class FailureLimiter:
    def __init__(
        self,
        *,
        max_failures: int = DEFAULT_MAX_FAILURES,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        max_keys: int = DEFAULT_MAX_KEYS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_failures < 1 or window_seconds <= 0 or max_keys < 1:
            raise ValueError("limiter settings must be positive")
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._clock = clock
        self._entries: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def retry_after(self, key: str) -> float | None:
        """Seconds to wait when the key is over the limit, otherwise None."""
        now = self._clock()
        entry = self._entries.get(key)
        if entry is None:
            return None
        start, count = entry
        if now - start >= self.window_seconds:
            self._entries.pop(key, None)
            return None
        if count < self.max_failures:
            return None
        return round(self.window_seconds - (now - start), 3)

    def record_failure(self, key: str) -> None:
        now = self._clock()
        start, count = self._entries.get(key, (now, 0))
        if now - start >= self.window_seconds:
            start, count = now, 0
        self._entries[key] = (start, count + 1)
        self._entries.move_to_end(key)
        self._trim(now)

    def record_success(self, key: str) -> None:
        self._entries.pop(key, None)

    def forget_all(self) -> None:
        self._entries.clear()

    def _trim(self, now: float) -> None:
        if len(self._entries) <= self.max_keys:
            return
        expired = [
            key
            for key, (start, _count) in self._entries.items()
            if now - start >= self.window_seconds
        ]
        for key in expired:
            self._entries.pop(key, None)
        while len(self._entries) > self.max_keys:
            self._entries.popitem(last=False)
