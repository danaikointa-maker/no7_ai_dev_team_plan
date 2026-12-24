"""Blocked-only P5.3 admission contract for a future dashboard demo/E2E pilot.

P5.1/P5.2 expose only one project-scoped page of persisted local-control
metadata. This pure module captures the still-missing authority, pilot,
truthfulness, RBAC/privacy, evidence, and Owner/Admin prerequisites for a
possible P5.3 demo and E2E workflow. It selects no source or pilot, creates no
demo data or UI, registers no route, and runs no browser, worker, transport, or
external action. Every valid record remains blocked.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class DashboardDemoE2EAdmissionError(ValueError):
    """A proposed P5.3 demo/E2E admission crossed a fail-closed boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
DASHBOARD_DEMO_E2E_ADMISSION_ID = re.compile(r"^ddea_[a-z0-9][a-z0-9_-]{2,61}$")

ADMISSION_STATE = "blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence"
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")

ADMISSION_FIELDS = frozenset(
    {
        "schema_version",
        "dashboard_demo_e2e_admission_id",
        "mode",
        "admission_state",
        "p5_binding",
        "authoritative_model_plan",
        "demo_truthfulness_plan",
        "workflow_e2e_plan",
        "rbac_privacy_refusal_plan",
        "evidence_plan",
        "owner_authorization_gate",
        "implementation_constraints",
        "demo_e2e_admission_sha256",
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
        "dashboard_read_model_admission_state",
    }
)
AUTHORITATIVE_MODEL_PLAN_FIELDS = frozenset(
    {
        "persisted_event_authority_state",
        "persisted_approval_authority_state",
        "event_approval_linkage_state",
        "pilot_tenant_project_scope_state",
        "pilot_repository_state",
        "model_retention_state",
        "runtime_or_stream_source_state",
        "cross_project_source_state",
    }
)
DEMO_TRUTHFULNESS_PLAN_FIELDS = frozenset(
    {
        "demo_mode_state",
        "unambiguous_demo_label_requirement",
        "demo_label_copy_state",
        "live_state_claim_state",
        "synthetic_demo_fixture_state",
        "demo_to_live_equivalence_state",
        "unavailable_or_refusal_rendering_state",
        "live_transport_state",
    }
)
WORKFLOW_E2E_PLAN_FIELDS = frozenset(
    {
        "onboarding_workflow_state",
        "task_filtering_workflow_state",
        "approval_readout_workflow_state",
        "audit_readout_workflow_state",
        "browser_e2e_execution_state",
        "pilot_environment_state",
        "test_data_creation_state",
        "test_cleanup_state",
    }
)
RBAC_PRIVACY_REFUSAL_PLAN_FIELDS = frozenset(
    {
        "pilot_scope_rbac_contract_state",
        "non_disclosure_requirement",
        "safe_projection_contract_state",
        "refusal_contract_state",
        "raw_event_payload_state",
        "actor_identity_state",
        "approval_outcome_state",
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
        "demo_ui_state",
        "synthetic_fixture_state",
        "e2e_runner_state",
        "browser_automation_state",
        "polling_subscription_state",
        "websocket_state",
        "live_progress_state",
        "worker_runtime_state",
        "source_model_shell_test_state",
        "external_dispatch_state",
    }
)

EVIDENCE_SLOT_ORDER = (
    "authoritative_persisted_event_and_approval_model",
    "approved_pilot_tenant_project_repository_scope",
    "demo_truthfulness_label_and_live_state_separation",
    "scope_rbac_safe_projection_and_non_disclosure_refusal",
    "onboarding_task_filtering_approval_audit_e2e_design",
    "owner_product_browser_accessibility_pilot_review",
)
EVIDENCE_SLOT_MODES = {
    "authoritative_persisted_event_and_approval_model": "owner_manual_policy_review",
    "approved_pilot_tenant_project_repository_scope": "owner_manual_policy_review",
    "demo_truthfulness_label_and_live_state_separation": "owner_manual_policy_review",
    "scope_rbac_safe_projection_and_non_disclosure_refusal": "owner_manual_policy_review",
    "onboarding_task_filtering_approval_audit_e2e_design": "owner_manual_policy_review",
    "owner_product_browser_accessibility_pilot_review": (
        "owner_manual_browser_accessibility_review"
    ),
}

