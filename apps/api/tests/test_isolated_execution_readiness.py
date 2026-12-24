from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_isolated_execution_readiness
from no7_api.isolated_execution_readiness import (
    IsolatedExecutionReadinessError,
    compute_isolated_execution_readiness_sha256,
    isolated_execution_admission_state,
)

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def readiness() -> dict:
    result = {
        "schema_version": "1.0",
        "readiness_id": "uir_legacy-42",
        "mode": "readiness_only",
        "execution_state": "blocked_pending_host_acceptance",
        "tenant_id": str(uuid4()),
        "no7_project_id": str(uuid4()),
        "work_item_id": "uwi_legacy-42",
        "plan_id": "uwp_legacy-42-v1",
        "work_package_id": "wp_implementation-1",
        "immutable_batch": {
            "batch_ref": "batch-legacy-42-v1",
            "source_provenance_ref": "provenance-canonical-42",
            "canonical_source_sha256": DIGEST_A,
            "approved_plan_sha256": DIGEST_B,
            "batch_approval": {
                "approval_ref": "approval-batch-42",
                "approver_user_id": str(uuid4()),
                "approver_role": "owner",
                "approved_at": "2026-12-02T02:00:00Z",
            },
        },
        "isolation": {
            "provider": "docker_desktop_wsl2",
            "host_attestation_ref": "host-attestation-42",
            "docker_desktop_evidence_ref": "docker-evidence-42",
            "wsl2_evidence_ref": "wsl2-evidence-42",
            "image_sha256": DIGEST_A,
            "network_policy": "deny_by_default",
            "source_mount_policy": "approved_worktree_only",
            "shell_policy": "deny_by_default",
            "secrets_policy": "deny",
            "host_acceptance_state": "unverified",
        },
        "constraints": {
            "max_parallel_workers": 1,
            "allowed_tool_refs": ["tool-read-source", "tool-run-approved-test"],
            "timeout_seconds": 900,
            "retry_limit": 0,
        },
        "readiness_sha256": "0" * 64,
    }
    result["readiness_sha256"] = compute_isolated_execution_readiness_sha256(result)
    return result


def test_valid_readiness_record_stays_blocked_and_cannot_start_a_worker() -> None:
    record = readiness()
    validate_isolated_execution_readiness(record)
    assert isolated_execution_admission_state(record) == "blocked_pending_host_acceptance"


def test_schema_rejects_shell_source_path_and_command_fields() -> None:
    unsafe_path = readiness()
    unsafe_path["immutable_batch"]["source_path"] = "C:/private/source"
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(unsafe_path)

    unsafe_command = readiness()
    unsafe_command["command"] = "docker run --privileged"
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(unsafe_command)


def test_digest_binds_immutable_batch_and_policy_references() -> None:
    record = readiness()
    record["immutable_batch"]["canonical_source_sha256"] = DIGEST_B
    with pytest.raises(IsolatedExecutionReadinessError, match="readiness_sha256"):
        validate_isolated_execution_readiness(record)

    record = readiness()
    record["constraints"]["allowed_tool_refs"] = ["tool-other"]
    with pytest.raises(IsolatedExecutionReadinessError, match="readiness_sha256"):
        validate_isolated_execution_readiness(record)


def test_schema_cannot_loosen_isolation_or_mark_host_accepted() -> None:
    record = readiness()
    record["isolation"]["shell_policy"] = "allow"
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(record)

    record = readiness()
    record["isolation"]["host_acceptance_state"] = "verified"
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(record)

    record = readiness()
    record["constraints"]["max_parallel_workers"] = 2
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(record)


def test_owner_or_admin_approval_and_bounded_constraints_are_required() -> None:
    record = readiness()
    record["immutable_batch"]["batch_approval"]["approver_role"] = "developer"
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(record)

    record = readiness()
    record["constraints"]["timeout_seconds"] = 7200
    with pytest.raises(ValidationError):
        validate_isolated_execution_readiness(record)


def test_direct_python_call_refuses_extra_nested_fields_before_returning_state() -> None:
    record = readiness()
    record["isolation"]["network_url"] = "https://example.invalid"
    record["readiness_sha256"] = compute_isolated_execution_readiness_sha256(record)
    with pytest.raises(IsolatedExecutionReadinessError, match="approved contract"):
        isolated_execution_admission_state(record)


def test_canonical_readiness_digest_is_stable_for_an_equivalent_copy() -> None:
    record = readiness()
    copied_digest = compute_isolated_execution_readiness_sha256(deepcopy(record))
    assert copied_digest == record["readiness_sha256"]
