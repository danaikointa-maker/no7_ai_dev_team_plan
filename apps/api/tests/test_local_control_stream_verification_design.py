"""P4.3 design-only guardrails for future local-control stream verification."""

from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api import main
from no7_api.contracts import validate_local_control_stream_verification_design
from no7_api.local_control_stream_verification_design import (
    LocalControlStreamVerificationDesignError,
    compute_local_control_stream_verification_design_sha256,
    local_control_stream_verification_admission_state,
)


def verification_design() -> dict:
    result = {
        "schema_version": "1.0",
        "stream_verification_design_id": "lcsvd_stream-42",
        "mode": "stream_verification_design_only",
        "design_state": "blocked_pending_service_authorization_and_acceptance_evidence",
        "p4_contract_binding": {
            "p4_1_event_contract": "local_control_event_envelope_v1",
            "p4_1_snapshot_contract": "local_control_run_snapshot_v1",
            "p4_1_replay_contract": "local_control_http_replay_v1",
            "replay_cursor_fields": ["run_id", "after_sequence", "after_event_id"],
            "p4_2_transport_contract": "local_control_stream_transport_design_v1",
            "p4_2_design_state": "blocked_pending_owner_and_transport_evidence",
            "gateway_path": "/ws",
            "transport_implementation_state": "not_implemented",
        },
        "synthetic_fixture_boundary": {
            "fixture_data_scope": "synthetic_local_control_safe_metadata_only",
            "credentials_sessions_origins": "not_present",
            "actor_source_artifact_command_credential_data": "not_present",
            "cross_project_payload": "not_present",
            "network_connection": "not_created",
            "fixture_execution_state": "not_run",
            "measurement_result_state": "not_collected",
        },
        "verification_matrix": {
            "collection_state": "not_collected",
            "scenarios": [
                {
                    "scenario_id": "snapshot_then_events_strictly_after_cursor",
                    "scenario_ref": "snapshot-order-scenario-42",
                    "verification_mode": "design_only_metadata_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "snapshot_precedes_only_strictly_later_events",
                },
                {
                    "scenario_id": "valid_server_cursor_resume",
                    "scenario_ref": "valid-cursor-scenario-42",
                    "verification_mode": "design_only_metadata_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "resume_uses_exact_run_sequence_event_id",
                },
                {
                    "scenario_id": "invalid_stale_or_gap_cursor",
                    "scenario_ref": "invalid-cursor-scenario-42",
                    "verification_mode": "design_only_metadata_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "fresh_snapshot_and_http_replay_required",
                },
                {
                    "scenario_id": "duplicate_event_id_delivery",
                    "scenario_ref": "duplicate-event-scenario-42",
                    "verification_mode": "design_only_metadata_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "event_id_deduplicate_required",
                },
                {
                    "scenario_id": "project_run_scope_isolation",
                    "scenario_ref": "project-run-isolation-scenario-42",
                    "verification_mode": "owner_manual_policy_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "one_project_one_run_scope_required",
                },
                {
                    "scenario_id": "privacy_projection_refusal",
                    "scenario_ref": "privacy-refusal-scenario-42",
                    "verification_mode": "owner_manual_policy_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "unsafe_fields_and_cross_project_data_excluded",
                },
                {
                    "scenario_id": "disconnect_reconnect_atomicity",
                    "scenario_ref": "reconnect-atomicity-scenario-42",
                    "verification_mode": "owner_manual_policy_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "atomicity_evidence_required_before_service",
                },
                {
                    "scenario_id": "slow_consumer_backpressure_bounds",
                    "scenario_ref": "backpressure-scenario-42",
                    "verification_mode": "owner_manual_policy_review",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "fanout_and_load_policy_not_selected",
                },
                {
                    "scenario_id": "gateway_host_browser_load_acceptance",
                    "scenario_ref": "host-browser-load-scenario-42",
                    "verification_mode": "owner_manual_host_acceptance",
                    "execution_state": "not_run",
                    "expected_safety_outcome": "target_hardware_and_browser_evidence_required",
                },
            ],
        },
        "evidence_plan": {
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "p4_1_cursor_snapshot_fixture_boundary",
                    "slot_ref": "p4-1-cursor-fixture-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "p4_2_auth_origin_rbac_refusal_requirements",
                    "slot_ref": "p4-2-refusal-requirements-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "stream_snapshot_subscription_atomicity_evidence",
                    "slot_ref": "stream-atomicity-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "stream_privacy_isolation_backpressure_evidence",
                    "slot_ref": "stream-privacy-backpressure-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "target_hardware_gateway_browser_load_acceptance",
                    "slot_ref": "target-hardware-browser-slot-42",
                    "collection_mode": "owner_manual_host_acceptance",
                    "collection_state": "not_collected",
                },
            ],
        },
        "owner_authorization_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_slot_ref": "stream-verification-owner-slot-42",
            "approval_scope": "one_gateway_one_environment_one_stream_verification_plan",
        },
        "execution_constraints": {
            "route_registration_state": "not_registered",
            "listener_state": "disabled",
            "connection_attempt_state": "not_created",
            "stream_service_state": "disabled",
            "synthetic_fixture_runner_state": "not_created",
            "load_generation_state": "disabled",
            "target_hardware_state": "not_authorized",
            "queue_fanout_state": "not_created",
            "worker_runtime_state": "disabled",
            "source_model_shell_test_state": "disabled",
            "external_network_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "verification_design_sha256": "0" * 64,
    }
    result["verification_design_sha256"] = compute_local_control_stream_verification_design_sha256(
        result
    )
    return result


