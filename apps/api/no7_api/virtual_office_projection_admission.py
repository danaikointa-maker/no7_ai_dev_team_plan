"""Blocked-only P6.2 admission contract for a future virtual-office projection.

The existing P4/P5 records provide no authoritative worker/task state suitable for
an office. This pure module preserves that boundary while recording the missing
persisted authority, safe visual projection, truthfulness, accessibility, source
scope, evidence, and Owner/Admin prerequisites. It selects no source, defines no
mapping, and creates no Phaser scene, UI, asset, route, browser, worker, or
runtime capability. Every valid record remains blocked.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class VirtualOfficeProjectionAdmissionError(ValueError):
    """A P6.2 projection admission record crossed a fail-closed boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
VIRTUAL_OFFICE_PROJECTION_ADMISSION_ID = re.compile(r"^vopa_[a-z0-9][a-z0-9_-]{2,61}$")

ADMISSION_STATE = "blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence"
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")

ADMISSION_FIELDS = frozenset(
    {
        "schema_version",
        "virtual_office_projection_admission_id",
        "mode",
        "admission_state",
        "existing_boundary_binding",
        "authoritative_state_plan",
        "visual_projection_plan",
        "interaction_accessibility_plan",
        "rbac_privacy_refusal_plan",
        "evidence_plan",
        "owner_authorization_gate",
        "implementation_constraints",
        "projection_admission_sha256",
    }
)
EXISTING_BOUNDARY_BINDING_FIELDS = frozenset(
    {
        "p5_board_state",
        "p5_source_state",
        "p5_project_scope",
        "p5_transport_state",
        "p5_websocket_state",
        "p5_live_progress_state",
        "p4_1_local_control_projection_state",
        "p4_2_p4_3_design_projection_state",
        "dashboard_read_model_admission_state",
        "dashboard_demo_e2e_admission_state",
    }
)
AUTHORITATIVE_STATE_PLAN_FIELDS = frozenset(
    {
        "persisted_worker_state_authority_state",
        "persisted_task_state_authority_state",
        "ordered_event_input_contract_state",
        "worker_task_event_linkage_state",
        "source_scope_and_retention_state",
        "source_freshness_and_staleness_state",
        "runtime_or_stream_source_state",
        "cross_project_source_state",
    }
)
VISUAL_PROJECTION_PLAN_FIELDS = frozenset(
    {
        "office_projection_state",
        "event_to_animation_mapping_state",
        "visual_state_transition_state",
        "worker_marker_or_sprite_state",
        "activity_inference_state",
        "idle_animation_activity_claim_state",
        "live_state_claim_state",
        "stale_or_unreachable_behavior_state",
        "demo_to_live_equivalence_state",
    }
)
INTERACTION_ACCESSIBILITY_PLAN_FIELDS = frozenset(
    {
        "navigation_waypoint_state",
        "camera_control_state",
        "reduced_motion_static_projection_state",
        "keyboard_static_fallback_state",
        "reduced_motion_policy_state",
        "target_device_performance_budget_state",
        "browser_accessibility_execution_state",
    }
)
RBAC_PRIVACY_REFUSAL_PLAN_FIELDS = frozenset(
    {
        "project_scope_rbac_contract_state",
        "non_disclosure_requirement",
        "safe_visual_projection_contract_state",
        "refusal_contract_state",
        "raw_event_payload_state",
        "worker_identity_state",
        "task_content_and_assignment_state",
        "actor_identity_and_approval_outcome_state",
        "opaque_document_source_artifact_command_credential_state",
        "cross_project_payload_state",
        "privacy_filter_implementation_state",
        "read_mutation_state",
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
        "phaser_scene_state",
        "isometric_layout_state",
        "sprite_or_asset_selection_state",
        "event_to_animation_reducer_state",
        "navigation_camera_state",
        "office_ui_state",
        "browser_runtime_state",
        "polling_subscription_state",
        "websocket_state",
        "live_progress_state",
        "worker_runtime_state",
        "source_model_shell_test_state",
        "external_dispatch_state",
    }
)

EVIDENCE_SLOT_ORDER = (
    "authoritative_persisted_worker_task_state_and_ordered_event_contract",
    "project_scope_rbac_safe_visual_projection_and_non_disclosure_refusal",
    "truthful_visual_state_stale_unreachable_and_no_activity_inference",
    "event_to_visual_mapping_reduced_motion_static_fallback_and_accessibility_design",
    "target_device_performance_and_browser_accessibility_review",
    "owner_authorization_frontend_source_and_asset_scope",
)
EVIDENCE_SLOT_MODES = {
    "authoritative_persisted_worker_task_state_and_ordered_event_contract": (
        "owner_manual_policy_review"
    ),
    "project_scope_rbac_safe_visual_projection_and_non_disclosure_refusal": (
        "owner_manual_policy_review"
    ),
    "truthful_visual_state_stale_unreachable_and_no_activity_inference": (
        "owner_manual_policy_review"
    ),
    "event_to_visual_mapping_reduced_motion_static_fallback_and_accessibility_design": (
        "owner_manual_policy_review"
    ),
    "target_device_performance_and_browser_accessibility_review": (
        "owner_manual_browser_accessibility_review"
    ),
    "owner_authorization_frontend_source_and_asset_scope": ("owner_manual_source_license_review"),
}

