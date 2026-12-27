from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("oidc_subject", name="uq_users_oidc_subject"),
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint("global_role IN ('user', 'super_admin')", name="ck_users_global_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    oidc_subject: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(320))
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    global_role: Mapped[str] = mapped_column(String(32), default="user", server_default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=func.true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )


class Tenant(Base):
    __tablename__ = "tenants"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended')", name="ck_tenants_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(32), default="active", server_default="active")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    memberships: Mapped[list[TenantMembership]] = relationship(back_populates="tenant")
    projects: Mapped[list[Project]] = relationship(back_populates="tenant")


class TenantMembership(Base):
    __tablename__ = "tenant_memberships"
    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id", name="uq_tenant_membership"),
        CheckConstraint(
            "role IN ('owner', 'admin', 'member')",
            name="ck_tenant_membership_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(32), default="member", server_default="member")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=func.true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    tenant: Mapped[Tenant] = relationship(back_populates="memberships")


class Project(Base):
    __tablename__ = "projects"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_projects_tenant_id_id"),
        CheckConstraint(
            "status IN ('registered', 'active', 'archived')",
            name="ck_projects_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), index=True)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    repository_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="registered", server_default="registered"
    )
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    tenant: Mapped[Tenant] = relationship(back_populates="projects")
    memberships: Mapped[list[ProjectMembership]] = relationship(back_populates="project")


class CentralTask(Base):
    """No7-owned task metadata, not a worker execution record."""

    __tablename__ = "central_tasks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            name="fk_central_tasks_project",
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('backlog')", name="ck_central_tasks_status"),
        CheckConstraint("version >= 1", name="ck_central_tasks_version"),
        Index("ix_central_tasks_project_created", "project_id", "created_at", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="backlog", server_default="backlog")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )


class ProjectMembership(Base):
    __tablename__ = "project_memberships"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_membership"),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_project_memberships_tenant_project",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "user_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.user_id"],
            ondelete="CASCADE",
            name="fk_project_memberships_tenant_user",
        ),
        CheckConstraint(
            "role IN ('owner', 'developer', 'reviewer', 'viewer')",
            name="ck_project_membership_role",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    role: Mapped[str] = mapped_column(String(32), default="viewer", server_default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=func.true())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )

    project: Mapped[Project] = relationship(back_populates="memberships")


class KanboProjectLink(Base):
    """No7-owned allow-list mapping for one Kanbo workspace/project pair.

    Kanbo may record the matching IDs locally, but only a No7 project Owner can
    create this receiver-side link. That prevents a signed producer from
    dynamically choosing an unrelated No7 project at delivery time.
    """

    __tablename__ = "kanbo_project_links"
    __table_args__ = (
        UniqueConstraint(
            "platform_workspace_id",
            "platform_project_id",
            name="uq_kanbo_project_links_platform_project",
        ),
        UniqueConstraint("project_id", name="uq_kanbo_project_links_project"),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_kanbo_project_links_tenant_project",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    platform_workspace_id: Mapped[str] = mapped_column(String(128))
    platform_project_id: Mapped[str] = mapped_column(String(128))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default=func.true())
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )


class CrossProjectEvent(Base):
    """A de-duplicated, display-safe integration event received from Kanbo."""

    __tablename__ = "cross_project_events"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ("
            "'kanbo.project.created','kanbo.project.mapped','kanbo.task.created',"
            "'kanbo.task.assigned','kanbo.task.status_changed',"
            "'kanbo.local_source.plan_approved'"
            ")",
            name="ck_cross_project_events_type",
        ),
        CheckConstraint(
            "sequence IS NULL OR sequence >= 0", name="ck_cross_project_events_sequence"
        ),
        Index("ix_cross_project_events_link_received", "link_id", "received_at", "id"),
        Index("ix_cross_project_events_link_occurred", "link_id", "occurred_at", "id"),
    )

    # The producer's UUID event_id is the primary key/idempotency key.
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    link_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kanbo_project_links.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(80))
    platform_task_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    correlation_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sequence: Mapped[int | None] = mapped_column(nullable=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), index=True
    )
    signature_key_id: Mapped[str] = mapped_column(String(128))


