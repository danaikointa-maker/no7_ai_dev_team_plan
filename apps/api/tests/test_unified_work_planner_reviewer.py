"""Pure U16 planner/reviewer reports stay deterministic and metadata-only."""

from __future__ import annotations

import json
from copy import deepcopy

import pytest
from no7_api.unified_work_planner_reviewer import (
    PLANNER_REVIEW_ADAPTER_STATE,
    PLANNER_REVIEW_STATE,
    UnifiedWorkPlannerReviewerDigestMismatch,
    UnifiedWorkPlannerReviewerError,
    read_only_planner_reviewer_report,
)
from no7_api.unified_work_topology import unified_work_plan_topology

DIGEST = "a" * 64


def plan() -> dict:
    return {
        "schema_version": "1.0",
        "plan_id": "uwp_review-42-v1",
        "work_item_id": "uwi_review-42",
        "intake_snapshot_sha256": DIGEST,
        "version": 1,
        "proposal_source": "ai_planner",
        "status": "approved",
        "risk_class": "elevated",
        "created_at": "2026-12-02T00:00:00Z",
        "approval": {
            "approval_ref": "owner-approval-review-42",
            "approver_user_id": "00000000-0000-4000-8000-000000000042",
            "approver_role": "owner",
            "decision": "approved",
            "decided_at": "2026-12-02T00:05:00Z",
        },
        "required_plan_gates": ["owner_approval", "security_review"],
        "work_packages": [
            {
                "package_id": "wp_review-qa",
                "department": "qa",
                "action": "test_design",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_review-design"],
                "input_refs": ["design-review-42"],
                "output_refs": ["test-plan-review-42"],
                "required_gates": ["test_evidence"],
            },
            {
                "package_id": "wp_review-design",
                "department": "architecture",
                "action": "architecture",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_review-discovery"],
                "input_refs": ["analysis-review-42"],
                "output_refs": ["design-review-42"],
                "required_gates": ["owner_approval", "security_review"],
            },
            {
                "package_id": "wp_review-discovery",
                "department": "product",
                "action": "analysis",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-review-42"],
                "output_refs": ["analysis-review-42"],
                "required_gates": [],
            },
        ],
    }


def plan_digest(document: dict) -> str:
    return unified_work_plan_topology(document)["plan_sha256"]


def assert_report_is_read_only(report: dict) -> None:
    assert report["review_state"] == PLANNER_REVIEW_STATE
    assert report["planner_reviewer_adapter_state"] == PLANNER_REVIEW_ADAPTER_STATE
    assert report["input_record_state"] == "persisted_plan_metadata_only"
    assert report["plan_validation_state"] == "validated"
    assert report["planner_proposal_state"] == "not_generated"
    assert report["review_decision_state"] == "not_generated"
    assert report["plan_persistence_state"] == "unchanged"
    assert report["lifecycle_transition_state"] == "not_applied"
    assert report["runtime_authorization_state"] == "not_authorized"
    assert report["queue_admission_state"] == "not_admitted"
    assert report["queue_state"] == "not_created"
    assert report["worker_assignment_state"] == "not_created"
    assert report["worker_runtime_state"] == "disabled"
    assert report["execution_state"] == "disabled"
    assert report["model_invocation_state"] == "disabled"
    assert report["shell_execution_state"] == "disabled"
    assert report["test_execution_state"] == "disabled"
    assert report["source_access_state"] == "not_granted"
    assert report["quota_reservation_state"] == "not_reserved"
    assert report["budget_allocation_state"] == "not_allocated"
    assert report["external_dispatch_state"] == "disabled"


def test_planner_reviewer_report_is_deterministic_safe_and_not_applied() -> None:
    document = plan()
    original = deepcopy(document)
    digest = plan_digest(document)

    first = read_only_planner_reviewer_report(document, persisted_document_sha256=digest)
    second = read_only_planner_reviewer_report(deepcopy(document), persisted_document_sha256=digest)

    assert first == second
    assert document == original
    assert set(first) == {
        "review_version",
        "review_state",
        "planner_reviewer_adapter_state",
        "input_record_state",
        "plan_id",
        "work_item_id",
        "plan_document_sha256",
        "plan_status",
        "risk_class",
        "package_count",
        "declared_plan_gates",
        "dependency_layers",
        "package_reviews",
        "plan_validation_state",
        "planner_proposal_state",
        "review_decision_state",
        "plan_persistence_state",
        "lifecycle_transition_state",
        "runtime_authorization_state",
        "queue_admission_state",
        "queue_state",
        "worker_assignment_state",
        "worker_runtime_state",
        "execution_state",
        "model_invocation_state",
        "shell_execution_state",
        "test_execution_state",
        "source_access_state",
        "quota_reservation_state",
        "budget_allocation_state",
        "external_dispatch_state",
    }
    assert first["plan_id"] == "uwp_review-42-v1"
    assert first["work_item_id"] == "uwi_review-42"
    assert first["plan_document_sha256"] == digest
    assert first["plan_status"] == "approved"
    assert first["risk_class"] == "elevated"
    assert first["package_count"] == 3
    assert first["declared_plan_gates"] == ["owner_approval", "security_review"]
    assert first["dependency_layers"] == [
        {"layer": 0, "package_ids": ["wp_review-discovery"]},
        {"layer": 1, "package_ids": ["wp_review-design"]},
        {"layer": 2, "package_ids": ["wp_review-qa"]},
    ]
    assert first["package_reviews"] == [
        {
            "package_id": "wp_review-design",
            "department": "architecture",
            "action": "architecture",
            "dependency_count": 1,
            "declared_required_gates": ["owner_approval", "security_review"],
            "execution_mode": "proposal_only",
            "package_review_state": "metadata_checked_not_executed",
        },
        {
            "package_id": "wp_review-discovery",
            "department": "product",
            "action": "analysis",
            "dependency_count": 0,
            "declared_required_gates": [],
            "execution_mode": "proposal_only",
            "package_review_state": "metadata_checked_not_executed",
        },
        {
            "package_id": "wp_review-qa",
            "department": "qa",
            "action": "test_design",
            "dependency_count": 1,
            "declared_required_gates": ["test_evidence"],
            "execution_mode": "proposal_only",
            "package_review_state": "metadata_checked_not_executed",
        },
    ]
    assert_report_is_read_only(first)

    serialized = json.dumps(first).lower()
    for forbidden in (
        "input_refs",
        "output_refs",
        "brief-review-42",
        "owner-approval-review-42",
        "approver_user_id",
        "00000000-0000-4000-8000-000000000042",
    ):
        assert forbidden not in serialized


def test_planner_reviewer_refuses_invalid_or_tampered_persisted_metadata() -> None:
    document = plan()
    digest = plan_digest(document)

    with pytest.raises(UnifiedWorkPlannerReviewerDigestMismatch, match="digest"):
        read_only_planner_reviewer_report(document, persisted_document_sha256="b" * 64)
    with pytest.raises(UnifiedWorkPlannerReviewerError, match="digest is invalid"):
        read_only_planner_reviewer_report(document, persisted_document_sha256="not-a-digest")

    unsafe_execution_mode = plan()
    unsafe_execution_mode["work_packages"][0]["execution_mode"] = "execute_now"
    with pytest.raises(UnifiedWorkPlannerReviewerError, match="contract-valid proposal-only plan"):
        read_only_planner_reviewer_report(
            unsafe_execution_mode,
            persisted_document_sha256=digest,
        )

    with pytest.raises(UnifiedWorkPlannerReviewerError, match="plan metadata object"):
        read_only_planner_reviewer_report([], persisted_document_sha256=digest)
