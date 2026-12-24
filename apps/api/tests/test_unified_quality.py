from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_unified_qc_decision, validate_unified_work_evidence
from no7_api.unified_quality import (
    UnifiedQualityError,
    compute_evidence_bundle_sha256,
    compute_qc_decision_sha256,
    validate_qc_gate,
)

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def base_ids() -> dict[str, str]:
    return {
        "tenant_id": str(uuid4()),
        "no7_project_id": str(uuid4()),
        "work_item_id": "uwi_legacy-42",
        "plan_id": "uwp_legacy-42-v1",
        "work_package_id": "wp_implementation-1",
    }


def evidence_records() -> list[dict]:
    ids = base_ids()
    return [
        {
            "schema_version": "1.0",
            "evidence_id": "uev_implementation-1",
            "mode": "metadata_only",
            **ids,
            "evidence_type": "implementation",
            "result": "passed",
            "artifact_ref": "artifact-implementation-42",
            "artifact_sha256": DIGEST_A,
            "produced_by": {
                "actor_kind": "human",
                "actor_ref": "engineer-42",
                "human_user_id": str(uuid4()),
                "producer_role": "engineering",
            },
            "produced_at": "2026-12-02T01:00:00Z",
            "redaction_state": "verified",
        },
        {
            "schema_version": "1.0",
            "evidence_id": "uev_qa-test-1",
            "mode": "metadata_only",
            **ids,
            "evidence_type": "test",
            "result": "passed",
            "artifact_ref": "artifact-test-42",
            "artifact_sha256": DIGEST_B,
            "produced_by": {
                "actor_kind": "human",
                "actor_ref": "qa-42",
                "human_user_id": str(uuid4()),
                "producer_role": "qa",
            },
            "produced_at": "2026-12-02T01:01:00Z",
            "redaction_state": "verified",
        },
    ]


def qc_decision(records: list[dict]) -> dict:
    first = records[0]
    result = {
        "schema_version": "1.0",
        "qc_decision_id": "uqc_legacy-42",
        "mode": "review_only",
        "tenant_id": first["tenant_id"],
        "no7_project_id": first["no7_project_id"],
        "work_item_id": first["work_item_id"],
        "plan_id": first["plan_id"],
        "work_package_id": first["work_package_id"],
        "evidence_refs": sorted(record["evidence_id"] for record in records),
        "evidence_bundle_sha256": compute_evidence_bundle_sha256(records),
        "reviewed_by": {"user_id": str(uuid4()), "role": "reviewer"},
        "reviewed_at": "2026-12-02T01:02:00Z",
        "decision": "passed",
        "handoff_state": "ready_for_delivery",
        "delivery_dispatch_state": "disabled",
        "qc_decision_sha256": "0" * 64,
    }
    result["qc_decision_sha256"] = compute_qc_decision_sha256(result)
    return result


def test_passed_qa_and_independent_qc_produce_disabled_delivery_handoff() -> None:
    records = evidence_records()
    decision = qc_decision(records)
    for record in records:
        validate_unified_work_evidence(record)
    validate_unified_qc_decision(decision)

    handoff = validate_qc_gate(decision, records)
    assert handoff == {
        "handoff_state": "ready_for_delivery",
        "delivery_dispatch_state": "disabled",
    }


def test_evidence_schema_rejects_raw_content_paths_and_unverified_redaction() -> None:
    unsafe_path = evidence_records()[0]
    unsafe_path["artifact_ref"] = "C:/private/source"
    with pytest.raises(ValidationError):
        validate_unified_work_evidence(unsafe_path)

    unsafe_content = evidence_records()[0]
    unsafe_content["logs"] = "unbounded test output"
    with pytest.raises(ValidationError):
        validate_unified_work_evidence(unsafe_content)

    unverified = evidence_records()[0]
    unverified["redaction_state"] = "unknown"
    with pytest.raises(ValidationError):
        validate_unified_work_evidence(unverified)


def test_qc_gate_rejects_tampered_bundle_and_mismatched_scope() -> None:
    records = evidence_records()
    decision = qc_decision(records)
    decision["evidence_bundle_sha256"] = DIGEST_A
    decision["qc_decision_sha256"] = compute_qc_decision_sha256(decision)
    with pytest.raises(UnifiedQualityError, match="evidence_bundle_sha256"):
        validate_qc_gate(decision, records)

    records = evidence_records()
    decision = qc_decision(records)
    records[1]["no7_project_id"] = str(uuid4())
    with pytest.raises(UnifiedQualityError, match="outside QC decision"):
        validate_qc_gate(decision, records)


def test_qc_gate_requires_qa_test_and_all_passed_evidence_for_a_pass() -> None:
    records = evidence_records()
    records[1]["produced_by"]["producer_role"] = "engineering"
    decision = qc_decision(records)
    with pytest.raises(UnifiedQualityError, match="producer department"):
        validate_qc_gate(decision, records)

    records = evidence_records()
    records[1]["result"] = "failed"
    decision = qc_decision(records)
    with pytest.raises(UnifiedQualityError, match="cannot pass"):
        validate_qc_gate(decision, records)


def test_qc_reviewer_must_be_independent_and_review_after_evidence() -> None:
    records = evidence_records()
    decision = qc_decision(records)
    decision["reviewed_by"]["user_id"] = records[0]["produced_by"]["human_user_id"]
    decision["qc_decision_sha256"] = compute_qc_decision_sha256(decision)
    with pytest.raises(UnifiedQualityError, match="independent"):
        validate_qc_gate(decision, records)

    records = evidence_records()
    decision = qc_decision(records)
    decision["reviewed_at"] = "2026-12-02T01:00:30Z"
    decision["qc_decision_sha256"] = compute_qc_decision_sha256(decision)
    with pytest.raises(UnifiedQualityError, match="cannot precede"):
        validate_qc_gate(decision, records)


def test_non_passing_qc_cannot_claim_ready_delivery_or_enable_dispatch() -> None:
    records = evidence_records()
    decision = qc_decision(records)
    decision["decision"] = "rework_required"
    decision["handoff_state"] = "ready_for_delivery"
    decision["qc_decision_sha256"] = compute_qc_decision_sha256(decision)
    with pytest.raises(UnifiedQualityError, match="handoff_state"):
        validate_unified_qc_decision(decision)

    decision = qc_decision(records)
    decision["delivery_dispatch_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_unified_qc_decision(decision)


def test_evidence_bundle_digest_is_order_independent_and_direct_call_is_strict() -> None:
    records = evidence_records()
    reversed_digest = compute_evidence_bundle_sha256(list(reversed(records)))
    assert compute_evidence_bundle_sha256(records) == reversed_digest

    unsafe_records = deepcopy(records)
    unsafe_records[0]["source_url"] = "https://example.invalid"
    decision = qc_decision(unsafe_records)
    with pytest.raises(UnifiedQualityError, match="approved contract"):
        validate_qc_gate(decision, unsafe_records)
