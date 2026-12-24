"""Pin the blocked admission boundary before any dashboard read-model expansion exists."""

from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api import main
from no7_api.contracts import validate_dashboard_read_model_admission
from no7_api.dashboard_read_model_admission import (
    DashboardReadModelAdmissionError,
    compute_dashboard_read_model_admission_sha256,
    dashboard_read_model_admission_state,
)


def admission_design() -> dict:
    result = {
        "schema_version": "1.0",
        "dashboard_read_model_admission_id": "drma_p5-board-42",
        "mode": "dashboard_read_model_admission_design_only",
        "admission_state": "blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence",
        "p5_binding": {
            "board_state": "persisted_local_control_metadata_only",
            "source_state": "local_control_run_snapshots",
            "project_scope": "one_project_per_request",
            "transport_state": "http_read_only",
            "websocket_state": "not_available",
            "live_progress_state": "not_available",
            "p4_2_p4_3_design_data_state": "not_authoritative_for_dashboard_data",
        },
        "surface_admission_matrix": [
            {
                "surface_id": "campus_or_tenant_aggregate",
                "admission_state": "blocked_pending_authoritative_contract",
                "authoritative_source_state": "not_selected",
                "scope_rbac_contract_state": "not_selected",
                "safe_projection_contract_state": "not_selected",
                "refusal_contract_state": "not_selected",
                "implementation_state": "not_implemented",
            },
            {
                "surface_id": "task_or_worker_inspector",
                "admission_state": "blocked_pending_authoritative_contract",
                "authoritative_source_state": "not_selected",
                "scope_rbac_contract_state": "not_selected",
                "safe_projection_contract_state": "not_selected",
                "refusal_contract_state": "not_selected",
                "implementation_state": "not_implemented",
            },
            {
                "surface_id": "activity_or_log_timeline",
                "admission_state": "blocked_pending_authoritative_contract",
                "authoritative_source_state": "not_selected",
                "scope_rbac_contract_state": "not_selected",
                "safe_projection_contract_state": "not_selected",
                "refusal_contract_state": "not_selected",
                "implementation_state": "not_implemented",
            },
            {
                "surface_id": "remote_search_or_alerts",
                "admission_state": "blocked_pending_authoritative_contract",
                "authoritative_source_state": "not_selected",
                "scope_rbac_contract_state": "not_selected",
                "safe_projection_contract_state": "not_selected",
                "refusal_contract_state": "not_selected",
                "implementation_state": "not_implemented",
            },
            {
                "surface_id": "roles_or_assignment_view",
                "admission_state": "blocked_pending_authoritative_contract",
                "authoritative_source_state": "not_selected",
                "scope_rbac_contract_state": "not_selected",
                "safe_projection_contract_state": "not_selected",
                "refusal_contract_state": "not_selected",
                "implementation_state": "not_implemented",
            },
            {
                "surface_id": "approval_console",
                "admission_state": "blocked_pending_authoritative_contract",
                "authoritative_source_state": "not_selected",
                "scope_rbac_contract_state": "not_selected",
                "safe_projection_contract_state": "not_selected",
                "refusal_contract_state": "not_selected",
                "implementation_state": "not_implemented",
            },
        ],
        "query_and_freshness_plan": {
            "server_filter_contract_state": "not_selected",
            "ordering_contract_state": "not_selected",
            "freshness_contract_state": "not_selected",
            "empty_result_semantics_state": "not_selected",
            "pagination_or_cursor_contract_state": "not_selected",
            "live_state": "not_available",
        },
        "rbac_and_refusal_plan": {
            "existing_project_rbac_reuse_requirement": "required_when_project_scoped",
            "aggregate_scope_rbac_contract_state": "not_selected",
            "non_disclosure_requirement": "deny_without_disclosure",
            "authorization_state": "not_authorized",
            "read_mutation_state": "no_mutation",
        },
        "privacy_boundary": {
            "safe_projection_contract_state": "not_selected",
            "raw_event_payload_state": "excluded",
            "actor_identity_and_approval_outcome_state": "excluded",
            "opaque_document_source_artifact_command_credential_state": "excluded",
            "worker_log_identity_test_state": "excluded",
            "cross_project_payload_state": "excluded",
            "privacy_filter_implementation_state": "not_implemented",
        },
        "evidence_plan": {
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "authoritative_persisted_source_and_materialization",
                    "slot_ref": "persisted-source-materialization-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "scope_rbac_and_non_disclosure_refusal",
                    "slot_ref": "scope-rbac-refusal-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "safe_projection_and_privacy_refusal",
                    "slot_ref": "safe-projection-privacy-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "query_order_freshness_empty_semantics",
                    "slot_ref": "query-order-empty-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "owner_product_browser_accessibility_review",
                    "slot_ref": "owner-product-browser-accessibility-slot-42",
                    "collection_mode": "owner_manual_browser_accessibility_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "owner_authorization_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_slot_ref": "dashboard-extension-owner-slot-42",
            "approval_scope": "one_dashboard_extension_contract_one_persisted_authoritative_source",
        },
        "implementation_constraints": {
            "route_registration_state": "not_registered",
            "database_migration_state": "not_created",
            "read_model_materialization_state": "not_created",
            "polling_subscription_state": "not_created",
            "websocket_state": "not_available",
            "live_progress_state": "not_available",
            "worker_runtime_state": "disabled",
            "source_model_shell_test_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "admission_sha256": "0" * 64,
    }
    result["admission_sha256"] = compute_dashboard_read_model_admission_sha256(result)
    return result


def test_valid_admission_design_stays_blocked_and_does_not_mutate_input() -> None:
    record = admission_design()
    original = deepcopy(record)

    validate_dashboard_read_model_admission(record)
    assert dashboard_read_model_admission_state(record) == (
        "blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence"
    )
    assert record == original


def test_schema_refuses_source_selection_completion_claims_and_unsafe_fields() -> None:
    source_selected = admission_design()
    source_selected["surface_admission_matrix"][0]["authoritative_source_state"] = (
        "local_control_run_snapshots"
    )
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(source_selected)

    completion_claim = admission_design()
    completion_claim["surface_admission_matrix"][1]["implementation_state"] = "implemented"
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(completion_claim)

    p4_design_as_data = admission_design()
    p4_design_as_data["p5_binding"]["p4_2_p4_3_design_data_state"] = "authoritative"
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(p4_design_as_data)

    raw_event = admission_design()
    raw_event["privacy_boundary"]["event"] = {"payload": "private"}
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(raw_event)

    owner_approved = admission_design()
    owner_approved["owner_authorization_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(owner_approved)

    evidence_collected = admission_design()
    evidence_collected["evidence_plan"]["evidence_slots"][0]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(evidence_collected)

    route_registered = admission_design()
    route_registered["implementation_constraints"]["route_registration_state"] = "registered"
    with pytest.raises(ValidationError):
        validate_dashboard_read_model_admission(route_registered)


def test_semantics_require_canonical_surface_evidence_and_owner_order() -> None:
    record = admission_design()
    surfaces = record["surface_admission_matrix"]
    surfaces[0], surfaces[1] = surfaces[1], surfaces[0]
    record["admission_sha256"] = compute_dashboard_read_model_admission_sha256(record)
    with pytest.raises(
        DashboardReadModelAdmissionError, match="canonical blocked entries and order"
    ):
        validate_dashboard_read_model_admission(record)

    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ["owner", "admin"]
    record["admission_sha256"] = compute_dashboard_read_model_admission_sha256(record)
    with pytest.raises(DashboardReadModelAdmissionError, match="eligible_roles"):
        validate_dashboard_read_model_admission(record)

    record = admission_design()
    slots = record["evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    record["admission_sha256"] = compute_dashboard_read_model_admission_sha256(record)
    with pytest.raises(DashboardReadModelAdmissionError, match="canonical order"):
        validate_dashboard_read_model_admission(record)


def test_digest_binds_blocked_source_and_evidence_references() -> None:
    record = admission_design()
    record["evidence_plan"]["evidence_slots"][0]["slot_ref"] = "replacement-source-slot-42"
    with pytest.raises(DashboardReadModelAdmissionError, match="admission_sha256"):
        validate_dashboard_read_model_admission(record)

    record = admission_design()
    record["owner_authorization_gate"]["approval_slot_ref"] = "replacement-owner-slot-42"
    with pytest.raises(DashboardReadModelAdmissionError, match="admission_sha256"):
        validate_dashboard_read_model_admission(record)


def test_direct_python_call_refuses_non_json_and_extra_nested_fields_before_returning_state() -> (
    None
):
    record = admission_design()
    record["implementation_constraints"]["public_listener"] = "0.0.0.0"
    record["admission_sha256"] = compute_dashboard_read_model_admission_sha256(record)

    with pytest.raises(DashboardReadModelAdmissionError, match="approved contract"):
        dashboard_read_model_admission_state(record)

    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ("admin", "owner")
    with pytest.raises(DashboardReadModelAdmissionError, match="must be a list"):
        dashboard_read_model_admission_state(record)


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


def test_admission_design_does_not_register_a_dashboard_route() -> None:
    paths = set(main.app.openapi()["paths"]) | _registered_route_paths()
    assert not {path for path in paths if "dashboard-read-model-admission" in path}
