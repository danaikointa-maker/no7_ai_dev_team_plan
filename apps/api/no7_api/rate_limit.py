"""Failure limiters for repeated authentication failures.

Two implementations behind one small interface (`retry_after`, `record_failure`, `record_success`):

* ``FailureLimiter`` — bounded, in-process. Always available. With more than one API process each
  process counts on its own, so the effective limit multiplies by the number of processes.
* ``RedisFailureLimiter`` — a fixed window in Redis, shared by every process behind the same
  ``NO7_REDIS_URL``. Selecting it is what makes the limit meaningful on a multi-process target.

The Redis implementation degrades instead of failing: if Redis is unreachable the request still gets
the in-process limit (never an open door, never a 500), and one warning is logged per interval so a
Redis outage cannot flood the log.
"""

import hashlib
import logging
import math
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, Protocol

DEFAULT_MAX_FAILURES = 20
DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_MAX_KEYS = 10_000
REDIS_KEY_PREFIX = "no7:authfail:"
OFFICE_WORKER_REDIS_KEY_PREFIX = "no7:office-worker:"
FALLBACK_LOG_INTERVAL_SECONDS = 60.0
REDIS_SOCKET_TIMEOUT_SECONDS = 1.5
DEFAULT_OFFICE_WORKER_REQUESTS = 120
DEFAULT_OFFICE_WORKER_WINDOW_SECONDS = 60.0

limiter_logger = logging.getLogger("no7_api.rate_limit")


class FailureLimiterProtocol(Protocol):
    def retry_after(self, key: str) -> float | None: ...

    def record_failure(self, key: str) -> None: ...

    def record_success(self, key: str) -> None: ...


class RequestLimiterProtocol(Protocol):
    def consume(self, key: str) -> float | None: ...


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