EXPECTED_P5_BINDING = {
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
}
EXPECTED_AUTHORITATIVE_MODEL_PLAN = {
    "persisted_event_authority_state": "not_selected",
    "persisted_approval_authority_state": "not_selected",
    "event_approval_linkage_state": "not_selected",
    "pilot_tenant_project_scope_state": "not_selected",
    "pilot_repository_state": "not_selected",
    "model_retention_state": "not_selected",
    "runtime_or_stream_source_state": "excluded",
    "cross_project_source_state": "excluded",
}
EXPECTED_DEMO_TRUTHFULNESS_PLAN = {
    "demo_mode_state": "not_created",
    "unambiguous_demo_label_requirement": "required_before_any_implementation",
    "demo_label_copy_state": "not_selected",
    "live_state_claim_state": "not_available",
    "synthetic_demo_fixture_state": "not_created",
    "demo_to_live_equivalence_state": "forbidden",
    "unavailable_or_refusal_rendering_state": "must_not_render_as_demo_success",
    "live_transport_state": "not_available",
}
EXPECTED_WORKFLOW_E2E_PLAN = {
    "onboarding_workflow_state": "not_selected",
    "task_filtering_workflow_state": "not_selected",
    "approval_readout_workflow_state": "not_selected",
    "audit_readout_workflow_state": "not_selected",
    "browser_e2e_execution_state": "not_run",
    "pilot_environment_state": "not_selected",
    "test_data_creation_state": "not_created",
    "test_cleanup_state": "not_selected",
}
EXPECTED_RBAC_PRIVACY_REFUSAL_PLAN = {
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
}
EXPECTED_IMPLEMENTATION_CONSTRAINTS = {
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
}