EXPECTED_EXISTING_BOUNDARY_BINDING = {
    "p5_board_state": "persisted_local_control_metadata_only",
    "p5_source_state": "local_control_run_snapshots",
    "p5_project_scope": "one_project_per_request",
    "p5_transport_state": "http_read_only",
    "p5_websocket_state": "not_available",
    "p5_live_progress_state": "not_available",
    "p4_1_local_control_projection_state": "not_authoritative_for_office_state",
    "p4_2_p4_3_design_projection_state": "not_authoritative_for_office_state",
    "dashboard_read_model_admission_state": (
        "blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence"
    ),
    "dashboard_demo_e2e_admission_state": (
        "blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence"
    ),
}
EXPECTED_AUTHORITATIVE_STATE_PLAN = {
    "persisted_worker_state_authority_state": "not_selected",
    "persisted_task_state_authority_state": "not_selected",
    "ordered_event_input_contract_state": "not_selected",
    "worker_task_event_linkage_state": "not_selected",
    "source_scope_and_retention_state": "not_selected",
    "source_freshness_and_staleness_state": "not_selected",
    "runtime_or_stream_source_state": "excluded",
    "cross_project_source_state": "excluded",
}
EXPECTED_VISUAL_PROJECTION_PLAN = {
    "office_projection_state": "not_created",
    "event_to_animation_mapping_state": "not_defined",
    "visual_state_transition_state": "not_defined",
    "worker_marker_or_sprite_state": "not_created",
    "activity_inference_state": "forbidden",
    "idle_animation_activity_claim_state": "forbidden",
    "live_state_claim_state": "not_available",
    "stale_or_unreachable_behavior_state": "required_before_any_implementation",
    "demo_to_live_equivalence_state": "forbidden",
}
EXPECTED_INTERACTION_ACCESSIBILITY_PLAN = {
    "navigation_waypoint_state": "not_defined",
    "camera_control_state": "not_defined",
    "reduced_motion_static_projection_state": "not_created",
    "keyboard_static_fallback_state": "not_created",
    "reduced_motion_policy_state": "required_before_any_implementation",
    "target_device_performance_budget_state": "not_selected",
    "browser_accessibility_execution_state": "not_run",
}
EXPECTED_RBAC_PRIVACY_REFUSAL_PLAN = {
    "project_scope_rbac_contract_state": "not_selected",
    "non_disclosure_requirement": "deny_without_disclosure",
    "safe_visual_projection_contract_state": "not_selected",
    "refusal_contract_state": "not_selected",
    "raw_event_payload_state": "excluded",
    "worker_identity_state": "excluded",
    "task_content_and_assignment_state": "excluded",
    "actor_identity_and_approval_outcome_state": "excluded",
    "opaque_document_source_artifact_command_credential_state": "excluded",
    "cross_project_payload_state": "excluded",
    "privacy_filter_implementation_state": "not_implemented",
    "read_mutation_state": "no_mutation",
}
EXPECTED_IMPLEMENTATION_CONSTRAINTS = {
    "route_registration_state": "not_registered",
    "database_migration_state": "not_created",
    "read_model_materialization_state": "not_created",
    "phaser_scene_state": "not_created",
    "isometric_layout_state": "not_created",
    "sprite_or_asset_selection_state": "not_selected",
    "event_to_animation_reducer_state": "not_created",
    "navigation_camera_state": "not_created",
    "office_ui_state": "not_created",
    "browser_runtime_state": "disabled",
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
        raise VirtualOfficeProjectionAdmissionError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise VirtualOfficeProjectionAdmissionError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise VirtualOfficeProjectionAdmissionError(f"{field_name} must be an object")
    return value


def _require_list(value: object, field_name: str) -> list[object]:
    if not isinstance(value, list):
        raise VirtualOfficeProjectionAdmissionError(f"{field_name} must be a list")
    return value


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise VirtualOfficeProjectionAdmissionError(f"{field_name} must be text")
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise VirtualOfficeProjectionAdmissionError(
            f"{field_name} must be a bounded opaque reference"
        )
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise VirtualOfficeProjectionAdmissionError(
            f"{field_name} must be a lowercase SHA-256 digest"
        )
    return value


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_text_mapping(
    value: object,
    fields: frozenset[str],
    field_name: str,
) -> dict[str, str]:
    mapping = _require_mapping(value, field_name)
    return {
        name: _require_text(mapping.get(name), f"{field_name}.{name}") for name in sorted(fields)
    }


def _canonical_evidence_slots(value: object) -> list[dict[str, str]]:
    slots = _require_list(value, "evidence_plan.evidence_slots")
    canonical_slots: list[dict[str, str]] = []
    for index, slot in enumerate(slots):
        candidate = _require_mapping(slot, f"evidence_plan.evidence_slots[{index}]")
        canonical_slots.append(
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
    return canonical_slots


def _canonical_virtual_office_projection_admission_payload(
    admission: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a digest payload without admitting visual state or an office runtime."""

    evidence_plan = _require_mapping(admission.get("evidence_plan"), "evidence_plan")
    owner_gate = _require_mapping(
        admission.get("owner_authorization_gate"), "owner_authorization_gate"
    )
    eligible_roles = _require_list(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )

    return {
        "admission_state": _require_text(admission.get("admission_state"), "admission_state"),
        "authoritative_state_plan": _canonical_text_mapping(
            admission.get("authoritative_state_plan"),
            AUTHORITATIVE_STATE_PLAN_FIELDS,
            "authoritative_state_plan",
        ),
        "evidence_plan": {
            "collection_state": _require_text(
                evidence_plan.get("collection_state"), "evidence_plan.collection_state"
            ),
            "evidence_slots": _canonical_evidence_slots(evidence_plan.get("evidence_slots")),
        },
        "existing_boundary_binding": _canonical_text_mapping(
            admission.get("existing_boundary_binding"),
            EXISTING_BOUNDARY_BINDING_FIELDS,
            "existing_boundary_binding",
        ),
        "implementation_constraints": _canonical_text_mapping(
            admission.get("implementation_constraints"),
            IMPLEMENTATION_CONSTRAINT_FIELDS,
            "implementation_constraints",
        ),
        "interaction_accessibility_plan": _canonical_text_mapping(
            admission.get("interaction_accessibility_plan"),
            INTERACTION_ACCESSIBILITY_PLAN_FIELDS,
            "interaction_accessibility_plan",
        ),
        "mode": _require_text(admission.get("mode"), "mode"),
        "owner_authorization_gate": {
            "approval_scope": _require_text(
                owner_gate.get("approval_scope"), "owner_authorization_gate.approval_scope"
            ),
            "approval_slot_ref": _require_opaque_ref(
                owner_gate.get("approval_slot_ref"),
                "owner_authorization_gate.approval_slot_ref",
            ),
            "approval_state": _require_text(
                owner_gate.get("approval_state"), "owner_authorization_gate.approval_state"
            ),
            "eligible_roles": [
                _require_text(value, "owner_authorization_gate.eligible_roles")
                for value in eligible_roles
            ],
        },
        "rbac_privacy_refusal_plan": _canonical_text_mapping(
            admission.get("rbac_privacy_refusal_plan"),
            RBAC_PRIVACY_REFUSAL_PLAN_FIELDS,
            "rbac_privacy_refusal_plan",
        ),
        "schema_version": _require_text(admission.get("schema_version"), "schema_version"),
        "virtual_office_projection_admission_id": _require_text(
            admission.get("virtual_office_projection_admission_id"),
            "virtual_office_projection_admission_id",
        ),
        "visual_projection_plan": _canonical_text_mapping(
            admission.get("visual_projection_plan"),
            VISUAL_PROJECTION_PLAN_FIELDS,
            "visual_projection_plan",
        ),
    }


def compute_virtual_office_projection_admission_sha256(admission: Mapping[str, Any]) -> str:
    """Hash the complete blocked P6.2 design without admitting an office projection."""

    payload = _canonical_virtual_office_projection_admission_payload(admission)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _require_expected_mapping(
    value: object,
    expected: Mapping[str, str],
    field_name: str,
) -> Mapping[str, Any]:
    mapping = _require_exact_fields(value, frozenset(expected), field_name)
    for name, expected_value in expected.items():
        if mapping.get(name) != expected_value:
            raise VirtualOfficeProjectionAdmissionError(
                f"{field_name}.{name} must remain {expected_value}"
            )
    return mapping


def validate_virtual_office_projection_admission_semantics(
    admission: Mapping[str, Any],
) -> None:
    """Fail closed until P6.2 has authoritative state and a separately approved scope."""

    record = _require_exact_fields(
        admission, ADMISSION_FIELDS, "virtual office projection admission"
    )
    if record.get("schema_version") != "1.0":
        raise VirtualOfficeProjectionAdmissionError("schema_version must remain 1.0")
    if record.get("mode") != "virtual_office_projection_admission_design_only":
        raise VirtualOfficeProjectionAdmissionError(
            "mode must remain virtual_office_projection_admission_design_only"
        )
    if record.get("admission_state") != ADMISSION_STATE:
        raise VirtualOfficeProjectionAdmissionError("admission_state must remain blocked")
    admission_id = _require_text(
        record.get("virtual_office_projection_admission_id"),
        "virtual_office_projection_admission_id",
    )
    if not VIRTUAL_OFFICE_PROJECTION_ADMISSION_ID.fullmatch(admission_id):
        raise VirtualOfficeProjectionAdmissionError(
            "virtual_office_projection_admission_id must be a bounded design identifier"
        )

    _require_expected_mapping(
        record.get("existing_boundary_binding"),
        EXPECTED_EXISTING_BOUNDARY_BINDING,
        "existing_boundary_binding",
    )
    _require_expected_mapping(
        record.get("authoritative_state_plan"),
        EXPECTED_AUTHORITATIVE_STATE_PLAN,
        "authoritative_state_plan",
    )
    _require_expected_mapping(
        record.get("visual_projection_plan"),
        EXPECTED_VISUAL_PROJECTION_PLAN,
        "visual_projection_plan",
    )
    _require_expected_mapping(
        record.get("interaction_accessibility_plan"),
        EXPECTED_INTERACTION_ACCESSIBILITY_PLAN,
        "interaction_accessibility_plan",
    )
    _require_expected_mapping(
        record.get("rbac_privacy_refusal_plan"),
        EXPECTED_RBAC_PRIVACY_REFUSAL_PLAN,
        "rbac_privacy_refusal_plan",
    )
    _require_expected_mapping(
        record.get("implementation_constraints"),
        EXPECTED_IMPLEMENTATION_CONSTRAINTS,
        "implementation_constraints",
    )

    evidence_plan = _require_exact_fields(
        record.get("evidence_plan"), EVIDENCE_PLAN_FIELDS, "evidence_plan"
    )
    if evidence_plan.get("collection_state") != "not_collected":
        raise VirtualOfficeProjectionAdmissionError(
            "evidence_plan.collection_state must remain not_collected"
        )
    evidence_slots = _require_list(
        evidence_plan.get("evidence_slots"), "evidence_plan.evidence_slots"
    )
    if len(evidence_slots) != len(EVIDENCE_SLOT_ORDER):
        raise VirtualOfficeProjectionAdmissionError(
            "evidence_plan.evidence_slots must have the canonical length"
        )
    for index, slot_id in enumerate(EVIDENCE_SLOT_ORDER):
        slot = _require_exact_fields(
            evidence_slots[index], EVIDENCE_SLOT_FIELDS, f"evidence_plan.evidence_slots[{index}]"
        )
        if slot.get("slot_id") != slot_id:
            raise VirtualOfficeProjectionAdmissionError(
                "evidence_plan.evidence_slots must keep canonical order"
            )
        if slot.get("collection_mode") != EVIDENCE_SLOT_MODES[slot_id]:
            raise VirtualOfficeProjectionAdmissionError(
                "evidence_plan slot collection_mode is not approved"
            )
        if slot.get("collection_state") != "not_collected":
            raise VirtualOfficeProjectionAdmissionError(
                "evidence_plan slot must remain not_collected"
            )
        _require_opaque_ref(slot.get("slot_ref"), f"evidence_plan.evidence_slots[{index}].slot_ref")

    owner_gate = _require_exact_fields(
        record.get("owner_authorization_gate"),
        OWNER_AUTHORIZATION_GATE_FIELDS,
        "owner_authorization_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise VirtualOfficeProjectionAdmissionError(
            "owner_authorization_gate approval must remain not_recorded"
        )
    eligible_roles = _require_list(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )
    if tuple(eligible_roles) != ELIGIBLE_APPROVER_ROLES:
        raise VirtualOfficeProjectionAdmissionError(
            "owner_authorization_gate.eligible_roles must keep canonical order"
        )
    _require_opaque_ref(
        owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
    )
    if (
        owner_gate.get("approval_scope")
        != "one_virtual_office_projection_contract_one_persisted_authoritative_state_model"
    ):
        raise VirtualOfficeProjectionAdmissionError(
            "owner_authorization_gate approval_scope is not approved"
        )

    expected_digest = compute_virtual_office_projection_admission_sha256(record)
    actual_digest = _require_sha256(
        record.get("projection_admission_sha256"), "projection_admission_sha256"
    )
    if actual_digest != expected_digest:
        raise VirtualOfficeProjectionAdmissionError(
            "projection_admission_sha256 does not bind the blocked design"
        )


def virtual_office_projection_admission_state(admission: Mapping[str, Any]) -> str:
    """Return the sole blocked state; it cannot create an office or an animation reducer."""

    validate_virtual_office_projection_admission_semantics(admission)
    return ADMISSION_STATE
