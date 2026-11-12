import asyncio
import logging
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
from no7_api.metrics import metrics
from no7_api.models import User
from no7_api.rate_limit import (
    FailureLimiter,
    FailureLimiterProtocol,
    RedisFailureLimiter,
    build_failure_limiter,
)
from no7_api.request_context import current_request_id
from no7_api.settings import Settings, get_settings

auth_logger = logging.getLogger("no7_api.auth")


def install_failure_limiter(settings: Settings | None = None) -> FailureLimiterProtocol:
    """Pick the limiter for this process: shared Redis when configured, in-process otherwise."""
    global AUTH_FAILURE_LIMITER
    resolved = settings if settings is not None else get_settings()
    AUTH_FAILURE_LIMITER = build_failure_limiter(resolved)
    return AUTH_FAILURE_LIMITER


def limiter_backend() -> str:
    """`redis` when the failure counter is shared by every process, `in_process` otherwise."""
    return "redis" if isinstance(AUTH_FAILURE_LIMITER, RedisFailureLimiter) else "in_process"


bearer_scheme = HTTPBearer(auto_error=False)
# Bound the credential before any base64/JWKS work; real tokens are far smaller.
MAX_BEARER_TOKEN_LENGTH = 8192
# Failure throttle for repeated authentication failures. `install_failure_limiter()` swaps in the
# Redis-backed implementation at startup when NO7_REDIS_URL is set; see no7_api.rate_limit.
AUTH_FAILURE_LIMITER: FailureLimiterProtocol = FailureLimiter()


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


def _auth_failure(
    status_code: int,
    code: str,
    headers: dict[str, str] | None = None,
) -> HTTPException:
    """Log why authentication/authorization failed, then hand back the exception to raise.

    Only the stable reason code is logged: never the bearer token, the subject or other claims, so
    the log stays safe to ship and still explains a stream of 401/403 responses.
    """
    # The request id joins this line to the access log for the same request, so an operator given a
    # request id can find out why it was refused. The token, subject and claims never appear.
    request_id = current_request_id()
    # The reason code is a constant from this module, so the series stays bounded.
    metrics.record_auth_failure(code)
    auth_logger.warning(
        "authentication_failed code=%s status=%s request_id=%s",
        code,
        status_code,
        request_id or "-",
        extra={"auth_failure": code, "status": status_code, "request_id": request_id},
    )
    return HTTPException(status_code=status_code, detail=code, headers=headers)


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> User:
    settings = get_settings()
    if not oidc_is_configured(settings):
        raise _auth_failure(status.HTTP_503_SERVICE_UNAVAILABLE, "identity_provider_not_configured")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _auth_failure(
            status.HTTP_401_UNAUTHORIZED,
            "bearer_token_required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    client_key = _client_key(request)
    retry_after = AUTH_FAILURE_LIMITER.retry_after(client_key)
    if retry_after is not None:
        raise _auth_failure(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "too_many_authentication_failures",
            headers={"Retry-After": str(max(1, int(retry_after + 0.999)))},
        )

    if len(credentials.credentials) > MAX_BEARER_TOKEN_LENGTH:
        AUTH_FAILURE_LIMITER.record_failure(client_key)
        raise _auth_failure(
            status.HTTP_401_UNAUTHORIZED,
            "invalid_identity_token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        claims = await verify_oidc_token(credentials.credentials, settings)
    except PyJWKClientConnectionError as exc:
        raise _auth_failure(
            status.HTTP_503_SERVICE_UNAVAILABLE, "identity_provider_unavailable"
        ) from exc
    except jwt.PyJWTError as exc:
        AUTH_FAILURE_LIMITER.record_failure(client_key)
        raise _auth_failure(
            status.HTTP_401_UNAUTHORIZED,
            "invalid_identity_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except Exception as exc:
        raise _auth_failure(
            status.HTTP_503_SERVICE_UNAVAILABLE, "identity_provider_unavailable"
        ) from exc

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject:
        raise _auth_failure(status.HTTP_401_UNAUTHORIZED, "invalid_identity_subject")
    if claims.get("email_verified") is False:
        raise _auth_failure(status.HTTP_403_FORBIDDEN, "verified_email_required")

    result = await session.execute(select(User).where(User.oidc_subject == subject))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise _auth_failure(status.HTTP_403_FORBIDDEN, "user_not_provisioned")
    AUTH_FAILURE_LIMITER.record_success(client_key)
    return user
