"""Blocked-only admission contract for dashboard read-model expansion.

P5.1/P5.2 expose only a project-scoped, persisted local-control checkpoint
index. This pure module records the prerequisites for a different dashboard
surface without selecting a source, exposing data, registering a route,
materialising a read model, polling, subscribing, or claiming lifecycle/live
state. Every valid record remains blocked.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class DashboardReadModelAdmissionError(ValueError):
    """A proposed dashboard expansion crossed the P5 read-model boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
DASHBOARD_READ_MODEL_ADMISSION_ID = re.compile(r"^drma_[a-z0-9][a-z0-9_-]{2,61}$")

ADMISSION_FIELDS = frozenset(
    {
        "schema_version",
        "dashboard_read_model_admission_id",
        "mode",
        "admission_state",
        "p5_binding",
        "surface_admission_matrix",
        "query_and_freshness_plan",
        "rbac_and_refusal_plan",
        "privacy_boundary",
        "evidence_plan",
        "owner_authorization_gate",
        "implementation_constraints",
        "admission_sha256",
    }
)
P5_BINDING_FIELDS = frozenset(
    {
        "board_state",
        "source_state",
        "project_scope",
        "transport_state",
        "websocket_state",
        "live_progress_state",
        "p4_2_p4_3_design_data_state",
    }
)
SURFACE_ADMISSION_FIELDS = frozenset(
    {
        "surface_id",
        "admission_state",
        "authoritative_source_state",
        "scope_rbac_contract_state",
        "safe_projection_contract_state",
        "refusal_contract_state",
        "implementation_state",
    }
)
QUERY_AND_FRESHNESS_PLAN_FIELDS = frozenset(
    {
        "server_filter_contract_state",
        "ordering_contract_state",
        "freshness_contract_state",
        "empty_result_semantics_state",
        "pagination_or_cursor_contract_state",
        "live_state",
    }
)
RBAC_AND_REFUSAL_PLAN_FIELDS = frozenset(
    {
        "existing_project_rbac_reuse_requirement",
        "aggregate_scope_rbac_contract_state",
        "non_disclosure_requirement",
        "authorization_state",
        "read_mutation_state",
    }
)
PRIVACY_BOUNDARY_FIELDS = frozenset(
    {
        "safe_projection_contract_state",
        "raw_event_payload_state",
        "actor_identity_and_approval_outcome_state",
        "opaque_document_source_artifact_command_credential_state",
        "worker_log_identity_test_state",
        "cross_project_payload_state",
        "privacy_filter_implementation_state",
    }
)
EVIDENCE_PLAN_FIELDS = frozenset({"collection_state", "evidence_slots"})
EVIDENCE_SLOT_FIELDS = frozenset({"slot_id", "slot_ref", "collection_mode", "collection_state"})
OWNER_AUTHORIZATION_GATE_FIELDS = frozenset(
    {"approval_state", "eligible_roles", "approval_slot_ref", "approval_scope"}
)
IMPLEMENTATION_CONSTRAINT_FIELDS = frozenset(
    {
        "route_registration_state",
        "database_migration_state",
        "read_model_materialization_state",
        "polling_subscription_state",
        "websocket_state",
        "live_progress_state",
        "worker_runtime_state",
        "source_model_shell_test_state",
        "external_dispatch_state",
    }
)

ADMISSION_STATE = "blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence"
SURFACE_ORDER = (
    "campus_or_tenant_aggregate",
    "task_or_worker_inspector",
    "activity_or_log_timeline",
    "remote_search_or_alerts",
    "roles_or_assignment_view",
    "approval_console",
)
EVIDENCE_SLOT_ORDER = (
    "authoritative_persisted_source_and_materialization",
    "scope_rbac_and_non_disclosure_refusal",
    "safe_projection_and_privacy_refusal",
    "query_order_freshness_empty_semantics",
    "owner_product_browser_accessibility_review",
)
EVIDENCE_SLOT_MODES = {
    "authoritative_persisted_source_and_materialization": "owner_manual_policy_review",
    "scope_rbac_and_non_disclosure_refusal": "owner_manual_policy_review",
    "safe_projection_and_privacy_refusal": "owner_manual_policy_review",
    "query_order_freshness_empty_semantics": "owner_manual_policy_review",
    "owner_product_browser_accessibility_review": "owner_manual_browser_accessibility_review",
}
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")

