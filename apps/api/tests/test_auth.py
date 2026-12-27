import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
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


@pytest.mark.parametrize(
    ("audience", "authorized_party", "accepted"),
    [
        ("no7-api", "no7-bff", True),
        (["no7-api", "other-api"], "no7-api", True),
        (["no7-api", "other-api"], "no7-bff", False),
        (["no7-api", "other-api"], None, False),
        (["other-api"], "no7-api", False),
    ],
)
def test_synthetic_oidc_audience_and_authorized_party_contract(
    monkeypatch, audience, authorized_party, accepted
) -> None:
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
    claims = {
        "sub": "synthetic-user",
        "iss": settings.oidc_issuer,
        "aud": audience,
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    if authorized_party is not None:
        claims["azp"] = authorized_party
    token = jwt.encode(claims, private_key, algorithm="RS256")
    if accepted:
        assert asyncio.run(auth.verify_oidc_token(token, settings))["sub"] == "synthetic-user"
    else:
        with pytest.raises(jwt.InvalidTokenError):
            asyncio.run(auth.verify_oidc_token(token, settings))
