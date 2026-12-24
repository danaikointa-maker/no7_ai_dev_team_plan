"""Blocked-only preparation validation for a future unified browser gateway acceptance.

This module creates no source, host, browser, certificate, or routing evidence. It
never operates Caddy, Kanbo, Lamplark, No7 API, cloudflared, a shell, worker,
source import, network listener, release, deployment, notification, or delivery
service. It validates only a bounded plan for Owner/Admin operators to collect
acceptance evidence outside this process.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from no7_api.unified_work import OPAQUE_REF


class UnifiedGatewayAcceptancePreparationError(ValueError):
    """A unified-gateway acceptance preparation violated a safety boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
GATEWAY_ACCEPTANCE_PLAN_ID = re.compile(r"^ugap_[a-z0-9][a-z0-9_-]{2,61}$")

PREPARATION_FIELDS = frozenset(
    {
        "schema_version",
        "gateway_acceptance_plan_id",
        "mode",
        "preparation_state",
        "runtime_binding",
        "owner_acceptance_gate",
        "frontend_source_plan",
        "host_evidence_plan",
        "route_verification_plan",
        "gateway_policy_plan",
        "execution_constraints",
        "acceptance_plan_sha256",
    }
)
RUNTIME_BINDING_FIELDS = frozenset(
    {
        "environment",
        "runtime_profile_slot_ref",
        "runtime_config_sha256",
        "route_manifest_sha256",
        "release_manifest_sha256",
        "expected_gateway_contract",
        "expected_external_access_state",
    }
)
OWNER_ACCEPTANCE_GATE_FIELDS = frozenset(
    {
        "approval_state",
        "eligible_roles",
        "approval_record_slot_ref",
        "approval_scope",
    }
)
FRONTEND_SOURCE_PLAN_FIELDS = frozenset({"collection_state", "components"})
FRONTEND_SOURCE_COMPONENT_FIELDS = frozenset(
    {
        "component",
        "component_source_sha256",
        "source_provenance_slot_ref",
        "license_review_slot_ref",
        "production_build_slot_ref",
        "base_path_policy",
        "collection_state",
    }
)
HOST_EVIDENCE_PLAN_FIELDS = frozenset({"host_reference", "collection_state", "evidence_slots"})
HOST_EVIDENCE_SLOT_FIELDS = frozenset(
    {"slot_id", "slot_ref", "collection_mode", "collection_state"}
)
ROUTE_VERIFICATION_PLAN_FIELDS = frozenset(
    {
        "gateway_route_contract",
        "kanbo_root_path",
        "lamplark_base_path",
        "api_base_path",
        "websocket_state",
        "verification_state",
    }
)
GATEWAY_POLICY_PLAN_FIELDS = frozenset(
    {
        "gateway_listener_policy",
        "internal_service_policy",
        "legacy_dashboard_policy",
        "external_access_policy",
        "verification_state",
    }
)
EXECUTION_CONSTRAINT_FIELDS = frozenset(
    {
        "gateway_start_state",
        "service_start_state",
        "tunnel_start_state",
        "source_import_state",
        "external_dispatch_state",
    }
)

