"""Read-only, proposal-only dependency topology for Unified Work plans.

This module validates one existing Unified Work plan and derives deterministic
DAG layers for review. It never writes a queue, creates a worker assignment,
reads source or artifacts, changes lifecycle state, invokes a shell, or starts
execution. A topology report remains a planning aid even when the underlying
plan carries a human approval record.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from jsonschema.exceptions import ValidationError

from no7_api.contracts import validate_unified_work_plan
from no7_api.unified_work import UnifiedWorkContractError

TOPOLOGY_REPORT_VERSION = 1
TOPOLOGY_REPORT_STATE = "proposal_only_not_scheduled"


class UnifiedWorkTopologyError(ValueError):
    """A plan cannot safely produce a deterministic proposal-only topology."""


def _validated_plan(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Validate a concrete plan before deriving a review-only projection."""

    if not isinstance(plan, dict):
        raise UnifiedWorkTopologyError("unified work topology requires a JSON object plan")
    try:
        validate_unified_work_plan(plan)
    except (ValidationError, UnifiedWorkContractError) as error:
        raise UnifiedWorkTopologyError(
            "unified work topology requires a contract-valid proposal-only plan"
        ) from error
    return plan


def _canonical_plan_sha256(plan: Mapping[str, Any]) -> str:
    """Fingerprint the full validated metadata plan without normalizing package order."""

    try:
        encoded = json.dumps(
            plan,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise UnifiedWorkTopologyError("unified work plan must be strict JSON") from error
    return hashlib.sha256(encoded).hexdigest()


def _dependency_layers(plan: Mapping[str, Any]) -> list[list[str]]:
    """Return stable topological layers after the plan contract has been validated."""

    packages = plan["work_packages"]
    dependencies = {package["package_id"]: frozenset(package["depends_on"]) for package in packages}
    remaining = set(dependencies)
    resolved: set[str] = set()
    layers: list[list[str]] = []

    while remaining:
        layer = sorted(
            package_id for package_id in remaining if dependencies[package_id].issubset(resolved)
        )
        if not layer:
            raise UnifiedWorkTopologyError(
                "unified work topology cannot resolve the validated dependency graph"
            )
        layers.append(layer)
        resolved.update(layer)
        remaining.difference_update(layer)
    return layers


def unified_work_plan_topology(plan: Mapping[str, Any]) -> dict[str, Any]:
    """Build a deterministic review report without admitting any scheduled work.

    The report intentionally exposes only plan/package identifiers and derived
    ordering. Opaque references, evidence gates, approval references, source
    references and artifact details remain in the original plan and are not
    echoed into the projection.
    """

    validated_plan = _validated_plan(plan)
    layers = _dependency_layers(validated_plan)
    return {
        "report_version": TOPOLOGY_REPORT_VERSION,
        "report_state": TOPOLOGY_REPORT_STATE,
        "plan_id": validated_plan["plan_id"],
        "plan_sha256": _canonical_plan_sha256(validated_plan),
        "plan_status": validated_plan["status"],
        "risk_class": validated_plan["risk_class"],
        "package_count": len(validated_plan["work_packages"]),
        "dependency_layers": [
            {"layer": index, "package_ids": package_ids} for index, package_ids in enumerate(layers)
        ],
        "queue_state": "not_created",
        "worker_assignment_state": "not_created",
        "execution_state": "disabled",
        "source_access_state": "not_granted",
    }
