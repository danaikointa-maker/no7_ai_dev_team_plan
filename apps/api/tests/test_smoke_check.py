import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

CLI_PATH = Path(__file__).resolve().parents[3] / "scripts" / "smoke_check.py"


def load_smoke_check():
    spec = importlib.util.spec_from_file_location("no7_smoke_check", CLI_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_fetch(responses):
    def fetch(url: str):
        path = url.split("://", 1)[1].split("/", 1)[1]
        return responses[path]

    return fetch


READY = {
    "status": "ready",
    "service": "no7-api",
    "dependencies": {"database": "available", "redis": "available"},
}
STATUS = {
    "service": "no7-api",
    "version": "0.1.0",
    "environment": "development",
    "identity_provider": "oidc_configured",
    "agent_execution": "disabled",
    "production_deployment": "disabled",
}


def test_healthy_service_passes_every_http_check() -> None:
    module = load_smoke_check()
    checks = module.check_http(
        "http://api.test",
        fetch=fake_fetch(
            {
                "health/live": (200, {"status": "alive", "service": "no7-api"}),
                "health/ready": (200, READY),
                "api/v1/status": (200, STATUS),
            }
        ),
    )
    assert {check["name"]: check["status"] for check in checks} == {
        "health_live": "ok",
        "health_ready": "ok",
        "api_status": "ok",
        "execution_disabled": "ok",
    }


def test_unready_dependency_and_missing_liveness_fail() -> None:
    module = load_smoke_check()
    checks = module.check_http(
        "http://api.test",
        fetch=fake_fetch(
            {
                "health/live": (503, {"status": "starting"}),
                "health/ready": (
                    503,
                    {"status": "not_ready", "dependencies": {"database": "unavailable"}},
                ),
                "api/v1/status": (200, STATUS),
            }
        ),
    )
    by_name = {check["name"]: check for check in checks}
    assert by_name["health_live"]["status"] == "failed"
    assert by_name["health_ready"]["status"] == "failed"
    assert "database" in by_name["health_ready"]["detail"]
    assert by_name["api_status"]["status"] == "ok"


def test_reenabled_execution_is_reported_as_a_failure() -> None:
    module = load_smoke_check()
    checks = module.check_http(
        "http://api.test",
        fetch=fake_fetch(
            {
                "health/live": (200, {"status": "alive"}),
                "health/ready": (200, READY),
                "api/v1/status": (200, {**STATUS, "agent_execution": "enabled"}),
            }
        ),
    )
    by_name = {check["name"]: check for check in checks}
    assert by_name["execution_disabled"]["status"] == "failed"
    assert "enabled" in by_name["execution_disabled"]["detail"]


def test_migration_check_compares_database_to_head() -> None:
    module = load_smoke_check()
    assert module.check_migrations("20261110_06", "20261110_06")[0]["status"] == "ok"
    behind = module.check_migrations("20261110_06", "20261110_05")[0]
    assert behind["status"] == "failed"
    assert "database=20261110_05" in behind["detail"]
    assert module.check_migrations(None, "20261110_06")[0]["status"] == "failed"


def test_database_revision_reads_alembic_output_and_surfaces_failures() -> None:
    module = load_smoke_check()

    def runner(command, **kwargs):
        assert command[-2:] == ["alembic", "current"]
        assert kwargs["timeout"] == module.COMMAND_TIMEOUT_SECONDS
        return subprocess.CompletedProcess(command, 0, stdout="20261110_06 (head)\n", stderr="")

    assert module.database_revision(runner) == "20261110_06"

    def failing_runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="could not connect")

    with pytest.raises(RuntimeError, match="could not connect"):
        module.database_revision(failing_runner)

    def empty_runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    with pytest.raises(RuntimeError, match="not migrated"):
        module.database_revision(empty_runner)

    def timing_out_runner(command, **kwargs):
        raise subprocess.TimeoutExpired(cmd=command, timeout=30)

    with pytest.raises(RuntimeError, match="timed out"):
        module.database_revision(timing_out_runner)


