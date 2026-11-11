#!/usr/bin/env python3
"""Read-only smoke check for a running No7 API.

Prints one JSON summary and exits non-zero when anything is wrong. It never writes to the database,
never authenticates and never fabricates a result: a check that cannot run is reported as `skipped`,
not as `ok`.

Two groups of checks:

* HTTP — `/health/live`, `/health/ready` and `/api/v1/status`. `/health/ready` must report every
  dependency as `available`; a `503` is a failure even if the process is alive.
* Headers — the security headers the API sets on every response (`no-store`, `nosniff`, `DENY`,
  `no-referrer`) must still be there, so a proxy that strips them is caught here.
* Alembic — the database revision reported by `alembic current` must equal the script head.
  This needs a reachable database, so it is optional (`--check-migrations`).

Only the Python standard library and the runtime dependencies are used.
"""

import argparse
import json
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


def fetch_json(url: str, timeout: float = HTTP_TIMEOUT_SECONDS) -> tuple[int, Any]:
    """GET a JSON document. HTTP error statuses are returned, not raised."""
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        checks = check_http(args.base_url) + check_security_headers(args.base_url)
    except OSError as error:  # nothing answered: one honest failure, not a traceback
        checks = [_check("http_reachable", False, f"{type(error).__name__}: {error}")]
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
