import asyncio
import logging
from contextlib import asynccontextmanager

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from jwt.exceptions import PyJWKClientConnectionError
from no7_api import auth, main
from no7_api.database import get_db_session
from no7_api.models import Base, User
from no7_api.settings import Settings
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

OIDC_SETTINGS = Settings(
    oidc_issuer="https://issuer.example.test",
    oidc_audience="no7-api",
    oidc_jwks_url="https://issuer.example.test/keys",
)


@asynccontextmanager
async def boundary_app(monkeypatch, *, provisioned_subject: str | None = None):
    """Expose the real auth dependency behind an in-memory database."""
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


def test_missing_or_non_bearer_credentials_are_rejected(monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch) as client:
            missing = await client.get("/api/v1/projects")
            assert missing.status_code == 401
            assert missing.json()["detail"] == "bearer_token_required"
            assert missing.headers["www-authenticate"] == "Bearer"

            basic = await client.get(
                "/api/v1/projects",
                headers={"Authorization": "Basic dXNlcjpwYXNzd29yZA=="},
            )
            assert basic.status_code == 401
            assert basic.json()["detail"] == "bearer_token_required"

    asyncio.run(scenario())


def test_oversized_bearer_token_is_rejected_without_verification(monkeypatch) -> None:
    async def unexpected_verification(*_args, **_kwargs):
        pytest.fail("an oversized credential must not reach token verification")

    async def scenario():
        async with boundary_app(monkeypatch) as client:
            monkeypatch.setattr(auth, "verify_oidc_token", unexpected_verification)
            oversized = "a" * (auth.MAX_BEARER_TOKEN_LENGTH + 1)
            response = await client.get(
                "/api/v1/projects",
                headers={"Authorization": f"Bearer {oversized}"},
            )
            assert response.status_code == 401
            assert response.json()["detail"] == "invalid_identity_token"
            assert response.headers["www-authenticate"] == "Bearer"

    asyncio.run(scenario())


def test_invalid_token_and_provider_outage_map_to_distinct_statuses(monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch) as client:

            async def invalid_token(_token, _settings):
                raise jwt.InvalidTokenError("bad token")

            monkeypatch.setattr(auth, "verify_oidc_token", invalid_token)
            invalid = await client.get(
                "/api/v1/projects", headers={"Authorization": "Bearer not-a-jwt"}
            )
            assert invalid.status_code == 401
            assert invalid.json()["detail"] == "invalid_identity_token"

            async def provider_down(_token, _settings):
                raise PyJWKClientConnectionError("jwks unreachable")

            monkeypatch.setattr(auth, "verify_oidc_token", provider_down)
            unavailable = await client.get(
                "/api/v1/projects", headers={"Authorization": "Bearer not-a-jwt"}
            )
            assert unavailable.status_code == 503
            assert unavailable.json()["detail"] == "identity_provider_unavailable"

    asyncio.run(scenario())


def test_unprovisioned_and_unverified_email_claims_are_forbidden(monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch) as client:

            async def unknown_subject(_token, _settings):
                return {"sub": "issuer|not-provisioned", "email_verified": True}

            monkeypatch.setattr(auth, "verify_oidc_token", unknown_subject)
            unknown = await client.get(
                "/api/v1/projects", headers={"Authorization": "Bearer token"}
            )
            assert unknown.status_code == 403
            assert unknown.json()["detail"] == "user_not_provisioned"

            async def unverified_email(_token, _settings):
                return {"sub": "issuer|provisioned", "email_verified": False}

            monkeypatch.setattr(auth, "verify_oidc_token", unverified_email)
            unverified = await client.get(
                "/api/v1/projects", headers={"Authorization": "Bearer token"}
            )
            assert unverified.status_code == 403
            assert unverified.json()["detail"] == "verified_email_required"

    asyncio.run(scenario())


def test_provisioned_subject_with_verified_email_is_accepted(monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch, provisioned_subject="issuer|provisioned") as client:

            async def valid_claims(_token, _settings):
                return {"sub": "issuer|provisioned", "email_verified": True}

            monkeypatch.setattr(auth, "verify_oidc_token", valid_claims)
            response = await client.get(
                "/api/v1/projects", headers={"Authorization": "Bearer token"}
            )
            assert response.status_code == 200
            assert response.json() == []

    asyncio.run(scenario())


