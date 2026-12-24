from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_delivery_readiness
from no7_api.delivery_readiness import (
    DeliveryReadinessError,
    compute_delivery_readiness_sha256,
    delivery_admission_state,
)

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
DIGEST_C = "c" * 64


def delivery_readiness() -> dict:
    result = {
        "schema_version": "1.0",
        "delivery_readiness_id": "udr_legacy-42",
        "mode": "readiness_only",
        "delivery_state": "blocked_pending_external_delivery",
        "tenant_id": str(uuid4()),
        "no7_project_id": str(uuid4()),
        "work_item_id": "uwi_legacy-42",
        "plan_id": "uwp_legacy-42-v1",
        "work_package_id": "wp_implementation-1",
        "quality_handoff": {
            "qc_decision_id": "uqc_legacy-42",
            "qc_decision_sha256": DIGEST_A,
            "evidence_bundle_sha256": DIGEST_B,
            "handoff_state": "ready_for_delivery",
        },
        "delivery_authorization": {
            "authorization_ref": "delivery-authorization-42",
            "authorized_by_user_id": str(uuid4()),
            "authorizer_role": "owner",
            "authorized_at": "2026-12-02T03:00:00Z",
        },
        "release_rollback": {
            "release_ref": "release-candidate-42",
            "release_sha256": DIGEST_C,
            "rollback_ref": "rollback-plan-42",
            "publication_state": "not_started",
            "external_dispatch_state": "disabled",
        },
        "delivery_sha256": "0" * 64,
    }
    result["delivery_sha256"] = compute_delivery_readiness_sha256(result)
    return result


def test_qc_handoff_and_owner_authorization_remain_blocked_for_external_delivery() -> None:
    readiness = delivery_readiness()
    validate_delivery_readiness(readiness)
    assert delivery_admission_state(readiness) == "blocked_pending_external_delivery"


def test_schema_rejects_external_target_url_raw_content_and_dispatch_fields() -> None:
    unsafe_url = delivery_readiness()
    unsafe_url["release_rollback"]["target_url"] = "https://example.invalid"
    with pytest.raises(ValidationError):
        validate_delivery_readiness(unsafe_url)

    unsafe_content = delivery_readiness()
    unsafe_content["customer_message"] = "Ship to customer now"
    with pytest.raises(ValidationError):
        validate_delivery_readiness(unsafe_content)


def test_digest_binds_qc_handoff_and_release_rollback_references() -> None:
    readiness = delivery_readiness()
    readiness["quality_handoff"]["qc_decision_sha256"] = DIGEST_C
    with pytest.raises(DeliveryReadinessError, match="delivery_sha256"):
        validate_delivery_readiness(readiness)

    readiness = delivery_readiness()
    readiness["release_rollback"]["rollback_ref"] = "rollback-plan-other"
    with pytest.raises(DeliveryReadinessError, match="delivery_sha256"):
        validate_delivery_readiness(readiness)


def test_schema_cannot_mark_publish_or_dispatch_as_started() -> None:
    readiness = delivery_readiness()
    readiness["release_rollback"]["publication_state"] = "published"
    with pytest.raises(ValidationError):
        validate_delivery_readiness(readiness)

    readiness = delivery_readiness()
    readiness["release_rollback"]["external_dispatch_state"] = "enabled"
    with pytest.raises(ValidationError):
        validate_delivery_readiness(readiness)


def test_owner_or_admin_authorization_and_qc_ready_handoff_are_required() -> None:
    readiness = delivery_readiness()
    readiness["delivery_authorization"]["authorizer_role"] = "developer"
    with pytest.raises(ValidationError):
        validate_delivery_readiness(readiness)

    readiness = delivery_readiness()
    readiness["quality_handoff"]["handoff_state"] = "not_ready"
    with pytest.raises(ValidationError):
        validate_delivery_readiness(readiness)


def test_direct_python_call_rejects_extra_fields_before_returning_state() -> None:
    readiness = delivery_readiness()
    readiness["release_rollback"]["publish_command"] = "release --production"
    readiness["delivery_sha256"] = compute_delivery_readiness_sha256(readiness)
    with pytest.raises(DeliveryReadinessError, match="approved contract"):
        delivery_admission_state(readiness)


def test_canonical_delivery_digest_is_stable_for_an_equivalent_copy() -> None:
    readiness = delivery_readiness()
    copied_digest = compute_delivery_readiness_sha256(deepcopy(readiness))
    assert copied_digest == readiness["delivery_sha256"]
