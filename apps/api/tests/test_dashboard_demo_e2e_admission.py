"""Pin the P5.3 demo/E2E admission boundary before a pilot or demo exists."""

from __future__ import annotations

from copy import deepcopy

import pytest
from jsonschema.exceptions import ValidationError
from no7_api import main
from no7_api.contracts import validate_dashboard_demo_e2e_admission
from no7_api.dashboard_demo_e2e_admission import (
    DashboardDemoE2EAdmissionError,
    compute_dashboard_demo_e2e_admission_sha256,
    dashboard_demo_e2e_admission_state,
)


def admission_design() -> dict:
    result = {
        "schema_version": "1.0",
        "dashboard_demo_e2e_admission_id": "ddea_p5-demo-42",
        "mode": "dashboard_demo_e2e_admission_design_only",
        "admission_state": (
            "blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence"
        ),
        "p5_binding": {
            "board_state": "persisted_local_control_metadata_only",
            "source_state": "local_control_run_snapshots",
            "project_scope": "one_project_per_request",
            "transport_state": "http_read_only",
            "websocket_state": "not_available",
            "live_progress_state": "not_available",
            "p4_2_p4_3_design_data_state": "not_authoritative_for_dashboard_data",
            "dashboard_read_model_admission_state": (
                "blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence"
            ),
        },
        "authoritative_model_plan": {
            "persisted_event_authority_state": "not_selected",
            "persisted_approval_authority_state": "not_selected",
            "event_approval_linkage_state": "not_selected",
            "pilot_tenant_project_scope_state": "not_selected",
            "pilot_repository_state": "not_selected",
            "model_retention_state": "not_selected",
            "runtime_or_stream_source_state": "excluded",
            "cross_project_source_state": "excluded",
        },
        "demo_truthfulness_plan": {
            "demo_mode_state": "not_created",
            "unambiguous_demo_label_requirement": "required_before_any_implementation",
            "demo_label_copy_state": "not_selected",
            "live_state_claim_state": "not_available",
            "synthetic_demo_fixture_state": "not_created",
            "demo_to_live_equivalence_state": "forbidden",
            "unavailable_or_refusal_rendering_state": "must_not_render_as_demo_success",
            "live_transport_state": "not_available",
        },
        "workflow_e2e_plan": {
            "onboarding_workflow_state": "not_selected",
            "task_filtering_workflow_state": "not_selected",
            "approval_readout_workflow_state": "not_selected",
            "audit_readout_workflow_state": "not_selected",
            "browser_e2e_execution_state": "not_run",
            "pilot_environment_state": "not_selected",
            "test_data_creation_state": "not_created",
            "test_cleanup_state": "not_selected",
        },
        "rbac_privacy_refusal_plan": {
            "pilot_scope_rbac_contract_state": "not_selected",
            "non_disclosure_requirement": "deny_without_disclosure",
            "safe_projection_contract_state": "not_selected",
            "refusal_contract_state": "not_selected",
            "raw_event_payload_state": "excluded",
            "actor_identity_state": "excluded",
            "approval_outcome_state": "excluded_pending_separate_safe_projection_contract",
            "opaque_document_source_artifact_command_credential_state": "excluded",
            "cross_project_payload_state": "excluded",
            "privacy_filter_implementation_state": "not_implemented",
            "read_mutation_state": "no_mutation",
        },
        "evidence_plan": {
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "authoritative_persisted_event_and_approval_model",
                    "slot_ref": "persisted-event-approval-model-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "approved_pilot_tenant_project_repository_scope",
                    "slot_ref": "pilot-scope-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "demo_truthfulness_label_and_live_state_separation",
                    "slot_ref": "demo-truthfulness-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "scope_rbac_safe_projection_and_non_disclosure_refusal",
                    "slot_ref": "pilot-rbac-privacy-refusal-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "onboarding_task_filtering_approval_audit_e2e_design",
                    "slot_ref": "workflow-e2e-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "owner_product_browser_accessibility_pilot_review",
                    "slot_ref": "owner-browser-accessibility-slot-42",
                    "collection_mode": "owner_manual_browser_accessibility_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "owner_authorization_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_slot_ref": "demo-e2e-owner-slot-42",
            "approval_scope": "one_demo_e2e_pilot_one_persisted_event_approval_model",
        },
        "implementation_constraints": {
            "route_registration_state": "not_registered",
            "database_migration_state": "not_created",
            "read_model_materialization_state": "not_created",
            "demo_ui_state": "not_created",
            "synthetic_fixture_state": "not_created",
            "e2e_runner_state": "disabled",
            "browser_automation_state": "disabled",
            "polling_subscription_state": "not_created",
            "websocket_state": "not_available",
            "live_progress_state": "not_available",
            "worker_runtime_state": "disabled",
            "source_model_shell_test_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "demo_e2e_admission_sha256": "0" * 64,
    }
    result["demo_e2e_admission_sha256"] = compute_dashboard_demo_e2e_admission_sha256(result)
    return result


def test_valid_demo_e2e_admission_stays_blocked_and_does_not_mutate_input() -> None:
    record = admission_design()
    original = deepcopy(record)

    validate_dashboard_demo_e2e_admission(record)
    assert dashboard_demo_e2e_admission_state(record) == (
        "blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence"
    )
    assert record == original


def test_schema_refuses_source_demo_e2e_and_completion_claims() -> None:
    source_selected = admission_design()
    source_selected["authoritative_model_plan"]["persisted_event_authority_state"] = (
        "local_control_events"
    )
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(source_selected)

    synthetic_fixture = admission_design()
    synthetic_fixture["demo_truthfulness_plan"]["synthetic_demo_fixture_state"] = "created"
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(synthetic_fixture)

    p4_design_as_data = admission_design()
    p4_design_as_data["p5_binding"]["p4_2_p4_3_design_data_state"] = "authoritative"
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(p4_design_as_data)

    raw_event = admission_design()
    raw_event["rbac_privacy_refusal_plan"]["event"] = {"payload": "private"}
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(raw_event)

    owner_approved = admission_design()
    owner_approved["owner_authorization_gate"]["approval_state"] = "approved"
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(owner_approved)

    evidence_collected = admission_design()
    evidence_collected["evidence_plan"]["evidence_slots"][0]["collection_state"] = "collected"
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(evidence_collected)

    demo_ui_created = admission_design()
    demo_ui_created["implementation_constraints"]["demo_ui_state"] = "created"
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(demo_ui_created)

    e2e_runner_enabled = admission_design()
    e2e_runner_enabled["implementation_constraints"]["e2e_runner_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_dashboard_demo_e2e_admission(e2e_runner_enabled)


def test_semantics_require_canonical_evidence_and_owner_order() -> None:
    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ["owner", "admin"]
    record["demo_e2e_admission_sha256"] = compute_dashboard_demo_e2e_admission_sha256(record)
    with pytest.raises(DashboardDemoE2EAdmissionError, match="eligible_roles"):
        validate_dashboard_demo_e2e_admission(record)

    record = admission_design()
    slots = record["evidence_plan"]["evidence_slots"]
    slots[0], slots[1] = slots[1], slots[0]
    record["demo_e2e_admission_sha256"] = compute_dashboard_demo_e2e_admission_sha256(record)
    with pytest.raises(DashboardDemoE2EAdmissionError, match="canonical order"):
        validate_dashboard_demo_e2e_admission(record)


def test_digest_binds_identity_evidence_and_owner_references() -> None:
    record = admission_design()
    record["dashboard_demo_e2e_admission_id"] = "ddea_p5-demo-replacement"
    with pytest.raises(DashboardDemoE2EAdmissionError, match="demo_e2e_admission_sha256"):
        validate_dashboard_demo_e2e_admission(record)

    record = admission_design()
    record["evidence_plan"]["evidence_slots"][0]["slot_ref"] = "replacement-model-slot-42"
    with pytest.raises(DashboardDemoE2EAdmissionError, match="demo_e2e_admission_sha256"):
        validate_dashboard_demo_e2e_admission(record)

    record = admission_design()
    record["owner_authorization_gate"]["approval_slot_ref"] = "replacement-owner-slot-42"
    with pytest.raises(DashboardDemoE2EAdmissionError, match="demo_e2e_admission_sha256"):
        validate_dashboard_demo_e2e_admission(record)


def test_direct_python_call_refuses_non_json_and_extra_nested_fields_before_returning_state() -> (
    None
):
    record = admission_design()
    record["implementation_constraints"]["public_demo_url"] = "https://example.invalid"
    record["demo_e2e_admission_sha256"] = compute_dashboard_demo_e2e_admission_sha256(record)
    with pytest.raises(DashboardDemoE2EAdmissionError, match="approved contract"):
        dashboard_demo_e2e_admission_state(record)

    record = admission_design()
    record["owner_authorization_gate"]["eligible_roles"] = ("admin", "owner")
    with pytest.raises(DashboardDemoE2EAdmissionError, match="must be a list"):
        dashboard_demo_e2e_admission_state(record)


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


def test_admission_design_does_not_register_a_demo_or_e2e_route() -> None:
    paths = set(main.app.openapi()["paths"]) | _registered_route_paths()
    assert not {path for path in paths if "dashboard-demo-e2e-admission" in path}
