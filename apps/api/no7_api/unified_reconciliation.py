"""Read-only reconciliation for safe unified-work metadata inventories.

The functions in this module compare bounded metadata snapshots only. They do
not fetch source systems, persist rows, enqueue work, mutate Kanbo/Lamplark,
launch models or workers, access source files, execute commands, or perform
GitHub, release, delivery, or deployment operations.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from no7_api.unified_work import OPAQUE_REF


class UnifiedReconciliationError(ValueError):
    """A read-only inventory or reconciliation boundary was violated."""


SOURCE_SYSTEMS = frozenset({"kanbo", "lamplark", "no7"})
STATE_HINTS = frozenset({"backlog", "progress", "review", "done", "archived", "unknown"})
RISK_HINTS = frozenset({"unknown", "standard", "elevated", "restricted"})
REVIEW_SCOPES = frozenset({"metadata_only", "owner_approved_read_only"})
SHA256_HEX = re.compile(r"^[a-f0-9]{64}$")
WORK_ITEM_ID = re.compile(r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$")
INVENTORY_ID = re.compile(r"^uinv_[a-z0-9][a-z0-9_-]{2,61}$")
REPORT_ID = re.compile(r"^urec_[a-f0-9]{32}$")
MAX_ITEMS = 500

INVENTORY_FIELDS = frozenset(
    {
        "schema_version",
        "inventory_id",
        "mode",
        "source_system",
        "source_instance_ref",
        "provenance_ref",
        "tenant_id",
        "project_id",
        "captured_at",
        "inventory_sha256",
        "items",
    }
)
INVENTORY_ITEM_FIELDS = frozenset(
    {
        "origin_ref",
        "metadata_sha256",
        "source_updated_at",
        "state_hint",
        "risk_hint",
        "review_scope",
    }
)
REPORT_FIELDS = frozenset(
    {
        "schema_version",
        "report_id",
        "mode",
        "inventory_id",
        "inventory_sha256",
        "source_system",
        "tenant_id",
        "project_id",
        "calculated_at",
        "status",
        "counts",
        "new_origin_refs",
        "changed_work_item_ids",
        "missing_work_item_ids",
        "stale_origin_refs",
    }
)
REPORT_COUNT_FIELDS = frozenset(
    {
        "source_items",
        "registered_items",
        "new_sources",
        "changed_items",
        "missing_items",
        "stale_sources",
    }
)


def _require_exact_fields(
    value: object, expected_fields: frozenset[str], field_name: str
) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise UnifiedReconciliationError(f"{field_name} must be an object")
    if set(value) != expected_fields:
        raise UnifiedReconciliationError(
            f"{field_name} fields are not exactly the approved contract"
        )
    return value


def _require_opaque_ref(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not OPAQUE_REF.fullmatch(value):
        raise UnifiedReconciliationError(f"{field_name} must be a bounded opaque reference")
    return value


def _require_sha256(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not SHA256_HEX.fullmatch(value):
        raise UnifiedReconciliationError(f"{field_name} must be a lowercase SHA-256 digest")
    return value


def _as_utc(value: object, field_name: str) -> datetime:
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise UnifiedReconciliationError(
                f"{field_name} must be an ISO-8601 timestamp"
            ) from error
    elif isinstance(value, datetime):
        parsed = value
    else:
        raise UnifiedReconciliationError(f"{field_name} must be an ISO-8601 timestamp")
    if parsed.tzinfo is None:
        raise UnifiedReconciliationError(f"{field_name} must include a timezone")
    return parsed.astimezone(UTC)


def _timestamp(value: object, field_name: str) -> str:
    return _as_utc(value, field_name).isoformat().replace("+00:00", "Z")


def _require_uuid(value: object, field_name: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError, AttributeError) as error:
        raise UnifiedReconciliationError(f"{field_name} must be a UUID") from error


def _canonical_json(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _canonical_inventory_payload(inventory: Mapping[str, Any]) -> dict[str, Any]:
    items = inventory.get("items")
    if not isinstance(items, list):
        raise UnifiedReconciliationError("inventory items must be a list")

    normalized_items: list[dict[str, str]] = []
    for item in items:
        if not isinstance(item, Mapping):
            raise UnifiedReconciliationError("inventory items must be objects")
        normalized_items.append(
            {
                "metadata_sha256": _require_sha256(
                    item.get("metadata_sha256"), "items.metadata_sha256"
                ),
                "origin_ref": _require_opaque_ref(item.get("origin_ref"), "items.origin_ref"),
                "review_scope": str(item.get("review_scope", "")),
                "risk_hint": str(item.get("risk_hint", "")),
                "source_updated_at": _timestamp(
                    item.get("source_updated_at"), "items.source_updated_at"
                ),
                "state_hint": str(item.get("state_hint", "")),
            }
        )

    return {
        "captured_at": _timestamp(inventory.get("captured_at"), "captured_at"),
        "mode": str(inventory.get("mode", "")),
        "project_id": str(_require_uuid(inventory.get("project_id"), "project_id")),
        "provenance_ref": _require_opaque_ref(inventory.get("provenance_ref"), "provenance_ref"),
        "schema_version": str(inventory.get("schema_version", "")),
        "source_instance_ref": _require_opaque_ref(
            inventory.get("source_instance_ref"), "source_instance_ref"
        ),
        "source_system": str(inventory.get("source_system", "")),
        "tenant_id": str(_require_uuid(inventory.get("tenant_id"), "tenant_id")),
        "items": sorted(normalized_items, key=lambda item: item["origin_ref"]),
    }


def compute_inventory_sha256(inventory: Mapping[str, Any]) -> str:
    """Hash the normalized safe metadata snapshot, independent of input ordering."""
    return hashlib.sha256(_canonical_json(_canonical_inventory_payload(inventory))).hexdigest()


def validate_unified_work_inventory_semantics(inventory: Mapping[str, Any]) -> None:
    """Check a bounded, metadata-only inventory even for direct Python callers."""
    inventory = _require_exact_fields(inventory, INVENTORY_FIELDS, "inventory")
    if inventory.get("schema_version") != "1.0":
        raise UnifiedReconciliationError("inventory schema_version is not supported")
    if not isinstance(inventory.get("inventory_id"), str) or not INVENTORY_ID.fullmatch(
        inventory["inventory_id"]
    ):
        raise UnifiedReconciliationError("inventory_id is invalid")
    if inventory.get("mode") != "read_only":
        raise UnifiedReconciliationError("unified work inventory mode must remain read_only")
    if inventory.get("source_system") not in SOURCE_SYSTEMS:
        raise UnifiedReconciliationError("inventory source_system is not supported")
    _require_opaque_ref(inventory.get("source_instance_ref"), "source_instance_ref")
    _require_opaque_ref(inventory.get("provenance_ref"), "provenance_ref")
    _require_uuid(inventory.get("tenant_id"), "tenant_id")
    _require_uuid(inventory.get("project_id"), "project_id")

    captured_at = _as_utc(inventory.get("captured_at"), "captured_at")
    items = inventory.get("items")
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise UnifiedReconciliationError(f"inventory items must be a list of at most {MAX_ITEMS}")

    origin_refs: set[str] = set()
    for item in items:
        item = _require_exact_fields(item, INVENTORY_ITEM_FIELDS, "inventory item")
        origin_ref = _require_opaque_ref(item.get("origin_ref"), "items.origin_ref")
        if origin_ref in origin_refs:
            raise UnifiedReconciliationError("inventory origin_ref values must be unique")
        origin_refs.add(origin_ref)
        _require_sha256(item.get("metadata_sha256"), "items.metadata_sha256")
        if item.get("state_hint") not in STATE_HINTS:
            raise UnifiedReconciliationError("items.state_hint is not supported")
        if item.get("risk_hint") not in RISK_HINTS:
            raise UnifiedReconciliationError("items.risk_hint is not supported")
        if item.get("review_scope") not in REVIEW_SCOPES:
            raise UnifiedReconciliationError("items.review_scope is not supported")
        if _as_utc(item.get("source_updated_at"), "items.source_updated_at") > captured_at:
            raise UnifiedReconciliationError("item source_updated_at cannot be after captured_at")

    actual_digest = _require_sha256(inventory.get("inventory_sha256"), "inventory_sha256")
    expected_digest = compute_inventory_sha256(inventory)
    if actual_digest != expected_digest:
        raise UnifiedReconciliationError("inventory_sha256 does not match normalized metadata")


@dataclass(frozen=True)
class RegisteredWorkSnapshot:
    """A No7-side record used only as reconciliation input, never a mutation request."""

    work_item_id: str
    tenant_id: UUID
    project_id: UUID
    origin_ref: str
    metadata_sha256: str
    source_updated_at: datetime

    def __post_init__(self) -> None:
        if not WORK_ITEM_ID.fullmatch(self.work_item_id):
            raise UnifiedReconciliationError("registered work_item_id is invalid")
        if not isinstance(self.tenant_id, UUID) or not isinstance(self.project_id, UUID):
            raise UnifiedReconciliationError(
                "registered snapshot tenant_id and project_id must be UUIDs"
            )
        _require_opaque_ref(self.origin_ref, "registered origin_ref")
        _require_sha256(self.metadata_sha256, "registered metadata_sha256")
        _as_utc(self.source_updated_at, "registered source_updated_at")


def _report_id(
    inventory: Mapping[str, Any], registered_snapshots: Sequence[RegisteredWorkSnapshot]
) -> str:
    registered = [
        {
            "metadata_sha256": snapshot.metadata_sha256,
            "origin_ref": snapshot.origin_ref,
            "project_id": str(snapshot.project_id),
            "source_updated_at": _timestamp(
                snapshot.source_updated_at, "registered source_updated_at"
            ),
            "tenant_id": str(snapshot.tenant_id),
            "work_item_id": snapshot.work_item_id,
        }
        for snapshot in registered_snapshots
    ]
    payload = {
        "inventory_id": str(inventory.get("inventory_id", "")),
        "inventory_sha256": str(inventory.get("inventory_sha256", "")),
        "registered": sorted(registered, key=lambda snapshot: snapshot["origin_ref"]),
    }
    return f"urec_{hashlib.sha256(_canonical_json(payload)).hexdigest()[:32]}"


def validate_unified_reconciliation_report_semantics(report: Mapping[str, Any]) -> None:
    """Make read-only reports deterministic, bounded, and truthfully labeled."""
    report = _require_exact_fields(report, REPORT_FIELDS, "reconciliation report")
    if report.get("schema_version") != "1.0":
        raise UnifiedReconciliationError("report schema_version is not supported")
    if report.get("mode") != "read_only":
        raise UnifiedReconciliationError("reconciliation report mode must remain read_only")
    if report.get("source_system") not in SOURCE_SYSTEMS:
        raise UnifiedReconciliationError("report source_system is not supported")
    if not isinstance(report.get("report_id"), str) or not REPORT_ID.fullmatch(report["report_id"]):
        raise UnifiedReconciliationError("report_id is invalid")
    if not isinstance(report.get("inventory_id"), str) or not INVENTORY_ID.fullmatch(
        report["inventory_id"]
    ):
        raise UnifiedReconciliationError("report inventory_id is invalid")
    _require_uuid(report.get("tenant_id"), "tenant_id")
    _require_uuid(report.get("project_id"), "project_id")
    _require_sha256(report.get("inventory_sha256"), "inventory_sha256")
    _as_utc(report.get("calculated_at"), "calculated_at")

    finding_fields = {
        "new_origin_refs": "origin",
        "changed_work_item_ids": "work_item",
        "missing_work_item_ids": "work_item",
        "stale_origin_refs": "origin",
    }
    findings: dict[str, list[str]] = {}
    for field_name, item_type in finding_fields.items():
        values = report.get(field_name)
        if not isinstance(values, list) or len(values) > MAX_ITEMS:
            raise UnifiedReconciliationError(f"{field_name} must be a bounded list")
        if any(not isinstance(value, str) for value in values):
            raise UnifiedReconciliationError(f"{field_name} must be a list of strings")
        if values != sorted(values) or len(values) != len(set(values)):
            raise UnifiedReconciliationError(f"{field_name} must be sorted and unique")
        if item_type == "origin":
            for value in values:
                _require_opaque_ref(value, field_name)
        else:
            for value in values:
                if not WORK_ITEM_ID.fullmatch(value):
                    raise UnifiedReconciliationError(
                        f"{field_name} contains an invalid work item id"
                    )
        findings[field_name] = values

    counts = _require_exact_fields(report.get("counts"), REPORT_COUNT_FIELDS, "report counts")
    expected_counts = {
        "new_sources": len(findings["new_origin_refs"]),
        "changed_items": len(findings["changed_work_item_ids"]),
        "missing_items": len(findings["missing_work_item_ids"]),
        "stale_sources": len(findings["stale_origin_refs"]),
    }
    for field_name in REPORT_COUNT_FIELDS:
        actual_value = counts.get(field_name)
        if not isinstance(actual_value, int) or isinstance(actual_value, bool) or actual_value < 0:
            raise UnifiedReconciliationError(f"counts.{field_name} must be a non-negative integer")
        expected_value = expected_counts.get(field_name)
        if expected_value is not None and actual_value != expected_value:
            raise UnifiedReconciliationError(f"counts.{field_name} does not match report findings")

    if counts["source_items"] < len(findings["new_origin_refs"]) + len(
        findings["changed_work_item_ids"]
    ):
        raise UnifiedReconciliationError("counts.source_items is lower than known source findings")
    if counts["registered_items"] < len(findings["changed_work_item_ids"]) + len(
        findings["missing_work_item_ids"]
    ):
        raise UnifiedReconciliationError(
            "counts.registered_items is lower than known registered findings"
        )

    has_findings = any(findings.values())
    expected_status = "review_required" if has_findings else "in_sync"
    if report.get("status") != expected_status:
        raise UnifiedReconciliationError("report status does not match reconciliation findings")


def reconcile_read_only_inventory(
    inventory: Mapping[str, Any],
    registered_snapshots: Sequence[RegisteredWorkSnapshot],
    *,
    calculated_at: datetime,
) -> dict[str, Any]:
    """Compare one approved metadata inventory with No7 records without side effects."""
    validate_unified_work_inventory_semantics(inventory)
    calculated_at_utc = _as_utc(calculated_at, "calculated_at")
    captured_at = _as_utc(inventory.get("captured_at"), "captured_at")
    if calculated_at_utc < captured_at:
        raise UnifiedReconciliationError("calculated_at cannot be before inventory captured_at")
    if isinstance(registered_snapshots, (str, bytes)):
        raise UnifiedReconciliationError("registered_snapshots must be a sequence of snapshots")

    tenant_id = _require_uuid(inventory.get("tenant_id"), "tenant_id")
    project_id = _require_uuid(inventory.get("project_id"), "project_id")
    registered_by_origin: dict[str, RegisteredWorkSnapshot] = {}
    for snapshot in registered_snapshots:
        if not isinstance(snapshot, RegisteredWorkSnapshot):
            raise UnifiedReconciliationError(
                "registered_snapshots must contain RegisteredWorkSnapshot"
            )
        if snapshot.tenant_id != tenant_id or snapshot.project_id != project_id:
            raise UnifiedReconciliationError(
                "registered snapshot is outside inventory tenant/project scope"
            )
        if snapshot.origin_ref in registered_by_origin:
            raise UnifiedReconciliationError("registered snapshot origin_ref values must be unique")
        registered_by_origin[snapshot.origin_ref] = snapshot

    source_origin_refs: set[str] = set()
    new_origin_refs: list[str] = []
    changed_work_item_ids: list[str] = []
    stale_origin_refs: list[str] = []
    for item in inventory["items"]:
        origin_ref = str(item["origin_ref"])
        source_origin_refs.add(origin_ref)
        registered = registered_by_origin.get(origin_ref)
        if registered is None:
            new_origin_refs.append(origin_ref)
            continue
        if item["metadata_sha256"] != registered.metadata_sha256:
            changed_work_item_ids.append(registered.work_item_id)
        if _as_utc(item["source_updated_at"], "items.source_updated_at") < _as_utc(
            registered.source_updated_at, "registered source_updated_at"
        ):
            stale_origin_refs.append(origin_ref)

    missing_work_item_ids = [
        snapshot.work_item_id
        for origin_ref, snapshot in registered_by_origin.items()
        if origin_ref not in source_origin_refs
    ]
    new_origin_refs.sort()
    changed_work_item_ids.sort()
    missing_work_item_ids.sort()
    stale_origin_refs.sort()
    status = (
        "review_required"
        if any((new_origin_refs, changed_work_item_ids, missing_work_item_ids, stale_origin_refs))
        else "in_sync"
    )

    report = {
        "schema_version": "1.0",
        "report_id": _report_id(inventory, registered_snapshots),
        "mode": "read_only",
        "inventory_id": inventory["inventory_id"],
        "inventory_sha256": inventory["inventory_sha256"],
        "source_system": inventory["source_system"],
        "tenant_id": str(tenant_id),
        "project_id": str(project_id),
        "calculated_at": _timestamp(calculated_at_utc, "calculated_at"),
        "status": status,
        "counts": {
            "source_items": len(inventory["items"]),
            "registered_items": len(registered_snapshots),
            "new_sources": len(new_origin_refs),
            "changed_items": len(changed_work_item_ids),
            "missing_items": len(missing_work_item_ids),
            "stale_sources": len(stale_origin_refs),
        },
        "new_origin_refs": new_origin_refs,
        "changed_work_item_ids": changed_work_item_ids,
        "missing_work_item_ids": missing_work_item_ids,
        "stale_origin_refs": stale_origin_refs,
    }
    validate_unified_reconciliation_report_semantics(report)
    return report