class CrossProjectRunCursor(Base):
    """Monotonic sequence guard for a future explicit No7 execution run."""

    __tablename__ = "cross_project_run_cursors"
    __table_args__ = (UniqueConstraint("link_id", "run_id", name="uq_cross_project_run_cursor"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    link_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kanbo_project_links.id", ondelete="CASCADE"), index=True
    )
    run_id: Mapped[str] = mapped_column(String(128))
    last_sequence: Mapped[int] = mapped_column()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), onupdate=utc_now
    )


class KanboProjectProjection(Base):
    """Latest safe event metadata for a linked Kanbo project."""

    __tablename__ = "kanbo_project_projections"

    link_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kanbo_project_links.id", ondelete="CASCADE"), primary_key=True
    )
    last_event_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    last_event_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_occurred_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_received_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class KanboTaskProjection(Base):
    """Materialized work-state only; never task text, code, or source references."""

    __tablename__ = "kanbo_task_projections"
    __table_args__ = (
        UniqueConstraint("link_id", "platform_task_id", name="uq_kanbo_task_projection"),
        CheckConstraint(
            "\"column\" IN ('backlog','progress','review','done')",
            name="ck_kanbo_task_projection_column",
        ),
        CheckConstraint(
            "priority IS NULL OR priority IN ('high','urgent')",
            name="ck_kanbo_task_projection_priority",
        ),
        CheckConstraint(
            "points IS NULL OR (points >= 0 AND points <= 100)",
            name="ck_kanbo_task_projection_points",
        ),
        Index("ix_kanbo_task_projection_link_updated", "link_id", "updated_at", "id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    link_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("kanbo_project_links.id", ondelete="CASCADE"), index=True
    )
    platform_task_id: Mapped[str] = mapped_column(String(128))
    key: Mapped[str] = mapped_column(String(64))
    column: Mapped[str] = mapped_column(String(32))
    priority: Mapped[str | None] = mapped_column(String(32), nullable=True)
    points: Mapped[int | None] = mapped_column(nullable=True)
    assignee_ids: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_event_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True))


class UnifiedWorkRecord(Base):
    """An immutable, schema-validated metadata record for the local unified-work chain.

    The JSON document is limited to intake, plan, evidence, or QC metadata by
    the API boundary. This model does not describe an executable job, source
    artifact, outbound command, delivery, or deployment.
    """

    __tablename__ = "unified_work_records"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "contract_type",
            "record_key",
            name="uq_unified_work_records_scope_type_key",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_unified_work_records_tenant_project",
        ),
        CheckConstraint(
            "contract_type IN ('intake','plan','evidence','qc_decision')",
            name="ck_unified_work_records_contract_type",
        ),
        CheckConstraint(
            "length(document_sha256) = 64",
            name="ck_unified_work_records_document_sha256_length",
        ),
        Index("ix_unified_work_records_project_created", "project_id", "created_at", "id"),
        Index(
            "ix_unified_work_records_project_work_item",
            "project_id",
            "work_item_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    contract_type: Mapped[str] = mapped_column(String(32))
    record_key: Mapped[str] = mapped_column(String(64))
    work_item_id: Mapped[str] = mapped_column(String(64))
    plan_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    work_package_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    document_sha256: Mapped[str] = mapped_column(String(64))
    document: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recorded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )


