from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_isolated_execution_acceptance_preparation
from no7_api.isolated_execution_acceptance_preparation import (
    IsolatedExecutionAcceptancePreparationError,
    compute_isolated_execution_acceptance_preparation_sha256,
    isolated_execution_preparation_admission_state,
)

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def preparation() -> dict:
    result = {
        "schema_version": "1.0",
        "acceptance_plan_id": "uiap_legacy-42",
        "mode": "acceptance_preparation_only",
        "preparation_state": "blocked_pending_owner_and_host_evidence",
        "tenant_id": str(uuid4()),
        "no7_project_id": str(uuid4()),
        "work_item_id": "uwi_legacy-42",
        "plan_id": "uwp_legacy-42-v1",
        "work_package_id": "wp_implementation-1",
        "readiness_binding": {
            "readiness_id": "uir_legacy-42",
            "readiness_sha256": DIGEST_A,
            "expected_execution_state": "blocked_pending_host_acceptance",
            "expected_host_acceptance_state": "unverified",
        },
        "owner_pilot_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_record_slot_ref": "owner-pilot-approval-slot-42",
            "approval_scope": "one_approved_immutable_batch",
        },
        "canonical_source_plan": {
            "canonical_source_sha256": DIGEST_A,
            "source_provenance_slot_ref": "source-provenance-slot-42",
            "license_review_slot_ref": "license-review-slot-42",
            "approved_worktree_slot_ref": "approved-worktree-slot-42",
            "collection_state": "not_collected",
            "license_decision_state": "not_recorded",
            "worktree_approval_state": "not_recorded",
        },
        "host_evidence_plan": {
            "host_reference": "windows-host-candidate-42",
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "windows_host_inventory",
                    "slot_ref": "host-inventory-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "docker_desktop_state",
                    "slot_ref": "docker-state-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "wsl2_state",
                    "slot_ref": "wsl2-state-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "virtualization_state",
                    "slot_ref": "virtualization-state-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "isolation_control_test_design",
                    "slot_ref": "isolation-control-plan-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "policy_verification_plan": {
            "network_policy": "deny_by_default",
            "shell_policy": "deny_by_default",
            "secrets_policy": "deny",
            "source_mount_policy": "approved_worktree_only",
            "verification_state": "not_run",
        },
        "execution_constraints": {
            "max_parallel_workers": 1,
            "retry_limit": 0,
            "worker_start_state": "disabled",
            "source_mount_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "acceptance_plan_sha256": "0" * 64,
    }
    result["acceptance_plan_sha256"] = compute_isolated_execution_acceptance_preparation_sha256(
        result
    )
    return result


def test_valid_preparation_stays_blocked_and_cannot_admit_a_worker() -> None:
    record = preparation()
    validate_isolated_execution_acceptance_preparation(record)
    assert isolated_execution_preparation_admission_state(record) == (
        "blocked_pending_owner_and_host_evidence"
    )


def test_schema_rejects_paths_commands_and_completion_claims() -> None:
    unsafe_path = preparation()
    unsafe_path["host_evidence_plan"]["host_reference"] = "C:/private/host"
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(unsafe_path)

    unsafe_worktree_path = preparation()
    unsafe_worktree_path["canonical_source_plan"]["approved_worktree_slot_ref"] = (
        "C:/private/source"
    )
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(unsafe_worktree_path)

    unsafe_command = preparation()
    unsafe_command["host_evidence_plan"]["evidence_slots"][0]["command"] = "docker run worker"
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(unsafe_command)

    owner_approved = preparation()
    owner_approved["owner_pilot_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(owner_approved)

    evidence_collected = preparation()
    evidence_collected["host_evidence_plan"]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(evidence_collected)

    license_decided = preparation()
    license_decided["canonical_source_plan"]["license_decision_state"] = "permitted"
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(license_decided)


def test_digest_binds_readiness_slots_and_disabled_constraints() -> None:
    record = preparation()
    record["readiness_binding"]["readiness_sha256"] = DIGEST_B
    with pytest.raises(IsolatedExecutionAcceptancePreparationError, match="acceptance_plan_sha256"):
        validate_isolated_execution_acceptance_preparation(record)

    record = preparation()
    record["canonical_source_plan"]["canonical_source_sha256"] = DIGEST_B
    with pytest.raises(IsolatedExecutionAcceptancePreparationError, match="acceptance_plan_sha256"):
        validate_isolated_execution_acceptance_preparation(record)

    record = preparation()
    record["host_evidence_plan"]["evidence_slots"][1]["slot_ref"] = "other-docker-slot"
    with pytest.raises(IsolatedExecutionAcceptancePreparationError, match="acceptance_plan_sha256"):
        validate_isolated_execution_acceptance_preparation(record)

    record = preparation()
    record["execution_constraints"]["worker_start_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_isolated_execution_acceptance_preparation(record)


def test_semantics_require_canonical_owner_roles_and_host_slot_order() -> None:
    record = preparation()
    record["owner_pilot_gate"]["eligible_roles"] = ["owner", "admin"]
    record["acceptance_plan_sha256"] = compute_isolated_execution_acceptance_preparation_sha256(
        record
    )
    with pytest.raises(IsolatedExecutionAcceptancePreparationError, match="eligible_roles"):
        validate_isolated_execution_acceptance_preparation(record)

    record = preparation()
    slots = record["host_evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    record["acceptance_plan_sha256"] = compute_isolated_execution_acceptance_preparation_sha256(
        record
    )
    with pytest.raises(IsolatedExecutionAcceptancePreparationError, match="canonical order"):
        validate_isolated_execution_acceptance_preparation(record)


def test_direct_python_call_refuses_extra_nested_fields_before_returning_state() -> None:
    record = preparation()
    record["policy_verification_plan"]["network_url"] = "https://example.invalid"
    record["acceptance_plan_sha256"] = compute_isolated_execution_acceptance_preparation_sha256(
        record
    )
    with pytest.raises(IsolatedExecutionAcceptancePreparationError, match="approved contract"):
        isolated_execution_preparation_admission_state(record)


def test_canonical_digest_is_stable_for_an_equivalent_copy() -> None:
    record = preparation()
    copied_digest = compute_isolated_execution_acceptance_preparation_sha256(deepcopy(record))
    assert copied_digest == record["acceptance_plan_sha256"]
