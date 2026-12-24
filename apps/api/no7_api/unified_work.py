"""Fail-closed planning rules for the unified Kanbo, Lamplark, and No7 work lifecycle.

This module validates planning metadata only. It deliberately has no HTTP router,
database writes, queue, model adapter, shell command, source checkout, Kanbo
mutation, pull-request, merge, deployment, or delivery capability.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal


class UnifiedWorkContractError(ValueError):
    """A planning contract or lifecycle gate was violated."""


OPAQUE_REF = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")

LIFECYCLE_STATES = frozenset(
    {
        "intake",
        "analysis",
        "planned",
        "awaiting_owner_approval",
        "approved",
        "assigned",
        "in_progress",
        "ready_for_test",
        "testing",
        "ready_for_qc",
        "qc",
        "ready_for_delivery",
        "delivered",
        "blocked",
        "failed",
        "cancelled",
    }
)

ALLOWED_LIFECYCLE_TRANSITIONS: dict[str, frozenset[str]] = {
    "intake": frozenset({"analysis", "blocked", "cancelled"}),
    "analysis": frozenset({"planned", "blocked", "cancelled"}),
    "planned": frozenset({"awaiting_owner_approval", "blocked", "cancelled"}),
    "awaiting_owner_approval": frozenset({"approved", "blocked", "cancelled"}),
    "approved": frozenset({"assigned", "blocked", "cancelled"}),
    "assigned": frozenset({"in_progress", "blocked", "cancelled"}),
    "in_progress": frozenset({"ready_for_test", "blocked", "failed", "cancelled"}),
    "ready_for_test": frozenset({"testing", "blocked", "cancelled"}),
    "testing": frozenset({"ready_for_qc", "in_progress", "blocked", "failed", "cancelled"}),
    "ready_for_qc": frozenset({"qc", "blocked", "cancelled"}),
    "qc": frozenset({"ready_for_delivery", "in_progress", "blocked", "failed", "cancelled"}),
    "ready_for_delivery": frozenset({"delivered", "blocked", "cancelled"}),
    # A blocked work item must be reassessed rather than silently resumed at a
    # later execution stage with stale approval or evidence.
    "blocked": frozenset({"analysis", "cancelled"}),
    "failed": frozenset(),
    "cancelled": frozenset(),
    "delivered": frozenset(),
}

AI_ALLOWED_TRANSITIONS = frozenset(
    {
        ("intake", "analysis"),
        ("analysis", "planned"),
        ("planned", "awaiting_owner_approval"),
    }
)

OWNER_ROLES = frozenset({"owner", "admin"})
HUMAN_ROLES = frozenset({"owner", "admin", "developer", "reviewer"})

# U14 stores this exact state as an immutable, audit-visible control record.
# The record is deliberately not a queue entry, task assignment, execution
# grant, budget/quota reservation, or source-access capability.
RUNTIME_TASK_NON_EXECUTING_STATES = {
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


def _require_opaque_ref(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise UnifiedWorkContractError(f"{field_name} must be a bounded opaque reference")


def _require_evidence(evidence_refs: Sequence[str], transition: tuple[str, str]) -> None:
    if isinstance(evidence_refs, (str, bytes)) or not evidence_refs:
        raise UnifiedWorkContractError(
            f"{transition[0]} -> {transition[1]} requires at least one evidence reference"
        )
    for evidence_ref in evidence_refs:
        _require_opaque_ref(evidence_ref, "evidence_refs")


def validate_unified_work_intake_semantics(intake: Mapping[str, Any]) -> None:
    """Defend the no-raw-content boundary after JSON Schema shape validation."""
    if intake.get("state") != "intake":
        raise UnifiedWorkContractError("new work intake must begin in intake state")
    _require_opaque_ref(str(intake.get("origin_ref", "")), "origin_ref")


def _detect_dependency_cycle(dependencies: Mapping[str, set[str]]) -> None:
    visited: set[str] = set()
    visiting: set[str] = set()

    def visit(package_id: str) -> None:
        if package_id in visiting:
            raise UnifiedWorkContractError("work package dependencies must be acyclic")
        if package_id in visited:
            return
        visiting.add(package_id)
        for dependency in dependencies[package_id]:
            visit(dependency)
        visiting.remove(package_id)
        visited.add(package_id)

    for package_id in dependencies:
        visit(package_id)


def validate_unified_work_plan_semantics(plan: Mapping[str, Any]) -> None:
    """Validate cross-package dependencies and approval gates without executing work."""
    required_plan_gates = set(plan.get("required_plan_gates", []))
    if "owner_approval" not in required_plan_gates:
        raise UnifiedWorkContractError("every unified work plan requires owner_approval")

    risk_class = plan.get("risk_class")
    if risk_class in {"elevated", "restricted"} and "security_review" not in required_plan_gates:
        raise UnifiedWorkContractError("elevated or restricted plans require security_review")
    if risk_class == "restricted" and "delivery_acceptance" not in required_plan_gates:
        raise UnifiedWorkContractError("restricted plans require delivery_acceptance")

    status = plan.get("status")
    approval = plan.get("approval")
    if status in {"approved", "rejected"}:
        if not isinstance(approval, Mapping):
            raise UnifiedWorkContractError(f"{status} plan status requires a human approval record")
        if approval.get("approver_role") not in OWNER_ROLES:
            raise UnifiedWorkContractError("only an owner or admin may resolve a unified work plan")
        if approval.get("decision") != status:
            raise UnifiedWorkContractError("approval decision must match plan status")
        _require_opaque_ref(str(approval.get("approval_ref", "")), "approval_ref")
    elif approval is not None:
        raise UnifiedWorkContractError(
            "unresolved or superseded plans must not carry an approval record"
        )

    packages = plan.get("work_packages")
    if not isinstance(packages, list) or not packages:
        raise UnifiedWorkContractError("a unified work plan requires at least one work package")

    package_ids: list[str] = []
    dependencies: dict[str, set[str]] = {}
    for package in packages:
        if not isinstance(package, Mapping):
            raise UnifiedWorkContractError("work_packages must contain objects")
        package_id = package.get("package_id")
        if not isinstance(package_id, str):
            raise UnifiedWorkContractError("work package id is required")
        package_ids.append(package_id)
        if package.get("execution_mode") != "proposal_only":
            raise UnifiedWorkContractError("work packages must remain proposal_only")
        dependencies[package_id] = set(package.get("depends_on", []))

    if len(package_ids) != len(set(package_ids)):
        raise UnifiedWorkContractError("work package ids must be unique")

    known_package_ids = set(package_ids)
    for package_id, package_dependencies in dependencies.items():
        if package_id in package_dependencies:
            raise UnifiedWorkContractError("a work package cannot depend on itself")
        unknown_dependencies = package_dependencies - known_package_ids
        if unknown_dependencies:
            joined = ", ".join(sorted(unknown_dependencies))
            raise UnifiedWorkContractError(f"work package depends on an unknown package: {joined}")

    _detect_dependency_cycle(dependencies)


def validate_lifecycle_transition(
    current_state: str,
    target_state: str,
    *,
    actor_kind: Literal["ai", "human"],
    actor_role: str | None = None,
    approval_ref: str | None = None,
    evidence_refs: Sequence[str] = (),
) -> None:
    """Permit only a gated state transition; this function performs no transition.

    AI actors can analyze, decompose, and submit a plan for approval. They cannot
    approve, assign, execute, QC, deliver, or override a blocked item. Human
    approval/evidence gates remain mandatory even after a plan exists.
    """
    if current_state not in LIFECYCLE_STATES or target_state not in LIFECYCLE_STATES:
        raise UnifiedWorkContractError("unknown unified work lifecycle state")
    if target_state not in ALLOWED_LIFECYCLE_TRANSITIONS[current_state]:
        raise UnifiedWorkContractError(
            f"transition {current_state} -> {target_state} is not allowed"
        )

    transition = (current_state, target_state)
    if actor_kind == "ai":
        if transition not in AI_ALLOWED_TRANSITIONS:
            raise UnifiedWorkContractError(
                "AI actors may only analyze, plan, and submit a plan for owner approval"
            )
        return
    if actor_kind != "human":
        raise UnifiedWorkContractError("actor_kind must be ai or human")
    if actor_role not in HUMAN_ROLES:
        raise UnifiedWorkContractError("human actor must have a recognized project role")

    if transition == ("awaiting_owner_approval", "approved"):
        if actor_role not in OWNER_ROLES:
            raise UnifiedWorkContractError("only an owner or admin may approve a plan")
        if approval_ref is None:
            raise UnifiedWorkContractError("plan approval requires an approval reference")
        _require_opaque_ref(approval_ref, "approval_ref")

    if target_state in {"ready_for_test", "ready_for_qc", "ready_for_delivery"}:
        _require_evidence(evidence_refs, transition)

    if transition == ("ready_for_delivery", "delivered"):
        if actor_role not in OWNER_ROLES:
            raise UnifiedWorkContractError("only an owner or admin may record delivery acceptance")
        if approval_ref is None:
            raise UnifiedWorkContractError("delivery acceptance requires an approval reference")
        _require_opaque_ref(approval_ref, "approval_ref")


def validate_unified_work_runtime_task_semantics(task: Mapping[str, Any]) -> None:
    """Keep a persisted U14 control record explicitly non-executing.

    JSON Schema constrains the full object shape. This semantic check remains
    separate so callers cannot turn a validated-looking mapping into an
    admission, assignment, reservation, source grant, or execution request by
    bypassing the schema entry point.
    """

    for field_name, expected_value in RUNTIME_TASK_NON_EXECUTING_STATES.items():
        if task.get(field_name) != expected_value:
            raise UnifiedWorkContractError(
                f"runtime task {field_name} must remain {expected_value}"
            )