class UnifiedWorkRuntimeTask(Base):
    """Immutable, non-executing control state for one approved work package.

    This table is intentionally not a queue. Every state column is constrained
    to the same deny-by-default value carried by the strict runtime-task
    document. No row contains an agent, command, source location, budget
    reservation, executable payload, or external dispatch instruction.
    """

    __tablename__ = "unified_work_runtime_tasks"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "runtime_task_id",
            name="uq_unified_work_runtime_tasks_scope_task",
        ),
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "plan_id",
            "work_package_id",
            name="uq_unified_work_runtime_tasks_scope_plan_package",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_unified_work_runtime_tasks_tenant_project",
        ),
        CheckConstraint(
            "length(plan_sha256) = 64",
            name="ck_unified_work_runtime_tasks_plan_sha256_length",
        ),
        CheckConstraint(
            "length(document_sha256) = 64",
            name="ck_unified_work_runtime_tasks_document_sha256_length",
        ),
        CheckConstraint(
            "runtime_task_state = 'registered_not_enqueued'",
            name="ck_unified_work_runtime_tasks_state",
        ),
        CheckConstraint(
            "queue_admission_state = 'not_admitted'",
            name="ck_unified_work_runtime_tasks_queue_admission",
        ),
        CheckConstraint(
            "queue_state = 'not_created'",
            name="ck_unified_work_runtime_tasks_queue_state",
        ),
        CheckConstraint(
            "worker_assignment_state = 'not_created'",
            name="ck_unified_work_runtime_tasks_worker_assignment",
        ),
        CheckConstraint(
            "worker_runtime_state = 'disabled'",
            name="ck_unified_work_runtime_tasks_worker_runtime",
        ),
        CheckConstraint(
            "execution_state = 'disabled'",
            name="ck_unified_work_runtime_tasks_execution",
        ),
        CheckConstraint(
            "source_access_state = 'not_granted'",
            name="ck_unified_work_runtime_tasks_source_access",
        ),
        CheckConstraint(
            "quota_reservation_state = 'not_reserved'",
            name="ck_unified_work_runtime_tasks_quota_reservation",
        ),
        CheckConstraint(
            "budget_allocation_state = 'not_allocated'",
            name="ck_unified_work_runtime_tasks_budget_allocation",
        ),
        CheckConstraint(
            "external_dispatch_state = 'disabled'",
            name="ck_unified_work_runtime_tasks_external_dispatch",
        ),
        Index("ix_unified_work_runtime_tasks_project_created", "project_id", "created_at", "id"),
        Index(
            "ix_unified_work_runtime_tasks_project_work_item",
            "project_id",
            "work_item_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    runtime_task_id: Mapped[str] = mapped_column(String(64))
    work_item_id: Mapped[str] = mapped_column(String(64))
    plan_id: Mapped[str] = mapped_column(String(64))
    plan_sha256: Mapped[str] = mapped_column(String(64))
    work_package_id: Mapped[str] = mapped_column(String(64))
    runtime_task_state: Mapped[str] = mapped_column(String(32))
    queue_admission_state: Mapped[str] = mapped_column(String(32))
    queue_state: Mapped[str] = mapped_column(String(32))
    worker_assignment_state: Mapped[str] = mapped_column(String(32))
    worker_runtime_state: Mapped[str] = mapped_column(String(32))
    execution_state: Mapped[str] = mapped_column(String(32))
    source_access_state: Mapped[str] = mapped_column(String(32))
    quota_reservation_state: Mapped[str] = mapped_column(String(32))
    budget_allocation_state: Mapped[str] = mapped_column(String(32))
    external_dispatch_state: Mapped[str] = mapped_column(String(32))
    document_sha256: Mapped[str] = mapped_column(String(64))
    document: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    registered_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )


