"""Validate a reviewed No7 staging/production release and approval evidence.

This tool is intentionally offline and dependency-free. It does not deploy,
contact a server, read a secret, or create an approval; the Ubuntu shell scripts
call it before they change the project-owned release symlink or systemd units.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

RELEASE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{7,64}$")
ENVIRONMENTS = frozenset({"staging", "production"})
RELEASE_FIELDS = frozenset({"release_id", "commit", "created_at", "verification"})
APPROVAL_FIELDS = frozenset(
    {
        "environment",
        "release_id",
        "release_commit",
        "approved_by",
        "approved_at",
        "expires_at",
        "acceptance_evidence",
    }
)
REQUIRED_VERIFICATION = {
    "python_tests": "passed",
    "frontend_tests": "passed",
    "source_license": "approved",
}
MAX_APPROVAL_LIFETIME = timedelta(hours=24)
MAX_FUTURE_APPROVAL_SKEW = timedelta(minutes=5)


class DeploymentGateError(ValueError):
    """A release or approval evidence file is unsafe, incomplete, or stale."""


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise DeploymentGateError(f"{label} must be a JSON object")
    return value


def _string(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise DeploymentGateError(f"{label} must be a non-empty string")
    return value.strip()


def _read_json(path: Path, label: str) -> dict[str, Any]:
    try:
        return _object(json.loads(path.read_text(encoding="utf-8")), label)
    except FileNotFoundError as error:
        raise DeploymentGateError(f"{label} does not exist: {path}") from error
    except json.JSONDecodeError as error:
        raise DeploymentGateError(f"{label} is not valid JSON: {error.msg}") from error


def _exact_fields(document: dict[str, Any], fields: frozenset[str], label: str) -> None:
    missing = sorted(fields - set(document))
    unknown = sorted(set(document) - fields)
    if missing or unknown:
        raise DeploymentGateError(
            f"{label} fields do not match the supported contract; "
            f"missing={missing} unknown={unknown}"
        )


def _timestamp(value: Any, label: str) -> datetime:
    try:
        result = datetime.fromisoformat(_string(value, label).replace("Z", "+00:00"))
    except ValueError as error:
        raise DeploymentGateError(f"{label} must be an ISO-8601 timestamp") from error
    if result.tzinfo is None:
        raise DeploymentGateError(f"{label} must include a timezone")
    return result.astimezone(UTC)


def release_directory(releases_root: Path, release_id: str) -> Path:
    if not RELEASE_ID_PATTERN.fullmatch(release_id):
        raise DeploymentGateError("release_id must be a short safe identifier")
    root = releases_root.expanduser().resolve()
    candidate = root / release_id
    if candidate.is_symlink() or not candidate.is_dir():
        raise DeploymentGateError(f"release directory must be a real directory: {candidate}")
    resolved = candidate.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise DeploymentGateError(
            "release directory escapes the configured releases root"
        ) from error
    return resolved


def validate_release(releases_root: Path, release_id: str) -> tuple[Path, dict[str, Any]]:
    directory = release_directory(releases_root, release_id)
    manifest = _read_json(directory / "RELEASE_MANIFEST.json", "release manifest")
    _exact_fields(manifest, RELEASE_FIELDS, "release manifest")
    if _string(manifest["release_id"], "release_manifest.release_id") != release_id:
        raise DeploymentGateError("release manifest release_id does not match directory")
    commit = _string(manifest["commit"], "release_manifest.commit").lower()
    if not COMMIT_PATTERN.fullmatch(commit):
        raise DeploymentGateError("release manifest commit must be a Git SHA")
    _timestamp(manifest["created_at"], "release_manifest.created_at")
    verification = _object(manifest["verification"], "release_manifest.verification")
    if set(verification) != set(REQUIRED_VERIFICATION):
        raise DeploymentGateError(
            "release manifest verification fields do not match the supported contract"
        )
    for name, expected in REQUIRED_VERIFICATION.items():
        if verification[name] != expected:
            raise DeploymentGateError(f"release manifest verification.{name} must be {expected!r}")
    return directory, manifest


def validate_approval(
    approval_file: Path, *, environment: str, release_id: str, release_commit: str
) -> dict[str, Any]:
    if environment not in ENVIRONMENTS:
        raise DeploymentGateError("environment must be staging or production")
    approval = _read_json(approval_file, "approval evidence")
    _exact_fields(approval, APPROVAL_FIELDS, "approval evidence")
    if _string(approval["environment"], "approval.environment") != environment:
        raise DeploymentGateError("approval environment does not match requested deployment")
    if _string(approval["release_id"], "approval.release_id") != release_id:
        raise DeploymentGateError("approval release_id does not match requested deployment")
    approved_commit = _string(approval["release_commit"], "approval.release_commit").lower()
    if approved_commit != release_commit:
        raise DeploymentGateError("approval release_commit does not match reviewed release")
    _string(approval["approved_by"], "approval.approved_by")
    approved_at = _timestamp(approval["approved_at"], "approval.approved_at")
    expires_at = _timestamp(approval["expires_at"], "approval.expires_at")
    if expires_at <= approved_at:
        raise DeploymentGateError("approval.expires_at must be after approval.approved_at")
    now = datetime.now(UTC)
    if approved_at > now + MAX_FUTURE_APPROVAL_SKEW:
        raise DeploymentGateError("approval.approved_at is implausibly in the future")
    if expires_at - approved_at > MAX_APPROVAL_LIFETIME:
        raise DeploymentGateError("approval lifetime must not exceed 24 hours")
    if expires_at <= now:
        raise DeploymentGateError("approval evidence is expired")
    evidence = approval["acceptance_evidence"]
    if (
        not isinstance(evidence, list)
        or not evidence
        or any(not isinstance(item, str) or not item for item in evidence)
    ):
        raise DeploymentGateError("approval.acceptance_evidence must be a non-empty string list")
    return {
        "environment": environment,
        "release_id": release_id,
        "release_commit": release_commit,
        "approved_by": approval["approved_by"],
        "expires_at": expires_at.astimezone(UTC).isoformat(),
        "evidence_count": len(evidence),
    }


def validate_gate(
    approval_file: Path, releases_root: Path, release_id: str, environment: str
) -> dict[str, Any]:
    directory, manifest = validate_release(releases_root, release_id)
    approval = validate_approval(
        approval_file,
        environment=environment,
        release_id=release_id,
        release_commit=manifest["commit"],
    )
    return {
        "ok": True,
        "environment": environment,
        "release_directory": str(directory),
        "release_id": release_id,
        "release_commit": manifest["commit"],
        "approved_by": approval["approved_by"],
        "approval_expires_at": approval["expires_at"],
        "acceptance_evidence_count": approval["evidence_count"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approval-file", type=Path, required=True)
    parser.add_argument("--releases-root", type=Path, default=Path("/opt/no7-officer/releases"))
    parser.add_argument("--release-id", required=True)
    parser.add_argument("--environment", choices=sorted(ENVIRONMENTS), required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        print(
            json.dumps(
                validate_gate(
                    args.approval_file, args.releases_root, args.release_id, args.environment
                ),
                indent=2,
                sort_keys=True,
            )
        )
    except DeploymentGateError as error:
        print(f"deployment-gate: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
