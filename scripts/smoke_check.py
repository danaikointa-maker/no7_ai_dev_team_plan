#!/usr/bin/env python3
"""Read-only smoke check for a running No7 API.

Prints one JSON summary and exits non-zero when anything is wrong. It never writes to the database,
never authenticates and never fabricates a result: a check that cannot run is reported as `skipped`,
not as `ok`.

These checks, all optional except the HTTP and header groups:

* HTTP — `/health/live`, `/health/ready` and `/api/v1/status`. `/health/ready` must report every
  dependency as `available`; a `503` is a failure even if the process is alive.
* Headers — the security headers the API sets on every response (`no-store`, `nosniff`, `DENY`,
  `no-referrer`) must still be there, so a proxy that strips them is caught here.
* Fail-closed — protected `GET` routes must refuse an unauthenticated or nonsense-token request with
  a known reason code. This catches a deployment where authentication was switched off or a proxy
  started answering for the API; it is optional (`--check-fail-closed`) and never writes.
* Alembic — the database revision reported by `alembic current` must equal the script head. This
  needs a reachable database, so it is optional (`--check-migrations`).
* Metrics — `/metrics` must answer with the expected counter names, so a deployment that lost
  the endpoint, or has it closed on purpose, is visible instead of silently unmonitored
  (`--check-metrics`).
* Dashboard — the dashboard must serve its own page *and* pass `/health/live` through its API proxy.
  A wrong `VITE_API_PROXY_TARGET` (the usual reason a bring-up "looks" fine but shows no data) fails
  here; it is optional (`--check-dashboard`).

Only the Python standard library and the runtime dependencies are used.
"""

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
ALEMBIC_INI = REPO_ROOT / "alembic.ini"
HTTP_TIMEOUT_SECONDS = 5.0
COMMAND_TIMEOUT_SECONDS = 30.0

Fetcher = Callable[[str], tuple[int, Any]]
HeaderFetcher = Callable[[str], tuple[int, dict[str, str]]]


