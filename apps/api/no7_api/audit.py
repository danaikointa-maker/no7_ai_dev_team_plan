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

# A domain prefix such as "project." selects every event of that domain.
AUDIT_ACTION_PREFIX_PATTERN = r"^[a-z][a-z0-9_]{0,63}\.$"

AuditActionPrefixFilter = Annotated[
    str | None,
    Query(
        alias="action_prefix",
        max_length=65,
        pattern=AUDIT_ACTION_PREFIX_PATTERN,
        description="Only entries whose action starts with this domain prefix, e.g. project.",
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

# Resource ids are stored as text (UUID strings today), so they are pattern-checked as text.
AUDIT_RESOURCE_ID_PATTERN = r"^[A-Za-z0-9._:-]{1,255}$"

# The filter contract shared by every audit readout. The routes declare these parameters one by one;
# `tests/test_projects.py` pins the OpenAPI schema of all three readouts to this tuple, so a filter
# cannot be added to one endpoint and forgotten on the others.
AUDIT_QUERY_PARAMETERS = (
    "action",
    "action_prefix",
    "request_id",
    "resource_type",
    "resource_id",
    "actor_user_id",
    "since",
    "until",
    "limit",
    "offset",
)

AuditResourceIdFilter = Annotated[
    str | None,
    Query(
        alias="resource_id",
        max_length=255,
        pattern=AUDIT_RESOURCE_ID_PATTERN,
        description=(
            "Return only entries about this exact tenant, project, account, or task control id."
        ),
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


def action_prefix_range(prefix: str | None) -> tuple[str, str] | None:
    """Turn "project." into the half-open range ["project.", "project/").

    A range keeps the predicate sargable, unlike a LIKE pattern, so an index on `action` can still
    be used when the planner chooses it.
    """
    if prefix is None:
        return None
    upper = prefix[:-1] + chr(ord(prefix[-1]) + 1)
    return prefix, upper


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
    Literal[
        "tenant",
        "project",
        "account",
        "unified_work_record",
        "unified_work_runtime_task",
        "unified_work_risky_action_approval",
    ]
    | None,
    Query(
        alias="resource_type",
        description=(
            "Return only tenant-, project-, account-, unified-work-record-, "
            "runtime-task-control-, or risky-action-approval-level entries."
        ),
    ),
]
