import asyncio
import logging
from pathlib import Path

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from no7_api import database, main
from no7_api.settings import Settings
from pydantic import ValidationError


def request(path: str) -> tuple[int, dict]:
    async def _request() -> tuple[int, dict]:
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            response = await client.get(path)
            return response.status_code, response.json()

    return asyncio.run(_request())


def test_database_session_fails_before_engine_creation_when_unconfigured(monkeypatch) -> None:
    monkeypatch.setattr(
        database,
        "get_settings",
        lambda: Settings(
            database_host=None,
            database_user=None,
            database_password=None,
            database_name=None,
        ),
    )
    monkeypatch.setattr(
        database,
        "get_session_factory",
        lambda: pytest.fail("unconfigured database must not create an engine"),
    )

    async def open_session():
        return await anext(database.get_db_session())

    with pytest.raises(HTTPException) as error:
        asyncio.run(open_session())

    assert error.value.status_code == 503
    assert error.value.detail == "database_not_configured"


def test_database_engine_uses_bounded_asyncpg_connect_timeout(monkeypatch) -> None:
    database.get_engine.cache_clear()
    captured = {}
    fake_engine = object()
    monkeypatch.setattr(database, "database_url", lambda: "postgresql+asyncpg://db/no7")

    def create_engine(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return fake_engine

    monkeypatch.setattr(database, "create_async_engine", create_engine)

    try:
        assert database.get_engine() is fake_engine
    finally:
        database.get_engine.cache_clear()

    assert captured["connect_args"] == {"timeout": 5.0}
    assert captured["pool_pre_ping"] is True


def test_liveness_does_not_claim_workers_are_active() -> None:
    code, body = request("/health/live")
    assert code == 200
    assert body == {"status": "alive", "service": "no7-api"}
    assert "workers" not in body


def test_database_url_uses_configured_port(monkeypatch) -> None:
    monkeypatch.setattr(
        database,
        "get_settings",
        lambda: Settings(
            database_host="db",
            database_port=6543,
            database_user="no7",
            database_password="test-only",
            database_name="no7",
        ),
    )

    assert database.database_url().port == 6543
    assert database.database_url().get_backend_name() == "postgresql"


def test_database_settings_reject_out_of_range_port() -> None:
    for port in (0, 65536, -1):
        with pytest.raises(ValidationError):
            Settings(
                database_host="db",
                database_port=port,
                database_user="no7",
                database_password="test-only",
                database_name="no7",
            )


def test_readiness_returns_ready_only_when_all_dependencies_pass(monkeypatch) -> None:
    settings = Settings(
        database_host="db",
        database_port=6543,
        database_user="no7",
        database_password="test-only",
        database_name="no7",
        redis_url="redis://cache",
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)

    class HealthyConnection:
        async def close(self, *, timeout):
            assert timeout == 1.5

    async def connect(**kwargs):
        assert kwargs["port"] == 6543
        assert kwargs["timeout"] == 1.5
        return HealthyConnection()

    class HealthyRedisClient:
        async def ping(self):
            return True

        async def aclose(self):
            return None

    class HealthyRedis:
        @staticmethod
        def from_url(_url, **kwargs):
            assert kwargs == {"socket_connect_timeout": 1.5, "socket_timeout": 1.5}
            return HealthyRedisClient()

    monkeypatch.setattr(main.asyncpg, "connect", connect)
    monkeypatch.setattr(main, "Redis", HealthyRedis)

    code, body = request("/health/ready")

    assert code == 200
    assert body["status"] == "ready"
    assert body["dependencies"] == {"database": "available", "redis": "available"}


def test_startup_explains_why_tokens_will_be_refused(caplog) -> None:
    with caplog.at_level("INFO", logger="no7_api.readiness"):
        main.warn_about_oidc_configuration(Settings())

    fully_configured = Settings(
        oidc_issuer="https://idp.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://idp.example.test/.well-known/jwks.json",
    )
    caplog.clear()
    with caplog.at_level("INFO", logger="no7_api.readiness"):
        main.warn_about_oidc_configuration(fully_configured)
    assert caplog.records == []

    caplog.clear()
    partial = Settings(
        oidc_issuer="http://idp.example.test",
        oidc_audience="no7-api",
    )
    with caplog.at_level("INFO", logger="no7_api.readiness"):
        main.warn_about_oidc_configuration(partial)

    messages = [record.getMessage() for record in caplog.records]
    assert "oidc_settings_ignored provided=oidc_issuer,oidc_audience" in messages
    # setting names only: the issuer value itself must not reach the log
    assert all("idp.example.test" not in message for message in messages)


def test_startup_validates_the_team_config_that_pins_execution_off(tmp_path, monkeypatch) -> None:
    repo_config = Path(__file__).resolve().parents[3] / "config" / "team.example.yaml"
    # the checked-in file is the one the Compose stack points at, so it must stay valid
    main.validate_team_config_at_startup(Settings(config_path=str(repo_config)))

    relaxed = tmp_path / "team.yaml"
    relaxed.write_text(
        repo_config.read_text(encoding="utf-8").replace(
            "shell_default: deny", "shell_default: allow"
        ),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="team config is invalid: execution.shell_default"):
        main.validate_team_config_at_startup(Settings(config_path=str(relaxed)))

    broken = tmp_path / "broken.yaml"
    broken.write_text("version: [unclosed", encoding="utf-8")
    with pytest.raises(RuntimeError, match="team config is invalid"):
        main.validate_team_config_at_startup(Settings(config_path=str(broken)))


def test_missing_team_config_is_logged_not_fatal(tmp_path, caplog) -> None:
    missing = tmp_path / "absent.yaml"

    with caplog.at_level("WARNING", logger="no7_api.readiness"):
        main.validate_team_config_at_startup(Settings(config_path=str(missing)))

    assert any("team_config_not_found" in record.getMessage() for record in caplog.records)


def test_readiness_logs_the_failure_reason_without_leaking_it(monkeypatch, caplog) -> None:
    """An operator needs a server-side clue; the public body must stay coarse."""

    async def refused(**kwargs):
        raise ConnectionRefusedError(f"no route to {kwargs.get('host')}")

    class RefusedRedisClient:
        async def ping(self):
            raise TimeoutError("redis unreachable")

        async def aclose(self):
            return None

    class RefusedRedis:
        @staticmethod
        def from_url(_url, **kwargs):
            return RefusedRedisClient()

    monkeypatch.setattr(main.asyncpg, "connect", refused)
    monkeypatch.setattr(main, "Redis", RefusedRedis)
    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: Settings(
            database_host="db.internal",
            database_user="no7",
            database_password="test-only",
            database_name="no7",
            redis_url="redis://redis:6379/0",
        ),
    )

    with caplog.at_level("WARNING", logger="no7_api.readiness"):
        code, body = request("/health/ready")

    assert code == 503
    assert body["dependencies"] == {"database": "unavailable", "redis": "unavailable"}
    # the public body carries no reason at all
    assert "error" not in str(body)
    assert "db.internal" not in str(body)

    logs = [record.getMessage() for record in caplog.records]
    assert "dependency_unavailable dependency=database error=ConnectionRefusedError" in logs
    assert "dependency_unavailable dependency=redis error=TimeoutError" in logs
    # the logged line names the exception class only, never the address or driver text
    assert all("db.internal" not in line and "no route to" not in line for line in logs)