def test_valid_verification_design_stays_blocked_and_does_not_mutate_input() -> None:
    design = verification_design()
    original = deepcopy(design)

    validate_local_control_stream_verification_design(design)
    assert local_control_stream_verification_admission_state(design) == (
        "blocked_pending_service_authorization_and_acceptance_evidence"
    )
    assert design == original


def test_schema_refuses_credentials_event_bodies_routes_connections_and_load_execution() -> None:
    credential_present = verification_design()
    credential_present["synthetic_fixture_boundary"]["credentials_sessions_origins"] = "present"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(credential_present)

    unsafe_event_body = verification_design()
    unsafe_event_body["synthetic_fixture_boundary"]["event"] = {"payload": "private"}
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(unsafe_event_body)

    route_registered = verification_design()
    route_registered["execution_constraints"]["route_registration_state"] = "registered"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(route_registered)

    connection_attempted = verification_design()
    connection_attempted["execution_constraints"]["connection_attempt_state"] = "attempted"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(connection_attempted)

    load_enabled = verification_design()
    load_enabled["execution_constraints"]["load_generation_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(load_enabled)


def test_schema_refuses_completion_claims_and_transport_implementation() -> None:
    scenario_run = verification_design()
    scenario_run["verification_matrix"]["scenarios"][0]["execution_state"] = "passed"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(scenario_run)

    evidence_collected = verification_design()
    evidence_collected["evidence_plan"]["evidence_slots"][0]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(evidence_collected)

    owner_approved = verification_design()
    owner_approved["owner_authorization_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(owner_approved)

    transport_implemented = verification_design()
    transport_implemented["p4_contract_binding"]["transport_implementation_state"] = "implemented"
    with pytest.raises(ValidationError):
        validate_local_control_stream_verification_design(transport_implemented)


def test_semantics_require_canonical_cursor_scenario_evidence_and_owner_order() -> None:
    design = verification_design()
    design["p4_contract_binding"]["replay_cursor_fields"] = [
        "after_sequence",
        "run_id",
        "after_event_id",
    ]
    design["verification_design_sha256"] = compute_local_control_stream_verification_design_sha256(
        design
    )
    with pytest.raises(
        LocalControlStreamVerificationDesignError, match="canonical server cursor order"
    ):
        validate_local_control_stream_verification_design(design)

    design = verification_design()
    scenarios = design["verification_matrix"]["scenarios"]
    scenarios[0], scenarios[1] = scenarios[1], scenarios[0]
    design["verification_design_sha256"] = compute_local_control_stream_verification_design_sha256(
        design
    )
    with pytest.raises(LocalControlStreamVerificationDesignError, match="canonical order"):
        validate_local_control_stream_verification_design(design)

    design = verification_design()
    design["verification_matrix"]["scenarios"][0]["expected_safety_outcome"] = (
        "event_id_deduplicate_required"
    )
    design["verification_design_sha256"] = compute_local_control_stream_verification_design_sha256(
        design
    )
    with pytest.raises(
        LocalControlStreamVerificationDesignError, match="unexpected safety outcome"
    ):
        validate_local_control_stream_verification_design(design)

    design = verification_design()
    design["owner_authorization_gate"]["eligible_roles"] = ["owner", "admin"]
    design["verification_design_sha256"] = compute_local_control_stream_verification_design_sha256(
        design
    )
    with pytest.raises(LocalControlStreamVerificationDesignError, match="eligible_roles"):
        validate_local_control_stream_verification_design(design)


def test_digest_binds_scenario_and_evidence_references() -> None:
    design = verification_design()
    design["verification_matrix"]["scenarios"][0]["scenario_ref"] = "replacement-scenario-ref-42"
    with pytest.raises(
        LocalControlStreamVerificationDesignError, match="verification_design_sha256"
    ):
        validate_local_control_stream_verification_design(design)

    design = verification_design()
    design["evidence_plan"]["evidence_slots"][0]["slot_ref"] = "replacement-evidence-slot-42"
    with pytest.raises(
        LocalControlStreamVerificationDesignError, match="verification_design_sha256"
    ):
        validate_local_control_stream_verification_design(design)


def test_direct_python_call_refuses_extra_nested_execution_fields() -> None:
    design = verification_design()
    design["execution_constraints"]["command"] = "run websocket load test"
    design["verification_design_sha256"] = compute_local_control_stream_verification_design_sha256(
        design
    )

    with pytest.raises(LocalControlStreamVerificationDesignError, match="approved contract"):
        local_control_stream_verification_admission_state(design)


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


def test_verification_design_does_not_register_a_websocket_route() -> None:
    assert "/ws" not in main.app.openapi()["paths"]
    assert not {
        path for path in _registered_route_paths() if path == "/ws" or path.startswith("/ws/")
    }
