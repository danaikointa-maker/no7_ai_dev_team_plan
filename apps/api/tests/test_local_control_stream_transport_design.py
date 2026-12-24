"""P4.2 design-only guardrails for a future local-control stream transport."""

from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api import main
from no7_api.contracts import validate_local_control_stream_transport_design
from no7_api.local_control_stream_transport_design import (
    LocalControlStreamTransportDesignError,
    compute_local_control_stream_transport_design_sha256,
    local_control_stream_transport_admission_state,
)


def transport_design() -> dict:
    result = {
        "schema_version": "1.0",
        "stream_transport_design_id": "lcstd_stream-42",
        "mode": "websocket_transport_design_only",
        "design_state": "blocked_pending_owner_and_transport_evidence",
        "p4_1_binding": {
            "event_contract": "local_control_event_envelope_v1",
            "snapshot_contract": "local_control_run_snapshot_v1",
            "replay_contract": "local_control_http_replay_v1",
            "replay_cursor_fields": ["run_id", "after_sequence", "after_event_id"],
            "initial_delivery": "snapshot_then_events_strictly_after_cursor",
            "server_sequence_authority": "persisted_contiguous_sequence",
        },
        "authentication_and_rbac_plan": {
            "http_identity_reference": "oidc_bearer_http_only",
            "websocket_credential_transport": "not_selected",
            "session_policy_state": "not_selected",
            "authentication_failure_behavior": "deny_without_fallback",
            "rbac_revalidation": "required_on_connect_subscribe_reconnect",
            "subscription_scope": "one_project_one_run_per_subscription",
            "authorization_state": "not_authorized",
        },
        "origin_plan": {
            "allowed_origin_source": "not_selected",
            "exact_origin_match": "required",
            "missing_or_invalid_origin": "deny",
            "origin_policy_state": "not_configured",
        },
        "privacy_plan": {
            "outbound_projection": "local_control_safe_metadata_only",
            "actor_identity_state": "excluded",
            "opaque_task_document_state": "excluded",
            "source_artifact_command_credential_state": "excluded",
            "cross_project_payload_state": "excluded",
            "payload_filter_policy": "fixed_schema_only",
            "privacy_filter_state": "not_implemented",
        },
        "reconnect_plan": {
            "stream_order": "ascending_contiguous_sequence_per_run",
            "resume_cursor_policy": "server_validated_run_sequence_event_id",
            "invalid_or_gap_cursor_behavior": "snapshot_then_http_replay_required",
            "duplicate_frame_policy": "event_id_deduplicate_required",
            "snapshot_subscription_atomicity_state": "not_implemented",
            "reconnect_test_state": "not_run",
        },
        "evidence_plan": {
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "oidc_websocket_credential_transport",
                    "slot_ref": "oidc-websocket-credential-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "origin_allowlist_and_session_policy",
                    "slot_ref": "origin-session-policy-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "project_rbac_subscription_revalidation",
                    "slot_ref": "project-rbac-revalidation-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "snapshot_subscription_atomicity_and_cursor_replay",
                    "slot_ref": "snapshot-cursor-atomicity-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "privacy_projection_and_refusal_tests",
                    "slot_ref": "privacy-refusal-tests-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "gateway_websocket_route_host_acceptance",
                    "slot_ref": "gateway-websocket-host-slot-42",
                    "collection_mode": "owner_manual_host_acceptance",
                    "collection_state": "not_collected",
                },
            ],
        },
        "owner_authorization_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_slot_ref": "stream-owner-approval-slot-42",
            "approval_scope": "one_gateway_one_environment_one_stream_contract",
        },
        "transport_constraints": {
            "gateway_path": "/ws",
            "route_registration_state": "not_registered",
            "listener_state": "disabled",
            "connection_acceptance_state": "disabled",
            "same_origin_state": "required_when_route_exists",
            "queue_fanout_state": "not_created",
            "worker_runtime_state": "disabled",
            "source_model_shell_test_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "design_sha256": "0" * 64,
    }
    result["design_sha256"] = compute_local_control_stream_transport_design_sha256(result)
    return result


