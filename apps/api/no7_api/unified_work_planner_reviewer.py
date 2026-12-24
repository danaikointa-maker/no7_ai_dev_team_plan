"""Deterministic, read-only planner/reviewer report over persisted plan metadata.

U16 is intentionally a narrow adapter boundary: its caller supplies only a
previously RBAC-authorized, immutable U7 plan record plus that record's digest.
The report validates and projects structural metadata; it does not create a new
plan, make a review decision, invoke a model, read source or artifacts, run a
shell or tests, mutate lifecycle/runtime state, or contact Kanbo, Lamplark,
GitHub, a queue, worker, or external dispatcher.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from no7_api.unified_work import RUNTIME_TASK_NON_EXECUTING_STATES
from no7_api.unified_work_topology import UnifiedWorkTopologyError, unified_work_plan_topology

PLANNER_REVIEW_VERSION = 1
PLANNER_REVIEW_STATE = "read_only_metadata_review"
PLANNER_REVIEW_ADAPTER_STATE = "deterministic_no_model_invocation"
PLAN_DOCUMENT_SHA256 = re.compile(r"^[a-f0-9]{64}$")


class UnifiedWorkPlannerReviewerError(ValueError):
    """A persisted plan cannot safely form a read-only planner/reviewer report."""


class UnifiedWorkPlannerReviewerDigestMismatch(UnifiedWorkPlannerReviewerError):
    """The stored immutable-record digest does not match its validated plan document."""


def _validated_document_sha256(value: object) -> str:
    if not isinstance(value, str) or not PLAN_DOCUMENT_SHA256.fullmatch(value):
        raise UnifiedWorkPlannerReviewerError("persisted plan document digest is invalid")
    return value


def _safe_package_reviews(plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Project only bounded structural fields; never echo opaque plan references."""

    packages = plan["work_packages"]
    return [
        {
            "package_id": package["package_id"],
            "department": package["department"],
            "action": package["action"],
            "dependency_count": len(package["depends_on"]),
            "declared_required_gates": sorted(package["required_gates"]),
            "execution_mode": package["execution_mode"],
            "package_review_state": "metadata_checked_not_executed",
        }
        for package in sorted(packages, key=lambda package: package["package_id"])
    ]


def read_only_planner_reviewer_report(
    plan: Mapping[str, Any],
    *,
    persisted_document_sha256: str,
) -> dict[str, Any]:
    """Validate and project one persisted proposal-only plan without an action.

    The digest binding prevents this adapter from presenting a derived report as
    belonging to a different immutable U7 record. The caller remains responsible
    for obtaining the plan through tenant/project RBAC; this pure function has no
    database, HTTP, model, source, shell, test, queue, worker, or mutation access.
    """

    if not isinstance(plan, Mapping):
        raise UnifiedWorkPlannerReviewerError("planner review requires a plan metadata object")
    document_sha256 = _validated_document_sha256(persisted_document_sha256)
    document = dict(plan)
    try:
        topology = unified_work_plan_topology(document)
    except UnifiedWorkTopologyError as error:
        raise UnifiedWorkPlannerReviewerError(
            "planner review requires a contract-valid proposal-only plan"
        ) from error
    if topology["plan_sha256"] != document_sha256:
        raise UnifiedWorkPlannerReviewerDigestMismatch(
            "persisted plan document digest does not match the validated plan"
        )

    return {
        "review_version": PLANNER_REVIEW_VERSION,
        "review_state": PLANNER_REVIEW_STATE,
        "planner_reviewer_adapter_state": PLANNER_REVIEW_ADAPTER_STATE,
        "input_record_state": "persisted_plan_metadata_only",
        "plan_id": topology["plan_id"],
        "work_item_id": document["work_item_id"],
        "plan_document_sha256": document_sha256,
        "plan_status": topology["plan_status"],
        "risk_class": topology["risk_class"],
        "package_count": topology["package_count"],
        "declared_plan_gates": sorted(document["required_plan_gates"]),
        "dependency_layers": topology["dependency_layers"],
        "package_reviews": _safe_package_reviews(document),
        "plan_validation_state": "validated",
        "planner_proposal_state": "not_generated",
        "review_decision_state": "not_generated",
        "plan_persistence_state": "unchanged",
        "lifecycle_transition_state": "not_applied",
        "runtime_authorization_state": "not_authorized",
        "queue_admission_state": RUNTIME_TASK_NON_EXECUTING_STATES["queue_admission_state"],
        "queue_state": RUNTIME_TASK_NON_EXECUTING_STATES["queue_state"],
        "worker_assignment_state": RUNTIME_TASK_NON_EXECUTING_STATES["worker_assignment_state"],
        "worker_runtime_state": RUNTIME_TASK_NON_EXECUTING_STATES["worker_runtime_state"],
        "execution_state": RUNTIME_TASK_NON_EXECUTING_STATES["execution_state"],
        "model_invocation_state": "disabled",
        "shell_execution_state": "disabled",
        "test_execution_state": "disabled",
        "source_access_state": RUNTIME_TASK_NON_EXECUTING_STATES["source_access_state"],
        "quota_reservation_state": RUNTIME_TASK_NON_EXECUTING_STATES["quota_reservation_state"],
        "budget_allocation_state": RUNTIME_TASK_NON_EXECUTING_STATES["budget_allocation_state"],
        "external_dispatch_state": RUNTIME_TASK_NON_EXECUTING_STATES["external_dispatch_state"],
    }
