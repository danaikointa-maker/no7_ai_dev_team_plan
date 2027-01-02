"""The Redis failure limiter: shared counting, hashed keys, safe fallback when Redis is down."""

import logging

import pytest
from no7_api.rate_limit import (
    REDIS_KEY_PREFIX,
    FailureLimiter,
    RedisFailureLimiter,
    build_failure_limiter,
)
from no7_api.settings import Settings


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeRedis:
    """Just the four commands the limiter uses, with per-key strings and TTLs."""

    def __init__(self) -> None:
        self.values: dict[str, int] = {}
        self.expires: dict[str, float] = {}
        self.deleted: list[str] = []
        self.calls: list[tuple[str, str]] = []

    def get(self, key: str) -> bytes | None:
        self.calls.append(("get", key))
        value = self.values.get(key)
        return None if value is None else str(value).encode()

    def incr(self, key: str) -> int:
        self.calls.append(("incr", key))
        self.values[key] = self.values.get(key, 0) + 1
        return self.values[key]

    def expire(self, key: str, seconds: int) -> bool:
        self.calls.append(("expire", key))
        self.expires[key] = float(seconds)
        return True

    def ttl(self, key: str) -> int:
        self.calls.append(("ttl", key))
        if key not in self.values:
            return -2
        return int(self.expires.get(key, -1))

    def delete(self, key: str) -> int:
        self.calls.append(("delete", key))
        self.deleted.append(key)
        existed = self.values.pop(key, None) is not None
        self.expires.pop(key, None)
        return 1 if existed else 0


class BrokenRedis:
    """Every command fails, the way an unreachable Redis does through the driver."""

    def __init__(self) -> None:
        self.calls = 0

    def _fail(self, *_args, **_kwargs):
        self.calls += 1
        raise ConnectionError("redis is not reachable")

    get = incr = expire = ttl = delete = _fail


class RefusedExpiryRedis(FakeRedis):
    """Redis can execute INCR but refuses EXPIRE without raising an error."""

    def expire(self, key: str, seconds: int) -> bool:
        self.calls.append(("expire", key))
        return False


class UnremovablePersistentCounterRedis(RefusedExpiryRedis):
    """A persistent counter remains readable even when Redis refuses cleanup."""

    def delete(self, key: str) -> int:
        self.calls.append(("delete", key))
        raise ConnectionError("redis cleanup is unavailable")


def build(client, clock, **kwargs) -> RedisFailureLimiter:
    return RedisFailureLimiter(
        client,
        max_failures=kwargs.pop("max_failures", 2),
        window_seconds=kwargs.pop("window_seconds", 60.0),
        clock=clock,
        **kwargs,
    )


def test_failures_are_counted_in_redis_and_only_block_at_the_limit() -> None:
    clock = FakeClock()
    client = FakeRedis()
    limiter = build(client, clock)

    limiter.record_failure("10.0.0.1")
    assert limiter.retry_after("10.0.0.1") is None  # one failure is below the limit of two

    limiter.record_failure("10.0.0.1")
    assert limiter.retry_after("10.0.0.1") == 60.0

    # A different caller has its own counter.
    assert limiter.retry_after("10.0.0.2") is None


def test_the_window_expires_and_the_expiry_is_set_only_once() -> None:
    clock = FakeClock()
    client = FakeRedis()
    limiter = build(client, clock)

    for _ in range(4):
        limiter.record_failure("10.0.0.3")
    expires = [call for call in client.calls if call[0] == "expire"]
    assert len(expires) == 1, "the TTL must not be pushed forward by every failure"

    # Once the window is gone Redis reports no key, so the caller is not blocked.
    client.values.clear()
    client.expires.clear()
    assert limiter.retry_after("10.0.0.3") is None


def test_a_refused_expiry_falls_back_and_does_not_keep_a_persistent_counter() -> None:
    clock = FakeClock()
    client = RefusedExpiryRedis()
    limiter = build(client, clock)
    key = limiter.redis_key("10.0.0.3")

    limiter.record_failure("10.0.0.3")
    limiter.record_failure("10.0.0.3")

    assert limiter.retry_after("10.0.0.3") is not None
    assert key not in client.values
    assert client.deleted == [key]


def test_a_threshold_counter_without_ttl_fails_closed_when_cleanup_fails() -> None:
    clock = FakeClock()
    client = UnremovablePersistentCounterRedis()
    limiter = build(client, clock)
    key = limiter.redis_key("10.0.0.3")
    client.values[key] = 2

    assert limiter.retry_after("10.0.0.3") is not None
    assert limiter.retry_after("10.0.0.3") is not None
    assert limiter._expiry_refused is True


def test_success_clears_the_counter() -> None:
    clock = FakeClock()
    client = FakeRedis()
    limiter = build(client, clock)

    limiter.record_failure("10.0.0.4")
    limiter.record_failure("10.0.0.4")
    assert limiter.retry_after("10.0.0.4") == 60.0

    limiter.record_success("10.0.0.4")
    assert limiter.retry_after("10.0.0.4") is None
    assert client.deleted == [limiter.redis_key("10.0.0.4")]


def test_keys_are_hashed_so_a_caller_cannot_choose_what_is_written() -> None:
    limiter_ = build(FakeRedis(), FakeClock())
    key = limiter_.redis_key("../../evil key with spaces\n")

    assert key.startswith(REDIS_KEY_PREFIX)
    assert "evil" not in key and " " not in key and "\n" not in key
    assert key == limiter_.redis_key("../../evil key with spaces\n"), "the mapping is stable"
    assert key != limiter_.redis_key("another key")


@pytest.fixture
def limiter_log(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    """Capture limiter warnings even when an in-process Alembic run disabled existing loggers."""
    logger = logging.getLogger("no7_api.rate_limit")
    previously_disabled = logger.disabled
    logger.disabled = False
    caplog.set_level(logging.WARNING, logger="no7_api.rate_limit")
    try:
        yield caplog
    finally:
        logger.disabled = previously_disabled


def test_an_unreachable_redis_falls_back_to_the_in_process_limit(limiter_log) -> None:
    clock = FakeClock()
    client = BrokenRedis()
    limiter = build(client, clock)
    caplog = limiter_log

    limiter.record_failure("10.0.0.5")
    limiter.record_failure("10.0.0.5")
    # The local fallback still counts, so the door is not opened by a Redis outage.
    assert limiter.retry_after("10.0.0.5") is not None

    # One warning per interval, not one per failed command.
    limiter.record_failure("10.0.0.6")
    clock.advance(61.0)
    limiter.record_failure("10.0.0.7")
    records = [record for record in caplog.records if record.name == "no7_api.rate_limit"]
    assert len(records) == 2
    messages = [record.getMessage() for record in records]
    assert all("failure_limiter_fallback_backend=redis" in message for message in messages)
    assert all(getattr(record, "limiter_backend", None) == "in_process" for record in records)


def test_build_picks_redis_only_when_a_url_is_configured() -> None:
    in_process = build_failure_limiter(Settings(redis_url=None))
    assert isinstance(in_process, FailureLimiter)
    assert not isinstance(in_process, RedisFailureLimiter)

    configured = build_failure_limiter(Settings(redis_url="redis://127.0.0.1:6379/0"))
    assert isinstance(configured, RedisFailureLimiter)
    # Building the client must not connect, otherwise a wrong URL would stop startup.
    configured._client.close()
