"""The Redis-backed failure limiter against a real Redis (opt-in: `NO7_TEST_REDIS=1`).

Every other test of this limiter uses a fake client, which cannot show that the real client behaves
the same way: a wrong `incr`/`expire` pairing, a key that never expires, or a key carrying the raw
client identity would all pass a fake. These tests run only when a Redis is reachable, because a
skipped test is honest and a test that pretends Redis away is not.

CI runs them (the `python` job has a `redis:7-alpine` service); the target VM's Redis is unproven.
"""

from __future__ import annotations

import os
import uuid

import pytest
from no7_api.rate_limit import (
    REDIS_KEY_PREFIX,
    RedisFailureLimiter,
    build_failure_limiter,
)
from no7_api.settings import Settings

REAL_REDIS = os.getenv("NO7_TEST_REDIS") == "1"
REDIS_URL = os.getenv("NO7_TEST_REDIS_URL", "redis://127.0.0.1:6379/0")

pytestmark = pytest.mark.skipif(
    not REAL_REDIS,
    reason="set NO7_TEST_REDIS=1 (and a reachable NO7_TEST_REDIS_URL) to run the real-Redis tests",
)


def client():
    from redis import Redis

    return Redis.from_url(REDIS_URL, socket_connect_timeout=1.5, socket_timeout=1.5)


def settings() -> Settings:
    return Settings(redis_url=REDIS_URL)


def unique_key() -> str:
    return f"test-{uuid.uuid4()}"


def test_the_real_client_is_selected_and_blocks_after_the_limit() -> None:
    limiter = build_failure_limiter(settings(), max_failures=3, window_seconds=30)
    key = unique_key()
    try:
        assert isinstance(limiter, RedisFailureLimiter)

        for _ in range(2):
            limiter.record_failure(key)
        assert limiter.retry_after(key) is None, "under the limit must not block"

        limiter.record_failure(key)
        wait = limiter.retry_after(key)
        assert wait is not None and 0 < wait <= 30
    finally:
        limiter.record_success(key)


def test_the_counter_is_a_hashed_key_that_expires() -> None:
    limiter = build_failure_limiter(settings(), max_failures=3, window_seconds=30)
    key = unique_key()
    connection = client()
    cache_key = RedisFailureLimiter.redis_key(key)
    try:
        for _ in range(3):
            limiter.record_failure(key)

        stored = connection.keys(f"*{key}*")
        assert stored == [], f"the raw client key must never reach Redis: {stored}"
        assert cache_key.startswith(REDIS_KEY_PREFIX)
        assert len(cache_key) == len(REDIS_KEY_PREFIX) + 40, (
            "a truncated sha256 digest, not the key"
        )

        assert int(connection.get(cache_key)) == 3
        ttl = connection.ttl(cache_key)
        assert 0 < ttl <= 30, "an unexpiring counter would throttle a client forever"
    finally:
        connection.delete(cache_key)
        connection.close()


def test_two_processes_share_one_window() -> None:
    first = build_failure_limiter(settings(), max_failures=2, window_seconds=30)
    second = build_failure_limiter(settings(), max_failures=2, window_seconds=30)
    key = unique_key()
    try:
        first.record_failure(key)
        first.record_failure(key)

        # A second process (its own client) sees the same counter — the point of the Redis limiter.
        assert second.retry_after(key) is not None
    finally:
        first.record_success(key)


def test_a_success_clears_the_counter_for_every_process() -> None:
    first = build_failure_limiter(settings(), max_failures=1, window_seconds=30)
    second = build_failure_limiter(settings(), max_failures=1, window_seconds=30)
    key = unique_key()
    try:
        first.record_failure(key)
        assert second.retry_after(key) is not None

        first.record_success(key)

        assert second.retry_after(key) is None
        assert client().exists(RedisFailureLimiter.redis_key(key)) == 0
    finally:
        first.record_success(key)


def test_an_unreachable_redis_degrades_instead_of_hanging_or_raising() -> None:
    """The real client, not a fake: a refused connection must still throttle in-process."""
    unreachable = Settings(redis_url="redis://127.0.0.1:9/0")
    limiter = build_failure_limiter(unreachable, max_failures=2, window_seconds=30)
    key = unique_key()

    for _ in range(2):
        limiter.record_failure(key)  # no exception, no multi-second hang

    assert limiter.retry_after(key) is not None, "the fallback must keep throttling"
