"""Shared query parameters for the audit read endpoints."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import HTTPException, Query

from no7_api.models import AuditLog
from no7_api.redaction import sanitize_audit_details
from no7_api.schemas import AuditLogRead

# Audit actions look like "tenant.member_added" / "project.status_changed".
AUDIT_ACTION_PATTERN = r"^[a-z][a-z0-9_]*\.[a-z0-9_]+$"

# Mirrors REQUEST_ID_PATTERN in request_context; query strings are pattern-checked as text.
AUDIT_REQUEST_ID_PATTERN = r"^[A-Za-z0-9._-]{8,64}$"

AuditActionFilter = Annotated[
    str | None,
    Query(
        max_length=64,
        pattern=AUDIT_ACTION_PATTERN,
        description="Return only entries with this exact action, e.g. project.member_added.",
    ),
]

AuditRequestIdFilter = Annotated[
    str | None,
    Query(
        alias="request_id",
        pattern=AUDIT_REQUEST_ID_PATTERN,
        description="Return only entries written by the request with this correlation id.",
    ),
]

AuditSinceFilter = Annotated[
    datetime | None,
    Query(
        description=(
            "Only entries created at or after this ISO-8601 timestamp. A timezone is required "
            "so the window cannot be shifted by the server's local clock."
        ),
    ),
]


AuditActorFilter = Annotated[
    UUID | None,
    Query(
        alias="actor_user_id",
        description="Return only entries whose actor is this user id.",
    ),
]


def require_timezone(value: datetime | None, name: str = "since") -> datetime | None:
    """Reject naive timestamps instead of letting the database guess a timezone."""
    if value is not None and value.tzinfo is None:
        raise HTTPException(
            status_code=422,
            detail=f"{name}_must_include_timezone",
        )
    return value


AuditUntilFilter = Annotated[
    datetime | None,
    Query(
        description=(
            "Only entries created at or before this ISO-8601 timestamp. A timezone is required for "
            "the same reason as `since`."
        ),
    ),
]


def audit_window(
    since: datetime | None,
    until: datetime | None,
) -> tuple[datetime | None, datetime | None]:
    """Validate a half-open-looking window and reject inverted or naive bounds."""
    since = require_timezone(since, "since")
    until = require_timezone(until, "until")
    if since is not None and until is not None and since > until:
        raise HTTPException(status_code=422, detail="invalid_audit_window")
    return since, until


def audit_log_read(entry: AuditLog) -> AuditLogRead:
    """Re-sanitize details on read.

    Rows written before the write-side guard existed (or by an older deployment) can still hold
    secrets or oversized payloads, so the read path cleans them again instead of trusting storage.
    """
    return AuditLogRead(
        id=entry.id,
        actor_user_id=entry.actor_user_id,
        project_id=entry.project_id,
        action=entry.action,
        resource_type=entry.resource_type,
        resource_id=entry.resource_id,
        details=sanitize_audit_details(entry.details or {}),
        created_at=entry.created_at,
    )


AuditResourceTypeFilter = Annotated[
    Literal["tenant", "project"] | None,
    Query(
        alias="resource_type",
        description="Return only tenant-level or only project-level entries.",
    ),
]
