import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from jwt.exceptions import PyJWKClientConnectionError
from no7_api import auth
from no7_api.settings import Settings


def test_oidc_configuration_requires_https() -> None:
    assert not auth.oidc_is_configured(Settings())
    assert not auth.oidc_is_configured(
        Settings(
            oidc_issuer="http://issuer.example.test",
            oidc_audience="no7-api",
            oidc_jwks_url="https://issuer.example.test/keys",
        )
    )
    assert auth.oidc_is_configured(
        Settings(
            oidc_issuer="https://issuer.example.test",
            oidc_audience="no7-api",
            oidc_jwks_url="https://issuer.example.test/keys",
        )
    )


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "https://user:secret@issuer.example.test/keys",
        "https://@issuer.example.test/keys",
        "https://issuer.example.test:invalid/keys",
        "https://issuer.example.test:65536/keys",
        "https://issuer.example.test/keys?token=secret",
        "https://issuer.example.test/keys#fragment",
        "https://issuer .example.test/keys",
        " https://issuer.example.test/keys",
    ],
)
def test_oidc_configuration_rejects_malformed_or_unsafe_urls(unsafe_url: str) -> None:
    valid_issuer = "https://issuer.example.test"
    valid_jwks_url = "https://issuer.example.test/keys"
    assert not auth.oidc_is_configured(
        Settings(
            oidc_issuer=unsafe_url,
            oidc_audience="no7-api",
            oidc_jwks_url=valid_jwks_url,
        )
    )
    assert not auth.oidc_is_configured(
        Settings(
            oidc_issuer=valid_issuer,
            oidc_audience="no7-api",
            oidc_jwks_url=unsafe_url,
        )
    )


@pytest.mark.parametrize("audience", ["", "   ", " no7-api", "no7-api "])
def test_oidc_configuration_rejects_blank_or_padded_audience(audience: str) -> None:
    assert not auth.oidc_is_configured(
        Settings(
            oidc_issuer="https://issuer.example.test",
            oidc_audience=audience,
            oidc_jwks_url="https://issuer.example.test/keys",
        )
    )


def test_current_user_fails_closed_when_identity_provider_is_unconfigured(monkeypatch) -> None:
    monkeypatch.setattr(auth, "get_settings", lambda: Settings())

    with pytest.raises(HTTPException) as error:
        asyncio.run(auth.get_current_user(None, None))

    assert error.value.status_code == 503
    assert error.value.detail == "identity_provider_not_configured"


def test_current_user_requires_bearer_credentials(monkeypatch) -> None:
    settings = Settings(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)

    with pytest.raises(HTTPException) as error:
        asyncio.run(auth.get_current_user(None, None))

    assert error.value.status_code == 401
    assert error.value.detail == "bearer_token_required"
    assert error.value.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    ("token_error", "status_code", "detail"),
    [
        (jwt.InvalidTokenError("bad signature"), 401, "invalid_identity_token"),
        (PyJWKClientConnectionError("JWKS unavailable"), 503, "identity_provider_unavailable"),
    ],
)
def test_current_user_maps_token_and_provider_errors_safely(
    monkeypatch, token_error: Exception, status_code: int, detail: str
) -> None:
    settings = Settings(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)

    async def fail_verification(_token, _settings):
        raise token_error

    monkeypatch.setattr(auth, "verify_oidc_token", fail_verification)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="invalid-token")

    with pytest.raises(HTTPException) as error:
        asyncio.run(auth.get_current_user(credentials, None))

    assert error.value.status_code == status_code
    assert error.value.detail == detail


def test_current_user_rejects_unprovisioned_subject(monkeypatch) -> None:
    settings = Settings(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)

    async def verified_claims(_token, _settings):
        return {"sub": "unknown-user"}

    class EmptySession:
        async def execute(self, _query):
            return SimpleNamespace(scalar_one_or_none=lambda: None)

    monkeypatch.setattr(auth, "verify_oidc_token", verified_claims)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="valid-token")

    with pytest.raises(HTTPException) as error:
        asyncio.run(auth.get_current_user(credentials, EmptySession()))

    assert error.value.status_code == 403
    assert error.value.detail == "user_not_provisioned"


def test_oidc_token_verifies_signature_issuer_and_audience(monkeypatch) -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    signing_key = SimpleNamespace(key=public_key)

    class FakeJwksClient:
        def get_signing_key_from_jwt(self, _token):
            return signing_key

    monkeypatch.setattr(auth, "_jwks_client", lambda _url: FakeJwksClient())
    settings = Settings(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    )
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": "user-123",
            "iss": settings.oidc_issuer,
            "aud": settings.oidc_audience,
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
    )
    claims = asyncio.run(auth.verify_oidc_token(token, settings))
    assert claims["sub"] == "user-123"


def test_oidc_token_rejects_audience_mismatch(monkeypatch) -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(
        auth,
        "_jwks_client",
        lambda _url: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=private_key.public_key())
        ),
    )
    settings = Settings(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    )
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": "user-123",
            "iss": settings.oidc_issuer,
            "aud": "another-api",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        private_key,
        algorithm="RS256",
    )
    try:
        asyncio.run(auth.verify_oidc_token(token, settings))
    except jwt.InvalidTokenError:
        pass
    else:
        raise AssertionError("token with a different audience must be rejected")
