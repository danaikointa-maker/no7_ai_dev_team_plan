"""Blocked-only delivery readiness validation for unified work.

This module validates local metadata references only. It has no GitHub client,
release publisher, deployment client, notification sender, external handoff,
network action, database write, shell, worker, or source access capability.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from no7_api.unified_work import OPAQUE_REF


class DeliveryReadinessError(ValueError):
    """A delivery-readiness record violated a fail-closed release boundary."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
DELIVERY_READINESS_ID = re.compile(r"^udr_[a-z0-9][a-z0-9_-]{2,61}$")
QC_DECISION_ID = re.compile(r"^uqc_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_ITEM_ID = re.compile(r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$")
PLAN_ID = re.compile(r"^uwp_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_PACKAGE_ID = re.compile(r"^wp_[a-z0-9][a-z0-9_-]{2,61}$")
OWNER_ROLES = frozenset({"owner", "admin"})

READINESS_FIELDS = frozenset(
    {
        "schema_version",
        "delivery_readiness_id",
        "mode",
        "delivery_state",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "work_package_id",
        "quality_handoff",
        "delivery_authorization",
        "release_rollback",
        "delivery_sha256",
    }
)
QUALITY_HANDOFF_FIELDS = frozenset(
    {"qc_decision_id", "qc_decision_sha256", "evidence_bundle_sha256", "handoff_state"}
)
AUTHORIZATION_FIELDS = frozenset(
    {"authorization_ref", "authorized_by_user_id", "authorizer_role", "authorized_at"}
)
RELEASE_ROLLBACK_FIELDS = frozenset(
    {
        "release_ref",
        "release_sha256",
        "rollback_ref",
        "publication_state",
        "external_dispatch_state",
    }
)


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise DeliveryReadinessError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise DeliveryReadinessError(f"{field_name} fields are not exactly the approved contract")
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise DeliveryReadinessError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise DeliveryReadinessError(f"{field_name} must be a lowercase SHA-256 digest")
    return value


def _require_uuid(value: object, field_name: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise DeliveryReadinessError(f"{field_name} must be a UUID") from error


def _as_utc(value: object, field_name: str) -> datetime:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise DeliveryReadinessError(f"{field_name} must be an ISO-8601 timestamp") from error
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise DeliveryReadinessError(f"{field_name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None:
        raise DeliveryReadinessError(f"{field_name} must include a timezone")
    return parsed.astimezone(UTC)


def _timestamp(value: object, field_name: str) -> str:
    return _as_utc(value, field_name).isoformat().replace("+00:00", "Z")


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_delivery_payload(readiness: Mapping[str, Any]) -> dict[str, Any]:
    handoff = readiness.get("quality_handoff")
    authorization = readiness.get("delivery_authorization")
    release_rollback = readiness.get("release_rollback")
    if not isinstance(handoff, Mapping):
        raise DeliveryReadinessError("quality_handoff must be an object")
    if not isinstance(authorization, Mapping):
        raise DeliveryReadinessError("delivery_authorization must be an object")
    if not isinstance(release_rollback, Mapping):
        raise DeliveryReadinessError("release_rollback must be an object")

    return {
        "delivery_authorization": {
            "authorization_ref": _require_opaque_ref(
                authorization.get("authorization_ref"), "delivery_authorization.authorization_ref"
            ),
            "authorized_at": _timestamp(
                authorization.get("authorized_at"), "delivery_authorization.authorized_at"
            ),
            "authorized_by_user_id": str(
                _require_uuid(
                    authorization.get("authorized_by_user_id"),
                    "delivery_authorization.authorized_by_user_id",
                )
            ),
            "authorizer_role": str(authorization.get("authorizer_role", "")),
        },
        "delivery_readiness_id": str(readiness.get("delivery_readiness_id", "")),
        "delivery_state": str(readiness.get("delivery_state", "")),
        "mode": str(readiness.get("mode", "")),
        "no7_project_id": str(_require_uuid(readiness.get("no7_project_id"), "no7_project_id")),
        "plan_id": str(readiness.get("plan_id", "")),
        "quality_handoff": {
            "evidence_bundle_sha256": _require_sha256(
                handoff.get("evidence_bundle_sha256"), "quality_handoff.evidence_bundle_sha256"
            ),
            "handoff_state": str(handoff.get("handoff_state", "")),
            "qc_decision_id": str(handoff.get("qc_decision_id", "")),
            "qc_decision_sha256": _require_sha256(
                handoff.get("qc_decision_sha256"), "quality_handoff.qc_decision_sha256"
            ),
        },
        "release_rollback": {
            "external_dispatch_state": str(release_rollback.get("external_dispatch_state", "")),
            "publication_state": str(release_rollback.get("publication_state", "")),
            "release_ref": _require_opaque_ref(
                release_rollback.get("release_ref"), "release_rollback.release_ref"
            ),
            "release_sha256": _require_sha256(
                release_rollback.get("release_sha256"), "release_rollback.release_sha256"
            ),
            "rollback_ref": _require_opaque_ref(
                release_rollback.get("rollback_ref"), "release_rollback.rollback_ref"
            ),
        },
        "schema_version": str(readiness.get("schema_version", "")),
        "tenant_id": str(_require_uuid(readiness.get("tenant_id"), "tenant_id")),
        "work_item_id": str(readiness.get("work_item_id", "")),
        "work_package_id": str(readiness.get("work_package_id", "")),
    }


def compute_delivery_readiness_sha256(readiness: Mapping[str, Any]) -> str:
    """Bind QC handoff, human authorization, and inactive release metadata."""
    return hashlib.sha256(_canonical_json(_canonical_delivery_payload(readiness))).hexdigest()


def validate_delivery_readiness_semantics(readiness: Mapping[str, Any]) -> None:
    """Validate delivery prerequisites while preserving a disabled external dispatch state."""
    readiness = _require_exact_fields(readiness, READINESS_FIELDS, "delivery readiness")
    if readiness.get("schema_version") != "1.0":
        raise DeliveryReadinessError("delivery readiness schema_version is not supported")
    delivery_readiness_id = readiness.get("delivery_readiness_id")
    if not isinstance(delivery_readiness_id, str) or not DELIVERY_READINESS_ID.fullmatch(
        delivery_readiness_id
    ):
        raise DeliveryReadinessError("delivery_readiness_id is invalid")
    if readiness.get("mode") != "readiness_only":
        raise DeliveryReadinessError("delivery readiness mode must remain readiness_only")
    if readiness.get("delivery_state") != "blocked_pending_external_delivery":
        raise DeliveryReadinessError("delivery state must remain blocked_pending_external_delivery")
    _require_uuid(readiness.get("tenant_id"), "tenant_id")
    _require_uuid(readiness.get("no7_project_id"), "no7_project_id")
    if not isinstance(readiness.get("work_item_id"), str) or not WORK_ITEM_ID.fullmatch(
        readiness["work_item_id"]
    ):
        raise DeliveryReadinessError("work_item_id is invalid")
    if not isinstance(readiness.get("plan_id"), str) or not PLAN_ID.fullmatch(readiness["plan_id"]):
        raise DeliveryReadinessError("plan_id is invalid")
    if not isinstance(readiness.get("work_package_id"), str) or not WORK_PACKAGE_ID.fullmatch(
        readiness["work_package_id"]
    ):
        raise DeliveryReadinessError("work_package_id is invalid")

    handoff = _require_exact_fields(
        readiness.get("quality_handoff"), QUALITY_HANDOFF_FIELDS, "quality_handoff"
    )
    if not isinstance(handoff.get("qc_decision_id"), str) or not QC_DECISION_ID.fullmatch(
        handoff["qc_decision_id"]
    ):
        raise DeliveryReadinessError("quality_handoff.qc_decision_id is invalid")
    _require_sha256(handoff.get("qc_decision_sha256"), "quality_handoff.qc_decision_sha256")
    _require_sha256(handoff.get("evidence_bundle_sha256"), "quality_handoff.evidence_bundle_sha256")
    if handoff.get("handoff_state") != "ready_for_delivery":
        raise DeliveryReadinessError("quality_handoff must be ready_for_delivery")

    authorization = _require_exact_fields(
        readiness.get("delivery_authorization"), AUTHORIZATION_FIELDS, "delivery_authorization"
    )
    _require_opaque_ref(
        authorization.get("authorization_ref"), "delivery_authorization.authorization_ref"
    )
    _require_uuid(
        authorization.get("authorized_by_user_id"), "delivery_authorization.authorized_by_user_id"
    )
    if authorization.get("authorizer_role") not in OWNER_ROLES:
        raise DeliveryReadinessError("delivery authorization must come from an owner or admin")
    _as_utc(authorization.get("authorized_at"), "delivery_authorization.authorized_at")

    release_rollback = _require_exact_fields(
        readiness.get("release_rollback"), RELEASE_ROLLBACK_FIELDS, "release_rollback"
    )
    _require_opaque_ref(release_rollback.get("release_ref"), "release_rollback.release_ref")
    _require_sha256(release_rollback.get("release_sha256"), "release_rollback.release_sha256")
    _require_opaque_ref(release_rollback.get("rollback_ref"), "release_rollback.rollback_ref")
    if release_rollback.get("publication_state") != "not_started":
        raise DeliveryReadinessError("release publication_state must remain not_started")
    if release_rollback.get("external_dispatch_state") != "disabled":
        raise DeliveryReadinessError("external delivery dispatch must remain disabled")

    actual_digest = _require_sha256(readiness.get("delivery_sha256"), "delivery_sha256")
    expected_digest = compute_delivery_readiness_sha256(readiness)
    if actual_digest != expected_digest:
        raise DeliveryReadinessError("delivery_sha256 does not match canonical readiness")


def delivery_admission_state(readiness: Mapping[str, Any]) -> str:
    """Return the only state this local contract permits; no external handoff occurs."""
    validate_delivery_readiness_semantics(readiness)
    return "blocked_pending_external_delivery"
