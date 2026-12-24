"""Blocked-only P4.2 design contract for a future local-control WebSocket transport.

This pure module records the decisions and evidence still required before a
WebSocket could be considered. It does not import a WebSocket implementation,
register a route, accept a connection, inspect credentials or headers, select a
session mechanism, read an origin, fan out events, or alter P4.1 persistence.
Every valid report remains blocked and unauthorised.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class LocalControlStreamTransportDesignError(ValueError):
    """A proposed P4.2 transport design violated a fail-closed boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
STREAM_TRANSPORT_DESIGN_ID = re.compile(r"^lcstd_[a-z0-9][a-z0-9_-]{2,61}$")

DESIGN_FIELDS = frozenset(
    {
        "schema_version",
        "stream_transport_design_id",
        "mode",
        "design_state",
        "p4_1_binding",
        "authentication_and_rbac_plan",
        "origin_plan",
        "privacy_plan",
        "reconnect_plan",
        "evidence_plan",
        "owner_authorization_gate",
        "transport_constraints",
        "design_sha256",
    }
)
P4_1_BINDING_FIELDS = frozenset(
    {
        "event_contract",
        "snapshot_contract",
        "replay_contract",
        "replay_cursor_fields",
        "initial_delivery",
        "server_sequence_authority",
    }
)
AUTHENTICATION_AND_RBAC_FIELDS = frozenset(
    {
        "http_identity_reference",
        "websocket_credential_transport",
        "session_policy_state",
        "authentication_failure_behavior",
        "rbac_revalidation",
        "subscription_scope",
        "authorization_state",
    }
)
ORIGIN_PLAN_FIELDS = frozenset(
    {
        "allowed_origin_source",
        "exact_origin_match",
        "missing_or_invalid_origin",
        "origin_policy_state",
    }
)
PRIVACY_PLAN_FIELDS = frozenset(
    {
        "outbound_projection",
        "actor_identity_state",
        "opaque_task_document_state",
        "source_artifact_command_credential_state",
        "cross_project_payload_state",
        "payload_filter_policy",
        "privacy_filter_state",
    }
)
RECONNECT_PLAN_FIELDS = frozenset(
    {
        "stream_order",
        "resume_cursor_policy",
        "invalid_or_gap_cursor_behavior",
        "duplicate_frame_policy",
        "snapshot_subscription_atomicity_state",
        "reconnect_test_state",
    }
)
EVIDENCE_PLAN_FIELDS = frozenset({"collection_state", "evidence_slots"})
EVIDENCE_SLOT_FIELDS = frozenset({"slot_id", "slot_ref", "collection_mode", "collection_state"})
OWNER_AUTHORIZATION_GATE_FIELDS = frozenset(
    {"approval_state", "eligible_roles", "approval_slot_ref", "approval_scope"}
)
TRANSPORT_CONSTRAINT_FIELDS = frozenset(
    {
        "gateway_path",
        "route_registration_state",
        "listener_state",
        "connection_acceptance_state",
        "same_origin_state",
        "queue_fanout_state",
        "worker_runtime_state",
        "source_model_shell_test_state",
        "external_dispatch_state",
    }
)

REPLAY_CURSOR_FIELDS = ("run_id", "after_sequence", "after_event_id")
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")
EVIDENCE_SLOT_ORDER = (
    "oidc_websocket_credential_transport",
    "origin_allowlist_and_session_policy",
    "project_rbac_subscription_revalidation",
    "snapshot_subscription_atomicity_and_cursor_replay",
    "privacy_projection_and_refusal_tests",
    "gateway_websocket_route_host_acceptance",
)
EVIDENCE_SLOT_MODES = {
    "oidc_websocket_credential_transport": "owner_manual_policy_review",
    "origin_allowlist_and_session_policy": "owner_manual_policy_review",
    "project_rbac_subscription_revalidation": "owner_manual_policy_review",
    "snapshot_subscription_atomicity_and_cursor_replay": "owner_manual_policy_review",
    "privacy_projection_and_refusal_tests": "owner_manual_policy_review",
    "gateway_websocket_route_host_acceptance": "owner_manual_host_acceptance",
}