def test_readiness_fails_closed_when_dependencies_are_missing(monkeypatch) -> None:
    async def no_dependencies():
        return {"database": "not_configured", "redis": "not_configured"}

    monkeypatch.setattr(main, "dependency_status", no_dependencies)
    code, body = request("/health/ready")
    assert code == 503
    assert body["status"] == "not_ready"


def test_database_readiness_bounds_connect_and_close_operations(monkeypatch) -> None:
    settings = Settings(
        database_host="db",
        database_user="no7",
        database_password="test-only",
        database_name="no7",
    )
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    connect_calls = []
    close_timeouts = []

    class HealthyConnection:
        async def close(self, *, timeout):
            close_timeouts.append(timeout)

    async def connect(**kwargs):
        connect_calls.append(kwargs)
        return HealthyConnection()

    monkeypatch.setattr(main.asyncpg, "connect", connect)

    dependencies = asyncio.run(main.dependency_status())

    assert dependencies["database"] == "available"
    assert connect_calls[0]["timeout"] == 1.5
    assert close_timeouts == [1.5]


def test_database_readiness_reports_connect_failure_as_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: Settings(
            database_host="db",
            database_user="no7",
            database_password="test-only",
            database_name="no7",
        ),
    )

    async def fail_connect(**_kwargs):
        raise ConnectionError("PostgreSQL unavailable")

    monkeypatch.setattr(main.asyncpg, "connect", fail_connect)

    code, body = request("/health/ready")

    assert code == 503
    assert body["dependencies"]["database"] == "unavailable"


