"""Blocked-only P6.1 admission contract for a future virtual-office scene architecture.

No canonical frontend source, revision, license, asset scope, state input, or
Owner/Admin decision currently admits an office scene. This pure module records
that absence without importing a source, installing Phaser, choosing assets, or
creating an isometric layout, route, UI, browser, worker, or runtime. Every
valid record remains blocked.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class VirtualOfficeSceneArchitectureAdmissionError(ValueError):
    """A P6.1 scene-architecture record crossed a fail-closed boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION_ID = re.compile(r"^vosaa_[a-z0-9][a-z0-9_-]{2,61}$")

ADMISSION_STATE = (
    "blocked_pending_authoritative_state_frontend_source_asset_license_and_owner_evidence"
)
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")

ADMISSION_FIELDS = frozenset(
    {
        "schema_version",
        "virtual_office_scene_architecture_admission_id",
        "mode",
        "admission_state",
        "existing_boundary_binding",
        "frontend_source_plan",
        "scene_architecture_plan",
        "truthfulness_accessibility_plan",
        "rbac_privacy_refusal_plan",
        "evidence_plan",
        "owner_authorization_gate",
        "implementation_constraints",
        "scene_architecture_admission_sha256",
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
        "p4_1_local_control_scene_input_state",
        "p4_2_p4_3_design_scene_input_state",
        "unified_gateway_office_route_state",
        "virtual_office_projection_admission_state",
    }
)
FRONTEND_SOURCE_PLAN_FIELDS = frozenset(
    {
        "canonical_frontend_source_state",
        "source_provenance_state",
        "source_license_state",
        "derivative_deployment_permission_state",
        "approved_revision_or_digest_state",
        "frontend_build_contract_state",
        "office_base_path_contract_state",
        "source_import_or_copy_state",
        "external_asset_network_policy_state",
    }
)
SCENE_ARCHITECTURE_PLAN_FIELDS = frozenset(
    {
        "phaser_dependency_state",
        "scene_boundary_state",
        "isometric_layout_coordinate_state",
        "scene_state_input_contract_state",
        "asset_manifest_state",
        "asset_license_attribution_state",
        "sprite_or_tile_selection_state",
        "scene_mount_state",
    }
)
TRUTHFULNESS_ACCESSIBILITY_PLAN_FIELDS = frozenset(
    {
        "office_projection_admission_dependency_state",
        "activity_inference_state",
        "live_state_claim_state",
        "demo_to_live_equivalence_state",
        "stale_unreachable_rendering_state",
        "reduced_motion_static_fallback_state",
        "keyboard_static_fallback_state",
        "browser_accessibility_execution_state",
    }
)
RBAC_PRIVACY_REFUSAL_PLAN_FIELDS = frozenset(
    {
        "project_scope_rbac_contract_state",
        "non_disclosure_requirement",
        "safe_visual_projection_contract_state",
        "refusal_contract_state",
        "raw_event_task_worker_payload_state",
        "identity_assignment_approval_state",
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
        "source_download_or_import_state",
        "source_copy_or_patch_state",
        "dependency_install_state",
        "package_manifest_change_state",
        "frontend_build_state",
        "route_registration_state",
        "database_migration_state",
        "read_model_materialization_state",
        "phaser_scene_state",
        "isometric_layout_state",
        "asset_copy_or_generation_state",
        "asset_loader_state",
        "office_ui_state",
        "browser_runtime_state",
        "network_asset_fetch_state",
        "polling_subscription_state",
        "websocket_state",
        "live_progress_state",
        "worker_runtime_state",
        "source_model_shell_test_state",
        "external_dispatch_state",
    }
)