def test_current_user_profile_returns_only_own_safe_fields(monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch, provisioned_subject="issuer|provisioned") as client:

            async def valid_claims(_token, _settings):
                return {"sub": "issuer|provisioned", "email_verified": True}

            monkeypatch.setattr(auth, "verify_oidc_token", valid_claims)
            response = await client.get("/api/v1/me", headers={"Authorization": "Bearer token"})
            assert response.status_code == 200
            body = response.json()
            assert body["email"] == "provisioned@example.test"
            assert body["display_name"] == "Provisioned User"
            assert body["global_role"] == "user"
            assert body["is_active"] is True
            assert set(body) == {"id", "email", "display_name", "global_role", "is_active"}
            assert "oidc_subject" not in body
            assert response.headers["cache-control"] == "no-store"

            unauthenticated = await client.get("/api/v1/me")
            assert unauthenticated.status_code == 401
            assert unauthenticated.json()["detail"] == "bearer_token_required"

    asyncio.run(scenario())


def test_current_user_profile_requires_a_provisioned_subject(monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch) as client:

            async def unknown_subject(_token, _settings):
                return {"sub": "issuer|missing", "email_verified": True}

            monkeypatch.setattr(auth, "verify_oidc_token", unknown_subject)
            response = await client.get("/api/v1/me", headers={"Authorization": "Bearer token"})
            assert response.status_code == 403
            assert response.json()["detail"] == "user_not_provisioned"

    asyncio.run(scenario())


@pytest.fixture
def auth_log(caplog):
    """Capture auth failures even when Alembic's fileConfig disabled pre-existing loggers."""
    logger = logging.getLogger("no7_api.auth")
    previously_disabled = logger.disabled
    logger.disabled = False
    caplog.set_level(logging.WARNING, logger="no7_api.auth")
    try:
        yield caplog
    finally:
        logger.disabled = previously_disabled


def test_authentication_failures_are_logged_without_secrets(auth_log, monkeypatch) -> None:
    async def scenario():
        async with boundary_app(monkeypatch) as client:

            async def invalid_token(_token, _settings):
                raise jwt.InvalidTokenError("bad token")

            monkeypatch.setattr(auth, "verify_oidc_token", invalid_token)
            missing = await client.get("/api/v1/me")
            assert missing.status_code == 401
            invalid = await client.get(
                "/api/v1/me", headers={"Authorization": "Bearer super-secret-token"}
            )
            assert invalid.status_code == 401

            async def unverified_email(_token, _settings):
                return {"sub": "issuer|provisioned", "email_verified": False}

            monkeypatch.setattr(auth, "verify_oidc_token", unverified_email)
            unverified = await client.get(
                "/api/v1/me", headers={"Authorization": "Bearer super-secret-token"}
            )
            assert unverified.status_code == 403

            records = [record for record in auth_log.records if record.name == "no7_api.auth"]
            messages = [record.getMessage() for record in records]
            assert any("code=bearer_token_required" in message for message in messages)
            assert any("code=invalid_identity_token" in message for message in messages)
            assert any("code=verified_email_required" in message for message in messages)
            for record in records:
                assert "super-secret-token" not in record.getMessage()
                assert getattr(record, "auth_failure", None)

    asyncio.run(scenario())


def test_auth_failure_log_names_the_request_id_so_the_line_can_be_joined(auth_log, monkeypatch):
    """An operator holding a request id must be able to find the refusal that carries it."""

    async def scenario():
        async with boundary_app(monkeypatch) as client:
            supplied = await client.get("/api/v1/me", headers={"X-Request-ID": "req-0123456789ab"})
            assert supplied.status_code == 401
            assert supplied.headers["x-request-id"] == "req-0123456789ab"

            rejection = await client.get("/api/v1/me", headers={"X-Request-ID": "id with spaces"})
            assert rejection.status_code == 401
            generated = rejection.headers["x-request-id"]
            # A value that does not match the strict pattern is replaced, never echoed back.
            assert generated != "id with spaces"

            records = [record for record in auth_log.records if record.name == "no7_api.auth"]
            messages = [record.getMessage() for record in records]
            assert any("request_id=req-0123456789ab" in message for message in messages)
            assert [record.request_id for record in records][-1] == generated
            # The refusal line never carries the credential or the client's raw value.
            for record in records:
                assert "Bearer" not in record.getMessage()
                assert "id with spaces" not in record.getMessage()

    asyncio.run(scenario())
