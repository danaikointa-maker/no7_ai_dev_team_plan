from __future__ import annotations

import json
from copy import deepcopy

import pytest
from no7_api.contracts import load_team_config
from no7_api.unified_work_schedule_preview import (
    SCHEDULE_PREVIEW_STATE,
    UnifiedWorkSchedulePreviewError,
    proposal_only_schedule_preview,
)

DIGEST = "a" * 64


def team_config() -> dict:
    return deepcopy(load_team_config())


def work_plan() -> dict:
    return {
        "schema_version": "1.0",
        "plan_id": "uwp_schedule-42-v1",
        "work_item_id": "uwi_schedule-42",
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


def test_schedule_preview_is_deterministic_bounded_and_not_enqueued() -> None:
    plan = work_plan()
    config = team_config()

    first = proposal_only_schedule_preview(plan, config)
    second = proposal_only_schedule_preview(deepcopy(plan), deepcopy(config))

    assert first == second
    assert set(first) == {
        "report_version",
        "report_state",
        "plan_id",
        "plan_sha256",
        "plan_status",
        "package_count",
        "dependency_layers",
        "declared_agent_count",
        "configured_max_parallel_workers",
        "planning_parallelism_limit",
        "task_timeout_seconds",
        "retry_limit",
        "max_attempts_per_package",
        "max_cost_usd_per_task",
        "worst_case_planned_cost_usd",
        "quota_reservation_state",
        "budget_allocation_state",
        "queue_state",
        "worker_assignment_state",
        "worker_runtime_state",
        "execution_state",
        "source_access_state",
        "external_dispatch_state",
    }
    assert first["report_state"] == SCHEDULE_PREVIEW_STATE
    assert first["declared_agent_count"] == 8
    assert first["configured_max_parallel_workers"] == 3
    assert first["planning_parallelism_limit"] == 2
    assert first["task_timeout_seconds"] == 1800
    assert first["retry_limit"] == 3
    assert first["max_attempts_per_package"] == 4
    assert first["max_cost_usd_per_task"] == "2.00"
    assert first["worst_case_planned_cost_usd"] == "8.00"
    assert first["quota_reservation_state"] == "not_reserved"
    assert first["budget_allocation_state"] == "not_allocated"
    assert first["queue_state"] == "not_created"
    assert first["worker_assignment_state"] == "not_created"
    assert first["worker_runtime_state"] == "disabled"
    assert first["execution_state"] == "disabled"
    assert first["source_access_state"] == "not_granted"
    assert first["external_dispatch_state"] == "disabled"

    serialized = json.dumps(first).lower()
    assert "input_refs" not in serialized
    assert "output_refs" not in serialized
    assert "approval_ref" not in serialized
    assert "command" not in serialized

    zero_budget = deepcopy(config)
    zero_budget["model_router"]["max_cost_usd_per_task"] = 0
    zero_budget_preview = proposal_only_schedule_preview(plan, zero_budget)
    assert zero_budget_preview["max_cost_usd_per_task"] == "0.00"
    assert zero_budget_preview["worst_case_planned_cost_usd"] == "0.00"
    assert zero_budget_preview["budget_allocation_state"] == "not_allocated"


def test_schedule_preview_refuses_unsafe_limits_or_inactive_registry_failures() -> None:
    excessive_retry = team_config()
    excessive_retry["team"]["max_retry_per_task"] = 4
    with pytest.raises(UnifiedWorkSchedulePreviewError, match="max_retry_per_task"):
        proposal_only_schedule_preview(work_plan(), excessive_retry)

    short_timeout = team_config()
    short_timeout["team"]["task_timeout_seconds"] = 59
    with pytest.raises(UnifiedWorkSchedulePreviewError, match="task_timeout_seconds"):
        proposal_only_schedule_preview(work_plan(), short_timeout)

    invalid_cost = team_config()
    invalid_cost["model_router"]["max_cost_usd_per_task"] = "NaN"
    with pytest.raises(UnifiedWorkSchedulePreviewError, match="max_cost_usd_per_task"):
        proposal_only_schedule_preview(work_plan(), invalid_cost)

    unsafe_capability = team_config()
    unsafe_capability["agents"][0]["permissions"].append("shell")
    with pytest.raises(UnifiedWorkSchedulePreviewError, match="inactive valid agent registry"):
        proposal_only_schedule_preview(work_plan(), unsafe_capability)


def test_invalid_plan_is_refused_and_approved_plan_stays_disabled() -> None:
    invalid_plan = work_plan()
    invalid_plan["work_packages"][0]["execution_mode"] = "execute_now"
    with pytest.raises(UnifiedWorkSchedulePreviewError, match="contract-valid proposal-only plan"):
        proposal_only_schedule_preview(invalid_plan, team_config())

    approved = work_plan()
    approved["status"] = "approved"
    approved["approval"] = {
        "approval_ref": "owner-approval-slot-42",
        "approver_user_id": "00000000-0000-4000-8000-000000000042",
        "approver_role": "owner",
        "decision": "approved",
        "decided_at": "2026-12-02T01:00:00Z",
    }
    preview = proposal_only_schedule_preview(approved, team_config())
    assert preview["plan_status"] == "approved"
    assert preview["queue_state"] == "not_created"
    assert preview["worker_assignment_state"] == "not_created"
    assert preview["execution_state"] == "disabled"