def test_database_readiness_reports_close_failure_as_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: Settings(
            database_host="db",
            database_user="no7",
            database_password="test-only",
            database_name="no7",
        ),
    )

    class BrokenCloseConnection:
        async def close(self, *, timeout):
            assert timeout == 1.5
            raise ConnectionError("PostgreSQL connection close failed")

    async def connect(**_kwargs):
        return BrokenCloseConnection()

    monkeypatch.setattr(main.asyncpg, "connect", connect)

    code, body = request("/health/ready")

    assert code == 503
    assert body["dependencies"]["database"] == "unavailable"


def test_readiness_reports_redis_client_construction_failure_as_unavailable(monkeypatch) -> None:
    # The scheme is validated by Settings now, so a construction failure is simulated at the client.
    monkeypatch.setattr(main, "get_settings", lambda: Settings(redis_url="redis://cache:6379/0"))

    class InvalidRedis:
        @staticmethod
        def from_url(_url, **_kwargs):
            raise ValueError("could not parse Redis URL")

    monkeypatch.setattr(main, "Redis", InvalidRedis)

    code, body = request("/health/ready")

    assert code == 503
    assert body["status"] == "not_ready"
    assert body["dependencies"]["redis"] == "unavailable"


def test_readiness_closes_redis_client_after_ping_failure(monkeypatch) -> None:
    monkeypatch.setattr(main, "get_settings", lambda: Settings(redis_url="redis://cache"))
    closed = []

    class FailingClient:
        async def ping(self):
            raise ConnectionError("Redis unavailable")

        async def aclose(self):
            closed.append(True)

    class FailingRedis:
        @staticmethod
        def from_url(_url, **kwargs):
            assert kwargs == {"socket_connect_timeout": 1.5, "socket_timeout": 1.5}
            return FailingClient()

    monkeypatch.setattr(main, "Redis", FailingRedis)

    dependencies = asyncio.run(main.dependency_status())

    assert dependencies["redis"] == "unavailable"
    assert closed == [True]


def test_readiness_reports_redis_cleanup_failure_as_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(main, "get_settings", lambda: Settings(redis_url="redis://cache"))
    closed = []

    class LeakingClient:
        async def ping(self):
            return True

        async def aclose(self):
            closed.append(True)
            raise RuntimeError("failed to close Redis client")

    class LeakingRedis:
        @staticmethod
        def from_url(_url, **_kwargs):
            return LeakingClient()

    monkeypatch.setattr(main, "Redis", LeakingRedis)

    code, body = request("/health/ready")

    assert code == 503
    assert body["dependencies"]["redis"] == "unavailable"
    assert closed == [True]


def test_system_status_reports_real_configuration_and_disables_unsafe_capabilities(
    monkeypatch,
) -> None:
    monkeypatch.setattr(main, "get_settings", lambda: Settings())
    code, body = request("/api/v1/status")
    assert code == 200
    assert body["identity_provider"] == "not_configured"
    assert body["agent_execution"] == "disabled"
    assert body["production_deployment"] == "disabled"


def test_api_responses_disable_caching_and_unsafe_content_sniffing() -> None:
    expected = {
        "cache-control": "no-store",
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
        "referrer-policy": "no-referrer",
    }

    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            for path in (
                "/health/live",
                "/health/ready",
                "/api/v1/status",
                "/api/v1/projects",
            ):
                response = await client.get(path)
                for header, value in expected.items():
                    assert response.headers[header] == value, (path, header)

    asyncio.run(scenario())


