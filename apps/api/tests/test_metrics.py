"""The /metrics endpoint and the counters behind it: bounded labels, no request data."""

import asyncio

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from no7_api import auth, main
from no7_api.metrics import MetricsRegistry, metrics, status_class
from no7_api.rate_limit import FailureLimiter
from no7_api.request_context import RequestContextMiddleware
from no7_api.settings import Settings


def get(path: str) -> tuple[int, str]:
    async def scenario():
        transport = ASGITransport(app=main.app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get(path)
            return response.status_code, response.text

    return asyncio.run(scenario())


@pytest.fixture(autouse=True)
def clean_metrics():
    metrics.reset()
    yield
    metrics.reset()


def test_status_class_is_coarse() -> None:
    assert status_class(200) == "2xx"
    assert status_class(401) == "4xx"
    assert status_class(503) == "5xx"
    assert status_class(199) == "1xx"
    # Anything outside the five classes must not invent a new label.
    assert status_class(0) == "other"
    assert status_class(999) == "other"


def test_rendered_text_uses_only_fixed_label_sets(monkeypatch) -> None:
    registry = MetricsRegistry()
    registry.record_request(200)
    registry.record_request(200)
    registry.record_request(401)
    registry.record_auth_failure("super_admin_required")
    registry.set_gauge("no7_auth_failure_limiter", {"backend": "in_process"}, 1)

    text = registry.render()
    assert 'no7_http_requests_total{class="2xx"} 2' in text
    assert 'no7_http_requests_total{class="4xx"} 1' in text
    assert 'no7_auth_failures_total{code="super_admin_required"} 1' in text
    assert 'no7_auth_failure_limiter{backend="in_process"} 1' in text
    # A scrape must never carry a path, an address, a request id or a credential.
    for leaked in ("127.0.0.1", "/api/v1", "Bearer", "request_id", "super-secret"):
        assert leaked not in text


def test_label_values_are_escaped() -> None:
    registry = MetricsRegistry()
    registry.record_auth_failure('odd"code\nnewline')
    text = registry.render()
    assert 'code="odd\\"code\\nnewline"' in text


def test_the_middleware_counts_every_response(monkeypatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(metrics, "record_request", calls.append)

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = RequestContextMiddleware(app)

    async def receive():
        return {"type": "http.request"}

    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    async def scenario() -> None:
        await middleware(
            {"type": "http", "method": "GET", "path": "/health/live", "headers": []},
            receive,
            send,
        )

    asyncio.run(scenario())
    assert calls == [200]
    # The response still carries the correlation id the middleware is there for.
    assert sent[0]["headers"][0][0] == b"x-request-id"


def test_metrics_endpoint_serves_prometheus_text_in_development() -> None:
    get("/health/live")
    status_code, body = get("/metrics")

    assert status_code == 200
    assert "no7_http_requests_total" in body
    assert body.endswith("\n")
    # The limiter backend is a label the operator needs, and nothing else about the process.
    assert "no7_auth_failure_limiter{" in body


def test_metrics_endpoint_is_closed_in_production_unless_enabled(monkeypatch) -> None:
    monkeypatch.setattr(main, "get_settings", lambda: Settings(environment="production"))
    assert get("/metrics")[0] == 404

    monkeypatch.setattr(
        main,
        "get_settings",
        lambda: Settings(environment="production", metrics_enabled=True),
    )
    assert get("/metrics")[0] == 200


def test_auth_refusals_increment_the_reason_counter(monkeypatch) -> None:
    monkeypatch.setattr(auth, "AUTH_FAILURE_LIMITER", FailureLimiter())
    monkeypatch.setattr(auth, "get_settings", lambda: Settings())

    recorded: list[str] = []
    monkeypatch.setattr(metrics, "record_auth_failure", recorded.append)

    async def scenario() -> None:
        with pytest.raises(HTTPException) as refusal:
            await auth.get_current_user(
                request=_request(),
                credentials=None,
                session=None,
            )
        assert refusal.value.detail == "identity_provider_not_configured"

    asyncio.run(scenario())
    assert recorded == ["identity_provider_not_configured"]


class _Request:
    client = None


def _request() -> _Request:
    return _Request()
