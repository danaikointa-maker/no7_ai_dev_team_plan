from __future__ import annotations

import json
from copy import deepcopy

import pytest
from no7_api.unified_work_topology import (
    TOPOLOGY_REPORT_STATE,
    UnifiedWorkTopologyError,
    unified_work_plan_topology,
)

DIGEST = "a" * 64


def work_plan() -> dict:
    return {
        "schema_version": "1.0",
        "plan_id": "uwp_topology-42-v1",
        "work_item_id": "uwi_topology-42",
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
                "package_id": "wp_qa-1",
                "department": "qa",
                "action": "test_design",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_design-1", "wp_security-1"],
                "input_refs": ["design-42", "security-review-42"],
                "output_refs": ["test-plan-42"],
                "required_gates": ["test_evidence"],
            },
            {
                "package_id": "wp_security-1",
                "department": "security",
                "action": "security_review",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_discovery-1"],
                "input_refs": ["analysis-42"],
                "output_refs": ["security-review-42"],
                "required_gates": ["security_review"],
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
                "package_id": "wp_discovery-1",
                "department": "product",
                "action": "analysis",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-42"],
                "output_refs": ["analysis-42"],
                "required_gates": [],
            },
        ],
    }


def test_topology_is_deterministic_and_remains_proposal_only() -> None:
    plan = work_plan()

    first = unified_work_plan_topology(plan)
    second = unified_work_plan_topology(deepcopy(plan))

    assert first == second
    assert set(first) == {
        "report_version",
        "report_state",
        "plan_id",
        "plan_sha256",
        "plan_status",
        "risk_class",
        "package_count",
        "dependency_layers",
        "queue_state",
        "worker_assignment_state",
        "execution_state",
        "source_access_state",
    }
    assert first["report_state"] == TOPOLOGY_REPORT_STATE
    assert first["package_count"] == 4
    assert first["dependency_layers"] == [
        {"layer": 0, "package_ids": ["wp_discovery-1"]},
        {"layer": 1, "package_ids": ["wp_design-1", "wp_security-1"]},
        {"layer": 2, "package_ids": ["wp_qa-1"]},
    ]
    assert first["queue_state"] == "not_created"
    assert first["worker_assignment_state"] == "not_created"
    assert first["execution_state"] == "disabled"
    assert first["source_access_state"] == "not_granted"
    assert len(first["plan_sha256"]) == 64

    serialized = json.dumps(first).lower()
    assert "input_refs" not in serialized
    assert "output_refs" not in serialized
    assert "approval_ref" not in serialized
    assert "required_gates" not in serialized

    approved = deepcopy(plan)
    approved["status"] = "approved"
    approved["approval"] = {
        "approval_ref": "owner-approval-slot-42",
        "approver_user_id": "00000000-0000-4000-8000-000000000042",
        "approver_role": "owner",
        "decision": "approved",
        "decided_at": "2026-12-02T01:00:00Z",
    }
    approved_report = unified_work_plan_topology(approved)
    assert approved_report["plan_status"] == "approved"
    assert approved_report["queue_state"] == "not_created"
    assert approved_report["worker_assignment_state"] == "not_created"
    assert approved_report["execution_state"] == "disabled"


def test_topology_has_stable_layers_even_when_plan_package_order_changes() -> None:
    original = work_plan()
    reordered = deepcopy(original)
    reordered["work_packages"].reverse()

    original_report = unified_work_plan_topology(original)
    reordered_report = unified_work_plan_topology(reordered)

    assert reordered_report["dependency_layers"] == original_report["dependency_layers"]
    assert reordered_report["plan_sha256"] != original_report["plan_sha256"]


def test_topology_refuses_invalid_or_non_proposal_plan() -> None:
    invalid_mode = work_plan()
    invalid_mode["work_packages"][0]["execution_mode"] = "execute_now"
    with pytest.raises(UnifiedWorkTopologyError, match="contract-valid proposal-only"):
        unified_work_plan_topology(invalid_mode)

    cyclic = work_plan()
    cyclic["work_packages"][3]["depends_on"] = ["wp_qa-1"]
    with pytest.raises(UnifiedWorkTopologyError, match="contract-valid proposal-only"):
        unified_work_plan_topology(cyclic)

    with pytest.raises(UnifiedWorkTopologyError, match="JSON object plan"):
        unified_work_plan_topology([])  # type: ignore[arg-type]
