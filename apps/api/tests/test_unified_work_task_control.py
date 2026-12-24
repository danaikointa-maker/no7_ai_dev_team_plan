"""Pure U15 task-control transition model tests; no queue or worker is started."""

from __future__ import annotations

from copy import deepcopy

import pytest
from no7_api.unified_work_task_control import (
    TASK_CONTROL_APPLICATION_STATE,
    TASK_CONTROL_REPORT_STATE,
    UnifiedWorkTaskControlError,
    review_only_task_control_transition,
)

DIGEST = "a" * 64


def runtime_task() -> dict:
    return {
        "schema_version": "1.0",
        "runtime_task_id": "urt_control-42",
        "tenant_id": "00000000-0000-4000-8000-000000000001",
        "no7_project_id": "00000000-0000-4000-8000-000000000002",
        "work_item_id": "uwi_control-42",
        "plan_id": "uwp_control-42-v1",
        "plan_sha256": DIGEST,
        "work_package_id": "wp_control-1",
        "runtime_task_state": "registered_not_enqueued",
        "queue_admission_state": "not_admitted",
        "queue_state": "not_created",
        "worker_assignment_state": "not_created",
        "worker_runtime_state": "disabled",
        "execution_state": "disabled",
        "source_access_state": "not_granted",
        "quota_reservation_state": "not_reserved",
        "budget_allocation_state": "not_allocated",
        "external_dispatch_state": "disabled",
    }


def review(
    state: str,
    event: str,
    attempt_number: int,
    retry_limit: int = 3,
    task: dict | None = None,
) -> dict:
    return review_only_task_control_transition(
        runtime_task() if task is None else task,
        modeled_state=state,
        event=event,
        attempt_number=attempt_number,
        retry_limit=retry_limit,
    )


def assert_report_is_non_executing(report: dict) -> None:
    assert report["report_state"] == TASK_CONTROL_REPORT_STATE
    assert report["transition_application_state"] == TASK_CONTROL_APPLICATION_STATE
    assert report["runtime_task_persistence_state"] == "unchanged"
    assert report["persisted_runtime_task_state"] == "registered_not_enqueued"
    assert report["queue_admission_state"] == "not_admitted"
    assert report["queue_state"] == "not_created"
    assert report["worker_assignment_state"] == "not_created"
    assert report["worker_runtime_state"] == "disabled"
    assert report["execution_state"] == "disabled"
    assert report["source_access_state"] == "not_granted"
    assert report["quota_reservation_state"] == "not_reserved"
    assert report["budget_allocation_state"] == "not_allocated"
    assert report["external_dispatch_state"] == "disabled"


def test_task_control_model_is_deterministic_and_never_applies_a_transition() -> None:
    task = runtime_task()
    original = deepcopy(task)

    first = review("registered_not_enqueued", "admit_to_queue", 0, task=task)
    second = review("registered_not_enqueued", "admit_to_queue", 0, task=deepcopy(task))

    assert first == second
    assert task == original
    assert set(first) == {
        "report_version",
        "report_state",
        "runtime_task_id",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "plan_sha256",
        "work_package_id",
        "modeled_current_state",
        "requested_event",
        "would_target_state",
        "attempt_number",
        "would_attempt_number",
        "retry_limit",
        "max_attempts",
        "remaining_retries",
        "transition_application_state",
        "runtime_task_persistence_state",
        "persisted_runtime_task_state",
        "queue_admission_state",
        "queue_state",
        "worker_assignment_state",
        "worker_runtime_state",
        "execution_state",
        "source_access_state",
        "quota_reservation_state",
        "budget_allocation_state",
        "external_dispatch_state",
    }
    for field_name in (
        "runtime_task_id",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "plan_sha256",
        "work_package_id",
    ):
        assert first[field_name] == task[field_name]
    assert first["modeled_current_state"] == "registered_not_enqueued"
    assert first["requested_event"] == "admit_to_queue"
    assert first["would_target_state"] == "queued"
    assert first["attempt_number"] == 0
    assert first["would_attempt_number"] == 0
    assert first["retry_limit"] == 3
    assert first["max_attempts"] == 4
    assert first["remaining_retries"] == 3
    assert_report_is_non_executing(first)


