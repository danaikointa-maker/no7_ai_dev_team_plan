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
    PrimaryKeyConstraint,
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


class OfficeTask(Base):
    """A durable Office task with optional reservation metadata, never execution authority."""

    __tablename__ = "office_tasks"
    __table_args__ = (
        UniqueConstraint("tenant_id", "project_id", "id", name="uq_office_tasks_scope_id"),
        UniqueConstraint(
            "tenant_id",
            "project_id",
            "requester_id",
            "idempotency_key",
            name="uq_office_tasks_idempotency",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_office_tasks_tenant_project",
        ),
        ForeignKeyConstraint(
            ["requester_id"], ["users.id"], ondelete="RESTRICT", name="fk_office_tasks_requester"
        ),
        CheckConstraint(
            "task_type IN ('software', 'quality_review', 'documentation', 'creative_video')",
            name="ck_office_tasks_type",
        ),
        CheckConstraint(
            "state IN ('queued', 'blocked', 'leased', 'review', 'completed', 'cancelled', "
            "'dead_letter', 'expired')",
            name="ck_office_tasks_state",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_office_tasks_attempt_count"),
        Index("ix_office_tasks_project_state_created", "project_id", "state", "created_at", "id"),
        Index(
            "ix_office_tasks_project_lease_expiry",
            "project_id",
            "state",
            "lease_expires_at",
            "created_at",
            "id",
        ),
        ForeignKeyConstraint(
            ["leased_by_credential_id"],
            ["office_worker_credentials.id"],
            ondelete="SET NULL",
            name="fk_office_tasks_lease_credential",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    requester_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    task_type: Mapped[str] = mapped_column(String(32), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False)
    task_contract: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    artifact_manifest: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, server_default="{}", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_generation: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    leased_by_credential_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )


class OfficeTaskDependency(Base):
    """Project-scoped DAG edges between durable Office task records."""

    __tablename__ = "office_task_dependencies"
    __table_args__ = (
        PrimaryKeyConstraint(
            "tenant_id",
            "project_id",
            "task_id",
            "depends_on_id",
            name="pk_office_task_dependencies",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "task_id"],
            ["office_tasks.tenant_id", "office_tasks.project_id", "office_tasks.id"],
            ondelete="CASCADE",
            name="fk_office_task_dependencies_task",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id", "depends_on_id"],
            ["office_tasks.tenant_id", "office_tasks.project_id", "office_tasks.id"],
            ondelete="CASCADE",
            name="fk_office_task_dependencies_parent",
        ),
        CheckConstraint("task_id <> depends_on_id", name="ck_office_task_dependencies_not_self"),
        Index(
            "ix_office_task_dependencies_parent",
            "tenant_id",
            "project_id",
            "depends_on_id",
            "task_id",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    task_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    depends_on_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)


class OfficeWorkerCredential(Base):
    """One project-scoped secret hash for a short-lived Office worker identity."""

    __tablename__ = "office_worker_credentials"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_office_worker_credentials_hash"),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="CASCADE",
            name="fk_office_worker_credentials_project",
        ),
        Index(
            "ix_office_worker_credentials_project_expiry",
            "project_id",
            "expires_at",
            "revoked_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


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


class OfficeApproval(Base):
    """One durable approval and queued work item; no executable command payload."""

    __tablename__ = "office_approvals"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "requested_by", "idempotency_key", name="uq_office_approval_request"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "project_id"],
            ["projects.tenant_id", "projects.id"],
            ondelete="RESTRICT",
            name="fk_office_approval_project",
        ),
        CheckConstraint(
            "state IN ('pending', 'queued', 'rejected', 'expired', 'cancelled', "
            "'changes_requested')",
            name="ck_office_approval_state",
        ),
        CheckConstraint(
            "review_decision IS NULL OR review_decision IN ('accepted', 'changes_requested')",
            name="ck_office_approval_review_decision",
        ),
        Index("ix_office_approval_queue", "project_id", "state", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True))
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True))
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    idempotency_key: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True))
    manifest: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    review_state: Mapped[str] = mapped_column(String(16), default="idle", server_default="idle")
    review_worker_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    review_generation: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    review_fence: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    review_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    review_cursor: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    review_lease_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_report: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    review_decision: Mapped[str | None] = mapped_column(String(24), nullable=True)
    review_decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    review_decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
