"""Pin the P6.1 scene/source boundary before an office frontend exists."""

from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api import main
from no7_api.contracts import validate_virtual_office_scene_architecture_admission
from no7_api.virtual_office_scene_architecture_admission import (
    VirtualOfficeSceneArchitectureAdmissionError,
    compute_virtual_office_scene_architecture_admission_sha256,
    virtual_office_scene_architecture_admission_state,
)


def admission_design() -> dict:
    result = {
        "schema_version": "1.0",
        "virtual_office_scene_architecture_admission_id": "vosaa_p6-scene-42",
        "mode": "virtual_office_scene_architecture_admission_design_only",
        "admission_state": (
            "blocked_pending_authoritative_state_frontend_source_asset_license_and_owner_evidence"
        ),
        "existing_boundary_binding": {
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
        },
        "frontend_source_plan": {
            "canonical_frontend_source_state": "not_selected",
            "source_provenance_state": "not_collected",
            "source_license_state": "not_collected",
            "derivative_deployment_permission_state": "not_recorded",
            "approved_revision_or_digest_state": "not_selected",
            "frontend_build_contract_state": "not_selected",
            "office_base_path_contract_state": "not_selected",
            "source_import_or_copy_state": "not_created",
            "external_asset_network_policy_state": "not_selected",
        },
        "scene_architecture_plan": {
            "phaser_dependency_state": "not_selected",
            "scene_boundary_state": "not_defined",
            "isometric_layout_coordinate_state": "not_defined",
            "scene_state_input_contract_state": "not_selected",
            "asset_manifest_state": "not_created",
            "asset_license_attribution_state": "not_selected",
            "sprite_or_tile_selection_state": "not_selected",
            "scene_mount_state": "not_created",
        },
        "truthfulness_accessibility_plan": {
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
        },
        "rbac_privacy_refusal_plan": {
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
        },
        "evidence_plan": {
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "canonical_frontend_source_provenance_revision_and_license",
                    "slot_ref": "office-source-provenance-license-slot-42",
                    "collection_mode": "owner_manual_source_license_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "asset_license_attribution_and_derivative_deployment_permission",
                    "slot_ref": "office-asset-license-permission-slot-42",
                    "collection_mode": "owner_manual_source_license_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "office_base_path_build_and_asset_loading_boundary",
                    "slot_ref": "office-base-path-build-slot-42",
                    "collection_mode": "owner_manual_source_license_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "scene_isometric_layout_and_state_input_architecture",
                    "slot_ref": "office-scene-layout-input-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": (
                        "projection_truthfulness_rbac_privacy_refusal_and_accessibility_boundary"
                    ),
                    "slot_ref": "office-projection-privacy-accessibility-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "owner_frontend_source_asset_scene_authorization",
                    "slot_ref": "office-owner-source-asset-scene-slot-42",
                    "collection_mode": "owner_manual_source_license_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "owner_authorization_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_slot_ref": "office-scene-owner-slot-42",
            "approval_scope": (
                "one_virtual_office_scene_architecture_contract_one_frontend_source_asset_scope"
            ),
        },
        "implementation_constraints": {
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
        },
        "scene_architecture_admission_sha256": "0" * 64,
    }
    result["scene_architecture_admission_sha256"] = (
        compute_virtual_office_scene_architecture_admission_sha256(result)
    )
    return result


def test_valid_scene_architecture_admission_stays_blocked_and_does_not_mutate_input() -> None:
    record = admission_design()
    original = deepcopy(record)

    validate_virtual_office_scene_architecture_admission(record)
    assert virtual_office_scene_architecture_admission_state(record) == (
        "blocked_pending_authoritative_state_frontend_source_asset_license_and_owner_evidence"
    )
    assert record == original


def test_schema_refuses_source_scene_asset_route_and_completion_claims() -> None:
    source_selected = admission_design()
    source_selected["frontend_source_plan"]["canonical_frontend_source_state"] = "selected"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(source_selected)

    p4_control_as_scene_input = admission_design()
    p4_control_as_scene_input["existing_boundary_binding"][
        "p4_1_local_control_scene_input_state"
    ] = "authoritative_for_office_scene"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(p4_control_as_scene_input)

    phaser_selected = admission_design()
    phaser_selected["scene_architecture_plan"]["phaser_dependency_state"] = "selected"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(phaser_selected)

    asset_created = admission_design()
    asset_created["implementation_constraints"]["asset_copy_or_generation_state"] = "created"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(asset_created)

    route_registered = admission_design()
    route_registered["implementation_constraints"]["route_registration_state"] = "registered"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(route_registered)

    raw_payload = admission_design()
    raw_payload["rbac_privacy_refusal_plan"]["task"] = {"body": "private"}
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(raw_payload)

    owner_approved = admission_design()
    owner_approved["owner_authorization_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(owner_approved)

    evidence_collected = admission_design()
    evidence_collected["evidence_plan"]["evidence_slots"][0]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_virtual_office_scene_architecture_admission(evidence_collected)


def test_semantics_require_canonical_evidence_and_owner_order() -> None:
    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ["owner", "admin"]
    record["scene_architecture_admission_sha256"] = (
        compute_virtual_office_scene_architecture_admission_sha256(record)
    )
    with pytest.raises(VirtualOfficeSceneArchitectureAdmissionError, match="eligible_roles"):
        validate_virtual_office_scene_architecture_admission(record)

    record = admission_design()
    slots = record["evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    record["scene_architecture_admission_sha256"] = (
        compute_virtual_office_scene_architecture_admission_sha256(record)
    )
    with pytest.raises(VirtualOfficeSceneArchitectureAdmissionError, match="canonical order"):
        validate_virtual_office_scene_architecture_admission(record)


def test_digest_binds_identity_evidence_and_owner_references() -> None:
    record = admission_design()
    record["virtual_office_scene_architecture_admission_id"] = "vosaa_p6-scene-replacement"
    with pytest.raises(
        VirtualOfficeSceneArchitectureAdmissionError, match="scene_architecture_admission_sha256"
    ):
        validate_virtual_office_scene_architecture_admission(record)

    record = admission_design()
    record["evidence_plan"]["evidence_slots"][0]["slot_ref"] = "replacement-source-slot-42"
    with pytest.raises(
        VirtualOfficeSceneArchitectureAdmissionError, match="scene_architecture_admission_sha256"
    ):
        validate_virtual_office_scene_architecture_admission(record)

    record = admission_design()
    record["owner_authorization_gate"]["approval_slot_ref"] = "replacement-owner-slot-42"
    with pytest.raises(
        VirtualOfficeSceneArchitectureAdmissionError, match="scene_architecture_admission_sha256"
    ):
        validate_virtual_office_scene_architecture_admission(record)


def test_direct_python_call_refuses_non_json_and_extra_nested_fields_before_returning_state() -> (
    None
):
    record = admission_design()
    record["implementation_constraints"]["asset_url"] = "https://example.invalid"
    record["scene_architecture_admission_sha256"] = (
        compute_virtual_office_scene_architecture_admission_sha256(record)
    )
    with pytest.raises(VirtualOfficeSceneArchitectureAdmissionError, match="approved contract"):
        virtual_office_scene_architecture_admission_state(record)

    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ("admin", "owner")
    with pytest.raises(VirtualOfficeSceneArchitectureAdmissionError, match="must be a list"):
        virtual_office_scene_architecture_admission_state(record)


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


def test_admission_design_does_not_register_an_office_or_scene_route() -> None:
    paths = set(main.app.openapi()["paths"]) | _registered_route_paths()
    assert not {path for path in paths if "office" in path or "scene" in path}