EXPECTED_P5_BINDING = {
    "board_state": "persisted_local_control_metadata_only",
    "source_state": "local_control_run_snapshots",
    "project_scope": "one_project_per_request",
    "transport_state": "http_read_only",
    "websocket_state": "not_available",
    "live_progress_state": "not_available",
    "p4_2_p4_3_design_data_state": "not_authoritative_for_dashboard_data",
}
EXPECTED_QUERY_AND_FRESHNESS_PLAN = {
    "server_filter_contract_state": "not_selected",
    "ordering_contract_state": "not_selected",
    "freshness_contract_state": "not_selected",
    "empty_result_semantics_state": "not_selected",
    "pagination_or_cursor_contract_state": "not_selected",
    "live_state": "not_available",
}
EXPECTED_RBAC_AND_REFUSAL_PLAN = {
    "existing_project_rbac_reuse_requirement": "required_when_project_scoped",
    "aggregate_scope_rbac_contract_state": "not_selected",
    "non_disclosure_requirement": "deny_without_disclosure",
    "authorization_state": "not_authorized",
    "read_mutation_state": "no_mutation",
}
EXPECTED_PRIVACY_BOUNDARY = {
    "safe_projection_contract_state": "not_selected",
    "raw_event_payload_state": "excluded",
    "actor_identity_and_approval_outcome_state": "excluded",
    "opaque_document_source_artifact_command_credential_state": "excluded",
    "worker_log_identity_test_state": "excluded",
    "cross_project_payload_state": "excluded",
    "privacy_filter_implementation_state": "not_implemented",
}
EXPECTED_IMPLEMENTATION_CONSTRAINTS = {
    "route_registration_state": "not_registered",
    "database_migration_state": "not_created",
    "read_model_materialization_state": "not_created",
    "polling_subscription_state": "not_created",
    "websocket_state": "not_available",
    "live_progress_state": "not_available",
    "worker_runtime_state": "disabled",
    "source_model_shell_test_state": "disabled",
    "external_dispatch_state": "disabled",
}


