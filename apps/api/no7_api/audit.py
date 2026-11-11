"""Shared query parameters for the audit read endpoints."""

from typing import Annotated

from fastapi import Query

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
