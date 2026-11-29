"""Read-only, credential-free health check for the VM100 Office API."""

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from urllib.parse import urlsplit

import httpx

PUBLIC_HOST = "agent.youridea168.com"
MAX_RESPONSE_BYTES = 8_192
TIMEOUT_SECONDS = 5.0


class ConnectivityCheckError(RuntimeError):
    """Stable, non-sensitive check failure suitable for console output."""


def validated_origin(
    value: str,
    *,
    allow_loopback_http: bool = False,
    allow_private_http: bool = False,
) -> str:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ConnectivityCheckError("invalid_api_origin") from exc
    host = parsed.hostname.lower() if parsed.hostname else ""
    if (
        value != value.strip()
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
        or not host
        or (port is not None and not 1 <= port <= 65535)
    ):
        raise ConnectivityCheckError("invalid_api_origin")

    if host == PUBLIC_HOST:
        if parsed.scheme != "https":
            raise ConnectivityCheckError("https_required")
        if port not in {None, 443}:
            raise ConnectivityCheckError("api_origin_not_allowed")
        return value.rstrip("/")
    if (
        allow_loopback_http
        and parsed.scheme == "http"
        and host in {"localhost", "127.0.0.1", "::1"}
    ):
        return value.rstrip("/")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if (
        allow_private_http
        and address is not None
        and address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and parsed.scheme == "http"
    ):
        return value.rstrip("/")
    raise ConnectivityCheckError("api_origin_not_allowed")


def _get_json(client: httpx.Client, url: str) -> tuple[int, dict]:
    try:
        with client.stream("GET", url) as response:
            if response.is_redirect:
                raise ConnectivityCheckError("redirect_refused")
            chunks = bytearray()
            for chunk in response.iter_bytes(chunk_size=1024):
                chunks.extend(chunk)
                if len(chunks) > MAX_RESPONSE_BYTES:
                    raise ConnectivityCheckError("response_too_large")
    except httpx.HTTPError as exc:
        raise ConnectivityCheckError("origin_unreachable") from exc
    try:
        payload = json.loads(chunks)
    except ValueError as exc:
        raise ConnectivityCheckError("invalid_health_response") from exc
    if not isinstance(payload, dict):
        raise ConnectivityCheckError("invalid_health_response")
    return response.status_code, payload


def check_api(client: httpx.Client, origin: str) -> dict[str, str]:
    live_status, live = _get_json(client, f"{origin}/health/live")
    if live_status != 200 or live.get("status") != "alive" or live.get("service") != "no7-api":
        raise ConnectivityCheckError("liveness_failed")

    ready_status, ready = _get_json(client, f"{origin}/health/ready")
    dependencies = ready.get("dependencies")
    if (
        ready_status != 200
        or ready.get("status") != "ready"
        or ready.get("service") != "no7-api"
        or not isinstance(dependencies, dict)
        or not dependencies
        or any(value != "available" for value in dependencies.values())
    ):
        raise ConnectivityCheckError("dependencies_not_ready")
    return {"liveness": "PASS", "readiness": "PASS"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        default=f"https://{PUBLIC_HOST}",
    )
    parser.add_argument("--allow-loopback-http", action="store_true")
    parser.add_argument("--allow-private-http", action="store_true")
    args = parser.parse_args()
    try:
        origin = validated_origin(
            args.base_url,
            allow_loopback_http=args.allow_loopback_http,
            allow_private_http=args.allow_private_http,
        )
        # Ignore ambient proxy variables, reject redirects, verify normal TLS and send no auth.
        with httpx.Client(
            follow_redirects=False,
            trust_env=False,
            verify=True,
            timeout=httpx.Timeout(TIMEOUT_SECONDS),
            headers={"Accept": "application/json"},
        ) as client:
            result = check_api(client, origin)
    except ConnectivityCheckError as exc:
        print(f"VM100 Office API check failed: {exc}", file=sys.stderr)
        return 2
    print(f"VM100 Office API: {origin}")
    print(f"Liveness: {result['liveness']}; readiness: {result['readiness']}")
    print("No credentials sent; checked GET /health/live and GET /health/ready only.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
