"""Deterministic, review-only task-control transitions for U14 records.

This module models the order a future scheduler/worker runtime would need to
honor for queue admission, assignment, heartbeats, timeout, retry, cancellation
and dead-letter handling. It validates an already non-executing U14 record and
returns a report that is explicitly not applied. It has no HTTP router,
database/session, queue backend, scheduler, worker, clock, source access,
model client, shell, test runner, mutation, or external dispatch capability.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from jsonschema.exceptions import ValidationError as JsonSchemaValidationError

from no7_api.contracts import validate_unified_work_runtime_task
from no7_api.unified_work import UnifiedWorkContractError

TASK_CONTROL_MODEL_VERSION = 1
TASK_CONTROL_REPORT_STATE = "review_only_transition_not_applied"
TASK_CONTROL_APPLICATION_STATE = "refused_runtime_not_authorized"
MAX_TASK_CONTROL_RETRY_LIMIT = 3

MODELED_TASK_STATES = frozenset(
    {
        "registered_not_enqueued",
        "queued",
        "assigned",
        "running",
        "timed_out",
        "retry_pending",
        "dead_lettered",
        "cancelled",
    }
)
MODELED_TASK_EVENTS = frozenset(
    {
        "admit_to_queue",
        "assign_worker",
        "start_attempt",
        "heartbeat",
        "timeout",
        "schedule_retry",
        "queue_retry",
        "cancel",
        "dead_letter",
    }
)
MODELED_TRANSITIONS = {
    ("registered_not_enqueued", "admit_to_queue"): "queued",
    ("registered_not_enqueued", "cancel"): "cancelled",
    ("queued", "assign_worker"): "assigned",
    ("queued", "cancel"): "cancelled",
    ("assigned", "start_attempt"): "running",
    ("assigned", "cancel"): "cancelled",
    ("running", "heartbeat"): "running",
    ("running", "timeout"): "timed_out",
    ("running", "cancel"): "cancelled",
    ("timed_out", "schedule_retry"): "retry_pending",
    ("timed_out", "dead_letter"): "dead_lettered",
    ("timed_out", "cancel"): "cancelled",
    ("retry_pending", "queue_retry"): "queued",
    ("retry_pending", "cancel"): "cancelled",
}


class UnifiedWorkTaskControlError(ValueError):
    """A requested review-only task-control transition is malformed or unsafe."""


def _validated_runtime_task(runtime_task: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(runtime_task, Mapping):
        raise UnifiedWorkTaskControlError("task control requires a runtime-task object")
    document = dict(runtime_task)
    try:
        validate_unified_work_runtime_task(document)
    except (JsonSchemaValidationError, UnifiedWorkContractError, TypeError, ValueError) as error:
        raise UnifiedWorkTaskControlError(
            "task control requires a contract-valid non-executing runtime task"
        ) from error
    return document


def _bounded_retry_limit(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise UnifiedWorkTaskControlError("retry_limit must be an integer")
    if not 0 <= value <= MAX_TASK_CONTROL_RETRY_LIMIT:
        raise UnifiedWorkTaskControlError(
            f"retry_limit must be an integer from 0 to {MAX_TASK_CONTROL_RETRY_LIMIT}"
        )
    return value


def _bounded_attempt_number(value: object, max_attempts: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise UnifiedWorkTaskControlError("attempt_number must be an integer")
    if not 0 <= value <= max_attempts:
        raise UnifiedWorkTaskControlError(
            f"attempt_number must be an integer from 0 to {max_attempts}"
        )
    return value


def _validate_state_attempt(
    modeled_state: object,
    attempt_number: int,
    max_attempts: int,
) -> str:
    if not isinstance(modeled_state, str) or modeled_state not in MODELED_TASK_STATES:
        raise UnifiedWorkTaskControlError("modeled_state is not recognized")
    if modeled_state == "registered_not_enqueued" and attempt_number != 0:
        raise UnifiedWorkTaskControlError("registered_not_enqueued requires attempt_number 0")
    if modeled_state in {"queued", "assigned"} and not 0 <= attempt_number < max_attempts:
        raise UnifiedWorkTaskControlError(
            f"{modeled_state} requires attempt_number before the maximum attempt"
        )
    if modeled_state in {"running", "timed_out"} and not 1 <= attempt_number <= max_attempts:
        raise UnifiedWorkTaskControlError(f"{modeled_state} requires an active attempt_number")
    if modeled_state == "retry_pending" and not 1 <= attempt_number < max_attempts:
        raise UnifiedWorkTaskControlError(
            "retry_pending requires an attempt_number with retry capacity remaining"
        )
    return modeled_state


def _transition_target(
    modeled_state: str, event: object, attempt_number: int, max_attempts: int
) -> str:
    if not isinstance(event, str) or event not in MODELED_TASK_EVENTS:
        raise UnifiedWorkTaskControlError("task-control event is not recognized")
    target_state = MODELED_TRANSITIONS.get((modeled_state, event))
    if target_state is None:
        raise UnifiedWorkTaskControlError(
            f"event {event} is not allowed from modeled_state {modeled_state}"
        )
    if event == "schedule_retry" and attempt_number >= max_attempts:
        raise UnifiedWorkTaskControlError("retry limit is exhausted; schedule_retry is refused")
    if event == "dead_letter" and attempt_number != max_attempts:
        raise UnifiedWorkTaskControlError("dead_letter requires an exhausted retry limit")
    return target_state


def _next_attempt_number(event: str, attempt_number: int) -> int:
    if event == "start_attempt":
        return attempt_number + 1
    return attempt_number


def _remaining_retries(attempt_number: int, retry_limit: int) -> int:
    return max(0, retry_limit - max(0, attempt_number - 1))


def review_only_task_control_transition(
    runtime_task: Mapping[str, Any],
    *,
    modeled_state: str,
    event: str,
    attempt_number: int,
    retry_limit: int,
) -> dict[str, Any]:
    """Review one deterministic transition without changing U14 persistence.

    ``modeled_state`` and ``would_target_state`` belong only to this static
    future-runtime model. The stored U14 task remains
    ``registered_not_enqueued`` and every operation returns an explicit refusal
    to apply the modeled transition.
    """

    document = _validated_runtime_task(runtime_task)
    bounded_retry_limit = _bounded_retry_limit(retry_limit)
    max_attempts = bounded_retry_limit + 1
    bounded_attempt_number = _bounded_attempt_number(attempt_number, max_attempts)
    current_state = _validate_state_attempt(
        modeled_state,
        bounded_attempt_number,
        max_attempts,
    )
    target_state = _transition_target(
        current_state,
        event,
        bounded_attempt_number,
        max_attempts,
    )
    next_attempt_number = _next_attempt_number(event, bounded_attempt_number)

    return {
        "report_version": TASK_CONTROL_MODEL_VERSION,
        "report_state": TASK_CONTROL_REPORT_STATE,
        "runtime_task_id": document["runtime_task_id"],
        "tenant_id": document["tenant_id"],
        "no7_project_id": document["no7_project_id"],
        "work_item_id": document["work_item_id"],
        "plan_id": document["plan_id"],
        "plan_sha256": document["plan_sha256"],
        "work_package_id": document["work_package_id"],
        "modeled_current_state": current_state,
        "requested_event": event,
        "would_target_state": target_state,
        "attempt_number": bounded_attempt_number,
        "would_attempt_number": next_attempt_number,
        "retry_limit": bounded_retry_limit,
        "max_attempts": max_attempts,
        "remaining_retries": _remaining_retries(next_attempt_number, bounded_retry_limit),
        "transition_application_state": TASK_CONTROL_APPLICATION_STATE,
        "runtime_task_persistence_state": "unchanged",
        "persisted_runtime_task_state": document["runtime_task_state"],
        "queue_admission_state": document["queue_admission_state"],
        "queue_state": document["queue_state"],
        "worker_assignment_state": document["worker_assignment_state"],
        "worker_runtime_state": document["worker_runtime_state"],
        "execution_state": document["execution_state"],
        "source_access_state": document["source_access_state"],
        "quota_reservation_state": document["quota_reservation_state"],
        "budget_allocation_state": document["budget_allocation_state"],
        "external_dispatch_state": document["external_dispatch_state"],
    }