class UnifiedWorkRiskyActionApproval(Base):
    """Time-bounded human decision metadata for a future risky task action.

    The row binds one request to an immutable U14 runtime-task control. A human
    decision is auditable, but is deliberately not runtime authorization: no
    queue, worker, source, shell, model, or external dispatcher reads this
    table in the current build.
    """

    __tablename__ = "unified_work_risky_action_approvals"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "approval_request_key",
            name="uq_uw_risky_approval_scope_key",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_uw_risky_approval_tenant_project",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_uw_risky_approval_runtime_task",
        ),
        CheckConstraint(
            "requested_action IN ("
            "'queue_admission','worker_assignment','worker_start','worker_retry',"
            "'source_access','shell_test_execution','external_dispatch'"
            ")",
            name="ck_uw_risky_approval_action",
        ),
        CheckConstraint(
            "requested_duration_minutes >= 5 AND requested_duration_minutes <= 60",
            name="ck_uw_risky_approval_duration",
        ),
        CheckConstraint(
            "length(plan_sha256) = 64",
            name="ck_uw_risky_approval_plan_sha256",
        ),
        CheckConstraint(
            "length(request_sha256) = 64",
            name="ck_uw_risky_approval_request_sha256",
        ),
        CheckConstraint("expires_at > requested_at", name="ck_uw_risky_approval_expiry"),
        CheckConstraint(
            "decision IS NULL OR decision IN ('approved','rejected')",
            name="ck_uw_risky_approval_decision",
        ),
        CheckConstraint(
            "(decision IS NULL AND decision_reason_ref IS NULL AND decided_by IS NULL "
            "AND decided_at IS NULL) OR (decision IN ('approved','rejected') "
            "AND decision_reason_ref IS NOT NULL AND decided_by IS NOT NULL "
            "AND decided_at IS NOT NULL)",
            name="ck_uw_risky_approval_resolution",
        ),
        CheckConstraint(
            "decided_by IS NULL OR decided_by <> requested_by",
            name="ck_uw_risky_approval_separation",
        ),
        Index("ix_uw_risky_approval_project_created", "project_id", "created_at", "id"),
        Index(
            "ix_uw_risky_approval_project_task_created",
            "project_id",
            "runtime_task_id",
            "created_at",
            "id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    approval_request_key: Mapped[str] = mapped_column(String(64))
    runtime_task_id: Mapped[str] = mapped_column(String(64))
    work_item_id: Mapped[str] = mapped_column(String(64))
    plan_id: Mapped[str] = mapped_column(String(64))
    plan_sha256: Mapped[str] = mapped_column(String(64))
    work_package_id: Mapped[str] = mapped_column(String(64))
    requested_action: Mapped[str] = mapped_column(String(32))
    request_reason_ref: Mapped[str] = mapped_column(String(128))
    requested_duration_minutes: Mapped[int] = mapped_column()
    request_sha256: Mapped[str] = mapped_column(String(64))
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    decision: Mapped[str | None] = mapped_column(String(16), nullable=True)
    decision_reason_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )


class LocalControlEvent(Base):
    """Immutable metadata-only event for a local, non-executing control run.

    This ledger is purposefully separate from the signed Kanbo integration
    tables and from the future worker-event-v1 producer contract. Its finite
    ``control.*`` event registry has no command, source, artifact, agent,
    worker, model, shell, test, network, or dispatch fields.
    """

    __tablename__ = "local_control_events"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "run_id",
            "sequence",
            name="uq_local_control_events_scope_run_sequence",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_local_control_events_tenant_project",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_local_control_events_runtime_task",
        ),
        CheckConstraint(
            "event_type IN ("
            "'control.run.opened','control.review.recorded',"
            "'control.approval.requested','control.approval.resolved',"
            "'control.run.closed'"
            ")",
            name="ck_local_control_events_type",
        ),
        CheckConstraint("sequence >= 0", name="ck_local_control_events_sequence"),
        CheckConstraint(
            "length(event_sha256) = 64",
            name="ck_local_control_events_sha256_length",
        ),
        Index(
            "ix_local_control_events_project_run_sequence",
            "project_id",
            "run_id",
            "sequence",
        ),
        Index(
            "ix_local_control_events_project_task_received",
            "project_id",
            "runtime_task_id",
            "received_at",
            "id",
        ),
    )

    # The producer's UUID is the global idempotency identity. A canonical
    # document digest below distinguishes an exact retry from a conflicted reuse.
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    runtime_task_id: Mapped[str] = mapped_column(String(64))
    run_id: Mapped[str] = mapped_column(String(64))
    sequence: Mapped[int] = mapped_column()
    event_type: Mapped[str] = mapped_column(String(64))
    correlation_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    event_sha256: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), index=True
    )
    recorded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class LocalControlRunCursor(Base):
    """Durable contiguous ordering guard for one local logical control run."""

    __tablename__ = "local_control_run_cursors"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "run_id",
            name="uq_local_control_run_cursors_scope_run",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_local_control_cursors_tenant_project",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_local_control_cursors_runtime_task",
        ),
        CheckConstraint("last_sequence >= 0", name="ck_local_control_cursors_last_sequence"),
        CheckConstraint("event_count >= 1", name="ck_local_control_cursors_event_count"),
        CheckConstraint(
            "event_count = last_sequence + 1",
            name="ck_local_control_cursors_contiguous_count",
        ),
        CheckConstraint(
            "stream_state IN ('open','closed')",
            name="ck_local_control_cursors_stream_state",
        ),
        Index(
            "ix_local_control_cursors_project_task_updated",
            "project_id",
            "runtime_task_id",
            "updated_at",
            "id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    runtime_task_id: Mapped[str] = mapped_column(String(64))
    run_id: Mapped[str] = mapped_column(String(64))
    last_sequence: Mapped[int] = mapped_column()
    last_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("local_control_events.id", ondelete="CASCADE")
    )
    event_count: Mapped[int] = mapped_column()
    stream_state: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), onupdate=utc_now
    )