def _require_exact_fields(
    value: object,
    expected_fields: frozenset[str],
    field_name: str,
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise DashboardDemoE2EAdmissionError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise DashboardDemoE2EAdmissionError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise DashboardDemoE2EAdmissionError(f"{field_name} must be an object")
    return value


def _require_list(value: object, field_name: str) -> list[object]:
    if not isinstance(value, list):
        raise DashboardDemoE2EAdmissionError(f"{field_name} must be a list")
    return value


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise DashboardDemoE2EAdmissionError(f"{field_name} must be text")
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise DashboardDemoE2EAdmissionError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise DashboardDemoE2EAdmissionError(f"{field_name} must be a lowercase SHA-256 digest")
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


def _canonical_dashboard_demo_e2e_admission_payload(
    admission: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a digest payload without accepting a source, demo, pilot, or E2E run."""

    evidence_plan = _require_mapping(admission.get("evidence_plan"), "evidence_plan")
    owner_gate = _require_mapping(
        admission.get("owner_authorization_gate"), "owner_authorization_gate"
    )
    eligible_roles = _require_list(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )

    return {
        "admission_state": _require_text(admission.get("admission_state"), "admission_state"),
        "authoritative_model_plan": _canonical_text_mapping(
            admission.get("authoritative_model_plan"),
            AUTHORITATIVE_MODEL_PLAN_FIELDS,
            "authoritative_model_plan",
        ),
        "dashboard_demo_e2e_admission_id": _require_text(
            admission.get("dashboard_demo_e2e_admission_id"),
            "dashboard_demo_e2e_admission_id",
        ),
        "demo_truthfulness_plan": _canonical_text_mapping(
            admission.get("demo_truthfulness_plan"),
            DEMO_TRUTHFULNESS_PLAN_FIELDS,
            "demo_truthfulness_plan",
        ),
        "evidence_plan": {
            "collection_state": _require_text(
                evidence_plan.get("collection_state"), "evidence_plan.collection_state"
            ),
            "evidence_slots": _canonical_evidence_slots(evidence_plan.get("evidence_slots")),
        },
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
        "p5_binding": _canonical_text_mapping(
            admission.get("p5_binding"), P5_BINDING_FIELDS, "p5_binding"
        ),
        "rbac_privacy_refusal_plan": _canonical_text_mapping(
            admission.get("rbac_privacy_refusal_plan"),
            RBAC_PRIVACY_REFUSAL_PLAN_FIELDS,
            "rbac_privacy_refusal_plan",
        ),
        "schema_version": _require_text(admission.get("schema_version"), "schema_version"),
        "workflow_e2e_plan": _canonical_text_mapping(
            admission.get("workflow_e2e_plan"),
            WORKFLOW_E2E_PLAN_FIELDS,
            "workflow_e2e_plan",
        ),
    }


def compute_dashboard_demo_e2e_admission_sha256(admission: Mapping[str, Any]) -> str:
    """Hash the complete blocked P5.3 plan without turning it into a pilot grant."""

    payload = _canonical_dashboard_demo_e2e_admission_payload(admission)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _require_expected_mapping(
    value: object,
    expected: Mapping[str, str],
    field_name: str,
) -> Mapping[str, Any]:
    mapping = _require_exact_fields(value, frozenset(expected), field_name)
    for name, expected_value in expected.items():
        if mapping.get(name) != expected_value:
            raise DashboardDemoE2EAdmissionError(
                f"{field_name}.{name} must remain {expected_value}"
            )
    return mapping


def validate_dashboard_demo_e2e_admission_semantics(admission: Mapping[str, Any]) -> None:
    """Fail closed until the P5.3 model, pilot, and Owner/Admin evidence are separately approved."""

    record = _require_exact_fields(admission, ADMISSION_FIELDS, "dashboard demo E2E admission")
    if record.get("schema_version") != "1.0":
        raise DashboardDemoE2EAdmissionError("schema_version must remain 1.0")
    if record.get("mode") != "dashboard_demo_e2e_admission_design_only":
        raise DashboardDemoE2EAdmissionError(
            "mode must remain dashboard_demo_e2e_admission_design_only"
        )
    if record.get("admission_state") != ADMISSION_STATE:
        raise DashboardDemoE2EAdmissionError("admission_state must remain blocked")
    admission_id = _require_text(
        record.get("dashboard_demo_e2e_admission_id"), "dashboard_demo_e2e_admission_id"
    )
    if not DASHBOARD_DEMO_E2E_ADMISSION_ID.fullmatch(admission_id):
        raise DashboardDemoE2EAdmissionError(
            "dashboard_demo_e2e_admission_id must be a bounded design identifier"
        )

    _require_expected_mapping(record.get("p5_binding"), EXPECTED_P5_BINDING, "p5_binding")
    _require_expected_mapping(
        record.get("authoritative_model_plan"),
        EXPECTED_AUTHORITATIVE_MODEL_PLAN,
        "authoritative_model_plan",
    )
    _require_expected_mapping(
        record.get("demo_truthfulness_plan"),
        EXPECTED_DEMO_TRUTHFULNESS_PLAN,
        "demo_truthfulness_plan",
    )
    _require_expected_mapping(
        record.get("workflow_e2e_plan"),
        EXPECTED_WORKFLOW_E2E_PLAN,
        "workflow_e2e_plan",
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
        raise DashboardDemoE2EAdmissionError(
            "evidence_plan.collection_state must remain not_collected"
        )
    evidence_slots = _require_list(
        evidence_plan.get("evidence_slots"), "evidence_plan.evidence_slots"
    )
    if len(evidence_slots) != len(EVIDENCE_SLOT_ORDER):
        raise DashboardDemoE2EAdmissionError(
            "evidence_plan.evidence_slots must have the canonical length"
        )
    for index, slot_id in enumerate(EVIDENCE_SLOT_ORDER):
        slot = _require_exact_fields(
            evidence_slots[index], EVIDENCE_SLOT_FIELDS, f"evidence_plan.evidence_slots[{index}]"
        )
        if slot.get("slot_id") != slot_id:
            raise DashboardDemoE2EAdmissionError(
                "evidence_plan.evidence_slots must keep canonical order"
            )
        if slot.get("collection_mode") != EVIDENCE_SLOT_MODES[slot_id]:
            raise DashboardDemoE2EAdmissionError(
                "evidence_plan slot collection_mode is not approved"
            )
        if slot.get("collection_state") != "not_collected":
            raise DashboardDemoE2EAdmissionError("evidence_plan slot must remain not_collected")
        _require_opaque_ref(slot.get("slot_ref"), f"evidence_plan.evidence_slots[{index}].slot_ref")

    owner_gate = _require_exact_fields(
        record.get("owner_authorization_gate"),
        OWNER_AUTHORIZATION_GATE_FIELDS,
        "owner_authorization_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise DashboardDemoE2EAdmissionError(
            "owner_authorization_gate approval must remain not_recorded"
        )
    eligible_roles = _require_list(
        owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles"
    )
    if tuple(eligible_roles) != ELIGIBLE_APPROVER_ROLES:
        raise DashboardDemoE2EAdmissionError(
            "owner_authorization_gate.eligible_roles must keep canonical order"
        )
    _require_opaque_ref(
        owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
    )
    if owner_gate.get("approval_scope") != "one_demo_e2e_pilot_one_persisted_event_approval_model":
        raise DashboardDemoE2EAdmissionError(
            "owner_authorization_gate approval_scope is not approved"
        )

    expected_digest = compute_dashboard_demo_e2e_admission_sha256(record)
    actual_digest = _require_sha256(
        record.get("demo_e2e_admission_sha256"), "demo_e2e_admission_sha256"
    )
    if actual_digest != expected_digest:
        raise DashboardDemoE2EAdmissionError(
            "demo_e2e_admission_sha256 does not bind the blocked design"
        )


def dashboard_demo_e2e_admission_state(admission: Mapping[str, Any]) -> str:
    """Return the sole blocked state; it cannot create a demo or execute an E2E workflow."""

    validate_dashboard_demo_e2e_admission_semantics(admission)
    return ADMISSION_STATE