def fetch_json(
    url: str,
    timeout: float = HTTP_TIMEOUT_SECONDS,
    headers: dict[str, str] | None = None,
) -> tuple[int, Any]:
    """GET a JSON document. HTTP error statuses are returned, not raised."""
    request_headers = {"Accept": "application/json", **(headers or {})}
    request = urllib.request.Request(url, headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:  # a 503 readiness response is still a real answer
        body = error.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(body or "{}")
        except json.JSONDecodeError:
            payload = {"raw": body[:200]}
        return error.code, payload


def fetch_headers(url: str, timeout: float = HTTP_TIMEOUT_SECONDS) -> tuple[int, dict[str, str]]:
    """GET a URL for its headers only and return the status plus lowercased name/value pairs.

    `HEAD` is not used: the API registers `GET` routes only, and a `405` would say nothing about
    whether the security headers are still applied to real responses.
    """
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            pairs = response.headers.items()
            return response.status, {name.lower(): value.lower() for name, value in pairs}
    except urllib.error.HTTPError as error:  # a 401/503 still carries the middleware headers
        pairs = (error.headers or {}).items()
        return error.code, {name.lower(): value.lower() for name, value in pairs}
    except OSError as error:
        return 0, {"error": f"{type(error).__name__}: {error}"}


SECURITY_HEADERS = {
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "x-frame-options": "deny",
    "referrer-policy": "no-referrer",
}


def check_security_headers(
    base_url: str, fetch: HeaderFetcher | None = None
) -> list[dict[str, str]]:
    """The headers the API sets on every response must survive whatever sits in front of it."""
    fetch = fetch or fetch_headers
    status, headers = fetch(f"{base_url.rstrip('/')}/health/live")
    missing = sorted(name for name in SECURITY_HEADERS if name not in headers)
    mismatched = sorted(
        f"{name}={headers[name]!r}"
        for name, expected in SECURITY_HEADERS.items()
        if name in headers and headers[name] != expected
    )
    detail = f"http {status} missing={missing or 'none'} mismatched={mismatched or 'none'}"
    return [_check("security_headers", status == 200 and not missing and not mismatched, detail)]


def _mapping(payload: Any) -> dict[str, Any]:
    """A proxy or a wrong port can answer 200 with HTML; treat anything but a mapping as empty."""
    return payload if isinstance(payload, dict) else {}


def _check(name: str, ok: bool, detail: str) -> dict[str, str]:
    return {"name": name, "status": "ok" if ok else "failed", "detail": detail}


def check_http(base_url: str, fetch: Fetcher | None = None) -> list[dict[str, str]]:
    fetch = fetch or fetch_json
    base = base_url.rstrip("/")
    results: list[dict[str, str]] = []

    status, raw = fetch(f"{base}/health/live")
    payload = _mapping(raw)
    results.append(
        _check(
            "health_live",
            status == 200 and payload.get("status") == "alive",
            f"http {status} status={payload.get('status')!r}",
        )
    )

    status, raw = fetch(f"{base}/health/ready")
    payload = _mapping(raw)
    declared = payload.get("dependencies")
    dependencies = declared if isinstance(declared, dict) else {}
    unavailable = sorted(name for name, value in dependencies.items() if value != "available")
    # A readiness body without the dependency map cannot be verified, so it is not a pass.
    results.append(
        _check(
            "health_ready",
            status == 200 and bool(dependencies) and not unavailable,
            f"http {status} dependencies={len(dependencies)} unavailable={unavailable or 'none'}",
        )
    )

    status, raw = fetch(f"{base}/api/v1/status")
    payload = _mapping(raw)
    results.append(
        _check(
            "api_status",
            status == 200 and payload.get("service") == "no7-api",
            f"http {status} service={payload.get('service')!r}",
        )
    )
    results.append(
        _check(
            "execution_disabled",
            payload.get("agent_execution") == "disabled"
            and payload.get("production_deployment") == "disabled",
            f"agent_execution={payload.get('agent_execution')!r} "
            f"production_deployment={payload.get('production_deployment')!r}",
        )
    )
    return results


def script_head() -> str | None:
    """Read the head revision from the migration scripts; no database connection is opened."""
    sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))
    try:
        from alembic.config import Config
        from alembic.script import ScriptDirectory
    finally:
        sys.path.pop(0)
    return ScriptDirectory.from_config(Config(str(ALEMBIC_INI))).get_current_head()