class LocalControlRunSnapshot(Base):
    """One bounded latest metadata checkpoint per local logical control run.

    Unlike durable event history, this row is intentionally updated in place.
    It never embeds an event body or an executable/task-state payload: the
    fixed fields merely anchor a later authorized replay to a cursor.
    """

    __tablename__ = "local_control_run_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "run_id",
            name="uq_local_control_run_snapshots_scope_run",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_local_control_snapshots_tenant_project",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "runtime_task_id"],
            [
                "unified_work_runtime_tasks.tenant_id",
                "unified_work_runtime_tasks.project_id",
                "unified_work_runtime_tasks.runtime_task_id",
            ],
            ondelete="RESTRICT",
            name="fk_local_control_snapshots_runtime_task",
        ),
        CheckConstraint("snapshot_version = 1", name="ck_local_control_snapshots_version"),
        CheckConstraint("snapshot_sequence >= 0", name="ck_local_control_snapshots_sequence"),
        CheckConstraint("event_count >= 1", name="ck_local_control_snapshots_event_count"),
        CheckConstraint(
            "event_count = snapshot_sequence + 1",
            name="ck_local_control_snapshots_contiguous_count",
        ),
        CheckConstraint(
            "stream_state IN ('open','closed')",
            name="ck_local_control_snapshots_stream_state",
        ),
        CheckConstraint(
            "length(snapshot_sha256) = 64",
            name="ck_local_control_snapshots_sha256_length",
        ),
        Index(
            "ix_local_control_snapshots_project_updated",
            "project_id",
            "updated_at",
            "id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True)
    runtime_task_id: Mapped[str] = mapped_column(String(64))
    run_id: Mapped[str] = mapped_column(String(64))
    snapshot_version: Mapped[int] = mapped_column(default=1, server_default="1")
    snapshot_sequence: Mapped[int] = mapped_column()
    snapshot_event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("local_control_events.id", ondelete="CASCADE")
    )
    event_count: Mapped[int] = mapped_column()
    stream_state: Mapped[str] = mapped_column(String(16))
    last_event_type: Mapped[str] = mapped_column(String(64))
    last_occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), onupdate=utc_now
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        # Match the tenant/project audit readouts: filter one scope, newest first, then id.
        Index("ix_audit_logs_tenant_created", "tenant_id", "created_at", "id"),
        Index("ix_audit_logs_project_created", "project_id", "created_at", "id"),
        # `?actor_user_id=` narrows the same readouts to one account.
        Index(
            "ix_audit_logs_tenant_actor_created", "tenant_id", "actor_user_id", "created_at", "id"
        ),
        Index(
            "ix_audit_logs_project_actor_created", "project_id", "actor_user_id", "created_at", "id"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # Null for account/platform events written by an operator CLI: there is no signed-in actor.
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(128), index=True)
    resource_type: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[str] = mapped_column(String(255))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now(), index=True
    )