def test_valid_stream_transport_design_stays_blocked_and_does_not_mutate_input() -> None:
    design = transport_design()
    original = deepcopy(design)

    validate_local_control_stream_transport_design(design)
    assert local_control_stream_transport_admission_state(design) == (
        "blocked_pending_owner_and_transport_evidence"
    )
    assert design == original


def test_schema_refuses_real_origin_credentials_route_registration_and_unsafe_fields() -> None:
    origin_selected = transport_design()
    origin_selected["origin_plan"]["allowed_origin_source"] = "https://office.example.test"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(origin_selected)

    credential_selected = transport_design()
    credential_selected["authentication_and_rbac_plan"]["websocket_credential_transport"] = (
        "query_token"
    )
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(credential_selected)

    route_registered = transport_design()
    route_registered["transport_constraints"]["route_registration_state"] = "registered"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(route_registered)

    unsafe_header = transport_design()
    unsafe_header["authentication_and_rbac_plan"]["authorization"] = "Bearer private-token"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(unsafe_header)

    unsafe_command = transport_design()
    unsafe_command["transport_constraints"]["command"] = "uvicorn --ws auto"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(unsafe_command)


def test_semantics_require_canonical_cursor_owner_and_evidence_order() -> None:
    design = transport_design()
    design["p4_1_binding"]["replay_cursor_fields"] = [
        "after_sequence",
        "run_id",
        "after_event_id",
    ]
    design["design_sha256"] = compute_local_control_stream_transport_design_sha256(design)
    with pytest.raises(
        LocalControlStreamTransportDesignError, match="canonical server cursor order"
    ):
        validate_local_control_stream_transport_design(design)

    design = transport_design()
    design["owner_authorization_gate"]["eligible_roles"] = ["owner", "admin"]
    design["design_sha256"] = compute_local_control_stream_transport_design_sha256(design)
    with pytest.raises(LocalControlStreamTransportDesignError, match="eligible_roles"):
        validate_local_control_stream_transport_design(design)

    design = transport_design()
    slots = design["evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    design["design_sha256"] = compute_local_control_stream_transport_design_sha256(design)
    with pytest.raises(LocalControlStreamTransportDesignError, match="canonical order"):
        validate_local_control_stream_transport_design(design)


def test_schema_refuses_unsafe_reconnect_privacy_or_owner_completion_claims() -> None:
    design = transport_design()
    design["reconnect_plan"]["duplicate_frame_policy"] = "accept_duplicates"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(design)

    design = transport_design()
    design["privacy_plan"]["actor_identity_state"] = "included"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(design)

    design = transport_design()
    design["owner_authorization_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(design)

    design = transport_design()
    design["evidence_plan"]["evidence_slots"][0]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_local_control_stream_transport_design(design)


def test_digest_binds_unresolved_evidence_and_owner_references() -> None:
    design = transport_design()
    design["evidence_plan"]["evidence_slots"][0]["slot_ref"] = "replacement-credential-slot-42"
    with pytest.raises(LocalControlStreamTransportDesignError, match="design_sha256"):
        validate_local_control_stream_transport_design(design)

    design = transport_design()
    design["owner_authorization_gate"]["approval_slot_ref"] = "replacement-owner-slot-42"
    with pytest.raises(LocalControlStreamTransportDesignError, match="design_sha256"):
        validate_local_control_stream_transport_design(design)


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


def test_direct_python_call_refuses_extra_nested_transport_fields() -> None:
    design = transport_design()
    design["transport_constraints"]["public_listener"] = "0.0.0.0"
    design["design_sha256"] = compute_local_control_stream_transport_design_sha256(design)

    with pytest.raises(LocalControlStreamTransportDesignError, match="approved contract"):
        local_control_stream_transport_admission_state(design)


def test_design_does_not_register_a_websocket_route() -> None:
    assert "/ws" not in main.app.openapi()["paths"]
    assert not {
        path for path in _registered_route_paths() if path == "/ws" or path.startswith("/ws/")
    }
