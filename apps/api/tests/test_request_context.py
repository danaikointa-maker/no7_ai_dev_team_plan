import asyncio
import logging
import re

import pytest
from httpx import ASGITransport, AsyncClient
from no7_api import main

HEX_ID = re.compile(r"\A[0-9a-f]{32}\Z")


@pytest.fixture
def access_log(caplog):
    """Capture access records even when another component disabled existing loggers.

    The PostgreSQL migration test runs Alembic's ``fileConfig``, which disables loggers that
    already exist; that must not make these assertions order-dependent.
    """
    logger = logging.getLogger("no7_api.request")
    previously_disabled = logger.disabled
    logger.disabled = False
    caplog.set_level(logging.INFO, logger="no7_api.request")
    try:
        yield caplog
    finally:
        logger.disabled = previously_disabled


def request(path: str, headers: dict[str, str] | None = None):
    async def _request():
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            return await client.get(path, headers=headers)

    return asyncio.run(_request())


def test_every_response_carries_a_generated_request_id(access_log) -> None:
    response = request("/health/live")

    request_id = response.headers["x-request-id"]
    assert HEX_ID.match(request_id)
    records = [record for record in access_log.records if record.name == "no7_api.request"]
    assert records
    record = records[-1]
    assert record.request_id == request_id
    assert record.method == "GET"
    assert record.path == "/health/live"
    assert record.status == 200
    assert isinstance(record.duration_ms, float)


def test_client_request_ids_are_reused_only_when_they_match_the_pattern() -> None:
    accepted = request("/health/live", headers={"X-Request-ID": "pilot-run-0001"})
    assert accepted.headers["x-request-id"] == "pilot-run-0001"

    for candidate in (
        "short",
        "has space 1234",
        "a" * 65,
        "id/with/slash",
        "newline\ninjected",
    ):
        rejected = request("/health/live", headers={"X-Request-ID": candidate})
        assert rejected.headers["x-request-id"] != candidate
        assert HEX_ID.match(rejected.headers["x-request-id"])


def test_access_log_omits_query_strings_and_records_error_status(access_log) -> None:
    missing = request("/does-not-exist?token=super-secret")
    assert missing.status_code == 404

    record = [entry for entry in access_log.records if entry.name == "no7_api.request"][-1]
    assert record.path == "/does-not-exist"
    assert record.status == 404
    assert "super-secret" not in access_log.text
    assert "token=" not in access_log.text


def test_oversized_body_rejection_still_reports_a_request_id() -> None:
    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
        ) as client:
            return await client.post("/api/v1/tenants", json={"name": "x" * (70 * 1024)})

    response = asyncio.run(scenario())
    assert response.status_code == 413
    assert HEX_ID.match(response.headers["x-request-id"])


@pytest.mark.parametrize("header", ["X-Request-ID", "x-request-id"])
def test_request_id_header_lookup_is_case_insensitive(header: str) -> None:
    response = request("/health/live", headers={header: "case-insensitive-id"})
    assert response.headers["x-request-id"] == "case-insensitive-id"


def test_access_log_neutralizes_control_characters_in_the_path(access_log) -> None:
    response = request("/health/%0aFAKE%20log%20line")

    assert response.status_code == 404
    record = [row for row in access_log.records if row.name == "no7_api.request"][-1]
    assert "\n" not in record.path
    assert "\n" not in record.getMessage()
    assert record.path.startswith("/health/?FAKE")
    assert "x-request-id" in response.headers


def test_access_log_truncates_pathological_paths(access_log) -> None:
    response = request("/health/" + "a" * 400)

    assert response.status_code == 404
    record = [row for row in access_log.records if row.name == "no7_api.request"][-1]
    assert record.path.endswith("...[truncated]")
    assert len(record.path) == 200 + len("...[truncated]")
