"""Blocked-only preparation validation for a future isolated worker host acceptance.

This module creates no host evidence and does not operate Docker Desktop, WSL2,
a shell, a worker, a source mount, network, GitHub, release, deployment,
notification, or delivery service. It validates only a bounded plan for an
Owner/Admin operator to collect acceptance evidence outside this process.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from no7_api.unified_work import OPAQUE_REF


class IsolatedExecutionAcceptancePreparationError(ValueError):
    """An isolated-execution acceptance preparation record violated a safety boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
ACCEPTANCE_PLAN_ID = re.compile(r"^uiap_[a-z0-9][a-z0-9_-]{2,61}$")
READINESS_ID = re.compile(r"^uir_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_ITEM_ID = re.compile(r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$")
PLAN_ID = re.compile(r"^uwp_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_PACKAGE_ID = re.compile(r"^wp_[a-z0-9][a-z0-9_-]{2,61}$")

PREPARATION_FIELDS = frozenset(
    {
        "schema_version",
        "acceptance_plan_id",
        "mode",
        "preparation_state",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "work_package_id",
        "readiness_binding",
        "owner_pilot_gate",
        "canonical_source_plan",
        "host_evidence_plan",
        "policy_verification_plan",
        "execution_constraints",
        "acceptance_plan_sha256",
    }
)
READINESS_BINDING_FIELDS = frozenset(
    {
        "readiness_id",
        "readiness_sha256",
        "expected_execution_state",
        "expected_host_acceptance_state",
    }
)
OWNER_PILOT_GATE_FIELDS = frozenset(
    {
        "approval_state",
        "eligible_roles",
        "approval_record_slot_ref",
        "approval_scope",
    }
)
CANONICAL_SOURCE_PLAN_FIELDS = frozenset(
    {
        "canonical_source_sha256",
        "source_provenance_slot_ref",
        "license_review_slot_ref",
        "approved_worktree_slot_ref",
        "collection_state",
        "license_decision_state",
        "worktree_approval_state",
    }
)
HOST_EVIDENCE_PLAN_FIELDS = frozenset({"host_reference", "collection_state", "evidence_slots"})
HOST_EVIDENCE_SLOT_FIELDS = frozenset(
    {"slot_id", "slot_ref", "collection_mode", "collection_state"}
)
POLICY_VERIFICATION_FIELDS = frozenset(
    {
        "network_policy",
        "shell_policy",
        "secrets_policy",
        "source_mount_policy",
        "verification_state",
    }
)
EXECUTION_CONSTRAINT_FIELDS = frozenset(
    {
        "max_parallel_workers",
        "retry_limit",
        "worker_start_state",
        "source_mount_state",
        "external_dispatch_state",
    }
)

HOST_EVIDENCE_SLOT_ORDER = (
    "windows_host_inventory",
    "docker_desktop_state",
    "wsl2_state",
    "virtualization_state",
    "isolation_control_test_design",
)
HOST_EVIDENCE_SLOT_MODES = {
    "windows_host_inventory": "owner_manual_read_only",
    "docker_desktop_state": "owner_manual_read_only",
    "wsl2_state": "owner_manual_read_only",
    "virtualization_state": "owner_manual_read_only",
    "isolation_control_test_design": "owner_manual_policy_review",
}
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise IsolatedExecutionAcceptancePreparationError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise IsolatedExecutionAcceptancePreparationError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise IsolatedExecutionAcceptancePreparationError(
            f"{field_name} must be a bounded opaque reference"
        )
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise IsolatedExecutionAcceptancePreparationError(
            f"{field_name} must be a lowercase SHA-256 digest"
        )
    return value


def _require_uuid(value: object, field_name: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise IsolatedExecutionAcceptancePreparationError(f"{field_name} must be a UUID") from error


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_preparation_payload(preparation: Mapping[str, Any]) -> dict[str, Any]:
    readiness = preparation.get("readiness_binding")
    owner_gate = preparation.get("owner_pilot_gate")
    source_plan = preparation.get("canonical_source_plan")
    host_plan = preparation.get("host_evidence_plan")
    policy = preparation.get("policy_verification_plan")
    constraints = preparation.get("execution_constraints")
    if not isinstance(readiness, Mapping):
        raise IsolatedExecutionAcceptancePreparationError("readiness_binding must be an object")
    if not isinstance(owner_gate, Mapping):
        raise IsolatedExecutionAcceptancePreparationError("owner_pilot_gate must be an object")
    if not isinstance(source_plan, Mapping):
        raise IsolatedExecutionAcceptancePreparationError("canonical_source_plan must be an object")
    if not isinstance(host_plan, Mapping):
        raise IsolatedExecutionAcceptancePreparationError("host_evidence_plan must be an object")
    if not isinstance(policy, Mapping):
        raise IsolatedExecutionAcceptancePreparationError(
            "policy_verification_plan must be an object"
        )
    if not isinstance(constraints, Mapping):
        raise IsolatedExecutionAcceptancePreparationError("execution_constraints must be an object")
    evidence_slots = host_plan.get("evidence_slots")
    if not isinstance(evidence_slots, Sequence) or isinstance(evidence_slots, (str, bytes)):
        raise IsolatedExecutionAcceptancePreparationError(
            "host_evidence_plan.evidence_slots must be a list"
        )

    canonical_slots: list[dict[str, str]] = []
    for slot in evidence_slots:
        if not isinstance(slot, Mapping):
            raise IsolatedExecutionAcceptancePreparationError(
                "host_evidence_plan.evidence_slots must contain objects"
            )
        canonical_slots.append(
            {
                "collection_mode": str(slot.get("collection_mode", "")),
                "collection_state": str(slot.get("collection_state", "")),
                "slot_id": str(slot.get("slot_id", "")),
                "slot_ref": _require_opaque_ref(
                    slot.get("slot_ref"), "host evidence slot.slot_ref"
                ),
            }
        )

    eligible_roles = owner_gate.get("eligible_roles")
    if not isinstance(eligible_roles, Sequence) or isinstance(eligible_roles, (str, bytes)):
        raise IsolatedExecutionAcceptancePreparationError(
            "owner_pilot_gate.eligible_roles must be a list"
        )

    return {
        "acceptance_plan_id": str(preparation.get("acceptance_plan_id", "")),
        "canonical_source_plan": {
            "approved_worktree_slot_ref": _require_opaque_ref(
                source_plan.get("approved_worktree_slot_ref"),
                "canonical_source_plan.approved_worktree_slot_ref",
            ),
            "canonical_source_sha256": _require_sha256(
                source_plan.get("canonical_source_sha256"),
                "canonical_source_plan.canonical_source_sha256",
            ),
            "collection_state": str(source_plan.get("collection_state", "")),
            "license_decision_state": str(source_plan.get("license_decision_state", "")),
            "license_review_slot_ref": _require_opaque_ref(
                source_plan.get("license_review_slot_ref"),
                "canonical_source_plan.license_review_slot_ref",
            ),
            "source_provenance_slot_ref": _require_opaque_ref(
                source_plan.get("source_provenance_slot_ref"),
                "canonical_source_plan.source_provenance_slot_ref",
            ),
            "worktree_approval_state": str(source_plan.get("worktree_approval_state", "")),
        },
        "execution_constraints": {
            "external_dispatch_state": str(constraints.get("external_dispatch_state", "")),
            "max_parallel_workers": constraints.get("max_parallel_workers"),
            "retry_limit": constraints.get("retry_limit"),
            "source_mount_state": str(constraints.get("source_mount_state", "")),
            "worker_start_state": str(constraints.get("worker_start_state", "")),
        },
        "host_evidence_plan": {
            "collection_state": str(host_plan.get("collection_state", "")),
            "evidence_slots": canonical_slots,
            "host_reference": _require_opaque_ref(
                host_plan.get("host_reference"), "host_evidence_plan.host_reference"
            ),
        },
        "mode": str(preparation.get("mode", "")),
        "no7_project_id": str(_require_uuid(preparation.get("no7_project_id"), "no7_project_id")),
        "owner_pilot_gate": {
            "approval_record_slot_ref": _require_opaque_ref(
                owner_gate.get("approval_record_slot_ref"),
                "owner_pilot_gate.approval_record_slot_ref",
            ),
            "approval_scope": str(owner_gate.get("approval_scope", "")),
            "approval_state": str(owner_gate.get("approval_state", "")),
            "eligible_roles": sorted(str(role) for role in eligible_roles),
        },
        "plan_id": str(preparation.get("plan_id", "")),
        "policy_verification_plan": {
            "network_policy": str(policy.get("network_policy", "")),
            "secrets_policy": str(policy.get("secrets_policy", "")),
            "shell_policy": str(policy.get("shell_policy", "")),
            "source_mount_policy": str(policy.get("source_mount_policy", "")),
            "verification_state": str(policy.get("verification_state", "")),
        },
        "preparation_state": str(preparation.get("preparation_state", "")),
        "readiness_binding": {
            "expected_execution_state": str(readiness.get("expected_execution_state", "")),
            "expected_host_acceptance_state": str(
                readiness.get("expected_host_acceptance_state", "")
            ),
            "readiness_id": str(readiness.get("readiness_id", "")),
            "readiness_sha256": _require_sha256(
                readiness.get("readiness_sha256"), "readiness_binding.readiness_sha256"
            ),
        },
        "schema_version": str(preparation.get("schema_version", "")),
        "tenant_id": str(_require_uuid(preparation.get("tenant_id"), "tenant_id")),
        "work_item_id": str(preparation.get("work_item_id", "")),
        "work_package_id": str(preparation.get("work_package_id", "")),
    }


def compute_isolated_execution_acceptance_preparation_sha256(
    preparation: Mapping[str, Any],
) -> str:
    """Bind all planned acceptance slots without creating a host acceptance result."""
    return hashlib.sha256(_canonical_json(_canonical_preparation_payload(preparation))).hexdigest()


def validate_isolated_execution_acceptance_preparation_semantics(
    preparation: Mapping[str, Any],
) -> None:
    """Validate the plan while keeping all owner and host evidence unobserved."""
    preparation = _require_exact_fields(preparation, PREPARATION_FIELDS, "acceptance preparation")
    if preparation.get("schema_version") != "1.0":
        raise IsolatedExecutionAcceptancePreparationError(
            "acceptance preparation schema_version is not supported"
        )
    acceptance_plan_id = preparation.get("acceptance_plan_id")
    if not isinstance(acceptance_plan_id, str) or not ACCEPTANCE_PLAN_ID.fullmatch(
        acceptance_plan_id
    ):
        raise IsolatedExecutionAcceptancePreparationError("acceptance_plan_id is invalid")
    if preparation.get("mode") != "acceptance_preparation_only":
        raise IsolatedExecutionAcceptancePreparationError(
            "acceptance preparation mode must remain acceptance_preparation_only"
        )
    if preparation.get("preparation_state") != "blocked_pending_owner_and_host_evidence":
        raise IsolatedExecutionAcceptancePreparationError(
            "preparation state must remain blocked_pending_owner_and_host_evidence"
        )
    _require_uuid(preparation.get("tenant_id"), "tenant_id")
    _require_uuid(preparation.get("no7_project_id"), "no7_project_id")
    if not isinstance(preparation.get("work_item_id"), str) or not WORK_ITEM_ID.fullmatch(
        preparation["work_item_id"]
    ):
        raise IsolatedExecutionAcceptancePreparationError("work_item_id is invalid")
    plan_id = preparation.get("plan_id")
    if not isinstance(plan_id, str) or not PLAN_ID.fullmatch(plan_id):
        raise IsolatedExecutionAcceptancePreparationError("plan_id is invalid")
    if not isinstance(preparation.get("work_package_id"), str) or not WORK_PACKAGE_ID.fullmatch(
        preparation["work_package_id"]
    ):
        raise IsolatedExecutionAcceptancePreparationError("work_package_id is invalid")

    readiness = _require_exact_fields(
        preparation.get("readiness_binding"), READINESS_BINDING_FIELDS, "readiness_binding"
    )
    readiness_id = readiness.get("readiness_id")
    if not isinstance(readiness_id, str) or not READINESS_ID.fullmatch(readiness_id):
        raise IsolatedExecutionAcceptancePreparationError(
            "readiness_binding.readiness_id is invalid"
        )
    _require_sha256(readiness.get("readiness_sha256"), "readiness_binding.readiness_sha256")
    if readiness.get("expected_execution_state") != "blocked_pending_host_acceptance":
        raise IsolatedExecutionAcceptancePreparationError(
            "readiness binding must remain blocked_pending_host_acceptance"
        )
    if readiness.get("expected_host_acceptance_state") != "unverified":
        raise IsolatedExecutionAcceptancePreparationError(
            "readiness binding must keep host acceptance unverified"
        )

    owner_gate = _require_exact_fields(
        preparation.get("owner_pilot_gate"), OWNER_PILOT_GATE_FIELDS, "owner_pilot_gate"
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise IsolatedExecutionAcceptancePreparationError(
            "owner pilot approval must remain not_recorded in preparation"
        )
    roles = owner_gate.get("eligible_roles")
    if not isinstance(roles, list) or roles != list(ELIGIBLE_APPROVER_ROLES):
        raise IsolatedExecutionAcceptancePreparationError(
            "owner_pilot_gate.eligible_roles must be the sorted owner/admin eligibility set"
        )
    _require_opaque_ref(
        owner_gate.get("approval_record_slot_ref"), "owner_pilot_gate.approval_record_slot_ref"
    )
    if owner_gate.get("approval_scope") != "one_approved_immutable_batch":
        raise IsolatedExecutionAcceptancePreparationError(
            "owner pilot approval scope must remain one_approved_immutable_batch"
        )

    source_plan = _require_exact_fields(
        preparation.get("canonical_source_plan"),
        CANONICAL_SOURCE_PLAN_FIELDS,
        "canonical_source_plan",
    )
    _require_sha256(
        source_plan.get("canonical_source_sha256"),
        "canonical_source_plan.canonical_source_sha256",
    )
    for field_name in (
        "source_provenance_slot_ref",
        "license_review_slot_ref",
        "approved_worktree_slot_ref",
    ):
        _require_opaque_ref(source_plan.get(field_name), f"canonical_source_plan.{field_name}")
    if source_plan.get("collection_state") != "not_collected":
        raise IsolatedExecutionAcceptancePreparationError(
            "canonical source evidence must remain not_collected in preparation"
        )
    if source_plan.get("license_decision_state") != "not_recorded":
        raise IsolatedExecutionAcceptancePreparationError(
            "canonical source license decision must remain not_recorded in preparation"
        )
    if source_plan.get("worktree_approval_state") != "not_recorded":
        raise IsolatedExecutionAcceptancePreparationError(
            "approved worktree state must remain not_recorded in preparation"
        )

    host_plan = _require_exact_fields(
        preparation.get("host_evidence_plan"), HOST_EVIDENCE_PLAN_FIELDS, "host_evidence_plan"
    )
    _require_opaque_ref(host_plan.get("host_reference"), "host_evidence_plan.host_reference")
    if host_plan.get("collection_state") != "not_collected":
        raise IsolatedExecutionAcceptancePreparationError(
            "host evidence collection must remain not_collected in preparation"
        )
    slots = host_plan.get("evidence_slots")
    if not isinstance(slots, list) or len(slots) != len(HOST_EVIDENCE_SLOT_ORDER):
        raise IsolatedExecutionAcceptancePreparationError(
            "host evidence plan must contain every required slot"
        )
    slot_ids: list[str] = []
    for slot in slots:
        checked_slot = _require_exact_fields(slot, HOST_EVIDENCE_SLOT_FIELDS, "host evidence slot")
        slot_id = checked_slot.get("slot_id")
        if not isinstance(slot_id, str):
            raise IsolatedExecutionAcceptancePreparationError("host evidence slot id is invalid")
        slot_ids.append(slot_id)
        _require_opaque_ref(checked_slot.get("slot_ref"), "host evidence slot.slot_ref")
        if checked_slot.get("collection_state") != "not_collected":
            raise IsolatedExecutionAcceptancePreparationError(
                "host evidence slots must remain not_collected in preparation"
            )
        if checked_slot.get("collection_mode") != HOST_EVIDENCE_SLOT_MODES.get(slot_id):
            raise IsolatedExecutionAcceptancePreparationError(
                "host evidence slot has an unexpected collection mode"
            )
    if tuple(slot_ids) != HOST_EVIDENCE_SLOT_ORDER:
        raise IsolatedExecutionAcceptancePreparationError(
            "host evidence slots must be complete, unique, and in canonical order"
        )

    policy = _require_exact_fields(
        preparation.get("policy_verification_plan"),
        POLICY_VERIFICATION_FIELDS,
        "policy_verification_plan",
    )
    expected_policy = {
        "network_policy": "deny_by_default",
        "shell_policy": "deny_by_default",
        "secrets_policy": "deny",
        "source_mount_policy": "approved_worktree_only",
        "verification_state": "not_run",
    }
    for field_name, expected_value in expected_policy.items():
        if policy.get(field_name) != expected_value:
            raise IsolatedExecutionAcceptancePreparationError(
                f"policy_verification_plan.{field_name} must remain {expected_value}"
            )

    constraints = _require_exact_fields(
        preparation.get("execution_constraints"),
        EXECUTION_CONSTRAINT_FIELDS,
        "execution_constraints",
    )
    if constraints.get("max_parallel_workers") != 1:
        raise IsolatedExecutionAcceptancePreparationError(
            "max_parallel_workers must remain 1 in preparation"
        )
    if constraints.get("retry_limit") != 0:
        raise IsolatedExecutionAcceptancePreparationError(
            "retry_limit must remain 0 in preparation"
        )
    for field_name in ("worker_start_state", "source_mount_state", "external_dispatch_state"):
        if constraints.get(field_name) != "disabled":
            raise IsolatedExecutionAcceptancePreparationError(
                f"execution_constraints.{field_name} must remain disabled"
            )

    actual_digest = _require_sha256(
        preparation.get("acceptance_plan_sha256"), "acceptance_plan_sha256"
    )
    expected_digest = compute_isolated_execution_acceptance_preparation_sha256(preparation)
    if actual_digest != expected_digest:
        raise IsolatedExecutionAcceptancePreparationError(
            "acceptance_plan_sha256 does not match canonical preparation"
        )


def isolated_execution_preparation_admission_state(preparation: Mapping[str, Any]) -> str:
    """Return the only permitted state; this helper cannot collect evidence or start a worker."""
    validate_isolated_execution_acceptance_preparation_semantics(preparation)
    return "blocked_pending_owner_and_host_evidence"
