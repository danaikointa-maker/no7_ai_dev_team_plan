from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Query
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


class OfficeTaskLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_runtime_seconds: int = Field(ge=1, le=3600)
    max_attempts: int = Field(ge=1, le=3)
    max_output_bytes: int | None = Field(default=None, ge=1, le=10485760)


class OfficeTaskResourceScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allowed_paths: list[str] = Field(max_length=100)


class OfficeTaskSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    project_id: UUID
    title: str = Field(min_length=1, max_length=160)
    task_type: Literal["software", "quality_review", "documentation", "creative_video"]
    requested_capabilities: list[str] = Field(max_length=4)
    base_sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    resource_scope: OfficeTaskResourceScope
    depends_on: list[UUID] = Field(max_length=100)
    human_review_required: bool = False
    limits: OfficeTaskLimits
    expires_at: datetime

    @model_validator(mode="after")
    def require_pinned_source_for_code_work(self):
        if {"patch.propose", "test.run_allowlisted"}.intersection(
            self.requested_capabilities
        ) and not self.base_sha:
            raise ValueError("base_sha is required for patch and test capabilities")
        return self


class OfficeTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    project_id: UUID
    requester_id: UUID
    task_type: str
    state: str
    task_contract: dict[str, Any]
    artifact_manifest: dict[str, dict[str, str | int]]
    created_at: datetime
    expires_at: datetime
    cancelled_at: datetime | None
    completed_at: datetime | None
    attempt_count: int


class OfficeTaskClaimRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lease_seconds: int = Field(default=60, ge=10, le=300)


class OfficeTaskLeaseRead(BaseModel):
    id: UUID
    project_id: UUID
    task_type: str
    task_contract: dict[str, Any]
    lease_generation: int
    lease_expires_at: datetime
    attempt_count: int


class OfficeTaskHeartbeatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lease_generation: int = Field(ge=1)
    lease_seconds: int = Field(default=60, ge=10, le=300)


class OfficeTaskHeartbeatRead(BaseModel):
    id: UUID
    lease_generation: int
    lease_expires_at: datetime


class OfficeTaskReleaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lease_generation: int = Field(ge=1)
    reason: str = Field(default="worker_released", min_length=1, max_length=120)


class OfficeTaskCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lease_generation: int = Field(ge=1)


class OfficeTaskExpiryRead(BaseModel):
    expired_count: int
    has_more: bool


class OfficeWorkerCredentialCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    ttl_seconds: int = Field(default=3600, ge=60, le=86400)

    @field_validator("name")
    @classmethod
    def normalize_worker_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("worker name cannot be blank")
        return value


class OfficeWorkerCredentialIssued(BaseModel):
    credential_id: UUID
    project_id: UUID
    name: str
    token: str
    expires_at: datetime


class OfficeWorkerIdentityRead(BaseModel):
    credential_id: UUID
    project_id: UUID
    name: str
    expires_at: datetime


class OfficeWorkerCredentialSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    last_used_at: datetime | None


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
