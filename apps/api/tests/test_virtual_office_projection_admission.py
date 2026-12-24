"""Pin the P6.2 office-projection boundary before state, mapping, or a scene exists."""

from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api import main
from no7_api.contracts import validate_virtual_office_projection_admission
from no7_api.virtual_office_projection_admission import (
    VirtualOfficeProjectionAdmissionError,
    compute_virtual_office_projection_admission_sha256,
    virtual_office_projection_admission_state,
)


def admission_design() -> dict:
    result = {
        "schema_version": "1.0",
        "virtual_office_projection_admission_id": "vopa_p6-projection-42",
        "mode": "virtual_office_projection_admission_design_only",
        "admission_state": (
            "blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence"
        ),
        "existing_boundary_binding": {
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
        },
        "authoritative_state_plan": {
            "persisted_worker_state_authority_state": "not_selected",
            "persisted_task_state_authority_state": "not_selected",
            "ordered_event_input_contract_state": "not_selected",
            "worker_task_event_linkage_state": "not_selected",
            "source_scope_and_retention_state": "not_selected",
            "source_freshness_and_staleness_state": "not_selected",
            "runtime_or_stream_source_state": "excluded",
            "cross_project_source_state": "excluded",
        },
        "visual_projection_plan": {
            "office_projection_state": "not_created",
            "event_to_animation_mapping_state": "not_defined",
            "visual_state_transition_state": "not_defined",
            "worker_marker_or_sprite_state": "not_created",
            "activity_inference_state": "forbidden",
            "idle_animation_activity_claim_state": "forbidden",
            "live_state_claim_state": "not_available",
            "stale_or_unreachable_behavior_state": "required_before_any_implementation",
            "demo_to_live_equivalence_state": "forbidden",
        },
        "interaction_accessibility_plan": {
            "navigation_waypoint_state": "not_defined",
            "camera_control_state": "not_defined",
            "reduced_motion_static_projection_state": "not_created",
            "keyboard_static_fallback_state": "not_created",
            "reduced_motion_policy_state": "required_before_any_implementation",
            "target_device_performance_budget_state": "not_selected",
            "browser_accessibility_execution_state": "not_run",
        },
        "rbac_privacy_refusal_plan": {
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
        },
        "evidence_plan": {
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": (
                        "authoritative_persisted_worker_task_state_and_ordered_event_contract"
                    ),
                    "slot_ref": "persisted-worker-task-event-model-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": (
                        "project_scope_rbac_safe_visual_projection_and_non_disclosure_refusal"
                    ),
                    "slot_ref": "office-rbac-privacy-refusal-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": (
                        "truthful_visual_state_stale_unreachable_and_no_activity_inference"
                    ),
                    "slot_ref": "office-truthfulness-stale-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": (
                        "event_to_visual_mapping_reduced_motion_static_fallback_and_accessibility_design"
                    ),
                    "slot_ref": "office-projection-accessibility-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "target_device_performance_and_browser_accessibility_review",
                    "slot_ref": "office-browser-performance-slot-42",
                    "collection_mode": "owner_manual_browser_accessibility_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "owner_authorization_frontend_source_and_asset_scope",
                    "slot_ref": "office-owner-source-asset-slot-42",
                    "collection_mode": "owner_manual_source_license_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "owner_authorization_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_slot_ref": "office-projection-owner-slot-42",
            "approval_scope": (
                "one_virtual_office_projection_contract_one_persisted_authoritative_state_model"
            ),
        },
        "implementation_constraints": {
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
        },
        "projection_admission_sha256": "0" * 64,
    }
    result["projection_admission_sha256"] = compute_virtual_office_projection_admission_sha256(
        result
    )
    return result


def test_valid_projection_admission_stays_blocked_and_does_not_mutate_input() -> None:
    record = admission_design()
    original = deepcopy(record)

    validate_virtual_office_projection_admission(record)
    assert virtual_office_projection_admission_state(record) == (
        "blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence"
    )
    assert record == original


def test_schema_refuses_state_mapping_scene_and_completion_claims() -> None:
    state_selected = admission_design()
    state_selected["authoritative_state_plan"]["persisted_worker_state_authority_state"] = (
        "local_control_events"
    )
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(state_selected)

    p4_control_as_office_state = admission_design()
    p4_control_as_office_state["existing_boundary_binding"][
        "p4_1_local_control_projection_state"
    ] = "authoritative_for_office_state"
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(p4_control_as_office_state)

    mapping_defined = admission_design()
    mapping_defined["visual_projection_plan"]["event_to_animation_mapping_state"] = "defined"
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(mapping_defined)

    phaser_scene_created = admission_design()
    phaser_scene_created["implementation_constraints"]["phaser_scene_state"] = "created"
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(phaser_scene_created)

    raw_event = admission_design()
    raw_event["rbac_privacy_refusal_plan"]["event"] = {"payload": "private"}
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(raw_event)

    browser_run = admission_design()
    browser_run["interaction_accessibility_plan"]["browser_accessibility_execution_state"] = "run"
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(browser_run)

    owner_approved = admission_design()
    owner_approved["owner_authorization_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(owner_approved)

    evidence_collected = admission_design()
    evidence_collected["evidence_plan"]["evidence_slots"][0]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_virtual_office_projection_admission(evidence_collected)


def test_semantics_require_canonical_evidence_and_owner_order() -> None:
    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ["owner", "admin"]
    record["projection_admission_sha256"] = compute_virtual_office_projection_admission_sha256(
        record
    )
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="eligible_roles"):
        validate_virtual_office_projection_admission(record)

    record = admission_design()
    slots = record["evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    record["projection_admission_sha256"] = compute_virtual_office_projection_admission_sha256(
        record
    )
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="canonical order"):
        validate_virtual_office_projection_admission(record)


def test_digest_binds_identity_evidence_and_owner_references() -> None:
    record = admission_design()
    record["virtual_office_projection_admission_id"] = "vopa_p6-projection-replacement"
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="projection_admission_sha256"):
        validate_virtual_office_projection_admission(record)

    record = admission_design()
    record["evidence_plan"]["evidence_slots"][0]["slot_ref"] = "replacement-state-slot-42"
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="projection_admission_sha256"):
        validate_virtual_office_projection_admission(record)

    record = admission_design()
    record["owner_authorization_gate"]["approval_slot_ref"] = "replacement-owner-slot-42"
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="projection_admission_sha256"):
        validate_virtual_office_projection_admission(record)


def test_direct_python_call_refuses_non_json_and_extra_nested_fields_before_returning_state() -> (
    None
):
    record = admission_design()
    record["implementation_constraints"]["office_preview_url"] = "https://example.invalid"
    record["projection_admission_sha256"] = compute_virtual_office_projection_admission_sha256(
        record
    )
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="approved contract"):
        virtual_office_projection_admission_state(record)

    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ("admin", "owner")
    with pytest.raises(VirtualOfficeProjectionAdmissionError, match="must be a list"):
        virtual_office_projection_admission_state(record)


def _registered_route_paths() -> set[str]:
    paths: set[str] = set()
    routers = [main.app]
    while routers:
        router = routers.pop()
        for route in router.routes:
            path = getattr(route, "path", None)
            if isinstance(path, str):
                paths.add(path)
            included = getattr(route, "original_router", None)
            if included is not None:
                routers.append(included)
    return paths


def test_admission_design_does_not_register_an_office_projection_or_animation_route() -> None:
    paths = set(main.app.openapi()["paths"]) | _registered_route_paths()
    assert not {path for path in paths if "office" in path or "animation" in path}
