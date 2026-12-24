"""Blocked-only P4.3 verification design for a future local-control stream.

This pure module records the replay, reconnect, ordering, privacy, isolation,
backpressure, and host-acceptance checks that a separately authorized stream
would need. It does not create a test runner, route, listener, connection,
credential/session/origin mechanism, load generator, target-hardware probe,
queue, worker, source reader, shell/test action, or external dispatch.
Every valid record remains blocked and unexecuted.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class LocalControlStreamVerificationDesignError(ValueError):
    """A P4.3 verification design violated a fail-closed boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
VERIFICATION_DESIGN_ID = re.compile(r"^lcsvd_[a-z0-9][a-z0-9_-]{2,61}$")

VERIFICATION_DESIGN_FIELDS = frozenset(
    {
        "schema_version",
        "stream_verification_design_id",
        "mode",
        "design_state",
        "p4_contract_binding",
        "synthetic_fixture_boundary",
        "verification_matrix",
        "evidence_plan",
        "owner_authorization_gate",
        "execution_constraints",
        "verification_design_sha256",
    }
)
P4_CONTRACT_BINDING_FIELDS = frozenset(
    {
        "p4_1_event_contract",
        "p4_1_snapshot_contract",
        "p4_1_replay_contract",
        "replay_cursor_fields",
        "p4_2_transport_contract",
        "p4_2_design_state",
        "gateway_path",
        "transport_implementation_state",
    }
)
SYNTHETIC_FIXTURE_BOUNDARY_FIELDS = frozenset(
    {
        "fixture_data_scope",
        "credentials_sessions_origins",
        "actor_source_artifact_command_credential_data",
        "cross_project_payload",
        "network_connection",
        "fixture_execution_state",
        "measurement_result_state",
    }
)
VERIFICATION_MATRIX_FIELDS = frozenset({"collection_state", "scenarios"})
VERIFICATION_SCENARIO_FIELDS = frozenset(
    {
        "scenario_id",
        "scenario_ref",
        "verification_mode",
        "execution_state",
        "expected_safety_outcome",
    }
)
EVIDENCE_PLAN_FIELDS = frozenset({"collection_state", "evidence_slots"})
EVIDENCE_SLOT_FIELDS = frozenset({"slot_id", "slot_ref", "collection_mode", "collection_state"})
OWNER_AUTHORIZATION_GATE_FIELDS = frozenset(
    {"approval_state", "eligible_roles", "approval_slot_ref", "approval_scope"}
)
EXECUTION_CONSTRAINT_FIELDS = frozenset(
    {
        "route_registration_state",
        "listener_state",
        "connection_attempt_state",
        "stream_service_state",
        "synthetic_fixture_runner_state",
        "load_generation_state",
        "target_hardware_state",
        "queue_fanout_state",
        "worker_runtime_state",
        "source_model_shell_test_state",
        "external_network_state",
        "external_dispatch_state",
    }
)

