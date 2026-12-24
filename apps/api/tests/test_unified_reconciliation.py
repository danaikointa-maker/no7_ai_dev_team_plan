from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import (
    validate_unified_reconciliation_report,
    validate_unified_work_inventory,
)
from no7_api.unified_reconciliation import (
    RegisteredWorkSnapshot,
    UnifiedReconciliationError,
    compute_inventory_sha256,
    reconcile_read_only_inventory,
)

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
DIGEST_C = "c" * 64
CAPTURED_AT = "2026-12-02T01:00:00Z"
CALCULATED_AT = datetime(2026, 12, 2, 1, 1, tzinfo=UTC)


def inventory() -> dict:
    result = {
        "schema_version": "1.0",
        "inventory_id": "uinv_kanbo-42",
        "mode": "read_only",
        "source_system": "kanbo",
        "source_instance_ref": "kanbo-office-1",
        "provenance_ref": "provenance-kanbo-42",
        "tenant_id": str(uuid4()),
        "project_id": str(uuid4()),
        "captured_at": CAPTURED_AT,
        "inventory_sha256": "0" * 64,
        "items": [
            {
                "origin_ref": "kanbo-task-1",
                "metadata_sha256": DIGEST_A,
                "source_updated_at": "2026-12-02T00:30:00Z",
                "state_hint": "backlog",
                "risk_hint": "standard",
                "review_scope": "metadata_only",
            }
        ],
    }
    result["inventory_sha256"] = compute_inventory_sha256(result)
    return result


def registered_for(source: dict, *, digest: str = DIGEST_A) -> RegisteredWorkSnapshot:
    return RegisteredWorkSnapshot(
        work_item_id="uwi_legacy-42",
        tenant_id=UUID(source["tenant_id"]),
        project_id=UUID(source["project_id"]),
        origin_ref="kanbo-task-1",
        metadata_sha256=digest,
        source_updated_at=datetime(2026, 12, 2, 0, 30, tzinfo=UTC),
    )


def reseal(source: dict) -> dict:
    source["inventory_sha256"] = compute_inventory_sha256(source)
    return source


def test_matching_inventory_produces_deterministic_in_sync_read_only_report() -> None:
    source = inventory()
    validate_unified_work_inventory(source)

    report = reconcile_read_only_inventory(
        source,
        [registered_for(source)],
        calculated_at=CALCULATED_AT,
    )
    validate_unified_reconciliation_report(report)

    assert report["status"] == "in_sync"
    assert report["new_origin_refs"] == []
    assert report["changed_work_item_ids"] == []
    assert report["missing_work_item_ids"] == []
    assert report["stale_origin_refs"] == []
    assert report["counts"] == {
        "source_items": 1,
        "registered_items": 1,
        "new_sources": 0,
        "changed_items": 0,
        "missing_items": 0,
        "stale_sources": 0,
    }


def test_digest_and_report_are_independent_of_inventory_and_snapshot_order() -> None:
    source = inventory()
    source["items"].append(
        {
            "origin_ref": "kanbo-task-2",
            "metadata_sha256": DIGEST_C,
            "source_updated_at": "2026-12-02T00:45:00Z",
            "state_hint": "progress",
            "risk_hint": "elevated",
            "review_scope": "metadata_only",
        }
    )
    reseal(source)
    second_snapshot = RegisteredWorkSnapshot(
        work_item_id="uwi_legacy-43",
        tenant_id=UUID(source["tenant_id"]),
        project_id=UUID(source["project_id"]),
        origin_ref="kanbo-task-2",
        metadata_sha256=DIGEST_C,
        source_updated_at=datetime(2026, 12, 2, 0, 45, tzinfo=UTC),
    )

    reordered_source = deepcopy(source)
    reordered_source["items"].reverse()
    reseal(reordered_source)
    first_report = reconcile_read_only_inventory(
        source,
        [registered_for(source), second_snapshot],
        calculated_at=CALCULATED_AT,
    )
    second_report = reconcile_read_only_inventory(
        reordered_source,
        [second_snapshot, registered_for(reordered_source)],
        calculated_at=CALCULATED_AT,
    )

    assert reordered_source["inventory_sha256"] == source["inventory_sha256"]
    assert second_report == first_report


