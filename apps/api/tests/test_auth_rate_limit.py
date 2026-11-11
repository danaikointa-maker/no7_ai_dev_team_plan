import asyncio
from contextlib import asynccontextmanager

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from no7_api import auth, main
from no7_api.database import get_db_session
from no7_api.models import Base, User
from no7_api.rate_limit import FailureLimiter
from no7_api.settings import Settings
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

OIDC_SETTINGS = Settings(
    oidc_issuer="https://issuer.example.test",
    oidc_audience="no7-api",
    oidc_jwks_url="https://issuer.example.test/keys",
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@asynccontextmanager
async def rate_limited_app(monkeypatch, *, provisioned_subject: str | None = None):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    if provisioned_subject is not None:
        async with factory() as session:
            session.add(
                User(
                    oidc_subject=provisioned_subject,
                    email="provisioned@example.test",
                    display_name="Provisioned User",
                )
            )
            await session.commit()

    async def override_db():
        async with factory() as session:
            yield session

    monkeypatch.setattr(auth, "get_settings", lambda: OIDC_SETTINGS)
    main.app.dependency_overrides[get_db_session] = override_db
    try:
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            yield client
    finally:
        main.app.dependency_overrides.clear()
        await engine.dispose()


def install_limiter(monkeypatch, clock: FakeClock, *, max_failures: int = 2) -> FailureLimiter:
    limiter = FailureLimiter(max_failures=max_failures, window_seconds=60.0, clock=clock)
    monkeypatch.setattr(auth, "AUTH_FAILURE_LIMITER", limiter)
    return limiter


def test_limiter_blocks_after_repeated_invalid_tokens_and_recovers(monkeypatch) -> None:
    clock = FakeClock()
    install_limiter(monkeypatch, clock)

    async def invalid_token(_token, _settings):
        raise jwt.InvalidTokenError("bad token")

    async def scenario():
        async with rate_limited_app(monkeypatch) as client:
            monkeypatch.setattr(auth, "verify_oidc_token", invalid_token)
            headers = {"Authorization": "Bearer bad-token"}
            for _ in range(2):
                response = await client.get("/api/v1/projects", headers=headers)
                assert response.status_code == 401
                assert response.json()["detail"] == "invalid_identity_token"

            blocked = await client.get("/api/v1/projects", headers=headers)
            assert blocked.status_code == 429
            assert blocked.json()["detail"] == "too_many_authentication_failures"
            assert 1 <= int(blocked.headers["retry-after"]) <= 60
            assert blocked.headers["cache-control"] == "no-store"

            clock.advance(61)
            recovered = await client.get("/api/v1/projects", headers=headers)
            assert recovered.status_code == 401
            assert recovered.json()["detail"] == "invalid_identity_token"

    asyncio.run(scenario())


def test_successful_authentication_clears_recorded_failures(monkeypatch) -> None:
    clock = FakeClock()
    limiter = install_limiter(monkeypatch, clock)
    headers = {"Authorization": "Bearer token"}

    async def invalid_token(_token, _settings):
        raise jwt.InvalidTokenError("bad token")

    async def valid_claims(_token, _settings):
        return {"sub": "issuer|provisioned", "email_verified": True}

    async def unverified(_token, _settings):
        return {"sub": "issuer|provisioned", "email_verified": False}

    async def scenario():
        async with rate_limited_app(
            monkeypatch, provisioned_subject="issuer|provisioned"
        ) as client:
            monkeypatch.setattr(auth, "verify_oidc_token", invalid_token)
            assert (await client.get("/api/v1/projects", headers=headers)).status_code == 401
            assert len(limiter._entries) == 1

            monkeypatch.setattr(auth, "verify_oidc_token", valid_claims)
            assert (await client.get("/api/v1/projects", headers=headers)).status_code == 200
            assert not limiter._entries

            monkeypatch.setattr(auth, "verify_oidc_token", unverified)
            assert (await client.get("/api/v1/projects", headers=headers)).status_code == 403
            # A denied-but-known user is not counted as a credential failure.
            assert not limiter._entries

            monkeypatch.setattr(auth, "verify_oidc_token", invalid_token)
            for _ in range(2):
                assert (await client.get("/api/v1/projects", headers=headers)).status_code == 401
            blocked = await client.get("/api/v1/projects", headers=headers)
            assert blocked.status_code == 429
            assert blocked.json()["detail"] == "too_many_authentication_failures"

    asyncio.run(scenario())


def test_failure_limiter_bounds_memory_and_window() -> None:
    clock = FakeClock()
    limiter = FailureLimiter(max_failures=5, window_seconds=10.0, max_keys=3, clock=clock)

    for index in range(10):
        limiter.record_failure(f"client-{index}")
    assert len(limiter._entries) <= 3
    assert limiter.retry_after("client-0") is None

    for _ in range(5):
        limiter.record_failure("client-x")
    assert limiter.retry_after("client-x") is not None

    limiter.record_success("client-x")
    assert limiter.retry_after("client-x") is None

    for _ in range(5):
        limiter.record_failure("client-y")
    assert limiter.retry_after("client-y") is not None
    clock.advance(11)
    assert limiter.retry_after("client-y") is None


def test_failure_limiter_rejects_invalid_settings() -> None:
    for kwargs in (
        {"max_failures": 0},
        {"window_seconds": 0},
        {"max_keys": 0},
    ):
        with pytest.raises(ValueError, match="positive"):
            FailureLimiter(**kwargs)
