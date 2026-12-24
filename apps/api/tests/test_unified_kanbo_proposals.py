from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_unified_work_kanbo_proposal
from no7_api.unified_kanbo_proposals import (
    UnifiedKanboProposalError,
    compute_kanbo_command_proposal_sha256,
    kanbo_adapter_execution_state,
)

DIGEST = "a" * 64


def proposal() -> dict:
    result = {
        "schema_version": "1.0",
        "command_id": "ukcp_legacy-42",
        "mode": "proposal_only",
        "target_system": "kanbo",
        "operation": "create_task",
        "tenant_id": str(uuid4()),
        "no7_project_id": str(uuid4()),
        "work_item_id": "uwi_legacy-42",
        "plan_id": "uwp_legacy-42-v1",
        "work_package_id": "wp_design-1",
        "plan_snapshot_sha256": DIGEST,
        "task_brief_ref": "brief-legacy-42",
        "acceptance_ref": "acceptance-legacy-42",
        "kanbo_destination": {
            "workspace_ref": "kanbo-workspace-1",
            "project_ref": "kanbo-project-42",
            "selected_by_user_id": str(uuid4()),
            "selector_role": "owner",
            "selected_at": "2026-12-02T01:00:00Z",
        },
        "idempotency_key": str(uuid4()),
        "proposed_by": {"actor_kind": "ai", "actor_ref": "ai-planner-v1"},
        "approval": {
            "approval_ref": "approval-legacy-42",
            "approver_user_id": str(uuid4()),
            "approver_role": "owner",
            "decision": "approved",
            "decided_at": "2026-12-02T01:01:00Z",
        },
        "proposed_at": "2026-12-02T00:59:00Z",
        "adapter_state": "disabled",
        "proposal_sha256": "0" * 64,
    }
    result["proposal_sha256"] = compute_kanbo_command_proposal_sha256(result)
    return result


def test_ai_proposal_needs_explicit_owner_selected_destination_and_approval() -> None:
    command_proposal = proposal()
    validate_unified_work_kanbo_proposal(command_proposal)
    assert kanbo_adapter_execution_state(command_proposal) == "disabled"


def test_schema_rejects_raw_task_content_source_paths_and_unknown_fields() -> None:
    unsafe_path = proposal()
    unsafe_path["task_brief_ref"] = "C:/private/source"
    with pytest.raises(ValidationError):
        validate_unified_work_kanbo_proposal(unsafe_path)

    unsafe_content = proposal()
    unsafe_content["task_title"] = "Deploy production now"
    with pytest.raises(ValidationError):
        validate_unified_work_kanbo_proposal(unsafe_content)


def test_proposal_digest_binds_destination_and_plan() -> None:
    command_proposal = proposal()
    command_proposal["kanbo_destination"]["project_ref"] = "kanbo-project-other"
    with pytest.raises(UnifiedKanboProposalError, match="proposal_sha256"):
        validate_unified_work_kanbo_proposal(command_proposal)

    command_proposal = proposal()
    command_proposal["plan_snapshot_sha256"] = "b" * 64
    with pytest.raises(UnifiedKanboProposalError, match="proposal_sha256"):
        validate_unified_work_kanbo_proposal(command_proposal)


def test_destination_and_approval_must_be_owner_or_admin_and_time_ordered() -> None:
    command_proposal = proposal()
    command_proposal["kanbo_destination"]["selector_role"] = "developer"
    with pytest.raises(ValidationError):
        validate_unified_work_kanbo_proposal(command_proposal)

    command_proposal = proposal()
    command_proposal["kanbo_destination"]["selected_at"] = "2026-12-02T00:57:00Z"
    command_proposal["approval"]["decided_at"] = "2026-12-02T00:58:00Z"
    command_proposal["proposal_sha256"] = compute_kanbo_command_proposal_sha256(command_proposal)
    with pytest.raises(UnifiedKanboProposalError, match="approved before"):
        validate_unified_work_kanbo_proposal(command_proposal)

    command_proposal = proposal()
    command_proposal["kanbo_destination"]["selected_at"] = "2026-12-02T01:02:00Z"
    command_proposal["proposal_sha256"] = compute_kanbo_command_proposal_sha256(command_proposal)
    with pytest.raises(UnifiedKanboProposalError, match="selected before approval"):
        validate_unified_work_kanbo_proposal(command_proposal)


def test_adapter_and_operation_cannot_be_enabled_or_generalized() -> None:
    command_proposal = proposal()
    command_proposal["adapter_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_unified_work_kanbo_proposal(command_proposal)

    command_proposal = proposal()
    command_proposal["operation"] = "delete_task"
    with pytest.raises(ValidationError):
        validate_unified_work_kanbo_proposal(command_proposal)


def test_direct_python_call_rejects_extra_field_before_any_adapter_state_is_read() -> None:
    unsafe = proposal()
    unsafe["kanbo_destination"]["url"] = "https://example.invalid"
    unsafe["proposal_sha256"] = compute_kanbo_command_proposal_sha256(unsafe)
    with pytest.raises(UnifiedKanboProposalError, match="approved contract"):
        kanbo_adapter_execution_state(unsafe)


def test_canonical_digest_is_stable_for_equivalent_proposal_copy() -> None:
    command_proposal = proposal()
    equivalent = deepcopy(command_proposal)
    assert compute_kanbo_command_proposal_sha256(equivalent) == command_proposal["proposal_sha256"]