@pytest.mark.parametrize(
    (
        "state",
        "event",
        "attempt_number",
        "retry_limit",
        "expected_target",
        "expected_attempt_number",
        "expected_remaining_retries",
    ),
    [
        ("registered_not_enqueued", "admit_to_queue", 0, 3, "queued", 0, 3),
        ("registered_not_enqueued", "cancel", 0, 3, "cancelled", 0, 3),
        ("queued", "assign_worker", 0, 3, "assigned", 0, 3),
        ("queued", "cancel", 0, 3, "cancelled", 0, 3),
        ("assigned", "start_attempt", 0, 3, "running", 1, 3),
        ("assigned", "cancel", 0, 3, "cancelled", 0, 3),
        ("running", "heartbeat", 1, 3, "running", 1, 3),
        ("running", "timeout", 1, 3, "timed_out", 1, 3),
        ("running", "cancel", 1, 3, "cancelled", 1, 3),
        ("timed_out", "schedule_retry", 1, 3, "retry_pending", 1, 3),
        ("timed_out", "dead_letter", 4, 3, "dead_lettered", 4, 0),
        ("timed_out", "cancel", 1, 3, "cancelled", 1, 3),
        ("retry_pending", "queue_retry", 1, 3, "queued", 1, 3),
        ("retry_pending", "cancel", 1, 3, "cancelled", 1, 3),
    ],
)
def test_task_control_model_covers_each_allowed_transition(
    state: str,
    event: str,
    attempt_number: int,
    retry_limit: int,
    expected_target: str,
    expected_attempt_number: int,
    expected_remaining_retries: int,
) -> None:
    report = review(state, event, attempt_number, retry_limit)

    assert report["would_target_state"] == expected_target
    assert report["would_attempt_number"] == expected_attempt_number
    assert report["remaining_retries"] == expected_remaining_retries
    assert_report_is_non_executing(report)


def test_task_control_model_enforces_retry_ceiling_and_dead_letter_order() -> None:
    started_without_retry = review("assigned", "start_attempt", 0, retry_limit=0)
    assert started_without_retry["would_attempt_number"] == 1
    assert started_without_retry["max_attempts"] == 1

    timed_out_without_retry = review("running", "timeout", 1, retry_limit=0)
    assert timed_out_without_retry["would_target_state"] == "timed_out"
    dead_letter_without_retry = review("timed_out", "dead_letter", 1, retry_limit=0)
    assert dead_letter_without_retry["would_target_state"] == "dead_lettered"
    assert dead_letter_without_retry["remaining_retries"] == 0
    assert_report_is_non_executing(dead_letter_without_retry)

    final_attempt = review("assigned", "start_attempt", 3, retry_limit=3)
    assert final_attempt["would_attempt_number"] == 4
    assert final_attempt["max_attempts"] == 4
    assert final_attempt["remaining_retries"] == 0
    dead_letter_after_three_retries = review("timed_out", "dead_letter", 4, retry_limit=3)
    assert dead_letter_after_three_retries["would_target_state"] == "dead_lettered"
    assert dead_letter_after_three_retries["remaining_retries"] == 0

    with pytest.raises(UnifiedWorkTaskControlError, match="retry limit is exhausted"):
        review("timed_out", "schedule_retry", 4, retry_limit=3)
    with pytest.raises(UnifiedWorkTaskControlError, match="requires an exhausted retry limit"):
        review("timed_out", "dead_letter", 1, retry_limit=3)
    with pytest.raises(UnifiedWorkTaskControlError, match="not allowed"):
        review("dead_lettered", "cancel", 4, retry_limit=3)


def test_task_control_model_refuses_invalid_u14_records_and_transition_inputs() -> None:
    unsafe_task = runtime_task()
    unsafe_task["queue_state"] = "created"
    with pytest.raises(UnifiedWorkTaskControlError, match="contract-valid non-executing"):
        review("registered_not_enqueued", "admit_to_queue", 0, task=unsafe_task)
    with pytest.raises(UnifiedWorkTaskControlError, match="contract-valid non-executing"):
        review("registered_not_enqueued", "admit_to_queue", 0, task={})

    with pytest.raises(UnifiedWorkTaskControlError, match="modeled_state is not recognized"):
        review("completed", "cancel", 0)
    with pytest.raises(UnifiedWorkTaskControlError, match="task-control event is not recognized"):
        review("queued", "approve", 0)
    with pytest.raises(UnifiedWorkTaskControlError, match="not allowed"):
        review("queued", "heartbeat", 0)
    with pytest.raises(UnifiedWorkTaskControlError, match="attempt_number"):
        review("running", "heartbeat", True)
    with pytest.raises(UnifiedWorkTaskControlError, match="attempt_number"):
        review("running", "heartbeat", 5)
    with pytest.raises(UnifiedWorkTaskControlError, match="retry_limit"):
        review("registered_not_enqueued", "admit_to_queue", 0, retry_limit=True)
    with pytest.raises(UnifiedWorkTaskControlError, match="retry_limit"):
        review("registered_not_enqueued", "admit_to_queue", 0, retry_limit=4)
    with pytest.raises(UnifiedWorkTaskControlError, match="requires attempt_number 0"):
        review("registered_not_enqueued", "cancel", 1)
    with pytest.raises(UnifiedWorkTaskControlError, match="retry_pending requires"):
        review("retry_pending", "queue_retry", 4, retry_limit=3)
