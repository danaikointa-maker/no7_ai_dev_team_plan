"""Shared query parameters for the audit read endpoints."""

from typing import Annotated

from fastapi import Query

# Audit actions look like "tenant.member_added" / "project.status_changed".
AUDIT_ACTION_PATTERN = r"^[a-z][a-z0-9_]*\.[a-z0-9_]+$"

AuditActionFilter = Annotated[
    str | None,
    Query(
        max_length=64,
        pattern=AUDIT_ACTION_PATTERN,
        description="Return only entries with this exact action, e.g. project.member_added.",
    ),
]
