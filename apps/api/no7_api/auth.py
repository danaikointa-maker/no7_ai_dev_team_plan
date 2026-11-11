import asyncio
from functools import lru_cache
from typing import Annotated, Any
from urllib.parse import urlsplit

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.database import get_db_session
from no7_api.models import User
from no7_api.rate_limit import FailureLimiter
from no7_api.settings import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)
# Bound the credential before any base64/JWKS work; real tokens are far smaller.
MAX_BEARER_TOKEN_LENGTH = 8192
# Single-process failure throttle; see no7_api.rate_limit for the distributed limitation.
AUTH_FAILURE_LIMITER = FailureLimiter()


def oidc_is_configured(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    if (
        not settings.oidc_issuer
        or not settings.oidc_audience
        or settings.oidc_audience != settings.oidc_audience.strip()
        or not settings.oidc_jwks_url
    ):
        return False
    for value in (settings.oidc_issuer, settings.oidc_jwks_url):
        try:
            parsed = urlsplit(value)
            port = parsed.port
        except ValueError:
            return False
        if (
            value != value.strip()
            or parsed.scheme != "https"
            or not parsed.hostname
            or any(character.isspace() for character in parsed.netloc)
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)
        ):
            return False
    return True


@lru_cache(maxsize=8)
def _jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, timeout=4)


def _decode_token(token: str, settings: Settings) -> dict[str, Any]:
    if not oidc_is_configured(settings):
        raise RuntimeError("OIDC configuration is missing or not HTTPS")
    signing_key = _jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
        options={"require": ["exp", "iat", "sub"]},
        leeway=30,
    )
    audiences = claims.get("aud")
    if isinstance(audiences, list) and len(audiences) > 1:
        if claims.get("azp") != settings.oidc_audience:
            raise jwt.InvalidTokenError("authorized party mismatch")
    return claims


async def verify_oidc_token(token: str, settings: Settings) -> dict[str, Any]:
    return await asyncio.to_thread(_decode_token, token, settings)


def _client_key(request: Request) -> str:
    return request.client.host if request.client and request.client.host else "unknown"


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> User:
    settings = get_settings()
    if not oidc_is_configured(settings):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="identity_provider_not_configured",
        )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="bearer_token_required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    client_key = _client_key(request)
    retry_after = AUTH_FAILURE_LIMITER.retry_after(client_key)
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_authentication_failures",
            headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
        )

    if len(credentials.credentials) > MAX_BEARER_TOKEN_LENGTH:
        AUTH_FAILURE_LIMITER.record_failure(client_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid_identity_token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = await verify_oidc_token(credentials.credentials, settings)
    except PyJWKClientConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="identity_provider_unavailable",
        ) from exc
    except jwt.PyJWTError as exc:
        AUTH_FAILURE_LIMITER.record_failure(client_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid_identity_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="identity_provider_unavailable",
        ) from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid_identity_subject",
        )
    if claims.get("email_verified") is False:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="verified_email_required")

    result = await session.execute(select(User).where(User.oidc_subject == subject))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="user_not_provisioned")
    AUTH_FAILURE_LIMITER.record_success(client_key)
    return user
