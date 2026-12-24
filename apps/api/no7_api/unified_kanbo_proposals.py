"""Approval-bound, non-executing Kanbo task proposals for unified work.

This module validates a proposal only. It has no Kanbo client, HTTP endpoint,
webhook, queue, database write, source access, shell, worker, GitHub, release,
or deployment capability. The contract fixes ``adapter_state`` to ``disabled``.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from no7_api.unified_work import OPAQUE_REF


class UnifiedKanboProposalError(ValueError):
    """A Kanbo task proposal crossed a fail-closed planning boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
COMMAND_ID = re.compile(r"^ukcp_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_ITEM_ID = re.compile(r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$")
PLAN_ID = re.compile(r"^uwp_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_PACKAGE_ID = re.compile(r"^wp_[a-z0-9][a-z0-9_-]{2,61}$")
OWNER_ROLES = frozenset({"owner", "admin"})

PROPOSAL_FIELDS = frozenset(
    {
        "schema_version",
        "command_id",
        "mode",
        "target_system",
        "operation",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "work_package_id",
        "plan_snapshot_sha256",
        "task_brief_ref",
        "acceptance_ref",
        "kanbo_destination",
        "idempotency_key",
        "proposed_by",
        "approval",
        "proposed_at",
        "adapter_state",
        "proposal_sha256",
    }
)
DESTINATION_FIELDS = frozenset(
    {"workspace_ref", "project_ref", "selected_by_user_id", "selector_role", "selected_at"}
)
PROPOSER_FIELDS = frozenset({"actor_kind", "actor_ref"})
APPROVAL_FIELDS = frozenset(
    {"approval_ref", "approver_user_id", "approver_role", "decision", "decided_at"}
)


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise UnifiedKanboProposalError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise UnifiedKanboProposalError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise UnifiedKanboProposalError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise UnifiedKanboProposalError(f"{field_name} must be a lowercase SHA-256 digest")
    return value


def _require_uuid(value: object, field_name: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise UnifiedKanboProposalError(f"{field_name} must be a UUID") from error


def _as_utc(value: object, field_name: str) -> datetime:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise UnifiedKanboProposalError(
                f"{field_name} must be an ISO-8601 timestamp"
            ) from error
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise UnifiedKanboProposalError(f"{field_name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None:
        raise UnifiedKanboProposalError(f"{field_name} must include a timezone")
    return parsed.astimezone(UTC)


def _timestamp(value: object, field_name: str) -> str:
    return _as_utc(value, field_name).isoformat().replace("+00:00", "Z")


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_proposal_payload(proposal: Mapping[str, Any]) -> dict[str, Any]:
    destination = proposal.get("kanbo_destination")
    proposer = proposal.get("proposed_by")
    approval = proposal.get("approval")
    if not isinstance(destination, Mapping):
        raise UnifiedKanboProposalError("kanbo_destination must be an object")
    if not isinstance(proposer, Mapping):
        raise UnifiedKanboProposalError("proposed_by must be an object")
    if not isinstance(approval, Mapping):
        raise UnifiedKanboProposalError("approval must be an object")

    return {
        "acceptance_ref": _require_opaque_ref(proposal.get("acceptance_ref"), "acceptance_ref"),
        "adapter_state": str(proposal.get("adapter_state", "")),
        "approval": {
            "approval_ref": _require_opaque_ref(
                approval.get("approval_ref"), "approval.approval_ref"
            ),
            "approver_role": str(approval.get("approver_role", "")),
            "approver_user_id": str(
                _require_uuid(approval.get("approver_user_id"), "approval.user")
            ),
            "decided_at": _timestamp(approval.get("decided_at"), "approval.decided_at"),
            "decision": str(approval.get("decision", "")),
        },
        "command_id": str(proposal.get("command_id", "")),
        "idempotency_key": str(_require_uuid(proposal.get("idempotency_key"), "idempotency_key")),
        "kanbo_destination": {
            "project_ref": _require_opaque_ref(
                destination.get("project_ref"), "kanbo_destination.project_ref"
            ),
            "selected_at": _timestamp(
                destination.get("selected_at"), "kanbo_destination.selected_at"
            ),
            "selected_by_user_id": str(
                _require_uuid(
                    destination.get("selected_by_user_id"),
                    "kanbo_destination.selected_by_user_id",
                )
            ),
            "selector_role": str(destination.get("selector_role", "")),
            "workspace_ref": _require_opaque_ref(
                destination.get("workspace_ref"), "kanbo_destination.workspace_ref"
            ),
        },
        "mode": str(proposal.get("mode", "")),
        "no7_project_id": str(_require_uuid(proposal.get("no7_project_id"), "no7_project_id")),
        "operation": str(proposal.get("operation", "")),
        "plan_id": str(proposal.get("plan_id", "")),
        "plan_snapshot_sha256": _require_sha256(
            proposal.get("plan_snapshot_sha256"), "plan_snapshot_sha256"
        ),
        "proposed_at": _timestamp(proposal.get("proposed_at"), "proposed_at"),
        "proposed_by": {
            "actor_kind": str(proposer.get("actor_kind", "")),
            "actor_ref": _require_opaque_ref(proposer.get("actor_ref"), "proposed_by.actor_ref"),
        },
        "schema_version": str(proposal.get("schema_version", "")),
        "target_system": str(proposal.get("target_system", "")),
        "task_brief_ref": _require_opaque_ref(proposal.get("task_brief_ref"), "task_brief_ref"),
        "tenant_id": str(_require_uuid(proposal.get("tenant_id"), "tenant_id")),
        "work_item_id": str(proposal.get("work_item_id", "")),
        "work_package_id": str(proposal.get("work_package_id", "")),
    }


def compute_kanbo_command_proposal_sha256(proposal: Mapping[str, Any]) -> str:
    """Return a digest binding the approved destination and every safe proposal field."""
    return hashlib.sha256(_canonical_json(_canonical_proposal_payload(proposal))).hexdigest()


def validate_unified_work_kanbo_proposal_semantics(proposal: Mapping[str, Any]) -> None:
    """Validate an approved command proposal while retaining a disabled adapter."""
    proposal = _require_exact_fields(proposal, PROPOSAL_FIELDS, "Kanbo command proposal")
    if proposal.get("schema_version") != "1.0":
        raise UnifiedKanboProposalError("proposal schema_version is not supported")
    if not isinstance(proposal.get("command_id"), str) or not COMMAND_ID.fullmatch(
        proposal["command_id"]
    ):
        raise UnifiedKanboProposalError("command_id is invalid")
    if proposal.get("mode") != "proposal_only":
        raise UnifiedKanboProposalError("proposal mode must remain proposal_only")
    if proposal.get("target_system") != "kanbo":
        raise UnifiedKanboProposalError("target_system must remain kanbo")
    if proposal.get("operation") != "create_task":
        raise UnifiedKanboProposalError("operation must remain create_task")
    if proposal.get("adapter_state") != "disabled":
        raise UnifiedKanboProposalError("Kanbo adapter state must remain disabled")

    _require_uuid(proposal.get("tenant_id"), "tenant_id")
    _require_uuid(proposal.get("no7_project_id"), "no7_project_id")
    _require_uuid(proposal.get("idempotency_key"), "idempotency_key")
    if not isinstance(proposal.get("work_item_id"), str) or not WORK_ITEM_ID.fullmatch(
        proposal["work_item_id"]
    ):
        raise UnifiedKanboProposalError("work_item_id is invalid")
    if not isinstance(proposal.get("plan_id"), str) or not PLAN_ID.fullmatch(proposal["plan_id"]):
        raise UnifiedKanboProposalError("plan_id is invalid")
    if not isinstance(proposal.get("work_package_id"), str) or not WORK_PACKAGE_ID.fullmatch(
        proposal["work_package_id"]
    ):
        raise UnifiedKanboProposalError("work_package_id is invalid")
    _require_sha256(proposal.get("plan_snapshot_sha256"), "plan_snapshot_sha256")
    _require_opaque_ref(proposal.get("task_brief_ref"), "task_brief_ref")
    _require_opaque_ref(proposal.get("acceptance_ref"), "acceptance_ref")
    proposed_at = _as_utc(proposal.get("proposed_at"), "proposed_at")

    destination = _require_exact_fields(
        proposal.get("kanbo_destination"), DESTINATION_FIELDS, "kanbo_destination"
    )
    _require_opaque_ref(destination.get("workspace_ref"), "kanbo_destination.workspace_ref")
    _require_opaque_ref(destination.get("project_ref"), "kanbo_destination.project_ref")
    _require_uuid(destination.get("selected_by_user_id"), "kanbo_destination.selected_by_user_id")
    if destination.get("selector_role") not in OWNER_ROLES:
        raise UnifiedKanboProposalError("Kanbo destination must be selected by an owner or admin")
    selected_at = _as_utc(destination.get("selected_at"), "kanbo_destination.selected_at")

    proposer = _require_exact_fields(proposal.get("proposed_by"), PROPOSER_FIELDS, "proposed_by")
    if proposer.get("actor_kind") not in {"ai", "human"}:
        raise UnifiedKanboProposalError("proposed_by.actor_kind is not supported")
    _require_opaque_ref(proposer.get("actor_ref"), "proposed_by.actor_ref")

    approval = _require_exact_fields(proposal.get("approval"), APPROVAL_FIELDS, "approval")
    _require_opaque_ref(approval.get("approval_ref"), "approval.approval_ref")
    _require_uuid(approval.get("approver_user_id"), "approval.approver_user_id")
    if approval.get("approver_role") not in OWNER_ROLES:
        raise UnifiedKanboProposalError("proposal approval must come from an owner or admin")
    if approval.get("decision") != "approved":
        raise UnifiedKanboProposalError("proposal approval decision must be approved")
    decided_at = _as_utc(approval.get("decided_at"), "approval.decided_at")
    if selected_at > decided_at:
        raise UnifiedKanboProposalError("Kanbo destination must be selected before approval")
    if decided_at < proposed_at:
        raise UnifiedKanboProposalError("proposal cannot be approved before it is proposed")

    actual_digest = _require_sha256(proposal.get("proposal_sha256"), "proposal_sha256")
    expected_digest = compute_kanbo_command_proposal_sha256(proposal)
    if actual_digest != expected_digest:
        raise UnifiedKanboProposalError("proposal_sha256 does not match canonical proposal")


def kanbo_adapter_execution_state(proposal: Mapping[str, Any]) -> str:
    """Return the only permitted adapter state; no adapter execution is implemented."""
    validate_unified_work_kanbo_proposal_semantics(proposal)
    return "disabled"
