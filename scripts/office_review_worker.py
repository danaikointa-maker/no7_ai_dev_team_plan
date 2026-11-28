"""Bounded metadata-review polling client. Never runs repository code or shell."""

from __future__ import annotations

import argparse
import os
import re
import time
from urllib.parse import urlsplit
from uuid import UUID

import httpx


class WorkerStopped(RuntimeError):
    """Only constant, non-sensitive failure codes may be surfaced to operators."""


def validated_origin(value: str, *, allow_loopback_http: bool = False) -> str:
    try:
        url = urlsplit(value)
        port = url.port
    except ValueError as exc:
        raise WorkerStopped("invalid_api_origin") from exc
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
        raise WorkerStopped("invalid_api_origin")
    if url.scheme != "https" and not (
        allow_loopback_http
        and url.scheme == "http"
        and url.hostname in {"127.0.0.1", "::1", "localhost"}
    ):
        raise WorkerStopped("https_required")
    return value.rstrip("/")


def poll_reviews(
    client: httpx.Client,
    *,
    origin: str,
    project_id: UUID,
    cycles: int = 1,
    interval: float = 5,
    sleeper=time.sleep,
) -> dict[str, int]:
    if type(cycles) is not int or not 1 <= cycles <= 300 or not 1 <= interval <= 30:
        raise WorkerStopped("invalid_poll_budget")
    path = f"{origin}/api/v1/projects/{project_id}/approvals"
    result = {"cycles": 0, "reviews": 0, "conflicts": 0}
    for cycle in range(cycles):
        try:
            response = client.get(path, params={"limit": 10, "review_candidates": "true"})
            if response.status_code != 200 or len(response.content) > 2_000_000:
                raise WorkerStopped("approval_list_unavailable")
            rows = response.json()
            if not isinstance(rows, list):
                raise WorkerStopped("invalid_approval_list")
            for row in rows[:10]:
                if (
                    not isinstance(row, dict)
                    or row.get("project_id") != str(project_id)
                    or row.get("state") != "queued"
                    or row.get("review_state") not in {"idle", "running"}
                ):
                    continue
                try:
                    approval_id = UUID(row["id"])
                except (KeyError, ValueError, TypeError, AttributeError) as exc:
                    raise WorkerStopped("invalid_approval_identity") from exc
                fingerprint = row.get("fingerprint")
                if not isinstance(fingerprint, str) or not re.fullmatch(
                    r"[a-f0-9]{64}", fingerprint
                ):
                    raise WorkerStopped("invalid_approval_fingerprint")
                decision = client.post(
                    f"{path}/{approval_id}/review", json={"fingerprint": fingerprint}
                )
                if decision.status_code == 409:
                    # Already leased/completed or scope changed: do not retry this request.
                    result["conflicts"] += 1
                    continue
                if decision.status_code != 200:
                    raise WorkerStopped("review_refused")
                report = decision.json()
                if (
                    report.get("kind") != "manifest_consistency_only"
                    or report.get("execution_enabled") is not False
                    or report.get("artifact_content_verified") is not False
                    or report.get("complete") is not True
                ):
                    raise WorkerStopped("unexpected_review_result")
                result["reviews"] += 1
        except (httpx.HTTPError, ValueError, TypeError, AttributeError) as exc:
            # A timeout may be after commit. Stop; never replay an ambiguous POST.
            raise WorkerStopped("transport_or_response_failure") from exc
        result["cycles"] += 1
        if cycle + 1 < cycles:
            sleeper(interval)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True, type=UUID)
    parser.add_argument("--cycles", type=int, default=1)
    parser.add_argument("--interval", type=float, default=5)
    parser.add_argument("--allow-loopback-http", action="store_true")
    args = parser.parse_args()
    try:
        origin = validated_origin(
            os.environ.get("NO7_OFFICE_REVIEW_API_ORIGIN", ""),
            allow_loopback_http=args.allow_loopback_http,
        )
        credential = os.environ.get("NO7_OFFICE_REVIEW_BEARER", "")
        if not credential or any(c.isspace() for c in credential):
            raise WorkerStopped("reviewer_identity_required")
        with httpx.Client(
            headers={"Authorization": "Bearer " + credential},
            timeout=10,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            print(
                poll_reviews(
                    client,
                    origin=origin,
                    project_id=args.project_id,
                    cycles=args.cycles,
                    interval=args.interval,
                )
            )
        return 0
    except WorkerStopped as exc:
        print("Office review worker stopped: " + str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
