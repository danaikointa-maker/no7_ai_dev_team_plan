from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_unified_gateway_acceptance_preparation
from no7_api.unified_gateway_acceptance_preparation import (
    UnifiedGatewayAcceptancePreparationError,
    compute_unified_gateway_acceptance_preparation_sha256,
    unified_gateway_preparation_admission_state,
)

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def preparation() -> dict:
    result = {
        "schema_version": "1.0",
        "gateway_acceptance_plan_id": "ugap_gateway-42",
        "mode": "gateway_acceptance_preparation_only",
        "preparation_state": "blocked_pending_owner_and_host_evidence",
        "runtime_binding": {
            "environment": "development",
            "runtime_profile_slot_ref": "runtime-profile-slot-42",
            "runtime_config_sha256": DIGEST_A,
            "route_manifest_sha256": DIGEST_B,
            "release_manifest_sha256": DIGEST_A,
            "expected_gateway_contract": "one_gateway_three_service_routes_v1",
            "expected_external_access_state": "disabled",
        },
        "owner_acceptance_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_record_slot_ref": "gateway-owner-approval-slot-42",
            "approval_scope": "one_environment_one_reviewed_release",
        },
        "frontend_source_plan": {
            "collection_state": "not_collected",
            "components": [
                {
                    "component": "kanbo",
                    "component_source_sha256": DIGEST_A,
                    "source_provenance_slot_ref": "kanbo-provenance-slot-42",
                    "license_review_slot_ref": "kanbo-license-slot-42",
                    "production_build_slot_ref": "kanbo-build-slot-42",
                    "base_path_policy": "root_only",
                    "collection_state": "not_collected",
                },
                {
                    "component": "lamplark",
                    "component_source_sha256": DIGEST_B,
                    "source_provenance_slot_ref": "lamplark-provenance-slot-42",
                    "license_review_slot_ref": "lamplark-license-slot-42",
                    "production_build_slot_ref": "lamplark-build-slot-42",
                    "base_path_policy": "office_only",
                    "collection_state": "not_collected",
                },
            ],
        },
        "host_evidence_plan": {
            "host_reference": "windows-gateway-host-candidate-42",
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "windows_gateway_host_inventory",
                    "slot_ref": "gateway-host-inventory-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "caddy_binary_provenance",
                    "slot_ref": "caddy-binary-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "caddy_configuration_validation_design",
                    "slot_ref": "caddy-validation-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "local_ca_browser_acceptance_design",
                    "slot_ref": "local-ca-browser-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "loopback_route_and_external_boundary_design",
                    "slot_ref": "route-boundary-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "route_verification_plan": {
            "gateway_route_contract": "one_gateway_three_service_routes_v1",
            "kanbo_root_path": "/",
            "lamplark_base_path": "/office",
            "api_base_path": "/api",
            "websocket_state": "disabled",
            "verification_state": "not_run",
        },
        "gateway_policy_plan": {
            "gateway_listener_policy": "loopback_only",
            "internal_service_policy": "loopback_only",
            "legacy_dashboard_policy": "loopback_operator_only",
            "external_access_policy": "disabled_pending_separate_acceptance",
            "verification_state": "not_run",
        },
        "execution_constraints": {
            "gateway_start_state": "disabled",
            "service_start_state": "disabled",
            "tunnel_start_state": "disabled",
            "source_import_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "acceptance_plan_sha256": "0" * 64,
    }
    result["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(result)
    return result


def test_valid_gateway_preparation_stays_blocked_and_cannot_start_services() -> None:
    record = preparation()
    validate_unified_gateway_acceptance_preparation(record)
    assert unified_gateway_preparation_admission_state(record) == (
        "blocked_pending_owner_and_host_evidence"
    )


def test_schema_rejects_paths_commands_and_completion_claims() -> None:
    unsafe_host_path = preparation()
    unsafe_host_path["host_evidence_plan"]["host_reference"] = "C:/private/gateway"
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(unsafe_host_path)

    unsafe_source_path = preparation()
    unsafe_source_path["frontend_source_plan"]["components"][0]["production_build_slot_ref"] = (
        "C:/private/kanbo"
    )
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(unsafe_source_path)

    unsafe_command = preparation()
    unsafe_command["host_evidence_plan"]["evidence_slots"][0]["command"] = "caddy run"
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(unsafe_command)

    owner_approved = preparation()
    owner_approved["owner_acceptance_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(owner_approved)

    source_collected = preparation()
    source_collected["frontend_source_plan"]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(source_collected)

    gateway_enabled = preparation()
    gateway_enabled["execution_constraints"]["gateway_start_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(gateway_enabled)


def test_digest_binds_runtime_source_and_route_plan() -> None:
    record = preparation()
    record["runtime_binding"]["runtime_config_sha256"] = DIGEST_B
    with pytest.raises(UnifiedGatewayAcceptancePreparationError, match="acceptance_plan_sha256"):
        validate_unified_gateway_acceptance_preparation(record)

    record = preparation()
    record["frontend_source_plan"]["components"][1]["component_source_sha256"] = DIGEST_A
    with pytest.raises(UnifiedGatewayAcceptancePreparationError, match="acceptance_plan_sha256"):
        validate_unified_gateway_acceptance_preparation(record)

    record = preparation()
    record["route_verification_plan"]["api_base_path"] = "/alternate-api"
    with pytest.raises(ValidationError):
        validate_unified_gateway_acceptance_preparation(record)


def test_semantics_require_canonical_owner_component_and_host_slot_order() -> None:
    record = preparation()
    record["owner_acceptance_gate"]["eligible_roles"] = ["owner", "admin"]
    record["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(record)
    with pytest.raises(UnifiedGatewayAcceptancePreparationError, match="eligible_roles"):
        validate_unified_gateway_acceptance_preparation(record)

    record = preparation()
    components = record["frontend_source_plan"]["components"]
    components[0], components[1] = components[1], components[0]
    record["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(record)
    with pytest.raises(UnifiedGatewayAcceptancePreparationError, match="canonical order"):
        validate_unified_gateway_acceptance_preparation(record)

    record = preparation()
    slots = record["host_evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    record["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(record)
    with pytest.raises(UnifiedGatewayAcceptancePreparationError, match="canonical order"):
        validate_unified_gateway_acceptance_preparation(record)


def test_direct_python_call_refuses_extra_nested_fields_before_returning_state() -> None:
    record = preparation()
    record["gateway_policy_plan"]["public_listener"] = "0.0.0.0"
    record["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(record)
    with pytest.raises(UnifiedGatewayAcceptancePreparationError, match="approved contract"):
        unified_gateway_preparation_admission_state(record)


def test_canonical_digest_is_stable_for_an_equivalent_copy() -> None:
    record = preparation()
    copied_digest = compute_unified_gateway_acceptance_preparation_sha256(deepcopy(record))
    assert copied_digest == record["acceptance_plan_sha256"]