EXPECTED_P4_1_BINDING = {
    "event_contract": "local_control_event_envelope_v1",
    "snapshot_contract": "local_control_run_snapshot_v1",
    "replay_contract": "local_control_http_replay_v1",
    "initial_delivery": "snapshot_then_events_strictly_after_cursor",
    "server_sequence_authority": "persisted_contiguous_sequence",
}
EXPECTED_AUTHENTICATION_AND_RBAC = {
    "http_identity_reference": "oidc_bearer_http_only",
    "websocket_credential_transport": "not_selected",
    "session_policy_state": "not_selected",
    "authentication_failure_behavior": "deny_without_fallback",
    "rbac_revalidation": "required_on_connect_subscribe_reconnect",
    "subscription_scope": "one_project_one_run_per_subscription",
    "authorization_state": "not_authorized",
}
EXPECTED_ORIGIN_PLAN = {
    "allowed_origin_source": "not_selected",
    "exact_origin_match": "required",
    "missing_or_invalid_origin": "deny",
    "origin_policy_state": "not_configured",
}
EXPECTED_PRIVACY_PLAN = {
    "outbound_projection": "local_control_safe_metadata_only",
    "actor_identity_state": "excluded",
    "opaque_task_document_state": "excluded",
    "source_artifact_command_credential_state": "excluded",
    "cross_project_payload_state": "excluded",
    "payload_filter_policy": "fixed_schema_only",
    "privacy_filter_state": "not_implemented",
}
EXPECTED_RECONNECT_PLAN = {
    "stream_order": "ascending_contiguous_sequence_per_run",
    "resume_cursor_policy": "server_validated_run_sequence_event_id",
    "invalid_or_gap_cursor_behavior": "snapshot_then_http_replay_required",
    "duplicate_frame_policy": "event_id_deduplicate_required",
    "snapshot_subscription_atomicity_state": "not_implemented",
    "reconnect_test_state": "not_run",
}
EXPECTED_TRANSPORT_CONSTRAINTS = {
    "gateway_path": "/ws",
    "route_registration_state": "not_registered",
    "listener_state": "disabled",
    "connection_acceptance_state": "disabled",
    "same_origin_state": "required_when_route_exists",
    "queue_fanout_state": "not_created",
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
        raise LocalControlStreamTransportDesignError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise LocalControlStreamTransportDesignError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise LocalControlStreamTransportDesignError(
            f"{field_name} must be a bounded opaque reference"
        )
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise LocalControlStreamTransportDesignError(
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
        raise LocalControlStreamTransportDesignError(f"{field_name} must be an object")
    return value


def _sequence(value: object, field_name: str) -> Sequence[object]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
        raise LocalControlStreamTransportDesignError(f"{field_name} must be a list")
    return value


def _canonical_stream_transport_design_payload(design: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize only bounded design metadata; never accept real origin/session data."""

    binding = _mapping(design.get("p4_1_binding"), "p4_1_binding")
    authentication = _mapping(
        design.get("authentication_and_rbac_plan"), "authentication_and_rbac_plan"
    )
    origin = _mapping(design.get("origin_plan"), "origin_plan")
    privacy = _mapping(design.get("privacy_plan"), "privacy_plan")
    reconnect = _mapping(design.get("reconnect_plan"), "reconnect_plan")
    evidence = _mapping(design.get("evidence_plan"), "evidence_plan")
    owner_gate = _mapping(design.get("owner_authorization_gate"), "owner_authorization_gate")
    constraints = _mapping(design.get("transport_constraints"), "transport_constraints")

    cursor_fields = _sequence(
        binding.get("replay_cursor_fields"), "p4_1_binding.replay_cursor_fields"
    )
    roles = _sequence(owner_gate.get("eligible_roles"), "owner_authorization_gate.eligible_roles")
    slots = _sequence(evidence.get("evidence_slots"), "evidence_plan.evidence_slots")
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
        "authentication_and_rbac_plan": {
            field_name: str(authentication.get(field_name, ""))
            for field_name in sorted(AUTHENTICATION_AND_RBAC_FIELDS)
        },
        "design_state": str(design.get("design_state", "")),
        "evidence_plan": {
            "collection_state": str(evidence.get("collection_state", "")),
            "evidence_slots": canonical_slots,
        },
        "mode": str(design.get("mode", "")),
        "origin_plan": {
            field_name: str(origin.get(field_name, "")) for field_name in sorted(ORIGIN_PLAN_FIELDS)
        },
        "owner_authorization_gate": {
            "approval_scope": str(owner_gate.get("approval_scope", "")),
            "approval_slot_ref": _require_opaque_ref(
                owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
            ),
            "approval_state": str(owner_gate.get("approval_state", "")),
            "eligible_roles": sorted(str(role) for role in roles),
        },
        "p4_1_binding": {
            "event_contract": str(binding.get("event_contract", "")),
            "initial_delivery": str(binding.get("initial_delivery", "")),
            "replay_contract": str(binding.get("replay_contract", "")),
            "replay_cursor_fields": [str(field) for field in cursor_fields],
            "server_sequence_authority": str(binding.get("server_sequence_authority", "")),
            "snapshot_contract": str(binding.get("snapshot_contract", "")),
        },
        "privacy_plan": {
            field_name: str(privacy.get(field_name, ""))
            for field_name in sorted(PRIVACY_PLAN_FIELDS)
        },
        "reconnect_plan": {
            field_name: str(reconnect.get(field_name, ""))
            for field_name in sorted(RECONNECT_PLAN_FIELDS)
        },
        "schema_version": str(design.get("schema_version", "")),
        "stream_transport_design_id": str(design.get("stream_transport_design_id", "")),
        "transport_constraints": {
            field_name: str(constraints.get(field_name, ""))
            for field_name in sorted(TRANSPORT_CONSTRAINT_FIELDS)
        },
    }


def compute_local_control_stream_transport_design_sha256(design: Mapping[str, Any]) -> str:
    """Bind a proposed transport policy without accepting a WebSocket connection."""

    payload = _canonical_stream_transport_design_payload(design)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def _require_exact_static_values(
    value: Mapping[str, Any],
    expected: Mapping[str, str],
    field_name: str,
) -> None:
    for field_name_suffix, expected_value in expected.items():
        if value.get(field_name_suffix) != expected_value:
            raise LocalControlStreamTransportDesignError(
                f"{field_name}.{field_name_suffix} must remain {expected_value}"
            )


def validate_local_control_stream_transport_design_semantics(
    design: Mapping[str, Any],
) -> None:
    """Validate unresolved prerequisites and forbid any transport authorization claim."""

    design = _require_exact_fields(design, DESIGN_FIELDS, "local control stream transport design")
    if design.get("schema_version") != "1.0":
        raise LocalControlStreamTransportDesignError(
            "stream transport schema_version is not supported"
        )
    design_id = design.get("stream_transport_design_id")
    if not isinstance(design_id, str) or not STREAM_TRANSPORT_DESIGN_ID.fullmatch(design_id):
        raise LocalControlStreamTransportDesignError("stream_transport_design_id is invalid")
    if design.get("mode") != "websocket_transport_design_only":
        raise LocalControlStreamTransportDesignError(
            "stream transport mode must remain websocket_transport_design_only"
        )
    if design.get("design_state") != "blocked_pending_owner_and_transport_evidence":
        raise LocalControlStreamTransportDesignError(
            "stream transport design state must remain blocked_pending_owner_and_transport_evidence"
        )

    binding = _require_exact_fields(design.get("p4_1_binding"), P4_1_BINDING_FIELDS, "p4_1_binding")
    _require_exact_static_values(binding, EXPECTED_P4_1_BINDING, "p4_1_binding")
    cursor_fields = binding.get("replay_cursor_fields")
    if not isinstance(cursor_fields, list) or tuple(cursor_fields) != REPLAY_CURSOR_FIELDS:
        raise LocalControlStreamTransportDesignError(
            "p4_1_binding.replay_cursor_fields must remain in canonical server cursor order"
        )

    authentication = _require_exact_fields(
        design.get("authentication_and_rbac_plan"),
        AUTHENTICATION_AND_RBAC_FIELDS,
        "authentication_and_rbac_plan",
    )
    _require_exact_static_values(
        authentication,
        EXPECTED_AUTHENTICATION_AND_RBAC,
        "authentication_and_rbac_plan",
    )

    origin = _require_exact_fields(design.get("origin_plan"), ORIGIN_PLAN_FIELDS, "origin_plan")
    _require_exact_static_values(origin, EXPECTED_ORIGIN_PLAN, "origin_plan")

    privacy = _require_exact_fields(design.get("privacy_plan"), PRIVACY_PLAN_FIELDS, "privacy_plan")
    _require_exact_static_values(privacy, EXPECTED_PRIVACY_PLAN, "privacy_plan")

    reconnect = _require_exact_fields(
        design.get("reconnect_plan"), RECONNECT_PLAN_FIELDS, "reconnect_plan"
    )
    _require_exact_static_values(reconnect, EXPECTED_RECONNECT_PLAN, "reconnect_plan")

    evidence = _require_exact_fields(
        design.get("evidence_plan"), EVIDENCE_PLAN_FIELDS, "evidence_plan"
    )
    if evidence.get("collection_state") != "not_collected":
        raise LocalControlStreamTransportDesignError(
            "evidence_plan.collection_state must remain not_collected"
        )
    slots = evidence.get("evidence_slots")
    if not isinstance(slots, list) or len(slots) != len(EVIDENCE_SLOT_ORDER):
        raise LocalControlStreamTransportDesignError(
            "evidence_plan must contain every required evidence slot"
        )
    slot_ids: list[str] = []
    for slot in slots:
        checked_slot = _require_exact_fields(slot, EVIDENCE_SLOT_FIELDS, "evidence plan slot")
        slot_id = checked_slot.get("slot_id")
        if not isinstance(slot_id, str):
            raise LocalControlStreamTransportDesignError("evidence plan slot id is invalid")
        slot_ids.append(slot_id)
        _require_opaque_ref(checked_slot.get("slot_ref"), "evidence plan slot.slot_ref")
        if checked_slot.get("collection_state") != "not_collected":
            raise LocalControlStreamTransportDesignError(
                "evidence plan slots must remain not_collected"
            )
        if checked_slot.get("collection_mode") != EVIDENCE_SLOT_MODES.get(slot_id):
            raise LocalControlStreamTransportDesignError(
                "evidence plan slot has an unexpected collection mode"
            )
    if tuple(slot_ids) != EVIDENCE_SLOT_ORDER:
        raise LocalControlStreamTransportDesignError(
            "evidence plan slots must be complete, unique, and in canonical order"
        )

    owner_gate = _require_exact_fields(
        design.get("owner_authorization_gate"),
        OWNER_AUTHORIZATION_GATE_FIELDS,
        "owner_authorization_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise LocalControlStreamTransportDesignError(
            "stream transport owner approval must remain not_recorded"
        )
    roles = owner_gate.get("eligible_roles")
    if not isinstance(roles, list) or tuple(roles) != ELIGIBLE_APPROVER_ROLES:
        raise LocalControlStreamTransportDesignError(
            "owner_authorization_gate.eligible_roles must remain the canonical owner/admin set"
        )
    _require_opaque_ref(
        owner_gate.get("approval_slot_ref"), "owner_authorization_gate.approval_slot_ref"
    )
    if owner_gate.get("approval_scope") != "one_gateway_one_environment_one_stream_contract":
        raise LocalControlStreamTransportDesignError(
            "owner_authorization_gate.approval_scope is invalid"
        )

    constraints = _require_exact_fields(
        design.get("transport_constraints"),
        TRANSPORT_CONSTRAINT_FIELDS,
        "transport_constraints",
    )
    _require_exact_static_values(
        constraints,
        EXPECTED_TRANSPORT_CONSTRAINTS,
        "transport_constraints",
    )

    actual_digest = _require_sha256(design.get("design_sha256"), "design_sha256")
    expected_digest = compute_local_control_stream_transport_design_sha256(design)
    if actual_digest != expected_digest:
        raise LocalControlStreamTransportDesignError(
            "design_sha256 does not match canonical stream transport design"
        )


def local_control_stream_transport_admission_state(design: Mapping[str, Any]) -> str:
    """Return the only allowed state; this function cannot register or start a transport."""

    validate_local_control_stream_transport_design_semantics(design)
    return "blocked_pending_owner_and_transport_evidence"
