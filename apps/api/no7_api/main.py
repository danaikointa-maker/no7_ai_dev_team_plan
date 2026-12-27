import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

import asyncpg
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse, Response
from redis.asyncio import Redis

from no7_api import __version__
from no7_api.auth import (
    get_current_user,
    install_failure_limiter,
    limiter_backend,
    oidc_is_configured,
)
from no7_api.central_tasks import router as central_tasks_router
from no7_api.contracts import load_team_config
from no7_api.cross_project import receiver_state
from no7_api.cross_project import router as cross_project_router
from no7_api.local_advisory import router as local_advisory_router
from no7_api.local_control_events import router as local_control_events_router
from no7_api.metrics import metrics
from no7_api.models import User
from no7_api.platform import router as platform_router
from no7_api.projects import router as projects_router
from no7_api.request_context import RequestContextMiddleware
from no7_api.request_limits import RequestBodyLimitMiddleware
from no7_api.schemas import CurrentUserRead
from no7_api.settings import get_settings
from no7_api.tenants import router as tenants_router
from no7_api.unified_work_planner_reviews import router as unified_work_planner_reviews_router
from no7_api.unified_work_registry import router as unified_work_registry_router
from no7_api.unified_work_risky_action_approvals import (
    router as unified_work_risky_action_approvals_router,
)
from no7_api.unified_work_runtime_tasks import router as unified_work_runtime_tasks_router

startup_logger = logging.getLogger("no7_api.startup")

APP_LOG_FORMAT = "%(levelname)s %(name)s %(message)s"


def configure_app_logging(level: int = logging.INFO) -> None:
    """Make this application's own log lines visible.

    Uvicorn configures its own loggers and leaves the root logger without a handler, so every
    `no7_api.*` INFO line (the startup OIDC explanation, the limiter backend) would otherwise be
    dropped in a container. Only the `no7_api` logger is touched: an existing handler wins, and the
    record still propagates so `caplog` and an external `--log-config` keep working.
    """
    logger = logging.getLogger("no7_api")
    if logger.level > level or logger.level == logging.NOTSET:
        logger.setLevel(level)
    if not logger.handlers and not logging.getLogger().handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(APP_LOG_FORMAT))
        logger.addHandler(handler)


def validate_team_config_at_startup(settings: Any | None = None) -> None:
    """Parse and validate the team config before the API serves anything.

    ``NO7_CONFIG_PATH`` points at the file that states ``execution.shell_default: deny`` and
    ``execution.production_deploy: deny``. Referencing it without validating it would let a broken
    or edited safety file pass unnoticed, so a parse or contract failure stops startup instead. A
    missing file is logged, not fatal: the default path is always set, and the API must still be
    startable where only the environment is supplied.
    """
    resolved = settings if settings is not None else get_settings()
    path = Path(resolved.config_path)
    try:
        load_team_config(path)
    except FileNotFoundError:
        readiness_logger.warning("team_config_not_found path=%s", path)
    except ValueError as error:
        raise RuntimeError(f"team config is invalid: {error}") from error


OIDC_SETTINGS = ("oidc_issuer", "oidc_audience", "oidc_jwks_url")


def warn_about_oidc_configuration(settings: Any | None = None) -> None:
    """Say, once at startup, why bearer tokens will be refused.

    Authentication stays fail-closed either way; this only removes the guessing when the service is
    reachable, healthy, and every request answers `503 identity_provider_not_configured`. Setting
    names are logged, never their values.
    """
    resolved = settings if settings is not None else get_settings()
    if oidc_is_configured(resolved):
        return
    provided = [name for name in OIDC_SETTINGS if getattr(resolved, name)]
    if not provided:
        readiness_logger.info("oidc_not_configured provided=none")
        return
    readiness_logger.warning("oidc_settings_ignored provided=%s", ",".join(provided))


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_app_logging()
    validate_team_config_at_startup()
    warn_about_oidc_configuration()
    install_failure_limiter()
    # This line decides whether the failure limit survives a second API process.
    startup_logger.info("auth_failure_limiter backend=%s", limiter_backend())
    yield


PRODUCTION_ENVIRONMENTS = frozenset({"production", "prod"})

# `/health/ready` is unauthenticated, so the response body stays coarse. The reason is logged
# server-side as an exception class name only: no host, user, DSN or driver message.
readiness_logger = logging.getLogger("no7_api.readiness")


def docs_enabled(settings: Any | None = None) -> bool:
    """Interactive docs and the OpenAPI schema are discoverable; keep them off in production.

    ``NO7_EXPOSE_DOCS`` wins when set, so an operator can force either state; otherwise docs are
    disabled whenever ``NO7_ENVIRONMENT`` names production.
    """
    resolved = settings if settings is not None else get_settings()
    if resolved.expose_docs is not None:
        return resolved.expose_docs
    return resolved.environment.strip().lower() not in PRODUCTION_ENVIRONMENTS