def test_main_reports_skipped_migrations_and_exit_codes(capsys, monkeypatch) -> None:
    module = load_smoke_check()
    healthy = fake_fetch(
        {
            "health/live": (200, {"status": "alive"}),
            "health/ready": (200, READY),
            "api/v1/status": (200, STATUS),
        }
    )
    monkeypatch.setattr(module, "fetch_json", healthy)
    monkeypatch.setattr(module, "fetch_headers", header_fetch(GOOD_HEADERS))

    assert module.main(["--base-url", "http://api.test"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["checks"][-1] == {
        "name": "migrations_at_head",
        "status": "skipped",
        "detail": "--check-migrations was not requested",
    }

    unready = fake_fetch(
        {
            "health/live": (200, {"status": "alive"}),
            "health/ready": (503, {"dependencies": {"redis": "unavailable"}}),
            "api/v1/status": (200, STATUS),
        }
    )
    monkeypatch.setattr(module, "fetch_json", unready)
    assert module.main(["--base-url", "http://api.test"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False

    monkeypatch.setattr(module, "fetch_json", healthy)
    monkeypatch.setattr(module, "script_head", lambda: "20261110_06")
    monkeypatch.setattr(module, "database_revision", lambda *args, **kwargs: "20261110_05")
    assert module.main(["--base-url", "http://api.test", "--check-migrations"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["checks"][-1]["name"] == "migrations_at_head"
    assert payload["checks"][-1]["status"] == "failed"


GOOD_HEADERS = {
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "x-frame-options": "deny",
    "referrer-policy": "no-referrer",
}


def header_fetch(headers):
    def fetch(url: str):
        return 200, dict(headers)

    return fetch


def test_security_headers_check_passes_and_names_what_is_missing() -> None:
    module = load_smoke_check()

    passing = module.check_security_headers("http://api.test", fetch=header_fetch(GOOD_HEADERS))
    assert [check["status"] for check in passing] == ["ok"]

    stripped = {name: value for name, value in GOOD_HEADERS.items() if name != "x-frame-options"}
    failing = module.check_security_headers("http://api.test", fetch=header_fetch(stripped))
    assert failing[0]["name"] == "security_headers"
    assert failing[0]["status"] == "failed"
    assert "x-frame-options" in failing[0]["detail"]

    wrong = {**GOOD_HEADERS, "cache-control": "public, max-age=60"}
    mismatched = module.check_security_headers("http://api.test", fetch=header_fetch(wrong))
    assert mismatched[0]["status"] == "failed"
    assert "cache-control='public, max-age=60'" in mismatched[0]["detail"]


def test_unreachable_api_is_one_failed_check_not_a_traceback(capsys, monkeypatch) -> None:
    module = load_smoke_check()

    def refuse(url: str):
        raise OSError("connection refused")

    monkeypatch.setattr(module, "fetch_json", refuse)
    monkeypatch.setattr(module, "fetch_headers", refuse)

    assert module.main(["--base-url", "http://api.test"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert [check["name"] for check in payload["checks"]] == [
        "http_reachable",
        "fail_closed_me",  # skipped, because --check-fail-closed was not requested
        "metrics_endpoint",  # skipped, because --check-metrics was not requested
        "dashboard_page",  # skipped, because --check-dashboard was not requested
        "migrations_at_head",
    ]
    assert "connection refused" in payload["checks"][0]["detail"]


def test_malformed_payloads_fail_without_crashing() -> None:
    """A proxy or the wrong port can answer 200 with HTML or a list; the check must stay honest."""
    module = load_smoke_check()

    html = fake_fetch(
        {
            "health/live": (200, "<html>proxy error</html>"),
            "health/ready": (200, "<html>proxy error</html>"),
            "api/v1/status": (200, ["unexpected", "list"]),
        }
    )
    by_name = {check["name"]: check for check in module.check_http("http://api.test", fetch=html)}
    assert {name: check["status"] for name, check in by_name.items()} == {
        "health_live": "failed",
        "health_ready": "failed",
        "api_status": "failed",
        "execution_disabled": "failed",
    }
    assert "dependencies=0" in by_name["health_ready"]["detail"]

    no_map = fake_fetch(
        {
            "health/live": (200, {"status": "alive"}),
            "health/ready": (200, {"status": "ready", "dependencies": ["database"]}),
            "api/v1/status": (200, STATUS),
        }
    )
    checks = {c["name"]: c for c in module.check_http("http://api.test", fetch=no_map)}
    # a readiness body without a dependency map cannot be verified, so it is not a pass
    assert checks["health_ready"]["status"] == "failed"
    assert checks["health_live"]["status"] == "ok"


def test_api_image_ships_what_the_documented_bringup_runs():
    """`docs/COMPOSE_BRINGUP.md` runs the smoke check inside the api image; keep that possible."""
    repo_root = CLI_PATH.parents[1]
    dockerfile = (repo_root / "apps" / "api" / "Dockerfile").read_text(encoding="utf-8")
    copied = [line.strip() for line in dockerfile.splitlines() if line.startswith("COPY ")]

    assert "COPY scripts/smoke_check.py ./scripts/smoke_check.py" in copied
    # the check resolves its repository root as the parent of `scripts/`, and reads these from it
    assert "COPY alembic.ini ./alembic.ini" in copied
    assert "COPY infra/migrations ./infra/migrations" in copied
    assert (repo_root / "alembic.ini").is_file()
    assert (repo_root / "infra" / "migrations" / "versions").is_dir()

    module = load_smoke_check()
    assert module.REPO_ROOT == repo_root == CLI_PATH.parents[1]
    assert module.ALEMBIC_INI == repo_root / "alembic.ini"

    guide = (repo_root / "docs" / "COMPOSE_BRINGUP.md").read_text(encoding="utf-8")
    command = "python scripts/smoke_check.py --base-url http://127.0.0.1:8000"
    assert f"{command} --check-migrations" in guide


def probe_fetch(responses, seen):
    def fetch(url: str, **kwargs):
        path = url.split("://", 1)[1].split("/", 1)[1]
        seen.append((path, kwargs.get("headers")))
        return responses[path]

    return fetch


CLOSED = {
    "api/v1/me": (401, {"detail": "bearer_token_required"}),
    "api/v1/platform/tenants": (503, {"detail": "identity_provider_not_configured"}),
    "api/v1/tenants": (503, {"detail": "identity_provider_not_configured"}),
    "api/v1/projects": (401, {"detail": "invalid_identity_token"}),
    # The nested route with a path parameter and a query, the one the audit panel calls.
    "api/v1/tenants/00000000-0000-4000-8000-000000000000/audit?limit=20": (
        401,
        {"detail": "bearer_token_required"},
    ),
}


def test_fail_closed_passes_when_every_protected_route_refuses() -> None:
    module = load_smoke_check()
    seen: list = []
    checks = module.check_fail_closed("http://api.test", fetch=probe_fetch(CLOSED, seen))

    assert {check["name"]: check["status"] for check in checks} == {
        "fail_closed_me": "ok",
        "fail_closed_platform_tenants": "ok",
        "fail_closed_tenants": "ok",
        "fail_closed_bogus_token": "ok",
        "fail_closed_tenant_audit": "ok",
    }
    # Only the bogus-token probe sends Authorization, and it is a constant, never a real token.
    sent = [(path, headers) for path, headers in seen if headers]
    assert sent == [("api/v1/projects", {"Authorization": f"Bearer {module.BOGUS_TOKEN}"})]


def test_fail_closed_reports_an_open_route_as_failed() -> None:
    module = load_smoke_check()
    open_registry = {**CLOSED, "api/v1/platform/tenants": (200, [])}
    checks = module.check_fail_closed("http://api.test", fetch=probe_fetch(open_registry, []))
    by_name = {check["name"]: check for check in checks}
    assert by_name["fail_closed_platform_tenants"]["status"] == "failed"
    assert "http 200" in by_name["fail_closed_platform_tenants"]["detail"]
    assert by_name["fail_closed_me"]["status"] == "ok"


def test_fail_closed_rejects_unknown_reason_codes_and_wrong_statuses() -> None:
    module = load_smoke_check()
    odd = {
        **CLOSED,
        "api/v1/me": (401, {"detail": "unauthorized"}),
        "api/v1/tenants": (405, {"detail": "bearer_token_required"}),
    }
    checks = module.check_fail_closed("http://api.test", fetch=probe_fetch(odd, []))
    by_name = {check["name"]: check for check in checks}
    assert by_name["fail_closed_me"]["status"] == "failed"
    assert "unauthorized" in by_name["fail_closed_me"]["detail"]
    assert by_name["fail_closed_tenants"]["status"] == "failed"


def test_main_marks_fail_closed_skipped_unless_requested(capsys, monkeypatch) -> None:
    module = load_smoke_check()
    healthy = fake_fetch(
        {
            "health/live": (200, {"status": "alive"}),
            "health/ready": (200, READY),
            "api/v1/status": (200, STATUS),
        }
    )
    monkeypatch.setattr(module, "fetch_json", healthy)
    monkeypatch.setattr(module, "fetch_headers", header_fetch(GOOD_HEADERS))

    assert module.main(["--base-url", "http://api.test"]) == 0
    payload = json.loads(capsys.readouterr().out)
    skipped = [check for check in payload["checks"] if check["name"] == "fail_closed_me"]
    assert skipped == [
        {
            "name": "fail_closed_me",
            "status": "skipped",
            "detail": "--check-fail-closed was not requested",
        }
    ]


def test_fail_closed_skips_when_no_database_reaches_the_auth_step() -> None:
    module = load_smoke_check()
    unconfigured = {path: (503, {"detail": "database_not_configured"}) for path in CLOSED}
    checks = module.check_fail_closed("http://api.test", fetch=probe_fetch(unconfigured, []))
    assert [check["status"] for check in checks] == ["skipped"] * len(CLOSED)
    assert "authentication was not exercised" in checks[0]["detail"]


DASHBOARD_HTML = (
    '<!doctype html><html><body><div id="root"></div>'
    '<script type="module" src="/src/main.tsx"></script></body></html>'
)


def dashboard_fetch_page(html: str, status: int = 200):
    def fetch(url: str):
        assert url.endswith("/"), url
        return status, html

    return fetch


AUDIT_PROBE_REQUEST_ID = "4f6a1c1e0d3b4c7a9d1e2b7f6a5c4d3e"


def fake_probe(status: int, payload: object, request_id: str | None = AUDIT_PROBE_REQUEST_ID):
    seen: list[str] = []

    def probe(url: str):
        seen.append(url)
        headers = {"content-type": "application/json"}
        if request_id is not None:
            headers["x-request-id"] = request_id
        return status, headers, payload

    probe.seen = seen  # type: ignore[attr-defined]
    return probe


def test_dashboard_check_requires_a_page_and_a_working_api_proxy() -> None:
    module = load_smoke_check()
    checks = module.check_dashboard(
        "http://dash.test",
        fetch_page=dashboard_fetch_page(DASHBOARD_HTML),
        fetch=fake_fetch({"health/live": (200, {"status": "alive"})}),
        probe=fake_probe(503, {"detail": "database_not_configured"}),
    )
    assert {check["name"]: check["status"] for check in checks} == {
        "dashboard_page": "ok",
        "dashboard_api_proxy": "ok",
        "dashboard_audit_proxy": "ok",
    }


def test_dashboard_check_reports_a_wrong_route_and_a_broken_proxy() -> None:
    module = load_smoke_check()

    # The wrong port answers something else: no mount point, no module script.
    wrong_port = module.check_dashboard(
        "http://dash.test",
        fetch_page=dashboard_fetch_page("<html><body>Not Found</body></html>", status=404),
        fetch=fake_fetch({"health/live": (200, {"status": "alive"})}),
        probe=fake_probe(503, {"detail": "database_not_configured"}),
    )
    by_name = {check["name"]: check for check in wrong_port}
    assert by_name["dashboard_page"]["status"] == "failed"
    assert "http 404" in by_name["dashboard_page"]["detail"]

    # The page is fine, but the dashboard cannot reach the API through its own proxy.
    broken_proxy = module.check_dashboard(
        "http://dash.test",
        fetch_page=dashboard_fetch_page(DASHBOARD_HTML),
        fetch=fake_fetch({"health/live": (500, {"error": "ECONNREFUSED"})}),
        probe=fake_probe(503, {"detail": "database_not_configured"}),
    )
    by_name = {check["name"]: check for check in broken_proxy}
    assert by_name["dashboard_page"]["status"] == "ok"
    assert by_name["dashboard_api_proxy"]["status"] == "failed"
    assert "http 500" in by_name["dashboard_api_proxy"]["detail"]


METRICS_BODY = (
    "# HELP no7_http_requests_total Requests handled, by response status class.\n"
    "# TYPE no7_http_requests_total counter\n"
    'no7_http_requests_total{class="2xx"} 3\n'
    "# HELP no7_auth_failures_total Authn/authz refusals by reason code.\n"
    "# TYPE no7_auth_failures_total counter\n"
    "# TYPE no7_auth_failure_limiter gauge\n"
    'no7_auth_failure_limiter{backend="redis"} 1\n'
    "# TYPE no7_http_request_duration_seconds histogram\n"
    'no7_http_request_duration_seconds_bucket{class="2xx",le="+Inf"} 3\n'
    'no7_http_request_duration_seconds_count{class="2xx"} 3\n'
)


def metrics_fetch(status: int, body: str, calls: list[str] | None = None):
    def fetch(url: str):
        if calls is not None:
            calls.append(url)
        if url.endswith("/metrics"):
            return status, body
        # The warm-up request that gives the histogram something to count.
        return 200, '{"status": "alive"}'

    return fetch


def test_metrics_check_passes_when_every_documented_counter_is_there() -> None:
    module = load_smoke_check()
    checks = module.check_metrics(
        "http://api.test", fetch_text_url=metrics_fetch(200, METRICS_BODY)
    )
    assert [check["status"] for check in checks] == ["ok"]


def test_metrics_check_names_a_missing_counter() -> None:
    module = load_smoke_check()
    body = METRICS_BODY.replace("# TYPE no7_auth_failures_total counter\n", "")
    checks = module.check_metrics("http://api.test", fetch_text_url=metrics_fetch(200, body))
    assert checks[0]["status"] == "failed"
    assert "no7_auth_failures_total" in checks[0]["detail"]


def test_the_metrics_check_makes_one_request_before_it_scrapes() -> None:
    module = load_smoke_check()
    calls: list[str] = []

    checks = module.check_metrics(
        "http://api.test/", fetch_text_url=metrics_fetch(200, METRICS_BODY, calls)
    )

    assert [check["status"] for check in checks] == ["ok"]
    assert calls == ["http://api.test/health/live", "http://api.test/metrics"]


def test_a_declared_but_empty_histogram_fails_the_check() -> None:
    module = load_smoke_check()
    empty = METRICS_BODY.replace(
        'no7_http_request_duration_seconds_count{class="2xx"} 3',
        'no7_http_request_duration_seconds_count{class="2xx"} 0',
    )

    checks = module.check_metrics("http://api.test", fetch_text_url=metrics_fetch(200, empty))

    assert checks[0]["status"] == "failed"
    assert "histogram_samples=0" in checks[0]["detail"]
    assert "not timing requests" in checks[0]["detail"]


def test_histogram_samples_ignores_buckets_and_sums() -> None:
    module = load_smoke_check()

    assert module.histogram_samples(METRICS_BODY) == 3
    assert module.histogram_samples('no7_http_request_duration_seconds_sum{class="2xx"} 9') == 0


def test_metrics_check_explains_the_production_404() -> None:
    module = load_smoke_check()
    checks = module.check_metrics("http://api.test", fetch_text_url=metrics_fetch(404, ""))
    assert checks[0]["status"] == "failed"
    assert "NO7_METRICS_ENABLED" in checks[0]["detail"]


def test_the_audit_probe_asks_for_a_nested_api_path_with_a_query() -> None:
    module = load_smoke_check()
    probe = fake_probe(503, {"detail": "database_not_configured"})

    check = module.check_dashboard_audit_proxy("http://dash.test/", probe=probe)

    assert check["status"] == "ok", check
    assert probe.seen == [
        "http://dash.test/api/v1/tenants/00000000-0000-4000-8000-000000000000/audit?limit=20&offset=0"
    ]
    assert "database_not_configured" in check["detail"]


def test_the_audit_probe_accepts_a_real_page_and_counts_it() -> None:
    module = load_smoke_check()

    check = module.check_dashboard_audit_proxy(
        "http://dash.test", probe=fake_probe(200, [{"id": "a"}, {"id": "b"}])
    )

    assert check["status"] == "ok", check
    assert "rows=2" in check["detail"]


def test_the_audit_probe_fails_when_the_api_path_is_not_forwarded() -> None:
    module = load_smoke_check()

    for status in (404, 405):
        check = module.check_dashboard_audit_proxy(
            "http://dash.test", probe=fake_probe(status, {"detail": "Not Found"})
        )
        assert check["status"] == "failed"
        assert "/api is not proxied" in check["detail"], check


def test_the_audit_probe_needs_a_refusal_code_and_a_correlation_id() -> None:
    module = load_smoke_check()

    # A refusal without the API's code could be the proxy talking, not the API.
    no_code = module.check_dashboard_audit_proxy(
        "http://dash.test", probe=fake_probe(503, {"error": "ECONNREFUSED"})
    )
    assert no_code["status"] == "failed"

    # The correlation id is how a refusal is found in the log, so it is part of the contract.
    no_request_id = module.check_dashboard_audit_proxy(
        "http://dash.test",
        probe=fake_probe(503, {"detail": "database_not_configured"}, request_id=None),
    )
    assert no_request_id["status"] == "failed"
    assert "request_id=missing" in no_request_id["detail"]

    # A 200 that is not a list is not the audit page either.
    wrong_shape = module.check_dashboard_audit_proxy(
        "http://dash.test", probe=fake_probe(200, {"detail": "ok"})
    )
    assert wrong_shape["status"] == "failed"


def test_the_fail_closed_probes_cover_a_nested_path_with_a_query() -> None:
    module = load_smoke_check()
    paths = [path for _, path, _ in module.FAIL_CLOSED_PROBES]

    # Flat collections alone would miss a router that mounts `/api/v1` wrongly: the panel calls a
    # nested path with a path parameter and a query string.
    nested = [path for path in paths if path.count("/") > 4 and "?" in path]
    assert nested, paths
    assert f"/api/v1/tenants/{module.PROBE_TENANT_ID}/audit?limit=20" in nested

    # Every probe stays a GET, and only the bogus-token one carries an Authorization header.
    assert all(not path.startswith(("POST", "PATCH", "PUT", "DELETE")) for path in paths)
    assert module.PROBE_TENANT_ID == "00000000-0000-4000-8000-000000000000"