def test_security_headers_are_present_on_error_responses() -> None:
    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            response = await client.get("/does-not-exist")
            assert response.status_code == 404
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["x-content-type-options"] == "nosniff"

    asyncio.run(scenario())


def test_oversized_request_bodies_are_rejected_before_routing() -> None:
    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            oversized = await client.post(
                "/api/v1/tenants",
                json={"name": "x" * (70 * 1024)},
            )
            assert oversized.status_code == 413
            assert oversized.json()["detail"] == "request_too_large"
            assert oversized.headers["cache-control"] == "no-store"
            assert oversized.headers["x-content-type-options"] == "nosniff"

            async def chunks():
                yield b'{"name": "'
                yield b"y" * 70000
                yield b'"}'

            chunked = await client.post(
                "/api/v1/tenants",
                content=chunks(),
                headers={"Content-Type": "application/json"},
            )
            assert chunked.status_code == 413
            assert chunked.json()["detail"] == "request_too_large"

            allowed = await client.post(
                "/api/v1/tenants",
                json={"name": "small-enough"},
            )
            assert allowed.status_code != 413

    asyncio.run(scenario())


def test_openapi_documentation_is_gated_by_environment() -> None:
    assert main.docs_enabled(Settings(environment="development")) is True
    assert main.docs_enabled(Settings(environment="staging")) is True
    assert main.docs_enabled(Settings(environment="production")) is False
    assert main.docs_enabled(Settings(environment=" PROD ")) is False
    assert main.docs_enabled(Settings(environment="production", expose_docs=True)) is True
    assert main.docs_enabled(Settings(environment="development", expose_docs=False)) is False


def test_default_app_serves_the_schema_and_docs() -> None:
    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=main.app), base_url="http://test"
        ) as client:
            schema = await client.get("/openapi.json")
            assert schema.status_code == 200
            assert "/api/v1/me" in schema.json()["paths"]
            docs = await client.get("/docs")
            assert docs.status_code == 200

    asyncio.run(scenario())


def test_redis_url_is_validated_at_startup_not_at_readiness() -> None:
    from pydantic import ValidationError

    assert Settings(redis_url=" rediss://cache:6380/0 ").redis_url == "rediss://cache:6380/0"
    assert Settings(redis_url="   ").redis_url is None
    assert Settings(redis_url=None).redis_url is None

    for typo in ("htp://cache:6379", "cache:6379", "http://cache:6379"):
        with pytest.raises(ValidationError, match="redis://"):
            Settings(redis_url=typo)


def test_blank_expose_docs_setting_is_treated_as_unset() -> None:
    assert Settings(expose_docs="").expose_docs is None
    assert Settings(expose_docs="  ").expose_docs is None
    assert main.docs_enabled(Settings(environment="production", expose_docs="")) is False
    assert main.docs_enabled(Settings(environment="development", expose_docs="")) is True


def test_startup_names_the_failure_limiter_backend(monkeypatch, caplog) -> None:
    """A multi-process deployment only shares the failure limit when this line says `redis`."""
    from no7_api import auth
    from no7_api.rate_limit import FailureLimiter

    caplog.set_level(logging.INFO, logger="no7_api.startup")

    monkeypatch.setattr(auth, "install_failure_limiter", lambda *_args: FailureLimiter())
    monkeypatch.setattr(auth, "limiter_backend", lambda: "in_process")
    monkeypatch.setattr(main, "install_office_worker_limiter", lambda *_args: None)
    monkeypatch.setattr(main, "office_worker_limiter_backend", lambda: "in_process")

    async def run_lifespan() -> None:
        async with main.lifespan(main.app):
            pass

    asyncio.run(run_lifespan())
    messages = [record.getMessage() for record in caplog.records]
    assert "auth_failure_limiter backend=in_process" in messages
    assert "office_worker_request_limiter backend=in_process" in messages

    # And the real selection agrees with the configured settings.
    assert isinstance(auth.install_failure_limiter(Settings(redis_url=None)), FailureLimiter)
    assert auth.limiter_backend() == "in_process"
