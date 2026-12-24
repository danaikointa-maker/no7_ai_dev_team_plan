"""Fail-closed readiness validation for a future Docker Desktop + WSL2 worker pilot.

This module is intentionally not a worker runtime. It validates references and
returns a permanently blocked state only. It has no Docker, WSL, shell, source
mount, process, network, database, GitHub, release, delivery, or deployment
capability.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from no7_api.unified_work import OPAQUE_REF


class IsolatedExecutionReadinessError(ValueError):
    """A proposed isolated-worker readiness record violated a safety boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
READINESS_ID = re.compile(r"^uir_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_ITEM_ID = re.compile(r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$")
PLAN_ID = re.compile(r"^uwp_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_PACKAGE_ID = re.compile(r"^wp_[a-z0-9][a-z0-9_-]{2,61}$")
OWNER_ROLES = frozenset({"owner", "admin"})

READINESS_FIELDS = frozenset(
    {
        "schema_version",
        "readiness_id",
        "mode",
        "execution_state",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "work_package_id",
        "immutable_batch",
        "isolation",
        "constraints",
        "readiness_sha256",
    }
)
IMMUTABLE_BATCH_FIELDS = frozenset(
    {
        "batch_ref",
        "source_provenance_ref",
        "canonical_source_sha256",
        "approved_plan_sha256",
        "batch_approval",
    }
)
BATCH_APPROVAL_FIELDS = frozenset(
    {"approval_ref", "approver_user_id", "approver_role", "approved_at"}
)
ISOLATION_FIELDS = frozenset(
    {
        "provider",
        "host_attestation_ref",
        "docker_desktop_evidence_ref",
        "wsl2_evidence_ref",
        "image_sha256",
        "network_policy",
        "source_mount_policy",
        "shell_policy",
        "secrets_policy",
        "host_acceptance_state",
    }
)
CONSTRAINT_FIELDS = frozenset(
    {"max_parallel_workers", "allowed_tool_refs", "timeout_seconds", "retry_limit"}
)


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise IsolatedExecutionReadinessError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise IsolatedExecutionReadinessError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise IsolatedExecutionReadinessError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise IsolatedExecutionReadinessError(f"{field_name} must be a lowercase SHA-256 digest")
    return value


def _require_uuid(value: object, field_name: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise IsolatedExecutionReadinessError(f"{field_name} must be a UUID") from error


def _as_utc(value: object, field_name: str) -> datetime:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise IsolatedExecutionReadinessError(
                f"{field_name} must be an ISO-8601 timestamp"
            ) from error
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise IsolatedExecutionReadinessError(f"{field_name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None:
        raise IsolatedExecutionReadinessError(f"{field_name} must include a timezone")
    return parsed.astimezone(UTC)


def _timestamp(value: object, field_name: str) -> str:
    return _as_utc(value, field_name).isoformat().replace("+00:00", "Z")


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_readiness_payload(readiness: Mapping[str, Any]) -> dict[str, Any]:
    immutable_batch = readiness.get("immutable_batch")
    isolation = readiness.get("isolation")
    constraints = readiness.get("constraints")
    if not isinstance(immutable_batch, Mapping):
        raise IsolatedExecutionReadinessError("immutable_batch must be an object")
    if not isinstance(isolation, Mapping):
        raise IsolatedExecutionReadinessError("isolation must be an object")
    if not isinstance(constraints, Mapping):
        raise IsolatedExecutionReadinessError("constraints must be an object")
    approval = immutable_batch.get("batch_approval")
    if not isinstance(approval, Mapping):
        raise IsolatedExecutionReadinessError("immutable_batch.batch_approval must be an object")
    allowed_tool_refs = constraints.get("allowed_tool_refs")
    if not isinstance(allowed_tool_refs, list):
        raise IsolatedExecutionReadinessError("constraints.allowed_tool_refs must be a list")

    return {
        "constraints": {
            "allowed_tool_refs": sorted(
                _require_opaque_ref(reference, "constraints.allowed_tool_refs")
                for reference in allowed_tool_refs
            ),
            "max_parallel_workers": constraints.get("max_parallel_workers"),
            "retry_limit": constraints.get("retry_limit"),
            "timeout_seconds": constraints.get("timeout_seconds"),
        },
        "execution_state": str(readiness.get("execution_state", "")),
        "immutable_batch": {
            "approved_plan_sha256": _require_sha256(
                immutable_batch.get("approved_plan_sha256"), "immutable_batch.approved_plan_sha256"
            ),
            "batch_approval": {
                "approval_ref": _require_opaque_ref(
                    approval.get("approval_ref"), "batch_approval.approval_ref"
                ),
                "approved_at": _timestamp(
                    approval.get("approved_at"), "batch_approval.approved_at"
                ),
                "approver_role": str(approval.get("approver_role", "")),
                "approver_user_id": str(
                    _require_uuid(
                        approval.get("approver_user_id"),
                        "batch_approval.approver_user_id",
                    )
                ),
            },
            "batch_ref": _require_opaque_ref(
                immutable_batch.get("batch_ref"), "immutable_batch.batch_ref"
            ),
            "canonical_source_sha256": _require_sha256(
                immutable_batch.get("canonical_source_sha256"),
                "immutable_batch.canonical_source_sha256",
            ),
            "source_provenance_ref": _require_opaque_ref(
                immutable_batch.get("source_provenance_ref"),
                "immutable_batch.source_provenance_ref",
            ),
        },
        "isolation": {
            "docker_desktop_evidence_ref": _require_opaque_ref(
                isolation.get("docker_desktop_evidence_ref"),
                "isolation.docker_desktop_evidence_ref",
            ),
            "host_acceptance_state": str(isolation.get("host_acceptance_state", "")),
            "host_attestation_ref": _require_opaque_ref(
                isolation.get("host_attestation_ref"), "isolation.host_attestation_ref"
            ),
            "image_sha256": _require_sha256(
                isolation.get("image_sha256"), "isolation.image_sha256"
            ),
            "network_policy": str(isolation.get("network_policy", "")),
            "provider": str(isolation.get("provider", "")),
            "secrets_policy": str(isolation.get("secrets_policy", "")),
            "shell_policy": str(isolation.get("shell_policy", "")),
            "source_mount_policy": str(isolation.get("source_mount_policy", "")),
            "wsl2_evidence_ref": _require_opaque_ref(
                isolation.get("wsl2_evidence_ref"), "isolation.wsl2_evidence_ref"
            ),
        },
        "mode": str(readiness.get("mode", "")),
        "no7_project_id": str(_require_uuid(readiness.get("no7_project_id"), "no7_project_id")),
        "plan_id": str(readiness.get("plan_id", "")),
        "readiness_id": str(readiness.get("readiness_id", "")),
        "schema_version": str(readiness.get("schema_version", "")),
        "tenant_id": str(_require_uuid(readiness.get("tenant_id"), "tenant_id")),
        "work_item_id": str(readiness.get("work_item_id", "")),
        "work_package_id": str(readiness.get("work_package_id", "")),
    }


def compute_isolated_execution_readiness_sha256(readiness: Mapping[str, Any]) -> str:
    """Bind all approved metadata while intentionally excluding runtime capability."""
    return hashlib.sha256(_canonical_json(_canonical_readiness_payload(readiness))).hexdigest()


def validate_isolated_execution_readiness_semantics(readiness: Mapping[str, Any]) -> None:
    """Validate a record that is permanently blocked until a future reviewed version exists."""
    readiness = _require_exact_fields(readiness, READINESS_FIELDS, "isolated execution readiness")
    if readiness.get("schema_version") != "1.0":
        raise IsolatedExecutionReadinessError("readiness schema_version is not supported")
    if not isinstance(readiness.get("readiness_id"), str) or not READINESS_ID.fullmatch(
        readiness["readiness_id"]
    ):
        raise IsolatedExecutionReadinessError("readiness_id is invalid")
    if readiness.get("mode") != "readiness_only":
        raise IsolatedExecutionReadinessError("readiness mode must remain readiness_only")
    if readiness.get("execution_state") != "blocked_pending_host_acceptance":
        raise IsolatedExecutionReadinessError(
            "execution state must remain blocked_pending_host_acceptance"
        )
    _require_uuid(readiness.get("tenant_id"), "tenant_id")
    _require_uuid(readiness.get("no7_project_id"), "no7_project_id")
    if not isinstance(readiness.get("work_item_id"), str) or not WORK_ITEM_ID.fullmatch(
        readiness["work_item_id"]
    ):
        raise IsolatedExecutionReadinessError("work_item_id is invalid")
    if not isinstance(readiness.get("plan_id"), str) or not PLAN_ID.fullmatch(readiness["plan_id"]):
        raise IsolatedExecutionReadinessError("plan_id is invalid")
    if not isinstance(readiness.get("work_package_id"), str) or not WORK_PACKAGE_ID.fullmatch(
        readiness["work_package_id"]
    ):
        raise IsolatedExecutionReadinessError("work_package_id is invalid")

    immutable_batch = _require_exact_fields(
        readiness.get("immutable_batch"), IMMUTABLE_BATCH_FIELDS, "immutable_batch"
    )
    _require_opaque_ref(immutable_batch.get("batch_ref"), "immutable_batch.batch_ref")
    _require_opaque_ref(
        immutable_batch.get("source_provenance_ref"), "immutable_batch.source_provenance_ref"
    )
    _require_sha256(
        immutable_batch.get("canonical_source_sha256"), "immutable_batch.canonical_source_sha256"
    )
    _require_sha256(
        immutable_batch.get("approved_plan_sha256"), "immutable_batch.approved_plan_sha256"
    )
    approval = _require_exact_fields(
        immutable_batch.get("batch_approval"),
        BATCH_APPROVAL_FIELDS,
        "immutable_batch.batch_approval",
    )
    _require_opaque_ref(approval.get("approval_ref"), "batch_approval.approval_ref")
    _require_uuid(approval.get("approver_user_id"), "batch_approval.approver_user_id")
    if approval.get("approver_role") not in OWNER_ROLES:
        raise IsolatedExecutionReadinessError(
            "immutable batch approval must come from an owner or admin"
        )
    _as_utc(approval.get("approved_at"), "batch_approval.approved_at")

    isolation = _require_exact_fields(readiness.get("isolation"), ISOLATION_FIELDS, "isolation")
    if isolation.get("provider") != "docker_desktop_wsl2":
        raise IsolatedExecutionReadinessError("isolation provider must remain docker_desktop_wsl2")
    for field_name in (
        "host_attestation_ref",
        "docker_desktop_evidence_ref",
        "wsl2_evidence_ref",
    ):
        _require_opaque_ref(isolation.get(field_name), f"isolation.{field_name}")
    _require_sha256(isolation.get("image_sha256"), "isolation.image_sha256")
    expected_isolation_policy = {
        "network_policy": "deny_by_default",
        "source_mount_policy": "approved_worktree_only",
        "shell_policy": "deny_by_default",
        "secrets_policy": "deny",
        "host_acceptance_state": "unverified",
    }
    for field_name, expected_value in expected_isolation_policy.items():
        if isolation.get(field_name) != expected_value:
            raise IsolatedExecutionReadinessError(
                f"isolation.{field_name} must remain {expected_value}"
            )

    constraints = _require_exact_fields(
        readiness.get("constraints"), CONSTRAINT_FIELDS, "constraints"
    )
    if constraints.get("max_parallel_workers") != 1:
        raise IsolatedExecutionReadinessError("max_parallel_workers must remain 1")
    if constraints.get("retry_limit") != 0:
        raise IsolatedExecutionReadinessError("retry_limit must remain 0")
    timeout_seconds = constraints.get("timeout_seconds")
    if not isinstance(timeout_seconds, int) or isinstance(timeout_seconds, bool):
        raise IsolatedExecutionReadinessError("timeout_seconds must be an integer")
    if not 60 <= timeout_seconds <= 3600:
        raise IsolatedExecutionReadinessError("timeout_seconds must stay between 60 and 3600")
    allowed_tool_refs = constraints.get("allowed_tool_refs")
    if not isinstance(allowed_tool_refs, list) or not 1 <= len(allowed_tool_refs) <= 8:
        raise IsolatedExecutionReadinessError(
            "allowed_tool_refs must contain 1 to 8 approved references"
        )
    if len(allowed_tool_refs) != len(set(allowed_tool_refs)):
        raise IsolatedExecutionReadinessError("allowed_tool_refs must be unique")
    for tool_ref in allowed_tool_refs:
        _require_opaque_ref(tool_ref, "constraints.allowed_tool_refs")

    actual_digest = _require_sha256(readiness.get("readiness_sha256"), "readiness_sha256")
    expected_digest = compute_isolated_execution_readiness_sha256(readiness)
    if actual_digest != expected_digest:
        raise IsolatedExecutionReadinessError("readiness_sha256 does not match canonical readiness")


def isolated_execution_admission_state(readiness: Mapping[str, Any]) -> str:
    """Return the only possible state; this module never starts a worker."""
    validate_isolated_execution_readiness_semantics(readiness)
    return "blocked_pending_host_acceptance"