def test_reconciliation_reports_new_changed_and_missing_work_without_mutating_inputs() -> None:
    source = inventory()
    source["items"][0]["metadata_sha256"] = DIGEST_B
    source["items"].append(
        {
            "origin_ref": "kanbo-task-2",
            "metadata_sha256": DIGEST_C,
            "source_updated_at": "2026-12-02T00:45:00Z",
            "state_hint": "progress",
            "risk_hint": "elevated",
            "review_scope": "metadata_only",
        }
    )
    reseal(source)
    missing = RegisteredWorkSnapshot(
        work_item_id="uwi_legacy-99",
        tenant_id=UUID(source["tenant_id"]),
        project_id=UUID(source["project_id"]),
        origin_ref="kanbo-task-99",
        metadata_sha256=DIGEST_A,
        source_updated_at=datetime(2026, 12, 2, 0, 30, tzinfo=UTC),
    )

    original = deepcopy(source)
    report = reconcile_read_only_inventory(
        source,
        [registered_for(source), missing],
        calculated_at=CALCULATED_AT,
    )

    assert source == original
    assert report["status"] == "review_required"
    assert report["new_origin_refs"] == ["kanbo-task-2"]
    assert report["changed_work_item_ids"] == ["uwi_legacy-42"]
    assert report["missing_work_item_ids"] == ["uwi_legacy-99"]


def test_reconciliation_reports_stale_source_metadata() -> None:
    source = inventory()
    source["items"][0]["source_updated_at"] = "2026-12-02T00:20:00Z"
    reseal(source)

    report = reconcile_read_only_inventory(
        source,
        [registered_for(source)],
        calculated_at=CALCULATED_AT,
    )

    assert report["status"] == "review_required"
    assert report["stale_origin_refs"] == ["kanbo-task-1"]


def test_inventory_rejects_paths_extra_content_and_tampered_digest() -> None:
    unsafe_path = inventory()
    unsafe_path["items"][0]["origin_ref"] = "C:/private/source"
    with pytest.raises(ValidationError):
        validate_unified_work_inventory(unsafe_path)

    unsafe_extra = inventory()
    unsafe_extra["items"][0]["title"] = "unbounded task body"
    with pytest.raises(ValidationError):
        validate_unified_work_inventory(unsafe_extra)
    with pytest.raises(UnifiedReconciliationError, match="approved contract"):
        reconcile_read_only_inventory(
            unsafe_extra,
            [registered_for(unsafe_extra)],
            calculated_at=CALCULATED_AT,
        )

    tampered = inventory()
    tampered["items"][0]["state_hint"] = "done"
    with pytest.raises(UnifiedReconciliationError, match="inventory_sha256"):
        validate_unified_work_inventory(tampered)


def test_inventory_rejects_duplicate_origin_and_future_item_timestamp() -> None:
    duplicate = inventory()
    duplicate["items"].append(deepcopy(duplicate["items"][0]))
    reseal(duplicate)
    with pytest.raises(UnifiedReconciliationError, match="origin_ref values must be unique"):
        validate_unified_work_inventory(duplicate)

    future_item = inventory()
    future_item["items"][0]["source_updated_at"] = "2026-12-02T01:01:00Z"
    reseal(future_item)
    with pytest.raises(UnifiedReconciliationError, match="cannot be after captured_at"):
        validate_unified_work_inventory(future_item)


def test_cross_project_registered_snapshot_is_rejected() -> None:
    source = inventory()
    outside_snapshot = RegisteredWorkSnapshot(
        work_item_id="uwi_legacy-42",
        tenant_id=UUID(source["tenant_id"]),
        project_id=uuid4(),
        origin_ref="kanbo-task-1",
        metadata_sha256=DIGEST_A,
        source_updated_at=datetime(2026, 12, 2, 0, 30, tzinfo=UTC),
    )

    with pytest.raises(UnifiedReconciliationError, match="outside inventory tenant/project scope"):
        reconcile_read_only_inventory(
            source,
            [outside_snapshot],
            calculated_at=CALCULATED_AT,
        )


def test_report_rejects_forged_in_sync_status_and_bad_count() -> None:
    source = inventory()
    report = reconcile_read_only_inventory(
        source,
        [registered_for(source)],
        calculated_at=CALCULATED_AT,
    )
    report["new_origin_refs"] = ["kanbo-task-2"]
    report["status"] = "in_sync"
    report["counts"]["new_sources"] = 0

    with pytest.raises(UnifiedReconciliationError, match="counts.new_sources"):
        validate_unified_reconciliation_report(report)
