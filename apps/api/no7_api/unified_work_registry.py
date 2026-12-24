"""Tenant/project-scoped immutable registry for validated unified-work metadata.

This router persists only a narrow set of already fail-closed contracts: intake,
plan (including an embedded Owner/Admin approval), redacted evidence, and QC
decisions. It has no worker launcher, shell, source checkout, artifact reader,
Kanbo adapter, GitHub client, release publisher, deployment client, queue, or
external delivery capability.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from jsonschema.exceptions import ValidationError as JsonSchemaValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from no7_api.auth import get_current_user
from no7_api.contracts import (
    validate_unified_qc_decision,
    validate_unified_work_evidence,
    validate_unified_work_intake,
    validate_unified_work_plan,
)
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Project, Tenant, UnifiedWorkRecord, User
from no7_api.pagination import DEFAULT_PAGE_SIZE, PageLimit, PageOffset
from no7_api.policy import project_role, tenant_role
from no7_api.redaction import attach_request_id, sanitize_audit_details
from no7_api.schemas import (
    UnifiedWorkRecordCreate,
    UnifiedWorkRecordDetail,
    UnifiedWorkRecordReceipt,
    UnifiedWorkRecordSummary,
    UnifiedWorkRecordTypeFilter,
    UnifiedWorkWorkItemFilter,
)
from no7_api.unified_quality import validate_qc_gate

router = APIRouter(
    prefix="/api/v1/projects/{project_id}/unified-work",
    tags=["unified work registry"],
)

# This is deliberately smaller than the catalog of pure local contracts. The
# first persistence slice records a linear, auditable intake -> plan -> evidence
# -> QC chain. Kanbo proposals and readiness contracts remain local-only until a
# separately approved registry extension reviews their external-action gates.
CONTRACT_TYPES = frozenset({"intake", "plan", "evidence", "qc_decision"})
CONTRACT_VALIDATORS: dict[str, Callable[[dict[str, Any]], None]] = {
    "intake": validate_unified_work_intake,
    "plan": validate_unified_work_plan,
    "evidence": validate_unified_work_evidence,
    "qc_decision": validate_unified_qc_decision,
}

MAX_DOCUMENT_BYTES = 64 * 1024
MANAGER_ROLES = frozenset({"owner", "admin"})
SENSITIVE_FIELD = re.compile(r"(?i)(?:password|secret|credential|api[-_]?key|private[-_]?key)")
SENSITIVE_VALUE_PATTERNS = (
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}"),
    re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


def _refusal(status_code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail)


def _canonical_document(document: dict[str, Any]) -> bytes:
    try:
        encoded = json.dumps(
            document,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as error:
        raise ValueError("document must be strict JSON") from error
    if len(encoded) > MAX_DOCUMENT_BYTES:
        raise ValueError("document exceeds the metadata-only storage bound")
    return encoded


def _reject_credential_material(value: object) -> None:
    """Reject credential-shaped values before a metadata document reaches storage."""
    if isinstance(value, Mapping):
        for key, nested in value.items():
            if SENSITIVE_FIELD.search(str(key)):
                raise ValueError("document contains a sensitive field name")
            _reject_credential_material(nested)
        return
    if isinstance(value, list):
        for item in value:
            _reject_credential_material(item)
        return
    if isinstance(value, str) and any(
        pattern.search(value) for pattern in SENSITIVE_VALUE_PATTERNS
    ):
        raise ValueError("document contains credential-shaped material")


def _validate_document(contract_type: str, document: dict[str, Any]) -> tuple[dict[str, Any], str]:
    if contract_type not in CONTRACT_TYPES or not isinstance(document, dict):
        raise _refusal(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_unified_work_contract")
    try:
        _reject_credential_material(document)
        CONTRACT_VALIDATORS[contract_type](document)
        encoded = _canonical_document(document)
    except (JsonSchemaValidationError, TypeError, ValueError, KeyError) as error:
        raise _refusal(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_unified_work_contract"
        ) from error
    return document, hashlib.sha256(encoded).hexdigest()


def _record_metadata(
    contract_type: str, document: dict[str, Any]
) -> tuple[str, str, str | None, str | None]:
    """Return the immutable local key plus the common chain identifiers."""
    if contract_type == "intake":
        return document["work_item_id"], document["work_item_id"], None, None
    if contract_type == "plan":
        return document["plan_id"], document["work_item_id"], document["plan_id"], None
    if contract_type == "evidence":
        return (
            document["evidence_id"],
            document["work_item_id"],
            document["plan_id"],
            document["work_package_id"],
        )
    return (
        document["qc_decision_id"],
        document["work_item_id"],
        document["plan_id"],
        document["work_package_id"],
    )


def _summary(record: UnifiedWorkRecord) -> UnifiedWorkRecordSummary:
    return UnifiedWorkRecordSummary(
        id=record.id,
        contract_type=record.contract_type,
        record_key=record.record_key,
        work_item_id=record.work_item_id,
        plan_id=record.plan_id,
        work_package_id=record.work_package_id,
        document_sha256=record.document_sha256,
        recorded_by=record.recorded_by,
        created_at=record.created_at,
    )


def _detail(record: UnifiedWorkRecord) -> UnifiedWorkRecordDetail:
    return UnifiedWorkRecordDetail(**_summary(record).model_dump(), document=record.document)


def _receipt(record: UnifiedWorkRecord, storage_state: str) -> UnifiedWorkRecordReceipt:
    return UnifiedWorkRecordReceipt(storage_state=storage_state, record=_detail(record))


async def _locked_project(session: AsyncSession, project_id: UUID) -> tuple[Project, Tenant]:
    project = await session.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    tenant = await session.scalar(
        select(Tenant).where(Tenant.id == project.tenant_id).with_for_update()
    )
    if tenant is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    return project, tenant


async def _readable_project(session: AsyncSession, project_id: UUID) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")
    return project


async def _registry_role(
    session: AsyncSession,
    project: Project,
    user: User,
    *,
    write: bool,
) -> str:
    """Apply project RBAC first, then tenant Owner/Admin visibility.

    This mirrors the existing project audit behavior: an explicit viewer does
    not gain a write path merely because their tenant role was later broadened.
    """
    role = await project_role(session, project.id, user)
    if role is not None:
        if write and role == "viewer":
            raise _refusal(status.HTTP_403_FORBIDDEN, "project_role_insufficient")
        return role
    inherited_role = await tenant_role(session, project.tenant_id, user)
    if inherited_role in {"owner", "admin", "super_admin"}:
        return inherited_role
    raise _refusal(status.HTTP_404_NOT_FOUND, "project_not_found")


async def _record_for_key(
    session: AsyncSession,
    project: Project,
    contract_type: str,
    record_key: str,
) -> UnifiedWorkRecord | None:
    return await session.scalar(
        select(UnifiedWorkRecord).where(
            UnifiedWorkRecord.tenant_id == project.tenant_id,
            UnifiedWorkRecord.project_id == project.id,
            UnifiedWorkRecord.contract_type == contract_type,
            UnifiedWorkRecord.record_key == record_key,
        )
    )


async def _require_intake(
    session: AsyncSession,
    project: Project,
    work_item_id: str,
) -> UnifiedWorkRecord:
    intake = await _record_for_key(session, project, "intake", work_item_id)
    if intake is None:
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_intake_not_recorded")
    return intake


async def _require_linked_plan(
    session: AsyncSession,
    project: Project,
    document: dict[str, Any],
    *,
    approved: bool,
) -> UnifiedWorkRecord:
    plan = await _record_for_key(session, project, "plan", document["plan_id"])
    if plan is None:
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_plan_not_recorded")
    plan_document = plan.document
    if plan_document.get("work_item_id") != document["work_item_id"]:
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_contract_link_mismatch")
    known_package_ids = {
        package.get("package_id")
        for package in plan_document.get("work_packages", [])
        if isinstance(package, dict)
    }
    if document["work_package_id"] not in known_package_ids:
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_package_not_in_plan")
    if approved and plan_document.get("status") != "approved":
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_plan_not_approved")
    return plan


async def _claimed_role_matches(
    session: AsyncSession,
    project: Project,
    subject_id: UUID,
    claimed_role: str,
) -> bool:
    subject = await session.get(User, subject_id)
    if subject is None or not subject.is_active:
        return False
    subject_project_role = await project_role(session, project.id, subject)
    subject_tenant_role = await tenant_role(session, project.tenant_id, subject)
    if claimed_role == "owner":
        return subject_project_role == "owner" or subject_tenant_role == "owner"
    if claimed_role == "admin":
        return subject_tenant_role == "admin"
    if claimed_role == "reviewer":
        return subject_project_role == "reviewer"
    return False


def _require_same_actor(actor: User, subject_id: UUID) -> None:
    if actor.id != subject_id:
        raise _refusal(status.HTTP_403_FORBIDDEN, "unified_work_identity_mismatch")


async def _validate_plan_approval(
    session: AsyncSession,
    project: Project,
    document: dict[str, Any],
    actor: User,
) -> None:
    approval = document.get("approval")
    if approval is None:
        return
    approver_id = UUID(str(approval["approver_user_id"]))
    _require_same_actor(actor, approver_id)
    if not await _claimed_role_matches(session, project, approver_id, approval["approver_role"]):
        raise _refusal(status.HTTP_403_FORBIDDEN, "unified_work_role_mismatch")


async def _validate_evidence_identity(
    document: dict[str, Any],
    actor: User,
    actor_role: str,
) -> None:
    producer = document["produced_by"]
    if producer["actor_kind"] == "human":
        _require_same_actor(actor, UUID(str(producer["human_user_id"])))
        return
    if actor_role not in MANAGER_ROLES:
        raise _refusal(status.HTTP_403_FORBIDDEN, "unified_work_role_mismatch")


async def _validate_qc_chain(
    session: AsyncSession,
    project: Project,
    document: dict[str, Any],
    actor: User,
) -> None:
    reviewer = document["reviewed_by"]
    reviewer_id = UUID(str(reviewer["user_id"]))
    _require_same_actor(actor, reviewer_id)
    if not await _claimed_role_matches(session, project, reviewer_id, reviewer["role"]):
        raise _refusal(status.HTTP_403_FORBIDDEN, "unified_work_role_mismatch")

    evidence_refs = document["evidence_refs"]
    evidence_records = (
        await session.scalars(
            select(UnifiedWorkRecord).where(
                UnifiedWorkRecord.tenant_id == project.tenant_id,
                UnifiedWorkRecord.project_id == project.id,
                UnifiedWorkRecord.contract_type == "evidence",
                UnifiedWorkRecord.record_key.in_(evidence_refs),
            )
        )
    ).all()
    if len(evidence_records) != len(evidence_refs):
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_evidence_not_recorded")
    try:
        validate_qc_gate(document, [record.document for record in evidence_records])
    except ValueError as error:
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_qc_gate_failed") from error


def _assert_direct_scope(document: dict[str, Any], project: Project, project_field: str) -> None:
    if (
        UUID(str(document["tenant_id"])) != project.tenant_id
        or UUID(str(document[project_field])) != project.id
    ):
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_scope_mismatch")


async def _validate_chain(
    session: AsyncSession,
    project: Project,
    contract_type: str,
    document: dict[str, Any],
    actor: User,
    actor_role: str,
) -> None:
    if contract_type == "intake":
        _assert_direct_scope(document, project, "project_id")
        return

    if contract_type == "plan":
        intake = await _require_intake(session, project, document["work_item_id"])
        intake_document = intake.document
        if (
            intake_document.get("source_snapshot_sha256") != document["intake_snapshot_sha256"]
            or intake_document.get("risk_class") != document["risk_class"]
        ):
            raise _refusal(status.HTTP_409_CONFLICT, "unified_work_contract_link_mismatch")
        await _validate_plan_approval(session, project, document, actor)
        return

    _assert_direct_scope(document, project, "no7_project_id")
    await _require_linked_plan(session, project, document, approved=True)
    if contract_type == "evidence":
        await _validate_evidence_identity(document, actor, actor_role)
        return
    await _validate_qc_chain(session, project, document, actor)


def _audit_recorded(actor: User, project: Project, record: UnifiedWorkRecord) -> AuditLog:
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action="unified_work.recorded",
        resource_type="unified_work_record",
        resource_id=str(record.id),
        details=sanitize_audit_details(
            attach_request_id(
                {
                    "contract_type": record.contract_type,
                    "record_key": record.record_key,
                    "work_item_id": record.work_item_id,
                    "document_sha256": record.document_sha256,
                }
            )
        ),
    )


def _audit_approval(actor: User, project: Project, record: UnifiedWorkRecord) -> AuditLog:
    approval = record.document["approval"]
    return AuditLog(
        actor_user_id=actor.id,
        tenant_id=project.tenant_id,
        project_id=project.id,
        action="unified_work.approval_recorded",
        resource_type="unified_work_record",
        resource_id=str(record.id),
        details=sanitize_audit_details(
            attach_request_id(
                {
                    "record_key": record.record_key,
                    "approval_ref": approval["approval_ref"],
                    "decision": approval["decision"],
                    "document_sha256": record.document_sha256,
                }
            )
        ),
    )


@router.post(
    "/records",
    response_model=UnifiedWorkRecordReceipt,
    status_code=status.HTTP_201_CREATED,
)
async def create_unified_work_record(
    project_id: UUID,
    payload: UnifiedWorkRecordCreate,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRecordReceipt:
    """Store one validated metadata record without creating a job or external action."""
    project, tenant = await _locked_project(session, project_id)
    scope_tenant_id, scope_project_id = project.tenant_id, project.id
    actor_role = await _registry_role(session, project, user, write=True)
    if tenant.status != "active":
        raise _refusal(status.HTTP_409_CONFLICT, "tenant_suspended")
    if project.status == "archived":
        raise _refusal(status.HTTP_409_CONFLICT, "project_archived")

    document, document_sha256 = _validate_document(payload.contract_type, payload.document)
    record_key, work_item_id, plan_id, work_package_id = _record_metadata(
        payload.contract_type, document
    )
    existing = await _record_for_key(session, project, payload.contract_type, record_key)
    if existing is not None:
        if existing.document_sha256 == document_sha256:
            response.status_code = status.HTTP_200_OK
            return _receipt(existing, "duplicate")
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_record_conflict")

    await _validate_chain(session, project, payload.contract_type, document, user, actor_role)
    record = UnifiedWorkRecord(
        tenant_id=project.tenant_id,
        project_id=project.id,
        contract_type=payload.contract_type,
        record_key=record_key,
        work_item_id=work_item_id,
        plan_id=plan_id,
        work_package_id=work_package_id,
        document_sha256=document_sha256,
        document=document,
        recorded_by=user.id,
    )
    try:
        session.add(record)
        await session.flush()
        session.add(_audit_recorded(user, project, record))
        if payload.contract_type == "plan" and document["approval"] is not None:
            session.add(_audit_approval(user, project, record))
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        existing = await session.scalar(
            select(UnifiedWorkRecord).where(
                UnifiedWorkRecord.tenant_id == scope_tenant_id,
                UnifiedWorkRecord.project_id == scope_project_id,
                UnifiedWorkRecord.contract_type == payload.contract_type,
                UnifiedWorkRecord.record_key == record_key,
            )
        )
        if existing is not None and existing.document_sha256 == document_sha256:
            response.status_code = status.HTTP_200_OK
            return _receipt(existing, "duplicate")
        raise _refusal(status.HTTP_409_CONFLICT, "unified_work_record_conflict") from error
    await session.refresh(record)
    return _receipt(record, "stored")


@router.get("/records", response_model=list[UnifiedWorkRecordSummary])
async def list_unified_work_records(
    project_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
    contract_type: UnifiedWorkRecordTypeFilter = None,
    work_item_id: UnifiedWorkWorkItemFilter = None,
    limit: PageLimit = DEFAULT_PAGE_SIZE,
    offset: PageOffset = 0,
) -> list[UnifiedWorkRecordSummary]:
    """Read bounded record metadata; document bodies require the detail endpoint."""
    project = await _readable_project(session, project_id)
    await _registry_role(session, project, user, write=False)
    statement = select(UnifiedWorkRecord).where(
        UnifiedWorkRecord.tenant_id == project.tenant_id,
        UnifiedWorkRecord.project_id == project.id,
    )
    if contract_type is not None:
        statement = statement.where(UnifiedWorkRecord.contract_type == contract_type)
    if work_item_id is not None:
        statement = statement.where(UnifiedWorkRecord.work_item_id == work_item_id)
    records = (
        await session.scalars(
            statement.order_by(UnifiedWorkRecord.created_at.desc(), UnifiedWorkRecord.id)
            .limit(limit)
            .offset(offset)
        )
    ).all()
    return [_summary(record) for record in records]


@router.get("/records/{record_id}", response_model=UnifiedWorkRecordDetail)
async def get_unified_work_record(
    project_id: UUID,
    record_id: UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> UnifiedWorkRecordDetail:
    """Read one immutable, already-validated metadata document within its project scope."""
    project = await _readable_project(session, project_id)
    await _registry_role(session, project, user, write=False)
    record = await session.scalar(
        select(UnifiedWorkRecord).where(
            UnifiedWorkRecord.id == record_id,
            UnifiedWorkRecord.tenant_id == project.tenant_id,
            UnifiedWorkRecord.project_id == project.id,
        )
    )
    if record is None:
        raise _refusal(status.HTTP_404_NOT_FOUND, "unified_work_record_not_found")
    return _detail(record)