def _require_exact_fields(
    value: object,
    expected_fields: frozenset[str],
    field_name: str,
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise DashboardReadModelAdmissionError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise DashboardReadModelAdmissionError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise DashboardReadModelAdmissionError(f"{field_name} must be an object")
    return value


def _require_sequence(value: object, field_name: str) -> Sequence[object]:
    # The design is a JSON contract: accepting a Python tuple through the
    # direct semantic helper would create a representation the schema rejects.
    if not isinstance(value, list):
        raise DashboardReadModelAdmissionError(f"{field_name} must be a list")
    return value


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise DashboardReadModelAdmissionError(f"{field_name} must be text")
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise DashboardReadModelAdmissionError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise DashboardReadModelAdmissionError(f"{field_name} must be a lowercase SHA-256 digest")
    return value


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_dashboard_read_model_admission_payload(
    admission: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a digest payload without accepting runtime or source data."""

    p5_binding = _require_mapping(admission.get("p5_binding"), "p5_binding")
    query_plan = _require_mapping(
        admission.get("query_and_freshness_plan"), "query_and_freshness_plan"
    )
    rbac_plan = _require_mapping(admission.get("rbac_and_refusal_plan"), "rbac_and_refusal_plan")
    privacy_boundary = _require_mapping(admission.get("privacy_boundary"), "privacy_boundary")
    evidence_plan = _require_mapping(admission.get("evidence_plan"), "evidence_plan")
    owner_gate = _require_mapping(
        admission.get("owner_authorization_gate"), "owner_authorization_gate"
    )
    constraints = _require_mapping(
        admission.get("implementation_constraints"), "implementation_constraints"
    )
    surfaces = _require_sequence(
        admission.get("surface_admission_matrix"), "surface_admission_matrix"
    )
    evidence_slots = _require_sequence(evidence_plan.get("evidence_slots"), "evidence_slots")
    eligible_roles = _require_sequence(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )

    canonical_surfaces: list[dict[str, str]] = []
    for index, surface in enumerate(surfaces):
        candidate = _require_mapping(surface, f"surface_admission_matrix[{index}]")
        canonical_surfaces.append(
            {
                "admission_state": _require_text(
                    candidate.get("admission_state"),
                    f"surface_admission_matrix[{index}].admission_state",
                ),
                "authoritative_source_state": _require_text(
                    candidate.get("authoritative_source_state"),
                    f"surface_admission_matrix[{index}].authoritative_source_state",
                ),
                "implementation_state": _require_text(
                    candidate.get("implementation_state"),
                    f"surface_admission_matrix[{index}].implementation_state",
                ),
                "refusal_contract_state": _require_text(
                    candidate.get("refusal_contract_state"),
                    f"surface_admission_matrix[{index}].refusal_contract_state",
                ),
                "safe_projection_contract_state": _require_text(
                    candidate.get("safe_projection_contract_state"),
                    f"surface_admission_matrix[{index}].safe_projection_contract_state",
                ),
                "scope_rbac_contract_state": _require_text(
                    candidate.get("scope_rbac_contract_state"),
                    f"surface_admission_matrix[{index}].scope_rbac_contract_state",
                ),
                "surface_id": _require_text(
                    candidate.get("surface_id"), f"surface_admission_matrix[{index}].surface_id"
                ),
            }
        )

    canonical_evidence_slots: list[dict[str, str]] = []
    for index, slot in enumerate(evidence_slots):
        candidate = _require_mapping(slot, f"evidence_plan.evidence_slots[{index}]")
        canonical_evidence_slots.append(
            {
                "collection_mode": _require_text(
                    candidate.get("collection_mode"),
                    f"evidence_plan.evidence_slots[{index}].collection_mode",
                ),
                "collection_state": _require_text(
                    candidate.get("collection_state"),
                    f"evidence_plan.evidence_slots[{index}].collection_state",
                ),
                "slot_id": _require_text(
                    candidate.get("slot_id"), f"evidence_plan.evidence_slots[{index}].slot_id"
                ),
                "slot_ref": _require_opaque_ref(
                    candidate.get("slot_ref"), f"evidence_plan.evidence_slots[{index}].slot_ref"
                ),
            }
        )

    return {
        "admission_state": _require_text(admission.get("admission_state"), "admission_state"),
        "dashboard_read_model_admission_id": _require_text(
            admission.get("dashboard_read_model_admission_id"),
            "dashboard_read_model_admission_id",
        ),
        "evidence_plan": {
            "collection_state": _require_text(
                evidence_plan.get("collection_state"), "evidence_plan.collection_state"
            ),
            "evidence_slots": canonical_evidence_slots,
        },
        "implementation_constraints": {
            field_name: _require_text(
                constraints.get(field_name), f"implementation_constraints.{field_name}"
            )
            for field_name in sorted(IMPLEMENTATION_CONSTRAINT_FIELDS)
        },
        "mode": _require_text(admission.get("mode"), "mode"),
        "owner_authorization_gate": {
            "approval_scope": _require_text(owner_gate.get("approval_scope"), "approval_scope"),
            "approval_slot_ref": _require_opaque_ref(
                owner_gate.get("approval_slot_ref"), "approval_slot_ref"
            ),
            "approval_state": _require_text(owner_gate.get("approval_state"), "approval_state"),
            "eligible_roles": [
                _require_text(value, "owner_authorization_gate.eligible_roles")
                for value in eligible_roles
            ],
        },
        "p5_binding": {
            field_name: _require_text(p5_binding.get(field_name), f"p5_binding.{field_name}")
            for field_name in sorted(P5_BINDING_FIELDS)
        },
        "privacy_boundary": {
            field_name: _require_text(
                privacy_boundary.get(field_name), f"privacy_boundary.{field_name}"
            )
            for field_name in sorted(PRIVACY_BOUNDARY_FIELDS)
        },
        "query_and_freshness_plan": {
            field_name: _require_text(
                query_plan.get(field_name), f"query_and_freshness_plan.{field_name}"
            )
            for field_name in sorted(QUERY_AND_FRESHNESS_PLAN_FIELDS)
        },
        "rbac_and_refusal_plan": {
            field_name: _require_text(
                rbac_plan.get(field_name), f"rbac_and_refusal_plan.{field_name}"
            )
            for field_name in sorted(RBAC_AND_REFUSAL_PLAN_FIELDS)
        },
        "schema_version": _require_text(admission.get("schema_version"), "schema_version"),
        "surface_admission_matrix": canonical_surfaces,
    }


def compute_dashboard_read_model_admission_sha256(admission: Mapping[str, Any]) -> str:
    """Hash the complete blocked design, including future evidence slot labels."""

    payload = _canonical_dashboard_read_model_admission_payload(admission)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _require_expected_mapping(
    value: object,
    expected: Mapping[str, str],
    field_name: str,
) -> Mapping[str, Any]:
    mapping = _require_exact_fields(value, frozenset(expected), field_name)
    for name, expected_value in expected.items():
        if mapping.get(name) != expected_value:
            raise DashboardReadModelAdmissionError(
                f"{field_name}.{name} must remain {expected_value}"
            )
    return mapping


def validate_dashboard_read_model_admission_semantics(admission: Mapping[str, Any]) -> None:
    """Fail closed until a separately authorized source/RBAC/privacy contract exists."""

    record = _require_exact_fields(admission, ADMISSION_FIELDS, "dashboard admission")
    if record.get("schema_version") != "1.0":
        raise DashboardReadModelAdmissionError("schema_version must remain 1.0")
    if record.get("mode") != "dashboard_read_model_admission_design_only":
        raise DashboardReadModelAdmissionError(
            "mode must remain dashboard_read_model_admission_design_only"
        )
    if record.get("admission_state") != ADMISSION_STATE:
        raise DashboardReadModelAdmissionError("admission_state must remain blocked")
    admission_id = _require_text(
        record.get("dashboard_read_model_admission_id"), "dashboard_read_model_admission_id"
    )
    if not DASHBOARD_READ_MODEL_ADMISSION_ID.fullmatch(admission_id):
        raise DashboardReadModelAdmissionError(
            "dashboard_read_model_admission_id must be a bounded design identifier"
        )

    _require_expected_mapping(record.get("p5_binding"), EXPECTED_P5_BINDING, "p5_binding")
    _require_expected_mapping(
        record.get("query_and_freshness_plan"),
        EXPECTED_QUERY_AND_FRESHNESS_PLAN,
        "query_and_freshness_plan",
    )
    _require_expected_mapping(
        record.get("rbac_and_refusal_plan"),
        EXPECTED_RBAC_AND_REFUSAL_PLAN,
        "rbac_and_refusal_plan",
    )
    _require_expected_mapping(
        record.get("privacy_boundary"), EXPECTED_PRIVACY_BOUNDARY, "privacy_boundary"
    )
    _require_expected_mapping(
        record.get("implementation_constraints"),
        EXPECTED_IMPLEMENTATION_CONSTRAINTS,
        "implementation_constraints",
    )

    surfaces = _require_sequence(record.get("surface_admission_matrix"), "surface_admission_matrix")
    if len(surfaces) != len(SURFACE_ORDER):
        raise DashboardReadModelAdmissionError(
            "surface_admission_matrix must have the canonical length"
        )
    for index, surface_id in enumerate(SURFACE_ORDER):
        surface = _require_exact_fields(
            surfaces[index], SURFACE_ADMISSION_FIELDS, f"surface_admission_matrix[{index}]"
        )
        expected_surface = {
            "surface_id": surface_id,
            "admission_state": "blocked_pending_authoritative_contract",
            "authoritative_source_state": "not_selected",
            "scope_rbac_contract_state": "not_selected",
            "safe_projection_contract_state": "not_selected",
            "refusal_contract_state": "not_selected",
            "implementation_state": "not_implemented",
        }
        if dict(surface) != expected_surface:
            raise DashboardReadModelAdmissionError(
                "surface_admission_matrix must keep canonical blocked entries and order"
            )

    evidence_plan = _require_exact_fields(
        record.get("evidence_plan"), EVIDENCE_PLAN_FIELDS, "evidence_plan"
    )
    if evidence_plan.get("collection_state") != "not_collected":
        raise DashboardReadModelAdmissionError(
            "evidence_plan.collection_state must remain not_collected"
        )
    evidence_slots = _require_sequence(
        evidence_plan.get("evidence_slots"), "evidence_plan.evidence_slots"
    )
    if len(evidence_slots) != len(EVIDENCE_SLOT_ORDER):
        raise DashboardReadModelAdmissionError(
            "evidence_plan.evidence_slots must have canonical length"
        )
    for index, slot_id in enumerate(EVIDENCE_SLOT_ORDER):
        slot = _require_exact_fields(
            evidence_slots[index], EVIDENCE_SLOT_FIELDS, f"evidence_plan.evidence_slots[{index}]"
        )
        if slot.get("slot_id") != slot_id:
            raise DashboardReadModelAdmissionError(
                "evidence_plan.evidence_slots must keep canonical order"
            )
        if slot.get("collection_mode") != EVIDENCE_SLOT_MODES[slot_id]:
            raise DashboardReadModelAdmissionError(
                "evidence_plan slot collection_mode is not approved"
            )
        if slot.get("collection_state") != "not_collected":
            raise DashboardReadModelAdmissionError("evidence_plan slot must remain not_collected")
        _require_opaque_ref(slot.get("slot_ref"), f"evidence_plan.evidence_slots[{index}].slot_ref")

    owner_gate = _require_exact_fields(
        record.get("owner_authorization_gate"),
        OWNER_AUTHORIZATION_GATE_FIELDS,
        "owner_authorization_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise DashboardReadModelAdmissionError(
            "owner_authorization_gate approval must remain not_recorded"
        )
    eligible_roles = _require_sequence(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )
    if tuple(eligible_roles) != ELIGIBLE_APPROVER_ROLES:
        raise DashboardReadModelAdmissionError(
            "owner_authorization_gate.eligible_roles must keep canonical order"
        )
    _require_opaque_ref(
        owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
    )
    if (
        owner_gate.get("approval_scope")
        != "one_dashboard_extension_contract_one_persisted_authoritative_source"
    ):
        raise DashboardReadModelAdmissionError(
            "owner_authorization_gate approval_scope is not approved"
        )

    expected_digest = compute_dashboard_read_model_admission_sha256(record)
    if _require_sha256(record.get("admission_sha256"), "admission_sha256") != expected_digest:
        raise DashboardReadModelAdmissionError("admission_sha256 does not bind the blocked design")


def dashboard_read_model_admission_state(admission: Mapping[str, Any]) -> str:
    """Return the sole valid state; it is not a read grant or implementation result."""

    validate_dashboard_read_model_admission_semantics(admission)
    return ADMISSION_STATE
