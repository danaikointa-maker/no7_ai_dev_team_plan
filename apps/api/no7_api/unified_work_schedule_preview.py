"""Static capacity and budget envelope for a proposal-only Unified Work plan.

This module combines an already-safe plan topology with inactive declared-agent
metadata and bounded local policy values. Its result is a review preview only:
it does not reserve budget, enqueue work, assign an agent, start a worker, read
source, invoke a shell, run tests, mutate state, or perform an external action.
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from no7_api.agent_capability_registry import (
    AgentCapabilityRegistryError,
    declared_agent_capability_registry,
)
from no7_api.unified_work_topology import (
    UnifiedWorkTopologyError,
    unified_work_plan_topology,
)

SCHEDULE_PREVIEW_VERSION = 1
SCHEDULE_PREVIEW_STATE = "proposal_only_not_enqueued"
MAX_PREVIEW_PARALLELISM = 32
MIN_PREVIEW_TIMEOUT_SECONDS = 60
MAX_PREVIEW_TIMEOUT_SECONDS = 3600
MAX_PREVIEW_RETRY_LIMIT = 3
MAX_PREVIEW_COST_USD_PER_TASK = Decimal("10000.00")
MONEY_QUANTUM = Decimal("0.01")


class UnifiedWorkSchedulePreviewError(ValueError):
    """A plan or local policy cannot safely form a non-executing schedule preview."""


def _require_mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise UnifiedWorkSchedulePreviewError(f"{field_name} must be an object")
    return value


def _bounded_integer(value: object, field_name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise UnifiedWorkSchedulePreviewError(
            f"{field_name} must be an integer from {minimum} to {maximum}"
        )
    return value


def _bounded_cost(value: object) -> Decimal:
    if isinstance(value, bool):
        raise UnifiedWorkSchedulePreviewError("model_router.max_cost_usd_per_task is invalid")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise UnifiedWorkSchedulePreviewError(
            "model_router.max_cost_usd_per_task is invalid"
        ) from error
    if not result.is_finite() or not Decimal("0") <= result <= MAX_PREVIEW_COST_USD_PER_TASK:
        raise UnifiedWorkSchedulePreviewError(
            "model_router.max_cost_usd_per_task is outside the preview bound"
        )
    return result


def _preview_limits(team_config: Mapping[str, Any]) -> tuple[int, int, int, Decimal]:
    team = _require_mapping(team_config.get("team"), "team")
    router = _require_mapping(team_config.get("model_router"), "model_router")
    return (
        _bounded_integer(
            team.get("max_parallel_workers"),
            "team.max_parallel_workers",
            1,
            MAX_PREVIEW_PARALLELISM,
        ),
        _bounded_integer(
            team.get("task_timeout_seconds"),
            "team.task_timeout_seconds",
            MIN_PREVIEW_TIMEOUT_SECONDS,
            MAX_PREVIEW_TIMEOUT_SECONDS,
        ),
        _bounded_integer(
            team.get("max_retry_per_task"),
            "team.max_retry_per_task",
            0,
            MAX_PREVIEW_RETRY_LIMIT,
        ),
        _bounded_cost(router.get("max_cost_usd_per_task")),
    )


def _money(value: Decimal) -> str:
    return format(value.quantize(MONEY_QUANTUM), "f")


def proposal_only_schedule_preview(
    plan: Mapping[str, Any], team_config: Mapping[str, Any]
) -> dict[str, Any]:
    """Derive a bounded planning envelope while retaining every execution gate.

    The cost figure multiplies the configured per-task cap by package count for
    review only. It is neither a reservation nor an authorization to call a
    model, start a worker, enqueue a package, assign an agent, or spend money.
    """

    if not isinstance(team_config, Mapping):
        raise UnifiedWorkSchedulePreviewError("team configuration must be an object")
    try:
        topology = unified_work_plan_topology(plan)
    except UnifiedWorkTopologyError as error:
        raise UnifiedWorkSchedulePreviewError(
            "schedule preview requires a contract-valid proposal-only plan"
        ) from error
    try:
        registry = declared_agent_capability_registry(team_config)
    except AgentCapabilityRegistryError as error:
        raise UnifiedWorkSchedulePreviewError(
            "schedule preview requires an inactive valid agent registry"
        ) from error

    max_workers, timeout_seconds, retry_limit, cost_per_task = _preview_limits(team_config)
    layers = topology["dependency_layers"]
    widest_layer = max(len(layer["package_ids"]) for layer in layers)
    planning_parallelism_limit = min(max_workers, registry["agent_count"], widest_layer)
    attempts_per_package = retry_limit + 1
    worst_case_cost = cost_per_task * topology["package_count"]

    return {
        "report_version": SCHEDULE_PREVIEW_VERSION,
        "report_state": SCHEDULE_PREVIEW_STATE,
        "plan_id": topology["plan_id"],
        "plan_sha256": topology["plan_sha256"],
        "plan_status": topology["plan_status"],
        "package_count": topology["package_count"],
        "dependency_layers": layers,
        "declared_agent_count": registry["agent_count"],
        "configured_max_parallel_workers": max_workers,
        "planning_parallelism_limit": planning_parallelism_limit,
        "task_timeout_seconds": timeout_seconds,
        "retry_limit": retry_limit,
        "max_attempts_per_package": attempts_per_package,
        "max_cost_usd_per_task": _money(cost_per_task),
        "worst_case_planned_cost_usd": _money(worst_case_cost),
        "quota_reservation_state": "not_reserved",
        "budget_allocation_state": "not_allocated",
        "queue_state": "not_created",
        "worker_assignment_state": "not_created",
        "worker_runtime_state": "disabled",
        "execution_state": "disabled",
        "source_access_state": "not_granted",
        "external_dispatch_state": "disabled",
    }