EVIDENCE_SLOT_ORDER = (
    "canonical_frontend_source_provenance_revision_and_license",
    "asset_license_attribution_and_derivative_deployment_permission",
    "office_base_path_build_and_asset_loading_boundary",
    "scene_isometric_layout_and_state_input_architecture",
    "projection_truthfulness_rbac_privacy_refusal_and_accessibility_boundary",
    "owner_frontend_source_asset_scene_authorization",
)
EVIDENCE_SLOT_MODES = {
    "canonical_frontend_source_provenance_revision_and_license": (
        "owner_manual_source_license_review"
    ),
    "asset_license_attribution_and_derivative_deployment_permission": (
        "owner_manual_source_license_review"
    ),
    "office_base_path_build_and_asset_loading_boundary": "owner_manual_source_license_review",
    "scene_isometric_layout_and_state_input_architecture": "owner_manual_policy_review",
    "projection_truthfulness_rbac_privacy_refusal_and_accessibility_boundary": (
        "owner_manual_policy_review"
    ),
    "owner_frontend_source_asset_scene_authorization": "owner_manual_source_license_review",
}

EXPECTED_EXISTING_BOUNDARY_BINDING = {
    "p5_board_state": "persisted_local_control_metadata_only",
    "p5_source_state": "local_control_run_snapshots",
    "p5_project_scope": "one_project_per_request",
    "p5_transport_state": "http_read_only",
    "p5_websocket_state": "not_available",
    "p5_live_progress_state": "not_available",
    "p4_1_local_control_scene_input_state": "not_authoritative_for_office_scene",
    "p4_2_p4_3_design_scene_input_state": "not_authoritative_for_office_scene",
    "unified_gateway_office_route_state": "contract_only_not_accepted",
    "virtual_office_projection_admission_state": (
        "blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence"
    ),
}
EXPECTED_FRONTEND_SOURCE_PLAN = {
    "canonical_frontend_source_state": "not_selected",
    "source_provenance_state": "not_collected",
    "source_license_state": "not_collected",
    "derivative_deployment_permission_state": "not_recorded",
    "approved_revision_or_digest_state": "not_selected",
    "frontend_build_contract_state": "not_selected",
    "office_base_path_contract_state": "not_selected",
    "source_import_or_copy_state": "not_created",
    "external_asset_network_policy_state": "not_selected",
}
EXPECTED_SCENE_ARCHITECTURE_PLAN = {
    "phaser_dependency_state": "not_selected",
    "scene_boundary_state": "not_defined",
    "isometric_layout_coordinate_state": "not_defined",
    "scene_state_input_contract_state": "not_selected",
    "asset_manifest_state": "not_created",
    "asset_license_attribution_state": "not_selected",
    "sprite_or_tile_selection_state": "not_selected",
    "scene_mount_state": "not_created",
}
EXPECTED_TRUTHFULNESS_ACCESSIBILITY_PLAN = {
    "office_projection_admission_dependency_state": (
        "blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence"
    ),
    "activity_inference_state": "forbidden",
    "live_state_claim_state": "not_available",
    "demo_to_live_equivalence_state": "forbidden",
    "stale_unreachable_rendering_state": "required_before_any_implementation",
    "reduced_motion_static_fallback_state": "not_created",
    "keyboard_static_fallback_state": "not_created",
    "browser_accessibility_execution_state": "not_run",
}
EXPECTED_RBAC_PRIVACY_REFUSAL_PLAN = {
    "project_scope_rbac_contract_state": "not_selected",
    "non_disclosure_requirement": "deny_without_disclosure",
    "safe_visual_projection_contract_state": "not_selected",
    "refusal_contract_state": "not_selected",
    "raw_event_task_worker_payload_state": "excluded",
    "identity_assignment_approval_state": "excluded",
    "opaque_document_source_artifact_command_credential_state": "excluded",
    "cross_project_payload_state": "excluded",
    "privacy_filter_implementation_state": "not_implemented",
    "read_mutation_state": "no_mutation",
}
EXPECTED_IMPLEMENTATION_CONSTRAINTS = {
    "source_download_or_import_state": "disabled",
    "source_copy_or_patch_state": "not_created",
    "dependency_install_state": "not_created",
    "package_manifest_change_state": "not_created",
    "frontend_build_state": "not_run",
    "route_registration_state": "not_registered",
    "database_migration_state": "not_created",
    "read_model_materialization_state": "not_created",
    "phaser_scene_state": "not_created",
    "isometric_layout_state": "not_created",
    "asset_copy_or_generation_state": "not_created",
    "asset_loader_state": "not_created",
    "office_ui_state": "not_created",
    "browser_runtime_state": "disabled",
    "network_asset_fetch_state": "disabled",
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
        raise VirtualOfficeSceneArchitectureAdmissionError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise VirtualOfficeSceneArchitectureAdmissionError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise VirtualOfficeSceneArchitectureAdmissionError(f"{field_name} must be an object")
    return value


def _require_list(value: object, field_name: str) -> list[object]:
    if not isinstance(value, list):
        raise VirtualOfficeSceneArchitectureAdmissionError(f"{field_name} must be a list")
    return value


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise VirtualOfficeSceneArchitectureAdmissionError(f"{field_name} must be text")
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise VirtualOfficeSceneArchitectureAdmissionError(
            f"{field_name} must be a bounded opaque reference"
        )
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise VirtualOfficeSceneArchitectureAdmissionError(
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


def _canonical_virtual_office_scene_architecture_admission_payload(
    admission: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a digest payload without selecting source, assets, or a scene implementation."""

    evidence_plan = _require_mapping(admission.get("evidence_plan"), "evidence_plan")
    owner_gate = _require_mapping(
        admission.get("owner_authorization_gate"), "owner_authorization_gate"
    )
    eligible_roles = _require_list(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )

    return {
        "admission_state": _require_text(admission.get("admission_state"), "admission_state"),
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
        "frontend_source_plan": _canonical_text_mapping(
            admission.get("frontend_source_plan"),
            FRONTEND_SOURCE_PLAN_FIELDS,
            "frontend_source_plan",
        ),
        "implementation_constraints": _canonical_text_mapping(
            admission.get("implementation_constraints"),
            IMPLEMENTATION_CONSTRAINT_FIELDS,
            "implementation_constraints",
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
        "scene_architecture_plan": _canonical_text_mapping(
            admission.get("scene_architecture_plan"),
            SCENE_ARCHITECTURE_PLAN_FIELDS,
            "scene_architecture_plan",
        ),
        "schema_version": _require_text(admission.get("schema_version"), "schema_version"),
        "truthfulness_accessibility_plan": _canonical_text_mapping(
            admission.get("truthfulness_accessibility_plan"),
            TRUTHFULNESS_ACCESSIBILITY_PLAN_FIELDS,
            "truthfulness_accessibility_plan",
        ),
        "virtual_office_scene_architecture_admission_id": _require_text(
            admission.get("virtual_office_scene_architecture_admission_id"),
            "virtual_office_scene_architecture_admission_id",
        ),
    }


def compute_virtual_office_scene_architecture_admission_sha256(
    admission: Mapping[str, Any],
) -> str:
    """Hash the complete blocked P6.1 design without admitting a source or scene."""

    payload = _canonical_virtual_office_scene_architecture_admission_payload(admission)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _require_expected_mapping(
    value: object,
    expected: Mapping[str, str],
    field_name: str,
) -> Mapping[str, Any]:
    mapping = _require_exact_fields(value, frozenset(expected), field_name)
    for name, expected_value in expected.items():
        if mapping.get(name) != expected_value:
            raise VirtualOfficeSceneArchitectureAdmissionError(
                f"{field_name}.{name} must remain {expected_value}"
            )
    return mapping


def validate_virtual_office_scene_architecture_admission_semantics(
    admission: Mapping[str, Any],
) -> None:
    """Fail closed until P6.1 has separately approved state, source, assets, and evidence."""

    record = _require_exact_fields(
        admission, ADMISSION_FIELDS, "virtual office scene architecture admission"
    )
    if record.get("schema_version") != "1.0":
        raise VirtualOfficeSceneArchitectureAdmissionError("schema_version must remain 1.0")
    if record.get("mode") != "virtual_office_scene_architecture_admission_design_only":
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "mode must remain virtual_office_scene_architecture_admission_design_only"
        )
    if record.get("admission_state") != ADMISSION_STATE:
        raise VirtualOfficeSceneArchitectureAdmissionError("admission_state must remain blocked")
    admission_id = _require_text(
        record.get("virtual_office_scene_architecture_admission_id"),
        "virtual_office_scene_architecture_admission_id",
    )
    if not VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION_ID.fullmatch(admission_id):
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "virtual_office_scene_architecture_admission_id must be a bounded design identifier"
        )

    _require_expected_mapping(
        record.get("existing_boundary_binding"),
        EXPECTED_EXISTING_BOUNDARY_BINDING,
        "existing_boundary_binding",
    )
    _require_expected_mapping(
        record.get("frontend_source_plan"),
        EXPECTED_FRONTEND_SOURCE_PLAN,
        "frontend_source_plan",
    )
    _require_expected_mapping(
        record.get("scene_architecture_plan"),
        EXPECTED_SCENE_ARCHITECTURE_PLAN,
        "scene_architecture_plan",
    )
    _require_expected_mapping(
        record.get("truthfulness_accessibility_plan"),
        EXPECTED_TRUTHFULNESS_ACCESSIBILITY_PLAN,
        "truthfulness_accessibility_plan",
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
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "evidence_plan.collection_state must remain not_collected"
        )
    evidence_slots = _require_list(
        evidence_plan.get("evidence_slots"), "evidence_plan.evidence_slots"
    )
    if len(evidence_slots) != len(EVIDENCE_SLOT_ORDER):
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "evidence_plan.evidence_slots must have the canonical length"
        )
    for index, slot_id in enumerate(EVIDENCE_SLOT_ORDER):
        slot = _require_exact_fields(
            evidence_slots[index], EVIDENCE_SLOT_FIELDS, f"evidence_plan.evidence_slots[{index}]"
        )
        if slot.get("slot_id") != slot_id:
            raise VirtualOfficeSceneArchitectureAdmissionError(
                "evidence_plan.evidence_slots must keep canonical order"
            )
        if slot.get("collection_mode") != EVIDENCE_SLOT_MODES[slot_id]:
            raise VirtualOfficeSceneArchitectureAdmissionError(
                "evidence_plan slot collection_mode is not approved"
            )
        if slot.get("collection_state") != "not_collected":
            raise VirtualOfficeSceneArchitectureAdmissionError(
                "evidence_plan slot must remain not_collected"
            )
        _require_opaque_ref(slot.get("slot_ref"), f"evidence_plan.evidence_slots[{index}].slot_ref")

    owner_gate = _require_exact_fields(
        record.get("owner_authorization_gate"),
        OWNER_AUTHORIZATION_GATE_FIELDS,
        "owner_authorization_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "owner_authorization_gate approval must remain not_recorded"
        )
    eligible_roles = _require_list(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )
    if tuple(eligible_roles) != ELIGIBLE_APPROVER_ROLES:
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "owner_authorization_gate.eligible_roles must keep canonical order"
        )
    _require_opaque_ref(
        owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
    )
    if (
        owner_gate.get("approval_scope")
        != "one_virtual_office_scene_architecture_contract_one_frontend_source_asset_scope"
    ):
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "owner_authorization_gate approval_scope is not approved"
        )

    expected_digest = compute_virtual_office_scene_architecture_admission_sha256(record)
    actual_digest = _require_sha256(
        record.get("scene_architecture_admission_sha256"), "scene_architecture_admission_sha256"
    )
    if actual_digest != expected_digest:
        raise VirtualOfficeSceneArchitectureAdmissionError(
            "scene_architecture_admission_sha256 does not bind the blocked design"
        )


def virtual_office_scene_architecture_admission_state(admission: Mapping[str, Any]) -> str:
    """Return the sole blocked state; it cannot import a source or create an office scene."""

    validate_virtual_office_scene_architecture_admission_semantics(admission)
    return ADMISSION_STATE