REPLAY_CURSOR_FIELDS = ("run_id", "after_sequence", "after_event_id")
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")
SCENARIO_ORDER = (
    "snapshot_then_events_strictly_after_cursor",
    "valid_server_cursor_resume",
    "invalid_stale_or_gap_cursor",
    "duplicate_event_id_delivery",
    "project_run_scope_isolation",
    "privacy_projection_refusal",
    "disconnect_reconnect_atomicity",
    "slow_consumer_backpressure_bounds",
    "gateway_host_browser_load_acceptance",
)
SCENARIO_MODES = {
    "snapshot_then_events_strictly_after_cursor": "design_only_metadata_review",
    "valid_server_cursor_resume": "design_only_metadata_review",
    "invalid_stale_or_gap_cursor": "design_only_metadata_review",
    "duplicate_event_id_delivery": "design_only_metadata_review",
    "project_run_scope_isolation": "owner_manual_policy_review",
    "privacy_projection_refusal": "owner_manual_policy_review",
    "disconnect_reconnect_atomicity": "owner_manual_policy_review",
    "slow_consumer_backpressure_bounds": "owner_manual_policy_review",
    "gateway_host_browser_load_acceptance": "owner_manual_host_acceptance",
}
SCENARIO_OUTCOMES = {
    "snapshot_then_events_strictly_after_cursor": "snapshot_precedes_only_strictly_later_events",
    "valid_server_cursor_resume": "resume_uses_exact_run_sequence_event_id",
    "invalid_stale_or_gap_cursor": "fresh_snapshot_and_http_replay_required",
    "duplicate_event_id_delivery": "event_id_deduplicate_required",
    "project_run_scope_isolation": "one_project_one_run_scope_required",
    "privacy_projection_refusal": "unsafe_fields_and_cross_project_data_excluded",
    "disconnect_reconnect_atomicity": "atomicity_evidence_required_before_service",
    "slow_consumer_backpressure_bounds": "fanout_and_load_policy_not_selected",
    "gateway_host_browser_load_acceptance": "target_hardware_and_browser_evidence_required",
}
EVIDENCE_SLOT_ORDER = (
    "p4_1_cursor_snapshot_fixture_boundary",
    "p4_2_auth_origin_rbac_refusal_requirements",
    "stream_snapshot_subscription_atomicity_evidence",
    "stream_privacy_isolation_backpressure_evidence",
    "target_hardware_gateway_browser_load_acceptance",
)
EVIDENCE_SLOT_MODES = {
    "p4_1_cursor_snapshot_fixture_boundary": "owner_manual_policy_review",
    "p4_2_auth_origin_rbac_refusal_requirements": "owner_manual_policy_review",
    "stream_snapshot_subscription_atomicity_evidence": "owner_manual_policy_review",
    "stream_privacy_isolation_backpressure_evidence": "owner_manual_policy_review",
    "target_hardware_gateway_browser_load_acceptance": "owner_manual_host_acceptance",
}

EXPECTED_P4_CONTRACT_BINDING = {
    "p4_1_event_contract": "local_control_event_envelope_v1",
    "p4_1_snapshot_contract": "local_control_run_snapshot_v1",
    "p4_1_replay_contract": "local_control_http_replay_v1",
    "p4_2_transport_contract": "local_control_stream_transport_design_v1",
    "p4_2_design_state": "blocked_pending_owner_and_transport_evidence",
    "gateway_path": "/ws",
    "transport_implementation_state": "not_implemented",
}
EXPECTED_SYNTHETIC_FIXTURE_BOUNDARY = {
    "fixture_data_scope": "synthetic_local_control_safe_metadata_only",
    "credentials_sessions_origins": "not_present",
    "actor_source_artifact_command_credential_data": "not_present",
    "cross_project_payload": "not_present",
    "network_connection": "not_created",
    "fixture_execution_state": "not_run",
    "measurement_result_state": "not_collected",
}
EXPECTED_EXECUTION_CONSTRAINTS = {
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
}