ENVIRONMENTS = frozenset({"development", "staging", "production"})
ELIGIBLE_APPROVER_ROLES = ("admin", "owner")
FRONTEND_COMPONENT_ORDER = ("kanbo", "lamplark")
FRONTEND_COMPONENT_BASE_PATHS = {
    "kanbo": "root_only",
    "lamplark": "office_only",
}
HOST_EVIDENCE_SLOT_ORDER = (
    "windows_gateway_host_inventory",
    "caddy_binary_provenance",
    "caddy_configuration_validation_design",
    "local_ca_browser_acceptance_design",
    "loopback_route_and_external_boundary_design",
)
HOST_EVIDENCE_SLOT_MODES = {
    "windows_gateway_host_inventory": "owner_manual_read_only",
    "caddy_binary_provenance": "owner_manual_read_only",
    "caddy_configuration_validation_design": "owner_manual_policy_review",
    "local_ca_browser_acceptance_design": "owner_manual_policy_review",
    "loopback_route_and_external_boundary_design": "owner_manual_policy_review",
}


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise UnifiedGatewayAcceptancePreparationError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise UnifiedGatewayAcceptancePreparationError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise UnifiedGatewayAcceptancePreparationError(
            f"{field_name} must be a bounded opaque reference"
        )
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise UnifiedGatewayAcceptancePreparationError(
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


def _canonical_gateway_preparation_payload(preparation: Mapping[str, Any]) -> dict[str, Any]:
    runtime = preparation.get("runtime_binding")
    owner_gate = preparation.get("owner_acceptance_gate")
    source_plan = preparation.get("frontend_source_plan")
    host_plan = preparation.get("host_evidence_plan")
    route_plan = preparation.get("route_verification_plan")
    policy_plan = preparation.get("gateway_policy_plan")
    constraints = preparation.get("execution_constraints")
    for field_name, value in (
        ("runtime_binding", runtime),
        ("owner_acceptance_gate", owner_gate),
        ("frontend_source_plan", source_plan),
        ("host_evidence_plan", host_plan),
        ("route_verification_plan", route_plan),
        ("gateway_policy_plan", policy_plan),
        ("execution_constraints", constraints),
    ):
        if not isinstance(value, Mapping):
            raise UnifiedGatewayAcceptancePreparationError(f"{field_name} must be an object")

    components = source_plan.get("components")
    if not isinstance(components, Sequence) or isinstance(components, (str, bytes)):
        raise UnifiedGatewayAcceptancePreparationError(
            "frontend_source_plan.components must be a list"
        )
    canonical_components: list[dict[str, str]] = []
    for component in components:
        if not isinstance(component, Mapping):
            raise UnifiedGatewayAcceptancePreparationError(
                "frontend_source_plan.components must contain objects"
            )
        canonical_components.append(
            {
                "base_path_policy": str(component.get("base_path_policy", "")),
                "collection_state": str(component.get("collection_state", "")),
                "component": str(component.get("component", "")),
                "component_source_sha256": _require_sha256(
                    component.get("component_source_sha256"),
                    "frontend source component.component_source_sha256",
                ),
                "license_review_slot_ref": _require_opaque_ref(
                    component.get("license_review_slot_ref"),
                    "frontend source component.license_review_slot_ref",
                ),
                "production_build_slot_ref": _require_opaque_ref(
                    component.get("production_build_slot_ref"),
                    "frontend source component.production_build_slot_ref",
                ),
                "source_provenance_slot_ref": _require_opaque_ref(
                    component.get("source_provenance_slot_ref"),
                    "frontend source component.source_provenance_slot_ref",
                ),
            }
        )

    evidence_slots = host_plan.get("evidence_slots")
    if not isinstance(evidence_slots, Sequence) or isinstance(evidence_slots, (str, bytes)):
        raise UnifiedGatewayAcceptancePreparationError(
            "host_evidence_plan.evidence_slots must be a list"
        )
    canonical_slots: list[dict[str, str]] = []
    for slot in evidence_slots:
        if not isinstance(slot, Mapping):
            raise UnifiedGatewayAcceptancePreparationError(
                "host_evidence_plan.evidence_slots must contain objects"
            )
        canonical_slots.append(
            {
                "collection_mode": str(slot.get("collection_mode", "")),
                "collection_state": str(slot.get("collection_state", "")),
                "slot_id": str(slot.get("slot_id", "")),
                "slot_ref": _require_opaque_ref(
                    slot.get("slot_ref"), "host evidence slot.slot_ref"
                ),
            }
        )

    eligible_roles = owner_gate.get("eligible_roles")
    if not isinstance(eligible_roles, Sequence) or isinstance(eligible_roles, (str, bytes)):
        raise UnifiedGatewayAcceptancePreparationError(
            "owner_acceptance_gate.eligible_roles must be a list"
        )

    return {
        "acceptance_plan_id": str(preparation.get("gateway_acceptance_plan_id", "")),
        "execution_constraints": {
            "external_dispatch_state": str(constraints.get("external_dispatch_state", "")),
            "gateway_start_state": str(constraints.get("gateway_start_state", "")),
            "service_start_state": str(constraints.get("service_start_state", "")),
            "source_import_state": str(constraints.get("source_import_state", "")),
            "tunnel_start_state": str(constraints.get("tunnel_start_state", "")),
        },
        "frontend_source_plan": {
            "collection_state": str(source_plan.get("collection_state", "")),
            "components": canonical_components,
        },
        "gateway_policy_plan": {
            "external_access_policy": str(policy_plan.get("external_access_policy", "")),
            "gateway_listener_policy": str(policy_plan.get("gateway_listener_policy", "")),
            "internal_service_policy": str(policy_plan.get("internal_service_policy", "")),
            "legacy_dashboard_policy": str(policy_plan.get("legacy_dashboard_policy", "")),
            "verification_state": str(policy_plan.get("verification_state", "")),
        },
        "host_evidence_plan": {
            "collection_state": str(host_plan.get("collection_state", "")),
            "evidence_slots": canonical_slots,
            "host_reference": _require_opaque_ref(
                host_plan.get("host_reference"), "host_evidence_plan.host_reference"
            ),
        },
        "mode": str(preparation.get("mode", "")),
        "owner_acceptance_gate": {
            "approval_record_slot_ref": _require_opaque_ref(
                owner_gate.get("approval_record_slot_ref"),
                "owner_acceptance_gate.approval_record_slot_ref",
            ),
            "approval_scope": str(owner_gate.get("approval_scope", "")),
            "approval_state": str(owner_gate.get("approval_state", "")),
            "eligible_roles": sorted(str(role) for role in eligible_roles),
        },
        "preparation_state": str(preparation.get("preparation_state", "")),
        "route_verification_plan": {
            "api_base_path": str(route_plan.get("api_base_path", "")),
            "gateway_route_contract": str(route_plan.get("gateway_route_contract", "")),
            "kanbo_root_path": str(route_plan.get("kanbo_root_path", "")),
            "lamplark_base_path": str(route_plan.get("lamplark_base_path", "")),
            "verification_state": str(route_plan.get("verification_state", "")),
            "websocket_state": str(route_plan.get("websocket_state", "")),
        },
        "runtime_binding": {
            "environment": str(runtime.get("environment", "")),
            "expected_external_access_state": str(
                runtime.get("expected_external_access_state", "")
            ),
            "expected_gateway_contract": str(runtime.get("expected_gateway_contract", "")),
            "release_manifest_sha256": _require_sha256(
                runtime.get("release_manifest_sha256"), "runtime_binding.release_manifest_sha256"
            ),
            "route_manifest_sha256": _require_sha256(
                runtime.get("route_manifest_sha256"), "runtime_binding.route_manifest_sha256"
            ),
            "runtime_config_sha256": _require_sha256(
                runtime.get("runtime_config_sha256"), "runtime_binding.runtime_config_sha256"
            ),
            "runtime_profile_slot_ref": _require_opaque_ref(
                runtime.get("runtime_profile_slot_ref"), "runtime_binding.runtime_profile_slot_ref"
            ),
        },
        "schema_version": str(preparation.get("schema_version", "")),
    }


def compute_unified_gateway_acceptance_preparation_sha256(
    preparation: Mapping[str, Any],
) -> str:
    """Bind planned gateway evidence without creating an acceptance result."""
    payload = _canonical_gateway_preparation_payload(preparation)
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def validate_unified_gateway_acceptance_preparation_semantics(
    preparation: Mapping[str, Any],
) -> None:
    """Validate a plan while keeping gateway approval and evidence unobserved."""
    preparation = _require_exact_fields(
        preparation, PREPARATION_FIELDS, "gateway acceptance preparation"
    )
    if preparation.get("schema_version") != "1.0":
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway acceptance preparation schema_version is not supported"
        )
    plan_id = preparation.get("gateway_acceptance_plan_id")
    if not isinstance(plan_id, str) or not GATEWAY_ACCEPTANCE_PLAN_ID.fullmatch(plan_id):
        raise UnifiedGatewayAcceptancePreparationError("gateway_acceptance_plan_id is invalid")
    if preparation.get("mode") != "gateway_acceptance_preparation_only":
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway acceptance mode must remain gateway_acceptance_preparation_only"
        )
    if preparation.get("preparation_state") != "blocked_pending_owner_and_host_evidence":
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway preparation state must remain blocked_pending_owner_and_host_evidence"
        )

    runtime = _require_exact_fields(
        preparation.get("runtime_binding"), RUNTIME_BINDING_FIELDS, "runtime_binding"
    )
    if runtime.get("environment") not in ENVIRONMENTS:
        raise UnifiedGatewayAcceptancePreparationError("runtime_binding.environment is invalid")
    _require_opaque_ref(
        runtime.get("runtime_profile_slot_ref"), "runtime_binding.runtime_profile_slot_ref"
    )
    for field_name in (
        "runtime_config_sha256",
        "route_manifest_sha256",
        "release_manifest_sha256",
    ):
        _require_sha256(runtime.get(field_name), f"runtime_binding.{field_name}")
    if runtime.get("expected_gateway_contract") != "one_gateway_three_service_routes_v1":
        raise UnifiedGatewayAcceptancePreparationError(
            "runtime binding must remain one_gateway_three_service_routes_v1"
        )
    if runtime.get("expected_external_access_state") != "disabled":
        raise UnifiedGatewayAcceptancePreparationError(
            "runtime binding must keep external access disabled"
        )

    owner_gate = _require_exact_fields(
        preparation.get("owner_acceptance_gate"),
        OWNER_ACCEPTANCE_GATE_FIELDS,
        "owner_acceptance_gate",
    )
    if owner_gate.get("approval_state") != "not_recorded":
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway owner approval must remain not_recorded in preparation"
        )
    roles = owner_gate.get("eligible_roles")
    if not isinstance(roles, list) or roles != list(ELIGIBLE_APPROVER_ROLES):
        raise UnifiedGatewayAcceptancePreparationError(
            "owner_acceptance_gate.eligible_roles must be the sorted owner/admin eligibility set"
        )
    _require_opaque_ref(
        owner_gate.get("approval_record_slot_ref"),
        "owner_acceptance_gate.approval_record_slot_ref",
    )
    if owner_gate.get("approval_scope") != "one_environment_one_reviewed_release":
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway approval scope must remain one_environment_one_reviewed_release"
        )

    source_plan = _require_exact_fields(
        preparation.get("frontend_source_plan"),
        FRONTEND_SOURCE_PLAN_FIELDS,
        "frontend_source_plan",
    )
    if source_plan.get("collection_state") != "not_collected":
        raise UnifiedGatewayAcceptancePreparationError(
            "frontend source evidence must remain not_collected in preparation"
        )
    components = source_plan.get("components")
    if not isinstance(components, list) or len(components) != len(FRONTEND_COMPONENT_ORDER):
        raise UnifiedGatewayAcceptancePreparationError(
            "frontend source plan must contain every required component"
        )
    component_names: list[str] = []
    for component in components:
        checked_component = _require_exact_fields(
            component, FRONTEND_SOURCE_COMPONENT_FIELDS, "frontend source component"
        )
        component_name = checked_component.get("component")
        if not isinstance(component_name, str):
            raise UnifiedGatewayAcceptancePreparationError(
                "frontend source component name is invalid"
            )
        component_names.append(component_name)
        _require_sha256(
            checked_component.get("component_source_sha256"),
            "frontend source component.component_source_sha256",
        )
        for field_name in (
            "source_provenance_slot_ref",
            "license_review_slot_ref",
            "production_build_slot_ref",
        ):
            _require_opaque_ref(
                checked_component.get(field_name), f"frontend source component.{field_name}"
            )
        if checked_component.get("collection_state") != "not_collected":
            raise UnifiedGatewayAcceptancePreparationError(
                "frontend source components must remain not_collected in preparation"
            )
        if checked_component.get("base_path_policy") != FRONTEND_COMPONENT_BASE_PATHS.get(
            component_name
        ):
            raise UnifiedGatewayAcceptancePreparationError(
                "frontend source component has an unexpected base-path policy"
            )
    if tuple(component_names) != FRONTEND_COMPONENT_ORDER:
        raise UnifiedGatewayAcceptancePreparationError(
            "frontend source components must be complete, unique, and in canonical order"
        )

    host_plan = _require_exact_fields(
        preparation.get("host_evidence_plan"), HOST_EVIDENCE_PLAN_FIELDS, "host_evidence_plan"
    )
    _require_opaque_ref(host_plan.get("host_reference"), "host_evidence_plan.host_reference")
    if host_plan.get("collection_state") != "not_collected":
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway host evidence collection must remain not_collected in preparation"
        )
    slots = host_plan.get("evidence_slots")
    if not isinstance(slots, list) or len(slots) != len(HOST_EVIDENCE_SLOT_ORDER):
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway host evidence plan must contain every required slot"
        )
    slot_ids: list[str] = []
    for slot in slots:
        checked_slot = _require_exact_fields(
            slot, HOST_EVIDENCE_SLOT_FIELDS, "gateway host evidence slot"
        )
        slot_id = checked_slot.get("slot_id")
        if not isinstance(slot_id, str):
            raise UnifiedGatewayAcceptancePreparationError(
                "gateway host evidence slot id is invalid"
            )
        slot_ids.append(slot_id)
        _require_opaque_ref(checked_slot.get("slot_ref"), "gateway host evidence slot.slot_ref")
        if checked_slot.get("collection_state") != "not_collected":
            raise UnifiedGatewayAcceptancePreparationError(
                "gateway host evidence slots must remain not_collected in preparation"
            )
        if checked_slot.get("collection_mode") != HOST_EVIDENCE_SLOT_MODES.get(slot_id):
            raise UnifiedGatewayAcceptancePreparationError(
                "gateway host evidence slot has an unexpected collection mode"
            )
    if tuple(slot_ids) != HOST_EVIDENCE_SLOT_ORDER:
        raise UnifiedGatewayAcceptancePreparationError(
            "gateway host evidence slots must be complete, unique, and in canonical order"
        )

    route_plan = _require_exact_fields(
        preparation.get("route_verification_plan"),
        ROUTE_VERIFICATION_PLAN_FIELDS,
        "route_verification_plan",
    )
    expected_route_plan = {
        "gateway_route_contract": "one_gateway_three_service_routes_v1",
        "kanbo_root_path": "/",
        "lamplark_base_path": "/office",
        "api_base_path": "/api",
        "websocket_state": "disabled",
        "verification_state": "not_run",
    }
    for field_name, expected_value in expected_route_plan.items():
        if route_plan.get(field_name) != expected_value:
            raise UnifiedGatewayAcceptancePreparationError(
                f"route_verification_plan.{field_name} must remain {expected_value}"
            )

    policy_plan = _require_exact_fields(
        preparation.get("gateway_policy_plan"),
        GATEWAY_POLICY_PLAN_FIELDS,
        "gateway_policy_plan",
    )
    expected_policy_plan = {
        "gateway_listener_policy": "loopback_only",
        "internal_service_policy": "loopback_only",
        "legacy_dashboard_policy": "loopback_operator_only",
        "external_access_policy": "disabled_pending_separate_acceptance",
        "verification_state": "not_run",
    }
    for field_name, expected_value in expected_policy_plan.items():
        if policy_plan.get(field_name) != expected_value:
            raise UnifiedGatewayAcceptancePreparationError(
                f"gateway_policy_plan.{field_name} must remain {expected_value}"
            )

    constraints = _require_exact_fields(
        preparation.get("execution_constraints"),
        EXECUTION_CONSTRAINT_FIELDS,
        "execution_constraints",
    )
    for field_name in EXECUTION_CONSTRAINT_FIELDS:
        if constraints.get(field_name) != "disabled":
            raise UnifiedGatewayAcceptancePreparationError(
                f"execution_constraints.{field_name} must remain disabled"
            )

    actual_digest = _require_sha256(
        preparation.get("acceptance_plan_sha256"), "acceptance_plan_sha256"
    )
    expected_digest = compute_unified_gateway_acceptance_preparation_sha256(preparation)
    if actual_digest != expected_digest:
        raise UnifiedGatewayAcceptancePreparationError(
            "acceptance_plan_sha256 does not match canonical gateway preparation"
        )


def unified_gateway_preparation_admission_state(preparation: Mapping[str, Any]) -> str:
    """Return the only permitted state; this helper cannot start or expose a service."""
    validate_unified_gateway_acceptance_preparation_semantics(preparation)
    return "blocked_pending_owner_and_host_evidence"