class RedisFailureLimiter:
    """Fixed-window failure counter shared by every process that points at the same Redis.

    The counter key is a hash of the client key, so a caller that can influence the key (a proxied
    address, a test) cannot write arbitrary keys into the database's Redis instance.
    """

    def __init__(
        self,
        client: Any,
        *,
        max_failures: int = DEFAULT_MAX_FAILURES,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        fallback: FailureLimiter | None = None,
        logger: logging.Logger = limiter_logger,
    ) -> None:
        if max_failures < 1 or window_seconds <= 0:
            raise ValueError("limiter settings must be positive")
        self._client = client
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._clock = clock
        self._fallback = (
            fallback
            if fallback is not None
            else FailureLimiter(
                max_failures=max_failures,
                window_seconds=window_seconds,
                clock=clock,
            )
        )
        self._logger = logger
        self._last_fallback_log = float("-inf")

    @staticmethod
    def redis_key(key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8", errors="replace")).hexdigest()[:40]
        return f"{REDIS_KEY_PREFIX}{digest}"

    def retry_after(self, key: str) -> float | None:
        cache_key = self.redis_key(key)
        try:
            count = int(self._client.get(cache_key) or 0)
            if count < self.max_failures:
                return None
            ttl = self._client.ttl(cache_key)
            if ttl is None or ttl <= 0:
                # The window expired between the two calls: not blocked.
                return None
            return round(float(ttl), 3)
        except Exception as error:  # noqa: BLE001 - any Redis/driver failure degrades, never raises
            self._degrade(error)
            return self._fallback.retry_after(key)

    def record_failure(self, key: str) -> None:
        cache_key = self.redis_key(key)
        try:
            count = int(self._client.incr(cache_key))
            if count == 1:
                # Set the expiry once, with the first failure of the window.
                self._client.expire(cache_key, max(1, math.ceil(self.window_seconds)))
        except Exception as error:  # noqa: BLE001
            self._degrade(error)
            self._fallback.record_failure(key)

    def record_success(self, key: str) -> None:
        cache_key = self.redis_key(key)
        try:
            self._client.delete(cache_key)
            # Clear the in-process fallback too, so a recovered Redis cannot resurrect an old count.
            self._fallback.record_success(key)
        except Exception as error:  # noqa: BLE001
            self._degrade(error)
            self._fallback.record_success(key)

    def _degrade(self, error: Exception) -> None:
        """Log a Redis failure at most once per interval, then serve from the local limiter."""
        now = self._clock()
        if now - self._last_fallback_log >= FALLBACK_LOG_INTERVAL_SECONDS:
            self._last_fallback_log = now
            self._logger.warning(
                "failure_limiter_fallback_backend=redis error=%s",
                type(error).__name__,
                extra={"limiter_backend": "in_process"},
            )


class FixedWindowRequestLimiter:
    """Bounded in-process request budget; suitable as fallback or for a single API process."""

    def __init__(
        self,
        *,
        max_requests: int = DEFAULT_OFFICE_WORKER_REQUESTS,
        window_seconds: float = DEFAULT_OFFICE_WORKER_WINDOW_SECONDS,
        max_keys: int = DEFAULT_MAX_KEYS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_requests < 1 or window_seconds <= 0 or max_keys < 1:
            raise ValueError("request limiter settings must be positive")
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_keys = max_keys
        self._clock = clock
        self._entries: OrderedDict[str, tuple[float, int]] = OrderedDict()

    def consume(self, key: str) -> float | None:
        now = self._clock()
        started, count = self._entries.get(key, (now, 0))
        if now - started >= self.window_seconds:
            started, count = now, 0
        count = min(count + 1, self.max_requests + 1)
        self._entries[key] = (started, count)
        self._entries.move_to_end(key)
        self._trim(now)
        if count <= self.max_requests:
            return None
        return max(0.001, round(self.window_seconds - (now - started), 3))

    def forget_all(self) -> None:
        self._entries.clear()

    def _trim(self, now: float) -> None:
        if len(self._entries) <= self.max_keys:
            return
        for key, (started, _) in list(self._entries.items()):
            if now - started >= self.window_seconds:
                self._entries.pop(key, None)
        while len(self._entries) > self.max_keys:
            self._entries.popitem(last=False)


class RedisRequestLimiter:
    """Shared fixed-window request budget with a bounded local fallback."""

    _CONSUME_SCRIPT = """
    local count = redis.call('INCR', KEYS[1])
    if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
    local ttl = redis.call('TTL', KEYS[1])
    if count > tonumber(ARGV[2]) then return math.max(ttl, 1) end
    return 0
    """

    def __init__(
        self,
        client: Any,
        *,
        max_requests: int = DEFAULT_OFFICE_WORKER_REQUESTS,
        window_seconds: float = DEFAULT_OFFICE_WORKER_WINDOW_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        fallback: FixedWindowRequestLimiter | None = None,
        logger: logging.Logger = limiter_logger,
    ) -> None:
        if max_requests < 1 or window_seconds <= 0:
            raise ValueError("request limiter settings must be positive")
        self._client = client
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._fallback = fallback or FixedWindowRequestLimiter(
            max_requests=max_requests, window_seconds=window_seconds, clock=clock
        )
        self._logger = logger
        self._last_fallback_log = float("-inf")

    @staticmethod
    def redis_key(key: str) -> str:
        digest = hashlib.sha256(key.encode("utf-8", errors="replace")).hexdigest()[:40]
        return f"{OFFICE_WORKER_REDIS_KEY_PREFIX}{digest}"

    def consume(self, key: str) -> float | None:
        cache_key = self.redis_key(key)
        try:
            retry_after = float(
                self._client.eval(
                    self._CONSUME_SCRIPT,
                    1,
                    cache_key,
                    max(1, math.ceil(self.window_seconds)),
                    self.max_requests,
                )
            )
            return round(retry_after, 3) if retry_after > 0 else None
        except Exception as error:  # noqa: BLE001 - redis outage retains bounded local controls
            now = self._clock()
            if now - self._last_fallback_log >= FALLBACK_LOG_INTERVAL_SECONDS:
                self._last_fallback_log = now
                self._logger.warning(
                    "office_worker_limiter_fallback_backend=in_process error=%s",
                    type(error).__name__,
                )
            return self._fallback.consume(key)


def build_office_worker_limiter(settings: Any) -> RequestLimiterProtocol:
    """Share per-worker request budgets through Redis when configured; otherwise bound locally."""
    redis_url = getattr(settings, "redis_url", None)
    if not redis_url:
        return FixedWindowRequestLimiter()
    from redis import Redis

    client = Redis.from_url(
        redis_url,
        socket_connect_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
        socket_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
    )
    return RedisRequestLimiter(client)


def build_failure_limiter(
    settings: Any,
    *,
    max_failures: int = DEFAULT_MAX_FAILURES,
    window_seconds: float = DEFAULT_WINDOW_SECONDS,
) -> FailureLimiterProtocol:
    """Redis when ``NO7_REDIS_URL`` is set, otherwise the bounded in-process limiter.

    Building the client does not connect: an unreachable Redis shows up as a fallback log line
    during a real request instead of preventing the process from starting.
    """
    redis_url = getattr(settings, "redis_url", None)
    if not redis_url:
        return FailureLimiter(max_failures=max_failures, window_seconds=window_seconds)
    from redis import Redis  # imported lazily so the in-process path has no dependency on it

    client = Redis.from_url(
        redis_url,
        socket_connect_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
        socket_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
    )
    return RedisFailureLimiter(
        client,
        max_failures=max_failures,
        window_seconds=window_seconds,
    )
