from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_unified_work_intake, validate_unified_work_plan
from no7_api.unified_work import UnifiedWorkContractError, validate_lifecycle_transition

DIGEST = "a" * 64


def intake() -> dict:
    return {
        "schema_version": "1.0",
        "work_item_id": "uwi_legacy-42",
        "tenant_id": str(uuid4()),
        "project_id": str(uuid4()),
        "origin": "legacy_kanbo",
        "origin_ref": "kanbo-task-42",
        "source_snapshot_sha256": DIGEST,
        "intake_mode": "legacy_work",
        "review_scope": "metadata_only",
        "risk_class": "elevated",
        "state": "intake",
        "labels": ["integration", "legacy"],
        "correlation_id": str(uuid4()),
        "recorded_at": "2026-12-02T00:00:00Z",
    }


def work_plan() -> dict:
    return {
        "schema_version": "1.0",
        "plan_id": "uwp_legacy-42-v1",
        "work_item_id": "uwi_legacy-42",
        "intake_snapshot_sha256": DIGEST,
        "version": 1,
        "proposal_source": "ai_planner",
        "status": "awaiting_owner_approval",
        "risk_class": "elevated",
        "created_at": "2026-12-02T00:00:00Z",
        "approval": None,
        "required_plan_gates": [
            "owner_approval",
            "security_review",
            "implementation_evidence",
            "test_evidence",
            "qc_signoff",
            "delivery_acceptance",
        ],
        "work_packages": [
            {
                "package_id": "wp_discovery-1",
                "department": "product",
                "action": "analysis",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-42"],
                "output_refs": ["analysis-42"],
                "required_gates": [],
            },
            {
                "package_id": "wp_design-1",
                "department": "architecture",
                "action": "architecture",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_discovery-1"],
                "input_refs": ["analysis-42"],
                "output_refs": ["design-42"],
                "required_gates": ["owner_approval", "security_review"],
            },
            {
                "package_id": "wp_qa-1",
                "department": "qa",
                "action": "test_design",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_design-1"],
                "input_refs": ["design-42"],
                "output_refs": ["test-plan-42"],
                "required_gates": ["test_evidence"],
            },
        ],
    }


def test_valid_metadata_intake_and_ai_proposed_plan_validate() -> None:
    validate_unified_work_intake(intake())
    validate_unified_work_plan(work_plan())


def test_intake_rejects_source_path_and_plan_rejects_command_field() -> None:
    unsafe_intake = intake()
    unsafe_intake["origin_ref"] = "C:/private/source"
    with pytest.raises(ValidationError):
        validate_unified_work_intake(unsafe_intake)

    unsafe_plan = work_plan()
    unsafe_plan["work_packages"][0]["command"] = "deploy --production"
    with pytest.raises(ValidationError):
        validate_unified_work_plan(unsafe_plan)


def test_plan_rejects_unknown_and_cyclic_dependencies() -> None:
    unknown_dependency = work_plan()
    unknown_dependency["work_packages"][1]["depends_on"] = ["wp_missing-1"]
    with pytest.raises(UnifiedWorkContractError, match="unknown package"):
        validate_unified_work_plan(unknown_dependency)

    cyclic_plan = work_plan()
    cyclic_plan["work_packages"][0]["depends_on"] = ["wp_qa-1"]
    with pytest.raises(UnifiedWorkContractError, match="acyclic"):
        validate_unified_work_plan(cyclic_plan)


def test_only_human_owner_or_admin_can_approve_ai_plan() -> None:
    with pytest.raises(UnifiedWorkContractError, match="AI actors"):
        validate_lifecycle_transition(
            "awaiting_owner_approval",
            "approved",
            actor_kind="ai",
        )

    with pytest.raises(UnifiedWorkContractError, match="approval reference"):
        validate_lifecycle_transition(
            "awaiting_owner_approval",
            "approved",
            actor_kind="human",
            actor_role="owner",
        )

    validate_lifecycle_transition(
        "awaiting_owner_approval",
        "approved",
        actor_kind="human",
        actor_role="owner",
        approval_ref="approval-42",
    )


def test_test_qc_and_delivery_handoffs_need_evidence_and_human_acceptance() -> None:
    with pytest.raises(UnifiedWorkContractError, match="requires at least one evidence"):
        validate_lifecycle_transition(
            "in_progress",
            "ready_for_test",
            actor_kind="human",
            actor_role="developer",
        )

    validate_lifecycle_transition(
        "in_progress",
        "ready_for_test",
        actor_kind="human",
        actor_role="developer",
        evidence_refs=["build-evidence-42"],
    )
    validate_lifecycle_transition(
        "testing",
        "ready_for_qc",
        actor_kind="human",
        actor_role="reviewer",
        evidence_refs=["test-evidence-42"],
    )

    with pytest.raises(UnifiedWorkContractError, match="delivery acceptance"):
        validate_lifecycle_transition(
            "ready_for_delivery",
            "delivered",
            actor_kind="human",
            actor_role="developer",
            evidence_refs=["qc-evidence-42"],
            approval_ref="delivery-42",
        )

    validate_lifecycle_transition(
        "ready_for_delivery",
        "delivered",
        actor_kind="human",
        actor_role="owner",
        evidence_refs=["qc-evidence-42"],
        approval_ref="delivery-42",
    )


def test_approved_plan_requires_owner_or_admin_decision() -> None:
    approved_plan = deepcopy(work_plan())
    approved_plan["status"] = "approved"
    approved_plan["approval"] = {
        "approval_ref": "approval-42",
        "approver_user_id": str(uuid4()),
        "approver_role": "developer",
        "decision": "approved",
        "decided_at": "2026-12-02T00:00:00Z",
    }
    with pytest.raises(ValidationError):
        validate_unified_work_plan(approved_plan)

    approved_plan["approval"]["approver_role"] = "owner"
    validate_unified_work_plan(approved_plan)