def _require_exact_fields(
    value: object,
    expected_fields: frozenset[str],
    field_name: str,
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise LocalControlStreamVerificationDesignError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise LocalControlStreamVerificationDesignError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise LocalControlStreamVerificationDesignError(
            f"{field_name} must be a bounded opaque reference"
        )
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise LocalControlStreamVerificationDesignError(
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


def _mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise LocalControlStreamVerificationDesignError(f"{field_name} must be an object")
    return value


def _sequence(value: object, field_name: str) -> Sequence[object]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise LocalControlStreamVerificationDesignError(f"{field_name} must be a list")
    return value


def _canonical_stream_verification_design_payload(design: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize a metadata-only test design without creating a fixture or transport."""

    binding = _mapping(design.get("p4_contract_binding"), "p4_contract_binding")
    fixture_boundary = _mapping(
        design.get("synthetic_fixture_boundary"), "synthetic_fixture_boundary"
    )
    matrix = _mapping(design.get("verification_matrix"), "verification_matrix")
    evidence = _mapping(design.get("evidence_plan"), "evidence_plan")
    owner_gate = _mapping(design.get("owner_authorization_gate"), "owner_authorization_gate")
    constraints = _mapping(design.get("execution_constraints"), "execution_constraints")

    cursor_fields = _sequence(
        binding.get("replay_cursor_fields"), "p4_contract_binding.replay_cursor_fields"
    )
    roles = _sequence(owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles")
    scenarios = _sequence(matrix.get("scenarios"), "verification_matrix.scenarios")
    slots = _sequence(evidence.get("evidence_slots"), "evidence_plan.evidence_slots")

    canonical_scenarios: list[dict[str, str]] = []
    for scenario in scenarios:
        scenario_mapping = _mapping(scenario, "verification_matrix.scenarios entry")
        canonical_scenarios.append(
            {
                "execution_state": str(scenario_mapping.get("execution_state", "")),
                "expected_safety_outcome": str(scenario_mapping.get("expected_safety_outcome", "")),
                "scenario_id": str(scenario_mapping.get("scenario_id", "")),
                "scenario_ref": _require_opaque_ref(
                    scenario_mapping.get("scenario_ref"), "verification scenario.scenario_ref"
                ),
                "verification_mode": str(scenario_mapping.get("verification_mode", "")),
            }
        )

    canonical_slots: list[dict[str, str]] = []
    for slot in slots:
        slot_mapping = _mapping(slot, "evidence_plan.evidence_slots entry")
        canonical_slots.append(
            {
                "collection_mode": str(slot_mapping.get("collection_mode", "")),
                "collection_state": str(slot_mapping.get("collection_state", "")),
                "slot_id": str(slot_mapping.get("slot_id", "")),
                "slot_ref": _require_opaque_ref(
                    slot_mapping.get("slot_ref"), "evidence plan slot.slot_ref"
                ),
            }
        )

    return {
        "design_state": str(design.get("design_state", "")),
        "evidence_plan": {
            "collection_state": str(evidence.get("collection_state", "")),
            "evidence_slots": canonical_slots,
        },
        "execution_constraints": {
            field_name: str(constraints.get(field_name, ""))
            for field_name in sorted(EXECUTION_CONSTRAINT_FIELDS)
        },
        "mode": str(design.get("mode", "")),
        "owner_authorization_gate": {
            "approval_scope": str(owner_gate.get("approval_scope", "")),
            "approval_slot_ref": _require_opaque_ref(
                owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
            ),
            "approval_state": str(owner_gate.get("approval_state", "")),
            "eligible_roles": sorted(str(role) for role in roles),
        },
        "p4_contract_binding": {
            "gateway_path": str(binding.get("gateway_path", "")),
            "p4_1_event_contract": str(binding.get("p4_1_event_contract", "")),
            "p4_1_replay_contract": str(binding.get("p4_1_replay_contract", "")),
            "p4_1_snapshot_contract": str(binding.get("p4_1_snapshot_contract", "")),
            "p4_2_design_state": str(binding.get("p4_2_design_state", "")),
            "p4_2_transport_contract": str(binding.get("p4_2_transport_contract", "")),
            "replay_cursor_fields": [str(field) for field in cursor_fields],
            "transport_implementation_state": str(
                binding.get("transport_implementation_state", "")
            ),
        },
        "schema_version": str(design.get("schema_version", "")),
        "stream_verification_design_id": str(design.get("stream_verification_design_id", "")),
        "synthetic_fixture_boundary": {
            field_name: str(fixture_boundary.get(field_name, ""))
            for field_name in sorted(SYNTHETIC_FIXTURE_BOUNDARY_FIELDS)
        },
        "verification_matrix": {
            "collection_state": str(matrix.get("collection_state", "")),
            "scenarios": canonical_scenarios,
        },
    }


def compute_local_control_stream_verification_design_sha256(design: Mapping[str, Any]) -> str:
    """Bind a P4.3 test design without running any fixture or socket."""

    payload = _canonical_stream_verification_design_payload(design)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _require_exact_static_values(
    value: Mapping[str, Any],
    expected: Mapping[str, str],
    field_name: str,
) -> None:
    for field_name_suffix, expected_value in expected.items():
        if value.get(field_name_suffix) != expected_value:
            raise LocalControlStreamVerificationDesignError(
                f"{field_name}.{field_name_suffix} must remain {expected_value}"
            )


def validate_local_control_stream_verification_design_semantics(
    design: Mapping[str, Any],
) -> None:
    """Validate an unexecuted P4.3 design and refuse test/service completion claims."""

    design = _require_exact_fields(
        design, VERIFICATION_DESIGN_FIELDS, "local control stream verification design"
    )
    if design.get("schema_version") != "1.0":
        raise LocalControlStreamVerificationDesignError(
            "stream verification schema_version is not supported"
        )
    design_id = design.get("stream_verification_design_id")
    if not isinstance(design_id, str) or not VERIFICATION_DESIGN_ID.fullmatch(design_id):
        raise LocalControlStreamVerificationDesignError("stream_verification_design_id is invalid")
    if design.get("mode") != "stream_verification_design_only":
        raise LocalControlStreamVerificationDesignError(
            "stream verification mode must remain stream_verification_design_only"
        )
    if (
        design.get("design_state")
        != "blocked_pending_service_authorization_and_acceptance_evidence"
    ):
        raise LocalControlStreamVerificationDesignError(
            "stream verification design state must remain "
            "blocked_pending_service_authorization_and_acceptance_evidence"
        )

    binding = _require_exact_fields(
        design.get("p4_contract_binding"), P4_CONTRACT_BINDING_FIELDS, "p4_contract_binding"
    )
    _require_exact_static_values(binding, EXPECTED_P4_CONTRACT_BINDING, "p4_contract_binding")
    cursor_fields = binding.get("replay_cursor_fields")
    if not isinstance(cursor_fields, list) or tuple(cursor_fields) != REPLAY_CURSOR_FIELDS:
        raise LocalControlStreamVerificationDesignError(
            "p4_contract_binding.replay_cursor_fields must remain in canonical server cursor order"
        )

    fixture_boundary = _require_exact_fields(
        design.get("synthetic_fixture_boundary"),
        SYNTHETIC_FIXTURE_BOUNDARY_FIELDS,
        "synthetic_fixture_boundary",
    )
    _require_exact_static_values(
        fixture_boundary, EXPECTED_SYNTHETIC_FIXTURE_BOUNDARY, "synthetic_fixture_boundary"
    )

    matrix = _require_exact_fields(
        design.get("verification_matrix"), VERIFICATION_MATRIX_FIELDS, "verification_matrix"
    )
    if matrix.get("collection_state") != "not_collected":
        raise LocalControlStreamVerificationDesignError(
            "verification_matrix.collection_state must remain not_collected"
        )
    scenarios = matrix.get("scenarios")
    if not isinstance(scenarios, list) or len(scenarios) != len(SCENARIO_ORDER):
        raise LocalControlStreamVerificationDesignError(
            "verification_matrix must contain every required scenario"
        )
    scenario_ids: list[str] = []
    for scenario in scenarios:
        checked_scenario = _require_exact_fields(
            scenario, VERIFICATION_SCENARIO_FIELDS, "verification scenario"
        )
        scenario_id = checked_scenario.get("scenario_id")
        if not isinstance(scenario_id, str):
            raise LocalControlStreamVerificationDesignError("verification scenario id is invalid")
        scenario_ids.append(scenario_id)
        _require_opaque_ref(
            checked_scenario.get("scenario_ref"), "verification scenario.scenario_ref"
        )
        if checked_scenario.get("execution_state") != "not_run":
            raise LocalControlStreamVerificationDesignError(
                "verification scenarios must remain not_run"
            )
        if checked_scenario.get("verification_mode") != SCENARIO_MODES.get(scenario_id):
            raise LocalControlStreamVerificationDesignError(
                "verification scenario has an unexpected verification mode"
            )
        if checked_scenario.get("expected_safety_outcome") != SCENARIO_OUTCOMES.get(scenario_id):
            raise LocalControlStreamVerificationDesignError(
                "verification scenario has an unexpected safety outcome"
            )
    if tuple(scenario_ids) != SCENARIO_ORDER:
        raise LocalControlStreamVerificationDesignError(
            "verification scenarios must be complete, unique, and in canonical order"
        )

    evidence = _require_exact_fields(
        design.get("evidence_plan"), EVIDENCE_PLAN_FIELDS, "evidence_plan"
    )
    if evidence.get("collection_state") != "not_collected":
        raise LocalControlStreamVerificationDesignError(
            "evidence_plan.collection_state must remain not_collected"
        )
    slots = evidence.get("evidence_slots")
    if not isinstance(slots, list) or len(slots) != len(EVIDENCE_SLOT_ORDER):
        raise LocalControlStreamVerificationDesignError(
            "evidence_plan must contain every required evidence slot"
        )
    slot_ids: list[str] = []
    for slot in slots:
        checked_slot = _require_exact_fields(slot, EVIDENCE_SLOT_FIELDS, "evidence plan slot")
        slot_id = checked_slot.get("slot_id")
        if not isinstance(slot_id, str):
            raise LocalControlStreamVerificationDesignError("evidence plan slot id is invalid")
        slot_ids.append(slot_id)
        _require_opaque_ref(checked_slot.get("slot_ref"), "evidence plan slot.slot_ref")
        if checked_slot.get("collection_state") != "not_collected":
            raise LocalControlStreamVerificationDesignError(
                "evidence plan slots must remain not_collected"
            )
        if checked_slot.get("collection_mode") != EVIDENCE_SLOT_MODES.get(slot_id):
            raise LocalControlStreamVerificationDesignError(
                "evidence plan slot has an unexpected collection mode"
            )
    if tuple(slot_ids) != EVIDENCE_SLOT_ORDER:
        raise LocalControlStreamVerificationDesignError(
            "evidence plan slots must be complete, unique, and in canonical order"
        )

    owner_gate = _require_exact_fields(
        design.get("owner_authorization_gate"),
        OWNER_AUTHORIZATION_GATE_FIELDS,
        "owner_authorization_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise LocalControlStreamVerificationDesignError(
            "stream verification owner approval must remain not_recorded"
        )
    roles = owner_gate.get("eligible_roles")
    if not isinstance(roles, list) or tuple(roles) != ELIGIBLE_APPROVER_ROLES:
        raise LocalControlStreamVerificationDesignError(
            "owner_authorization_gate.eligible_roles must remain the canonical owner/admin set"
        )
    _require_opaque_ref(
        owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
    )
    if (
        owner_gate.get("approval_scope")
        != "one_gateway_one_environment_one_stream_verification_plan"
    ):
        raise LocalControlStreamVerificationDesignError(
            "owner_authorization_gate.approval_scope is invalid"
        )

    constraints = _require_exact_fields(
        design.get("execution_constraints"), EXECUTION_CONSTRAINT_FIELDS, "execution_constraints"
    )
    _require_exact_static_values(
        constraints, EXPECTED_EXECUTION_CONSTRAINTS, "execution_constraints"
    )

    actual_digest = _require_sha256(
        design.get("verification_design_sha256"), "verification_design_sha256"
    )
    expected_digest = compute_local_control_stream_verification_design_sha256(design)
    if actual_digest != expected_digest:
        raise LocalControlStreamVerificationDesignError(
            "verification_design_sha256 does not match canonical stream verification design"
        )


def local_control_stream_verification_admission_state(design: Mapping[str, Any]) -> str:
    """Return the only permitted state; this helper cannot run a fixture or stream."""

    validate_local_control_stream_verification_design_semantics(design)
    return "blocked_pending_service_authorization_and_acceptance_evidence"