def database_revision(runner: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> str:
    """Ask Alembic which revision the database is on (`alembic current`)."""
    try:
        result = runner(
            [sys.executable, "-m", "alembic", "current"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("alembic current timed out") from error
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        raise RuntimeError(f"alembic current failed: {message[-1] if message else 'unknown error'}")
    revision = (result.stdout or "").strip().splitlines()
    if not revision:
        raise RuntimeError("alembic current reported no revision (database is not migrated)")
    return revision[-1].split(" ")[0]


def check_migrations(
    head: str | None,
    current: str,
) -> list[dict[str, str]]:
    if head is None:
        return [{"name": "alembic_head", "status": "failed", "detail": "no head revision found"}]
    return [
        _check(
            "migrations_at_head",
            current == head,
            f"database={current} head={head}",
        )
    ]


# Reason codes the API may answer a refused request with. Anything else — especially a 2xx — means
# the route is not actually protected on this deployment.
REFUSAL_CODES = frozenset(
    {
        "bearer_token_required",
        "identity_provider_not_configured",
        "invalid_identity_token",
        "too_many_authentication_failures",
        "user_not_provisioned",
    }
)
REFUSAL_STATUSES = frozenset({401, 403, 429, 503})

BOGUS_TOKEN = "smoke-check-not-a-jwt"

# The fail-closed probes: (name, path, authorization). Only `GET` routes — a write probe would
# create data if authentication were broken, which is exactly the failure this check reports safely.
# Kept as a constant so documentation can be checked against the probes that actually run.
# A fixed, valid UUID for path-parameter probes: it must parse as a UUID, or the route answers
# 422 and the probe would report a validation error as if it were a security answer.
PROBE_TENANT_ID = "00000000-0000-4000-8000-000000000000"

FAIL_CLOSED_PROBES = (
    ("fail_closed_me", "/api/v1/me", None),
    ("fail_closed_platform_tenants", "/api/v1/platform/tenants", None),
    ("fail_closed_tenants", "/api/v1/tenants", None),
    ("fail_closed_bogus_token", "/api/v1/projects", "Bearer " + BOGUS_TOKEN),
    # The route the dashboard's audit panel calls: a nested path with a path parameter and a query.
    ("fail_closed_tenant_audit", f"/api/v1/tenants/{PROBE_TENANT_ID}/audit?limit=20", None),
)


def check_fail_closed(base_url: str, fetch: Fetcher | None = None) -> list[dict[str, str]]:
    """Protected routes must refuse an unauthenticated caller, and say why.

    Only `GET` routes are probed: a write probe would create data if authentication were broken,
    which is exactly the failure this check is meant to report safely.
    """
    fetch = fetch or fetch_json
    base = base_url.rstrip("/")
    probes = [
        (name, f"{base}{path}", authorization) for name, path, authorization in FAIL_CLOSED_PROBES
    ]
    results: list[dict[str, str]] = []
    for name, url, authorization in probes:
        headers = {"Authorization": authorization} if authorization else None
        status, raw = fetch(url, headers=headers) if headers else fetch(url)
        payload = _mapping(raw)
        code = payload.get("detail")
        if code == "database_not_configured":
            # The route never reached the auth step, so the probe proves nothing either way.
            # Reported as skipped, never as ok; `health_ready` already fails in this state.
            results.append(
                {
                    "name": name,
                    "status": "skipped",
                    "detail": "database_not_configured: authentication was not exercised",
                }
            )
            continue
        refused = status in REFUSAL_STATUSES and code in REFUSAL_CODES
        results.append(
            _check(
                name,
                refused,
                f"http {status} code={code!r} "
                f"(expected one of {sorted(REFUSAL_CODES)} with http {sorted(REFUSAL_STATUSES)})",
            )
        )
    return results


# Every series the runbook relies on. A missing name means a scrape quietly loses signal.
LATENCY_METRIC = "no7_http_request_duration_seconds"

EXPECTED_METRIC_NAMES = (
    "no7_http_requests_total",
    "no7_auth_failures_total",
    "no7_auth_failure_limiter",
    LATENCY_METRIC,
)


def histogram_samples(body: str) -> int:
    """Sum the `_count` values of the latency histogram: a declared histogram may still be empty."""
    total = 0
    for line in body.splitlines():
        if not line.startswith(f"{LATENCY_METRIC}_count{{"):
            continue
        _, _, value = line.rpartition(" ")
        try:
            total += int(float(value))
        except ValueError:
            continue
    return total


def check_metrics(
    base_url: str,
    fetch_text_url: Callable[[str], tuple[int, str]] | None = None,
) -> list[dict[str, str]]:
    """`/metrics` must be a scrape with the series we document, and the histogram must hold samples.

    A `404` is reported with the reason: metrics are closed in production unless
    `NO7_METRICS_ENABLED` is set, so "not scraped" and "not configured" must not look the same.
    A histogram that is declared but has `_count 0` means the middleware stopped timing requests —
    the series exists and says nothing, which is the failure this probe is for. One request is sent
    first so the scrape has something to count; its own request is not in the response it renders.
    """
    fetch_text_url = fetch_text_url or fetch_text
    base = base_url.rstrip("/")
    # Best effort: a failure here is reported by `health_live`, not by the metric check.
    try:
        fetch_text_url(f"{base}/health/live")
    except OSError:
        pass
    status, body = fetch_text_url(f"{base}/metrics")
    if status == 404:
        return [
            _check(
                "metrics_endpoint",
                False,
                "http 404: metrics disabled (production default) — set NO7_METRICS_ENABLED",
            )
        ]
    missing = [name for name in EXPECTED_METRIC_NAMES if f"# TYPE {name} " not in body]
    samples = histogram_samples(body)
    detail = (
        f"http {status} missing={missing or 'none'} histogram_samples={samples} bytes={len(body)}"
    )
    if not missing and samples == 0:
        detail += f" — {LATENCY_METRIC} has no samples: the middleware is not timing requests"
    return [_check("metrics_endpoint", status == 200 and not missing and samples > 0, detail)]


# A probe that proves the dashboard forwards real API paths — not only `/health`.
PROBE_FAIL_CLOSED_STATUSES = frozenset({401, 403, 429, 503})
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

ProbeFetcher = Callable[[str], tuple[int, dict[str, str], Any]]


def fetch_probe(url: str, timeout: float = HTTP_TIMEOUT_SECONDS) -> tuple[int, dict[str, str], Any]:
    """GET a URL and return status, lowercased headers and the parsed body in one call.

    All three matter for the audit probe: the status says whether the path was forwarded, the body
    carries the API's refusal code, and `x-request-id` proves the request reached the middleware.
    """
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            headers = {name.lower(): value for name, value in response.headers.items()}
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:  # a 401/503 is still a real answer from the API
        status = error.code
        headers = {name.lower(): value for name, value in (error.headers or {}).items()}
        body = error.read().decode("utf-8", errors="replace")
    except OSError as error:
        return 0, {"error": f"{type(error).__name__}: {error}"}, None
    try:
        payload: Any = json.loads(body or "{}")
    except json.JSONDecodeError:
        payload = {"raw": body[:200]}
    return status, headers, payload


def check_dashboard_audit_proxy(
    dashboard_url: str, probe: ProbeFetcher | None = None
) -> dict[str, str]:
    """A nested API path with a query string must reach the API through the dashboard proxy.

    `dashboard_api_proxy` proves `/health/live` is forwarded; the panel needs more than that:
    `/api/v1/...` with a path parameter and a query string. A dev server that forwards flat paths
    only answers `404` here, which is the failure this probe exists for. Without a token the API
    answers with a fail-closed code plus a correlation id, so no credentials are needed.
    """
    probe = probe or fetch_probe
    base = dashboard_url.rstrip("/")
    status, headers, payload = probe(
        f"{base}/api/v1/tenants/{PROBE_TENANT_ID}/audit?limit=20&offset=0"
    )
    request_id = headers.get("x-request-id", "")
    detail = f"http {status} request_id={request_id or 'missing'}"

    if status == 200:
        rows = payload if isinstance(payload, list) else None
        counted = len(rows) if rows is not None else "n/a"
        return _check("dashboard_audit_proxy", rows is not None, f"{detail} rows={counted}")

    if status in PROBE_FAIL_CLOSED_STATUSES:
        code = _mapping(payload).get("detail")
        ok = (
            isinstance(code, str)
            and bool(code)
            and REQUEST_ID_PATTERN.fullmatch(request_id) is not None
        )
        return _check("dashboard_audit_proxy", ok, f"{detail} code={code!r}")

    hint = ""
    if status in (404, 405):
        hint = " — /api is not proxied: nested API paths or the query string are dropped"
    return _check("dashboard_audit_proxy", False, f"{detail}{hint}")


DASHBOARD_HTML_MARKERS = ('id="root"', 'type="module"')


def fetch_text(url: str, timeout: float = HTTP_TIMEOUT_SECONDS) -> tuple[int, str]:
    """GET a URL as text. HTTP error statuses are returned, not raised."""
    request = urllib.request.Request(url, headers={"Accept": "text/html,application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")


def check_dashboard(
    dashboard_url: str,
    fetch_page: Callable[[str], tuple[int, str]] | None = None,
    fetch: Fetcher | None = None,
    probe: ProbeFetcher | None = None,
) -> list[dict[str, str]]:
    """The dashboard is a second container: prove it serves its page and can still reach the API."""
    fetch_page = fetch_page or fetch_text
    fetch = fetch or fetch_json
    base = dashboard_url.rstrip("/")

    status, html = fetch_page(f"{base}/")
    missing = [marker for marker in DASHBOARD_HTML_MARKERS if marker not in html]
    # A proxy error page, an empty answer or the wrong port lands here: no mount point, no script.
    results = [
        _check(
            "dashboard_page",
            status == 200 and not missing,
            f"http {status} missing={missing or 'none'} bytes={len(html)}",
        )
    ]

    # `/health` is proxied to the API by the dashboard's dev server config: the only check that
    # proves the browser reaches the backend (a wrong proxy target fails here, not in the UI).
    proxied_status, raw = fetch(f"{base}/health/live")
    payload = _mapping(raw)
    results.append(
        _check(
            "dashboard_api_proxy",
            proxied_status == 200 and payload.get("status") == "alive",
            f"http {proxied_status} status={payload.get('status')!r}",
        )
    )

    # The panel's real traffic: `/api/...` with a path parameter and a query, not just `/health`.
    results.append(check_dashboard_audit_proxy(base, probe))
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="API base URL (default: http://127.0.0.1:8000)",
    )
    parser.add_argument(
        "--check-migrations",
        action="store_true",
        help="also require the database revision to equal the Alembic head (needs a database)",
    )
    parser.add_argument(
        "--check-fail-closed",
        action="store_true",
        help="also require protected GET routes to refuse unauthenticated or bogus-token calls",
    )
    parser.add_argument(
        "--check-metrics",
        action="store_true",
        help="also require /metrics to answer with the documented counter names",
    )
    parser.add_argument(
        "--check-dashboard",
        action="store_true",
        help="also require the dashboard to serve its page and proxy /health/live to the API",
    )
    parser.add_argument(
        "--dashboard-url",
        default="http://127.0.0.1:5173",
        help="dashboard base URL used by --check-dashboard (default: http://127.0.0.1:5173)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        checks = check_http(args.base_url) + check_security_headers(args.base_url)
    except OSError as error:  # nothing answered: one honest failure, not a traceback
        checks = [_check("http_reachable", False, f"{type(error).__name__}: {error}")]
    if args.check_fail_closed:
        try:
            checks.extend(check_fail_closed(args.base_url))
        except OSError as error:
            checks.append(
                {
                    "name": "fail_closed_me",
                    "status": "failed",
                    "detail": f"{type(error).__name__}: {error}",
                }
            )
    else:
        checks.append(
            {
                "name": "fail_closed_me",
                "status": "skipped",
                "detail": "--check-fail-closed was not requested",
            }
        )
    if args.check_metrics:
        try:
            checks.extend(check_metrics(args.base_url))
        except OSError as error:
            checks.append(
                {
                    "name": "metrics_endpoint",
                    "status": "failed",
                    "detail": f"{type(error).__name__}: {error}",
                }
            )
    else:
        checks.append(
            {
                "name": "metrics_endpoint",
                "status": "skipped",
                "detail": "--check-metrics was not requested",
            }
        )
    if args.check_dashboard:
        try:
            checks.extend(check_dashboard(args.dashboard_url))
        except OSError as error:
            checks.append(
                {
                    "name": "dashboard_page",
                    "status": "failed",
                    "detail": f"{type(error).__name__}: {error}",
                }
            )
    else:
        checks.append(
            {
                "name": "dashboard_page",
                "status": "skipped",
                "detail": "--check-dashboard was not requested",
            }
        )
    if args.check_migrations:
        try:
            checks.extend(check_migrations(script_head(), database_revision()))
        except (OSError, RuntimeError, ValueError) as error:
            checks.append({"name": "migrations_at_head", "status": "failed", "detail": str(error)})
    else:
        checks.append(
            {
                "name": "migrations_at_head",
                "status": "skipped",
                "detail": "--check-migrations was not requested",
            }
        )

    ok = all(check["status"] in {"ok", "skipped"} for check in checks)
    print(
        json.dumps(
            {
                "ok": ok,
                "base_url": args.base_url,
                "checks": checks,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
