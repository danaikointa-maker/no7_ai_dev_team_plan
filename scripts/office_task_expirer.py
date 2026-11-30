"""Run one bounded expiry sweep for a single Office project; safe for external schedulers."""

from __future__ import annotations

import argparse
import os
from urllib.parse import urlsplit
from uuid import UUID

import httpx

MAX_EXPIRY_BATCH = 100


class ExpiryStopped(RuntimeError):
    """Constant, non-sensitive failure codes surfaced to operators."""


def validated_origin(value: str, *, allow_loopback_http: bool = False) -> str:
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError as exc:
        raise ExpiryStopped("invalid_api_origin") from exc
    if (
        value != value.strip()
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path not in {"", "/"}
        or not url.hostname
        or (port is not None and port < 1)
    ):
        raise ExpiryStopped("invalid_api_origin")
    if url.scheme != "https" and not (
        allow_loopback_http
        and url.scheme == "http"
        and url.hostname in {"127.0.0.1", "::1", "localhost"}
    ):
        raise ExpiryStopped("https_required")
    return value.rstrip("/")


def expire_batch(client: httpx.Client, *, origin: str, project_id: UUID) -> dict[str, int | bool]:
    """Submit exactly one sweep; never replay a request with an ambiguous outcome."""
    path = f"{origin}/api/v1/projects/{project_id}/office-tasks/expire"
    try:
        response = client.post(path)
        if response.status_code != 200 or len(response.content) > 16_384:
            raise ExpiryStopped("expiry_sweep_refused")
        result = response.json()
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        # The server may have committed before a timeout; a later scheduler tick can inspect state.
        raise ExpiryStopped("transport_or_response_failure") from exc
    if not isinstance(result, dict):
        raise ExpiryStopped("invalid_expiry_result")
    expired_count = result.get("expired_count")
    has_more = result.get("has_more")
    if (
        type(expired_count) is not int
        or not 0 <= expired_count <= MAX_EXPIRY_BATCH
        or type(has_more) is not bool
    ):
        raise ExpiryStopped("invalid_expiry_result")
    return {"expired_count": expired_count, "has_more": has_more}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True, type=UUID)
    parser.add_argument("--allow-loopback-http", action="store_true")
    args = parser.parse_args()
    try:
        origin = validated_origin(
            os.environ.get("NO7_OFFICE_TASK_API_ORIGIN", ""),
            allow_loopback_http=args.allow_loopback_http,
        )
        credential = os.environ.get("NO7_OFFICE_TASK_WORKER_TOKEN", "")
        if not credential or any(character.isspace() for character in credential):
            raise ExpiryStopped("worker_identity_required")
        with httpx.Client(
            headers={"X-No7-Office-Worker": credential},
            timeout=10,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            print(expire_batch(client, origin=origin, project_id=args.project_id))
        return 0
    except ExpiryStopped as exc:
        print("Office task expiry stopped: " + str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