_DOCS_URL = "/docs" if docs_enabled() else None


def metrics_enabled(settings: Any | None = None) -> bool:
    """`/metrics` follows the same rule as the docs: off in production unless forced on.

    The body is aggregate counters only (no paths, addresses or tokens), but a production deployment
    should still decide deliberately who can scrape it, so the default stays closed there.
    """
    resolved = settings if settings is not None else get_settings()
    if resolved.metrics_enabled is not None:
        return resolved.metrics_enabled
    return resolved.environment.strip().lower() not in PRODUCTION_ENVIRONMENTS


app = FastAPI(
    title="No7 AI Officer Team API",
    version=__version__,
    description=(
        "Safe foundation API. Cross-project state projection is opt-in; agent execution and "
        "production actions are disabled."
    ),
    lifespan=lifespan,
    docs_url=_DOCS_URL,
    redoc_url="/redoc" if _DOCS_URL else None,
    openapi_url="/openapi.json" if _DOCS_URL else None,
)
app.include_router(projects_router)
app.include_router(central_tasks_router)
app.include_router(platform_router)
app.include_router(tenants_router)
app.include_router(cross_project_router)
app.include_router(local_control_events_router)
app.include_router(local_advisory_router)
app.include_router(unified_work_registry_router)
app.include_router(unified_work_planner_reviews_router)
app.include_router(unified_work_runtime_tasks_router)
app.include_router(unified_work_risky_action_approvals_router)

# Registered before the header middleware below so the header middleware stays outermost and
# its headers are also applied to 413 responses.
app.add_middleware(RequestBodyLimitMiddleware)
app.add_middleware(RequestContextMiddleware)

# API responses carry credentials or readiness state; never let a client or proxy reuse them.
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    return response


@app.get("/health/live", tags=["health"])
async def liveness() -> dict[str, str]:
    """Process liveness only; deliberately does not imply workers or integrations are active."""
    return {"status": "alive", "service": "no7-api"}


async def dependency_status() -> dict[str, str]:
    settings = get_settings()
    result = {"database": "not_configured", "redis": "not_configured"}

    database_configured = all(
        (
            settings.database_host,
            settings.database_user,
            settings.database_password,
            settings.database_name,
        )
    )
    if database_configured:
        try:
            connection = await asyncpg.connect(
                host=settings.database_host,
                port=settings.database_port,
                user=settings.database_user,
                password=settings.database_password,
                database=settings.database_name,
                timeout=1.5,
            )
            await connection.close(timeout=1.5)
            result["database"] = "available"
        except Exception as error:
            readiness_logger.warning(
                "dependency_unavailable dependency=database error=%s",
                type(error).__name__,
            )
            result["database"] = "unavailable"

    if settings.redis_url:
        client = None
        try:
            client = Redis.from_url(
                settings.redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            await client.ping()
            result["redis"] = "available"
        except Exception as error:
            readiness_logger.warning(
                "dependency_unavailable dependency=redis error=%s",
                type(error).__name__,
            )
            result["redis"] = "unavailable"
        finally:
            if client is not None:
                try:
                    await client.aclose()
                except Exception:
                    result["redis"] = "unavailable"

    return result


@app.get("/health/ready", tags=["health"])
async def readiness() -> JSONResponse:
    """Readiness reflects real dependency checks and never fabricates service availability."""
    dependencies = await dependency_status()
    ready = all(value == "available" for value in dependencies.values())
    code = status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE
    body: dict[str, Any] = {
        "status": "ready" if ready else "not_ready",
        "service": "no7-api",
        "dependencies": dependencies,
    }
    return JSONResponse(body, status_code=code)


@app.get("/metrics", include_in_schema=False)
async def prometheus_metrics() -> Response:
    """Aggregate counters in Prometheus text format, or 404 when metrics are not enabled."""
    if not metrics_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    metrics.set_gauge(
        "no7_auth_failure_limiter",
        {"backend": limiter_backend()},
        1,
    )
    return Response(content=metrics.render(), media_type="text/plain; version=0.0.4; charset=utf-8")


@app.get("/api/v1/status", tags=["system"])
async def system_status() -> dict[str, Any]:
    """Non-sensitive runtime status for the dashboard; contains no task/demo data."""
    settings = get_settings()
    return {
        "service": "no7-api",
        "version": __version__,
        "environment": settings.environment,
        "identity_provider": "oidc_configured"
        if oidc_is_configured(settings)
        else "not_configured",
        "cross_project_event_ingest": receiver_state(settings),
        "agent_execution": "disabled",
        "production_deployment": "disabled",
    }


@app.get("/api/v1/me", response_model=CurrentUserRead, tags=["identity"])
async def current_user_profile(
    user: Annotated[User, Depends(get_current_user)],
) -> CurrentUserRead:
    """Return only the caller's own profile; never another user's record or tokens."""
    return CurrentUserRead.model_validate(user)
