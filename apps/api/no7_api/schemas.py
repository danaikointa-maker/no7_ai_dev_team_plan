import re
from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Path, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TenantRole = Literal["owner", "admin", "member"]
ProjectRole = Literal["owner", "developer", "reviewer", "viewer"]


def _validate_repository_url(value: str | None) -> str | None:
    if value is None:
        return value
    value = value.strip()
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("repository_url must be an HTTPS URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("repository_url must not contain credentials, query, or fragment")
    return value


class TenantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("tenant name cannot be blank")
        return value


class TenantUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("tenant name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("tenant name cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("tenant description cannot be null")
        return value

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one tenant field must be updated")
        return self


TenantStatusFilter = Annotated[
    Literal["active", "suspended"] | None,
    Query(alias="status", description="Return only tenants with this lifecycle status."),
]


TenantMemberRoleFilter = Annotated[
    Literal["owner", "admin", "member"] | None,
    Query(alias="role", description="Return only members with this tenant role."),
]

TenantMemberAccountActiveFilter = Annotated[
    bool | None,
    Query(
        alias="account_active",
        description="Return only members whose account is active (true) or deactivated (false).",
    ),
]


class TenantStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "suspended"]


class TenantRead(BaseModel):
    id: UUID
    name: str
    description: str
    status: str
    created_at: datetime
    role: str


class TenantMemberCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID
    role: Literal["admin", "member"] = "member"


class TenantMemberRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["admin", "member"]


class TenantOwnershipTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID


class CurrentUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str | None
    global_role: str
    is_active: bool


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID | None
    project_id: UUID | None
    action: str
    resource_type: str
    resource_id: str
    details: dict[str, Any]
    created_at: datetime


class PlatformTenantRead(BaseModel):
    """Registry view for a super admin: the tenant plus how much is inside it."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    status: str
    created_at: datetime
    active_member_count: int
    project_count: int


class TenantMemberRead(BaseModel):
    user_id: UUID
    email: str
    display_name: str | None
    role: str
    is_active: bool
    account_active: bool


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: UUID
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=4000)
    repository_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("project name cannot be blank")
        return value

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str | None) -> str | None:
        return _validate_repository_url(value)


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    repository_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("project name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("project name cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("description cannot be null")
        return value

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str | None) -> str | None:
        return _validate_repository_url(value)

    @model_validator(mode="after")
    def require_a_change(self):
        if not self.model_fields_set:
            raise ValueError("at least one project field must be updated")
        return self


ProjectMemberRoleFilter = Annotated[
    Literal["owner", "developer", "reviewer", "viewer"] | None,
    Query(alias="role", description="Return only members with this project role."),
]

ProjectMemberAccountActiveFilter = Annotated[
    bool | None,
    Query(
        alias="account_active",
        description="Return only members whose account is active (true) or deactivated (false).",
    ),
]

ProjectTenantFilter = Annotated[
    UUID | None,
    Query(alias="tenant_id", description="Return only projects that belong to this tenant."),
]

ProjectStatusFilter = Annotated[
    Literal["registered", "active", "archived"] | None,
    Query(alias="status", description="Return only projects with this lifecycle status."),
]


class ProjectStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "archived"]


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    name: str
    description: str
    repository_url: str | None
    status: str
    created_at: datetime
    updated_at: datetime
    # Null when the project is visible through tenant administration rather than project membership.
    role: str | None


class ProjectMemberCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID
    role: ProjectRole


class ProjectMemberRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: ProjectRole


class ProjectMemberRead(BaseModel):
    user_id: UUID
    email: str
    display_name: str | None
    role: str
    is_active: bool
    account_active: bool


UnifiedWorkRecordType = Literal["intake", "plan", "evidence", "qc_decision"]
UNIFIED_WORK_ITEM_ID_PATTERN = r"^uwi_[a-z0-9][a-z0-9_-]{2,61}$"
UNIFIED_WORK_PLAN_ID_PATTERN = r"^uwp_[a-z0-9][a-z0-9_-]{2,61}$"


class UnifiedWorkRecordCreate(BaseModel):
    """One metadata-only contract to store after its type-specific validator passes."""

    model_config = ConfigDict(extra="forbid")

    contract_type: UnifiedWorkRecordType
    document: dict[str, Any]


class UnifiedWorkRecordSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    contract_type: UnifiedWorkRecordType
    record_key: str
    work_item_id: str
    plan_id: str | None
    work_package_id: str | None
    document_sha256: str
    recorded_by: UUID
    created_at: datetime


class UnifiedWorkRecordDetail(UnifiedWorkRecordSummary):
    document: dict[str, Any]


class UnifiedWorkRecordReceipt(BaseModel):
    storage_state: Literal["stored", "duplicate"]
    record: UnifiedWorkRecordDetail


UnifiedWorkPlannerReviewPlanId = Annotated[
    str,
    Path(
        min_length=7,
        max_length=64,
        pattern=UNIFIED_WORK_PLAN_ID_PATTERN,
        description="Exact immutable Unified Work plan identifier to review within this project.",
    ),
]

UnifiedWorkPlanGate = Literal[
    "owner_approval",
    "security_review",
    "implementation_evidence",
    "test_evidence",
    "qc_signoff",
    "delivery_acceptance",
]


class UnifiedWorkPlannerReviewDependencyLayer(BaseModel):
    """One safe derived dependency layer from a persisted proposal-only plan."""

    model_config = ConfigDict(extra="forbid")

    layer: int = Field(ge=0, le=31)
    package_ids: list[str] = Field(min_length=1, max_length=32)


class UnifiedWorkPlannerReviewPackage(BaseModel):
    """Structural package metadata; opaque input/output and approval refs are excluded."""

    model_config = ConfigDict(extra="forbid")

    package_id: str
    department: str
    action: str
    dependency_count: int = Field(ge=0, le=16)
    declared_required_gates: list[UnifiedWorkPlanGate] = Field(max_length=6)
    execution_mode: Literal["proposal_only"]
    package_review_state: Literal["metadata_checked_not_executed"]


class UnifiedWorkPlannerReview(BaseModel):
    """A deterministic, read-only report over one RBAC-authorized persisted plan."""

    model_config = ConfigDict(extra="forbid")

    review_version: Literal[1]
    review_state: Literal["read_only_metadata_review"]
    planner_reviewer_adapter_state: Literal["deterministic_no_model_invocation"]
    input_record_state: Literal["persisted_plan_metadata_only"]
    plan_id: str
    work_item_id: str
    plan_document_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    plan_status: Literal[
        "draft",
        "awaiting_owner_approval",
        "approved",
        "rejected",
        "superseded",
    ]
    risk_class: Literal["standard", "elevated", "restricted"]
    package_count: int = Field(ge=1, le=32)
    declared_plan_gates: list[UnifiedWorkPlanGate] = Field(min_length=1, max_length=8)
    dependency_layers: list[UnifiedWorkPlannerReviewDependencyLayer] = Field(
        min_length=1, max_length=32
    )
    package_reviews: list[UnifiedWorkPlannerReviewPackage] = Field(min_length=1, max_length=32)
    plan_validation_state: Literal["validated"]
    planner_proposal_state: Literal["not_generated"]
    review_decision_state: Literal["not_generated"]
    plan_persistence_state: Literal["unchanged"]
    lifecycle_transition_state: Literal["not_applied"]
    runtime_authorization_state: Literal["not_authorized"]
    queue_admission_state: Literal["not_admitted"]
    queue_state: Literal["not_created"]
    worker_assignment_state: Literal["not_created"]
    worker_runtime_state: Literal["disabled"]
    execution_state: Literal["disabled"]
    model_invocation_state: Literal["disabled"]
    shell_execution_state: Literal["disabled"]
    test_execution_state: Literal["disabled"]
    source_access_state: Literal["not_granted"]
    quota_reservation_state: Literal["not_reserved"]
    budget_allocation_state: Literal["not_allocated"]
    external_dispatch_state: Literal["disabled"]


class UnifiedWorkRuntimeTaskCreate(BaseModel):
    """One exact, non-executing U14 runtime-task control document."""

    model_config = ConfigDict(extra="forbid")

    document: dict[str, Any]


class UnifiedWorkRuntimeTaskSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    runtime_task_id: str
    work_item_id: str
    plan_id: str
    plan_sha256: str
    work_package_id: str
    runtime_task_state: Literal["registered_not_enqueued"]
    queue_admission_state: Literal["not_admitted"]
    queue_state: Literal["not_created"]
    worker_assignment_state: Literal["not_created"]
    worker_runtime_state: Literal["disabled"]
    execution_state: Literal["disabled"]
    source_access_state: Literal["not_granted"]
    quota_reservation_state: Literal["not_reserved"]
    budget_allocation_state: Literal["not_allocated"]
    external_dispatch_state: Literal["disabled"]
    document_sha256: str
    registered_by: UUID
    created_at: datetime


class UnifiedWorkRuntimeTaskDetail(UnifiedWorkRuntimeTaskSummary):
    document: dict[str, Any]


class UnifiedWorkRuntimeTaskReceipt(BaseModel):
    storage_state: Literal["stored", "duplicate"]
    task: UnifiedWorkRuntimeTaskDetail


RiskyActionType = Literal[
    "queue_admission",
    "worker_assignment",
    "worker_start",
    "worker_retry",
    "source_access",
    "shell_test_execution",
    "external_dispatch",
]
RiskyActionApprovalState = Literal["pending", "approved", "rejected", "expired"]
RISKY_ACTION_APPROVAL_REQUEST_KEY_PATTERN = r"^uap_[a-z0-9][a-z0-9_-]{2,61}$"
RUNTIME_TASK_ID_PATTERN = r"^urt_[a-z0-9][a-z0-9_-]{2,61}$"
OPAQUE_REFERENCE_PATTERN = r"^[A-Za-z0-9._:-]{1,128}$"
RISKY_ACTION_APPROVAL_REQUEST_KEY_RE = re.compile(RISKY_ACTION_APPROVAL_REQUEST_KEY_PATTERN)
RUNTIME_TASK_ID_RE = re.compile(RUNTIME_TASK_ID_PATTERN)
OPAQUE_REFERENCE_RE = re.compile(OPAQUE_REFERENCE_PATTERN)


def _bounded_pattern(value: str, pattern: re.Pattern[str]) -> str:
    """Reject non-string or non-matching bounded identifiers before persistence."""

    if not pattern.fullmatch(value):
        raise ValueError("invalid bounded identifier")
    return value


class UnifiedWorkRiskyActionApprovalRequestCreate(BaseModel):
    """Bounded metadata for a future risky-action approval request, not an action."""

    model_config = ConfigDict(extra="forbid")

    approval_request_key: str = Field(
        min_length=7,
        max_length=64,
        pattern=RISKY_ACTION_APPROVAL_REQUEST_KEY_PATTERN,
    )
    runtime_task_id: str = Field(min_length=7, max_length=64, pattern=RUNTIME_TASK_ID_PATTERN)
    requested_action: RiskyActionType
    request_reason_ref: str = Field(pattern=OPAQUE_REFERENCE_PATTERN)
    expires_in_minutes: int = Field(ge=5, le=60)

    @field_validator("approval_request_key")
    @classmethod
    def validate_approval_request_key(cls, value: str) -> str:
        return _bounded_pattern(value, RISKY_ACTION_APPROVAL_REQUEST_KEY_RE)

    @field_validator("runtime_task_id")
    @classmethod
    def validate_runtime_task_id(cls, value: str) -> str:
        return _bounded_pattern(value, RUNTIME_TASK_ID_RE)

    @field_validator("request_reason_ref")
    @classmethod
    def validate_request_reason_ref(cls, value: str) -> str:
        return _bounded_pattern(value, OPAQUE_REFERENCE_RE)


class UnifiedWorkRiskyActionApprovalDecisionCreate(BaseModel):
    """One immutable human decision; approved still does not authorize runtime work."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["approved", "rejected"]
    decision_reason_ref: str = Field(pattern=OPAQUE_REFERENCE_PATTERN)

    @field_validator("decision_reason_ref")
    @classmethod
    def validate_decision_reason_ref(cls, value: str) -> str:
        return _bounded_pattern(value, OPAQUE_REFERENCE_RE)


class UnifiedWorkRiskyActionApprovalSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    approval_request_key: str
    runtime_task_id: str
    work_item_id: str
    plan_id: str
    plan_sha256: str
    work_package_id: str
    requested_action: RiskyActionType
    requested_by: UUID
    requested_at: datetime
    expires_at: datetime
    decision: Literal["approved", "rejected"] | None
    decided_by: UUID | None
    decided_at: datetime | None
    approval_state: RiskyActionApprovalState
    runtime_authorization_state: Literal["not_authorized"]
    runtime_task_persistence_state: Literal["unchanged"]
    persisted_runtime_task_state: Literal["registered_not_enqueued"]
    queue_admission_state: Literal["not_admitted"]
    queue_state: Literal["not_created"]
    worker_assignment_state: Literal["not_created"]
    worker_runtime_state: Literal["disabled"]
    execution_state: Literal["disabled"]
    source_access_state: Literal["not_granted"]
    quota_reservation_state: Literal["not_reserved"]
    budget_allocation_state: Literal["not_allocated"]
    external_dispatch_state: Literal["disabled"]
    created_at: datetime


class UnifiedWorkRiskyActionApprovalDetail(UnifiedWorkRiskyActionApprovalSummary):
    request_reason_ref: str
    decision_reason_ref: str | None


class UnifiedWorkRiskyActionApprovalReceipt(BaseModel):
    storage_state: Literal["stored", "duplicate"]
    approval: UnifiedWorkRiskyActionApprovalDetail


UnifiedWorkRuntimeTaskWorkItemFilter = Annotated[
    str | None,
    Query(
        alias="work_item_id",
        min_length=4,
        max_length=64,
        pattern=UNIFIED_WORK_ITEM_ID_PATTERN,
        description="Return only immutable runtime-task control records for this work item.",
    ),
]


UnifiedWorkRiskyActionApprovalRuntimeTaskFilter = Annotated[
    str | None,
    Query(
        alias="runtime_task_id",
        min_length=7,
        max_length=64,
        pattern=RUNTIME_TASK_ID_PATTERN,
        description=(
            "Return only risky-action approval metadata for this immutable runtime-task control."
        ),
    ),
]


UnifiedWorkRecordTypeFilter = Annotated[
    UnifiedWorkRecordType | None,
    Query(
        alias="contract_type",
        description="Return only this immutable unified-work contract type.",
    ),
]

UnifiedWorkWorkItemFilter = Annotated[
    str | None,
    Query(
        alias="work_item_id",
        min_length=4,
        max_length=64,
        pattern=UNIFIED_WORK_ITEM_ID_PATTERN,
        description="Return only records for this unified-work item identifier.",
    ),
]


# P4.1 uses a dedicated, local control-plane stream identity. It is not a
# worker run identifier and cannot be submitted through the future worker-event
# contract without a separately authorized boundary.
LOCAL_CONTROL_RUN_ID_PATTERN = r"^ucr_[a-z0-9][a-z0-9_-]{2,61}$"
LocalControlEventType = Literal[
    "control.run.opened",
    "control.review.recorded",
    "control.approval.requested",
    "control.approval.resolved",
    "control.run.closed",
]
LocalControlStreamState = Literal["open", "closed"]


class LocalControlEventCreate(BaseModel):
    """One raw v1 local-control envelope, validated again by the route contract.

    Keeping the envelope under ``event`` lets the route map every JSON-schema
    or semantic failure to one stable refusal code rather than accepting a
    partially coerced request model. The envelope itself is strict and bounded
    by ``config/local-control-event-envelope.schema.json``.
    """

    model_config = ConfigDict(extra="forbid")

    event: dict[str, Any]


class LocalControlEventRead(BaseModel):
    """Safe, persisted event metadata; actor identity and free-form content stay out."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID
    event_type: LocalControlEventType
    runtime_task_id: str
    run_id: str
    sequence: int = Field(ge=0)
    correlation_id: UUID
    occurred_at: datetime
    received_at: datetime
    event_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    payload: dict[str, Any]


class LocalControlReplayCursor(BaseModel):
    """Server-derived positional metadata, never a bearer credential or authorization grant."""

    model_config = ConfigDict(extra="forbid")

    run_id: str = Field(pattern=LOCAL_CONTROL_RUN_ID_PATTERN)
    after_sequence: int = Field(ge=-1)
    after_event_id: UUID | None


class LocalControlRunSnapshotRead(BaseModel):
    """One bounded latest metadata checkpoint for a local logical control run."""

    model_config = ConfigDict(extra="forbid")

    id: UUID
    snapshot_version: Literal[1]
    snapshot_state: Literal["metadata_only_non_authoritative"]
    runtime_task_id: str
    run_id: str
    snapshot_sequence: int = Field(ge=0)
    snapshot_event_id: UUID
    event_count: int = Field(ge=1)
    stream_state: LocalControlStreamState
    last_event_type: LocalControlEventType
    last_occurred_at: datetime
    snapshot_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    runtime_authorization_state: Literal["not_authorized"]
    runtime_task_persistence_state: Literal["unchanged"]
    persisted_runtime_task_state: Literal["registered_not_enqueued"]
    queue_admission_state: Literal["not_admitted"]
    queue_state: Literal["not_created"]
    worker_assignment_state: Literal["not_created"]
    worker_runtime_state: Literal["disabled"]
    execution_state: Literal["disabled"]
    source_access_state: Literal["not_granted"]
    quota_reservation_state: Literal["not_reserved"]
    budget_allocation_state: Literal["not_allocated"]
    external_dispatch_state: Literal["disabled"]
    created_at: datetime
    updated_at: datetime


class LocalControlProjectBoardRead(BaseModel):
    """One bounded P5.1 index of persisted P4.1 snapshot checkpoints.

    This deliberately is not a task-execution or live-activity view. Entries
    reuse the exact safe snapshot projection, rather than exposing an actor,
    event payload, opaque task document, source, command, worker log, or a
    fabricated progress/approval state.
    """

    model_config = ConfigDict(extra="forbid")

    board_state: Literal["persisted_local_control_metadata_only"]
    source_state: Literal["local_control_run_snapshots"]
    transport_state: Literal["http_read_only"]
    websocket_state: Literal["not_available"]
    live_progress_state: Literal["not_available"]
    total_persisted_snapshots: int = Field(ge=0)
    limit: int = Field(ge=1, le=200)
    offset: int = Field(ge=0)
    snapshots: list[LocalControlRunSnapshotRead]


class LocalControlEventReceipt(BaseModel):
    """Idempotent write receipt: an event plus the atomically materialized checkpoint."""

    model_config = ConfigDict(extra="forbid")

    storage_state: Literal["stored", "duplicate"]
    event: LocalControlEventRead
    snapshot: LocalControlRunSnapshotRead
    event_cursor: LocalControlReplayCursor


class LocalControlRunReplayRead(BaseModel):
    """HTTP-only bounded historical replay; P4.2 WebSocket delivery remains unavailable."""

    model_config = ConfigDict(extra="forbid")

    replay_state: Literal["historical_metadata_only"]
    transport_state: Literal["http_read_only"]
    websocket_state: Literal["not_available"]
    snapshot: LocalControlRunSnapshotRead
    requested_cursor: LocalControlReplayCursor
    events: list[LocalControlEventRead]
    next_cursor: LocalControlReplayCursor
    has_more: bool


LocalControlRunId = Annotated[
    str,
    Path(
        min_length=7,
        max_length=64,
        pattern=LOCAL_CONTROL_RUN_ID_PATTERN,
        description="Exact local control-plane run identifier within this project.",
    ),
]

LocalControlReplayAfterSequence = Annotated[
    int,
    Query(
        alias="after_sequence",
        ge=-1,
        description=(
            "Replay strictly after this accepted per-run sequence; -1 starts at the immutable "
            "open event. This is positional metadata, not an authorization credential."
        ),
    ),
]
