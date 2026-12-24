"""Metadata-only QA/QC gates for the unified work lifecycle.

This module validates evidence and independent quality decisions in memory. It
has no API router, database write, queue, source/log access, worker launcher,
shell, Kanbo/Lamplark mutation, GitHub operation, release, or delivery client.
A passed QC decision can only report readiness; delivery dispatch remains off.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from no7_api.unified_work import OPAQUE_REF


class UnifiedQualityError(ValueError):
    """An evidence, QC independence, or handoff gate was violated."""


SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
EVIDENCE_ID = re.compile(r"^uev_[a-z0-9][a-z0-9_-]{2,61}$")
QC_DECISION_ID = re.compile(r"^uqc_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_ITEM_ID = re.compile(r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$")
PLAN_ID = re.compile(r"^uwp_[a-z0-9][a-z0-9_-]{2,61}$")
WORK_PACKAGE_ID = re.compile(r"^wp_[a-z0-9][a-z0-9_-]{2,61}$")
EVIDENCE_TYPES = frozenset({"implementation", "test", "security_review"})
EVIDENCE_RESULTS = frozenset({"passed", "failed", "inconclusive"})
ACTOR_KINDS = frozenset({"human", "ai", "system"})
PRODUCER_ROLES = frozenset({"engineering", "qa", "security"})
EXPECTED_PRODUCER_ROLE = {
    "implementation": "engineering",
    "test": "qa",
    "security_review": "security",
}
REVIEWER_ROLES = frozenset({"reviewer", "owner", "admin"})
QC_DECISIONS = frozenset({"passed", "rework_required", "blocked"})
MAX_EVIDENCE = 32

EVIDENCE_FIELDS = frozenset(
    {
        "schema_version",
        "evidence_id",
        "mode",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "work_package_id",
        "evidence_type",
        "result",
        "artifact_ref",
        "artifact_sha256",
        "produced_by",
        "produced_at",
        "redaction_state",
    }
)
PRODUCER_FIELDS = frozenset({"actor_kind", "actor_ref", "human_user_id", "producer_role"})
QC_FIELDS = frozenset(
    {
        "schema_version",
        "qc_decision_id",
        "mode",
        "tenant_id",
        "no7_project_id",
        "work_item_id",
        "plan_id",
        "work_package_id",
        "evidence_refs",
        "evidence_bundle_sha256",
        "reviewed_by",
        "reviewed_at",
        "decision",
        "handoff_state",
        "delivery_dispatch_state",
        "qc_decision_sha256",
    }
)
REVIEWER_FIELDS = frozenset({"user_id", "role"})


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise UnifiedQualityError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise UnifiedQualityError(f"{field_name} fields are not exactly the approved contract")
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise UnifiedQualityError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise UnifiedQualityError(f"{field_name} must be a lowercase SHA-256 digest")
    return value


def _require_uuid(value: object, field_name: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise UnifiedQualityError(f"{field_name} must be a UUID") from error


def _as_utc(value: object, field_name: str) -> datetime:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise UnifiedQualityError(f"{field_name} must be an ISO-8601 timestamp") from error
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise UnifiedQualityError(f"{field_name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None:
        raise UnifiedQualityError(f"{field_name} must include a timezone")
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


def _canonical_evidence_payload(evidence: Mapping[str, Any]) -> dict[str, Any]:
    producer = evidence.get("produced_by")
    if not isinstance(producer, Mapping):
        raise UnifiedQualityError("produced_by must be an object")
    return {
        "artifact_ref": _require_opaque_ref(evidence.get("artifact_ref"), "artifact_ref"),
        "artifact_sha256": _require_sha256(evidence.get("artifact_sha256"), "artifact_sha256"),
        "evidence_id": str(evidence.get("evidence_id", "")),
        "evidence_type": str(evidence.get("evidence_type", "")),
        "mode": str(evidence.get("mode", "")),
        "no7_project_id": str(_require_uuid(evidence.get("no7_project_id"), "no7_project_id")),
        "plan_id": str(evidence.get("plan_id", "")),
        "produced_at": _timestamp(evidence.get("produced_at"), "produced_at"),
        "produced_by": {
            "actor_kind": str(producer.get("actor_kind", "")),
            "actor_ref": _require_opaque_ref(producer.get("actor_ref"), "produced_by.actor_ref"),
            "human_user_id": (
                str(_require_uuid(producer.get("human_user_id"), "produced_by.human_user_id"))
                if producer.get("human_user_id") is not None
                else None
            ),
            "producer_role": str(producer.get("producer_role", "")),
        },
        "redaction_state": str(evidence.get("redaction_state", "")),
        "result": str(evidence.get("result", "")),
        "schema_version": str(evidence.get("schema_version", "")),
        "tenant_id": str(_require_uuid(evidence.get("tenant_id"), "tenant_id")),
        "work_item_id": str(evidence.get("work_item_id", "")),
        "work_package_id": str(evidence.get("work_package_id", "")),
    }


def compute_evidence_bundle_sha256(evidence_records: Sequence[Mapping[str, Any]]) -> str:
    """Digest evidence metadata independent of input order and without reading artifacts."""
    canonical_records = [_canonical_evidence_payload(record) for record in evidence_records]
    payload = {"evidence": sorted(canonical_records, key=lambda record: record["evidence_id"])}
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


def validate_unified_work_evidence_semantics(evidence: Mapping[str, Any]) -> None:
    """Validate a redacted evidence record even for direct Python callers."""
    evidence = _require_exact_fields(evidence, EVIDENCE_FIELDS, "evidence")
    if evidence.get("schema_version") != "1.0":
        raise UnifiedQualityError("evidence schema_version is not supported")
    if not isinstance(evidence.get("evidence_id"), str) or not EVIDENCE_ID.fullmatch(
        evidence["evidence_id"]
    ):
        raise UnifiedQualityError("evidence_id is invalid")
    if evidence.get("mode") != "metadata_only":
        raise UnifiedQualityError("evidence mode must remain metadata_only")
    _require_uuid(evidence.get("tenant_id"), "tenant_id")
    _require_uuid(evidence.get("no7_project_id"), "no7_project_id")
    if not isinstance(evidence.get("work_item_id"), str) or not WORK_ITEM_ID.fullmatch(
        evidence["work_item_id"]
    ):
        raise UnifiedQualityError("work_item_id is invalid")
    if not isinstance(evidence.get("plan_id"), str) or not PLAN_ID.fullmatch(evidence["plan_id"]):
        raise UnifiedQualityError("plan_id is invalid")
    if not isinstance(evidence.get("work_package_id"), str) or not WORK_PACKAGE_ID.fullmatch(
        evidence["work_package_id"]
    ):
        raise UnifiedQualityError("work_package_id is invalid")
    if evidence.get("evidence_type") not in EVIDENCE_TYPES:
        raise UnifiedQualityError("evidence_type is not supported")
    if evidence.get("result") not in EVIDENCE_RESULTS:
        raise UnifiedQualityError("evidence result is not supported")
    _require_opaque_ref(evidence.get("artifact_ref"), "artifact_ref")
    _require_sha256(evidence.get("artifact_sha256"), "artifact_sha256")
    _as_utc(evidence.get("produced_at"), "produced_at")
    if evidence.get("redaction_state") != "verified":
        raise UnifiedQualityError("evidence redaction_state must be verified")

    producer = _require_exact_fields(evidence.get("produced_by"), PRODUCER_FIELDS, "produced_by")
    if producer.get("actor_kind") not in ACTOR_KINDS:
        raise UnifiedQualityError("produced_by.actor_kind is not supported")
    _require_opaque_ref(producer.get("actor_ref"), "produced_by.actor_ref")
    if producer.get("producer_role") not in PRODUCER_ROLES:
        raise UnifiedQualityError("produced_by.producer_role is not supported")
    if producer["producer_role"] != EXPECTED_PRODUCER_ROLE[evidence["evidence_type"]]:
        raise UnifiedQualityError("evidence_type must match the producer department")
    human_user_id = producer.get("human_user_id")
    if producer.get("actor_kind") == "human":
        _require_uuid(human_user_id, "produced_by.human_user_id")
    elif human_user_id is not None:
        raise UnifiedQualityError("non-human evidence producer must not carry a human_user_id")


def _canonical_qc_payload(decision: Mapping[str, Any]) -> dict[str, Any]:
    reviewer = decision.get("reviewed_by")
    if not isinstance(reviewer, Mapping):
        raise UnifiedQualityError("reviewed_by must be an object")
    evidence_refs = decision.get("evidence_refs")
    if not isinstance(evidence_refs, list):
        raise UnifiedQualityError("evidence_refs must be a list")
    return {
        "decision": str(decision.get("decision", "")),
        "delivery_dispatch_state": str(decision.get("delivery_dispatch_state", "")),
        "evidence_bundle_sha256": _require_sha256(
            decision.get("evidence_bundle_sha256"), "evidence_bundle_sha256"
        ),
        "evidence_refs": sorted(str(value) for value in evidence_refs),
        "handoff_state": str(decision.get("handoff_state", "")),
        "mode": str(decision.get("mode", "")),
        "no7_project_id": str(_require_uuid(decision.get("no7_project_id"), "no7_project_id")),
        "plan_id": str(decision.get("plan_id", "")),
        "qc_decision_id": str(decision.get("qc_decision_id", "")),
        "reviewed_at": _timestamp(decision.get("reviewed_at"), "reviewed_at"),
        "reviewed_by": {
            "role": str(reviewer.get("role", "")),
            "user_id": str(_require_uuid(reviewer.get("user_id"), "reviewed_by.user_id")),
        },
        "schema_version": str(decision.get("schema_version", "")),
        "tenant_id": str(_require_uuid(decision.get("tenant_id"), "tenant_id")),
        "work_item_id": str(decision.get("work_item_id", "")),
        "work_package_id": str(decision.get("work_package_id", "")),
    }


def compute_qc_decision_sha256(decision: Mapping[str, Any]) -> str:
    """Bind the reviewer, evidence references, outcome, and disabled dispatch state."""
    return hashlib.sha256(_canonical_json(_canonical_qc_payload(decision))).hexdigest()


def validate_unified_qc_decision_semantics(decision: Mapping[str, Any]) -> None:
    """Validate a QC decision without turning it into a delivery action."""
    decision = _require_exact_fields(decision, QC_FIELDS, "QC decision")
    if decision.get("schema_version") != "1.0":
        raise UnifiedQualityError("QC decision schema_version is not supported")
    if not isinstance(decision.get("qc_decision_id"), str) or not QC_DECISION_ID.fullmatch(
        decision["qc_decision_id"]
    ):
        raise UnifiedQualityError("qc_decision_id is invalid")
    if decision.get("mode") != "review_only":
        raise UnifiedQualityError("QC decision mode must remain review_only")
    _require_uuid(decision.get("tenant_id"), "tenant_id")
    _require_uuid(decision.get("no7_project_id"), "no7_project_id")
    if not isinstance(decision.get("work_item_id"), str) or not WORK_ITEM_ID.fullmatch(
        decision["work_item_id"]
    ):
        raise UnifiedQualityError("work_item_id is invalid")
    if not isinstance(decision.get("plan_id"), str) or not PLAN_ID.fullmatch(decision["plan_id"]):
        raise UnifiedQualityError("plan_id is invalid")
    if not isinstance(decision.get("work_package_id"), str) or not WORK_PACKAGE_ID.fullmatch(
        decision["work_package_id"]
    ):
        raise UnifiedQualityError("work_package_id is invalid")

    evidence_refs = decision.get("evidence_refs")
    if not isinstance(evidence_refs, list) or not 2 <= len(evidence_refs) <= MAX_EVIDENCE:
        raise UnifiedQualityError("QC decision must reference between 2 and 32 evidence records")
    invalid_reference = any(
        not isinstance(reference, str) or not EVIDENCE_ID.fullmatch(reference)
        for reference in evidence_refs
    )
    if invalid_reference:
        raise UnifiedQualityError("QC evidence_refs contain an invalid evidence id")
    if evidence_refs != sorted(evidence_refs) or len(evidence_refs) != len(set(evidence_refs)):
        raise UnifiedQualityError("QC evidence_refs must be sorted and unique")
    _require_sha256(decision.get("evidence_bundle_sha256"), "evidence_bundle_sha256")

    reviewer = _require_exact_fields(decision.get("reviewed_by"), REVIEWER_FIELDS, "reviewed_by")
    _require_uuid(reviewer.get("user_id"), "reviewed_by.user_id")
    if reviewer.get("role") not in REVIEWER_ROLES:
        raise UnifiedQualityError("reviewed_by.role is not supported")
    _as_utc(decision.get("reviewed_at"), "reviewed_at")
    if decision.get("decision") not in QC_DECISIONS:
        raise UnifiedQualityError("QC decision outcome is not supported")
    expected_handoff = "ready_for_delivery" if decision.get("decision") == "passed" else "not_ready"
    if decision.get("handoff_state") != expected_handoff:
        raise UnifiedQualityError("handoff_state does not match QC decision")
    if decision.get("delivery_dispatch_state") != "disabled":
        raise UnifiedQualityError("delivery dispatch must remain disabled")
    actual_digest = _require_sha256(decision.get("qc_decision_sha256"), "qc_decision_sha256")
    expected_digest = compute_qc_decision_sha256(decision)
    if actual_digest != expected_digest:
        raise UnifiedQualityError("qc_decision_sha256 does not match canonical decision")


def validate_qc_gate(
    decision: Mapping[str, Any], evidence_records: Sequence[Mapping[str, Any]]
) -> dict[str, str]:
    """Validate QA evidence plus independent QC; return only a disabled-dispatch handoff state."""
    validate_unified_qc_decision_semantics(decision)
    if isinstance(evidence_records, (str, bytes)) or not isinstance(evidence_records, Sequence):
        raise UnifiedQualityError("evidence_records must be a sequence of evidence objects")
    if len(evidence_records) != len(decision["evidence_refs"]):
        raise UnifiedQualityError("QC evidence record count does not match evidence_refs")

    expected_scope = (
        UUID(str(decision["tenant_id"])),
        UUID(str(decision["no7_project_id"])),
        decision["work_item_id"],
        decision["plan_id"],
        decision["work_package_id"],
    )
    evidence_by_id: dict[str, Mapping[str, Any]] = {}
    latest_evidence_at: datetime | None = None
    human_producers: set[UUID] = set()
    has_implementation = False
    has_qa_test = False
    has_failed_or_inconclusive = False

    for evidence in evidence_records:
        validate_unified_work_evidence_semantics(evidence)
        evidence_scope = (
            UUID(str(evidence["tenant_id"])),
            UUID(str(evidence["no7_project_id"])),
            evidence["work_item_id"],
            evidence["plan_id"],
            evidence["work_package_id"],
        )
        if evidence_scope != expected_scope:
            raise UnifiedQualityError("evidence is outside QC decision tenant/project/work scope")
        evidence_id = evidence["evidence_id"]
        if evidence_id in evidence_by_id:
            raise UnifiedQualityError("QC evidence records must have unique evidence_id values")
        evidence_by_id[evidence_id] = evidence

        produced_at = _as_utc(evidence["produced_at"], "produced_at")
        latest_evidence_at = (
            max(latest_evidence_at, produced_at) if latest_evidence_at else produced_at
        )
        producer = evidence["produced_by"]
        if producer["actor_kind"] == "human":
            human_producers.add(UUID(str(producer["human_user_id"])))
        if evidence["evidence_type"] == "implementation":
            has_implementation = True
        if evidence["evidence_type"] == "test" and producer["producer_role"] == "qa":
            has_qa_test = True
        if evidence["result"] != "passed":
            has_failed_or_inconclusive = True

    if sorted(evidence_by_id) != decision["evidence_refs"]:
        raise UnifiedQualityError("QC evidence_refs do not exactly match evidence records")
    expected_bundle = compute_evidence_bundle_sha256(list(evidence_by_id.values()))
    if decision["evidence_bundle_sha256"] != expected_bundle:
        raise UnifiedQualityError("evidence_bundle_sha256 does not match evidence records")
    if not has_implementation or not has_qa_test:
        raise UnifiedQualityError("QC gate requires implementation and QA test evidence")

    reviewer_user_id = UUID(str(decision["reviewed_by"]["user_id"]))
    if reviewer_user_id in human_producers:
        raise UnifiedQualityError("QC reviewer must be independent from human evidence producers")
    reviewed_at = _as_utc(decision["reviewed_at"], "reviewed_at")
    if latest_evidence_at is not None and reviewed_at < latest_evidence_at:
        raise UnifiedQualityError("QC review cannot precede referenced evidence")
    if decision["decision"] == "passed" and has_failed_or_inconclusive:
        raise UnifiedQualityError("QC cannot pass while referenced evidence is not passed")

    return {
        "handoff_state": decision["handoff_state"],
        "delivery_dispatch_state": "disabled",
    }
