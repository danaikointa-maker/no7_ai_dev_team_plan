"""Redaction for audit details.

Audit rows are readable through the API, so a careless caller must not be able to persist
tokens, passwords or oversized payloads into them. ``sanitize_audit_details`` drops sensitive
keys, bounds string/list depth and caps the serialized size before the row is written.
"""

import json
import re
from typing import Any

from no7_api.request_context import current_request_id

SENSITIVE_KEY_PATTERN = re.compile(
    r"token|secret|password|passwd|authorization|api[-_]?key|credential|cookie|session|bearer",
    re.IGNORECASE,
)
# Dropping sensitive keys is not enough: a token pasted into an innocuous field ("note",
# "reason", a name) would still be persisted and served back by the audit readout. These match the
# shapes a leaked credential takes inside a value, and leave ordinary prose alone.
SENSITIVE_VALUE_PATTERNS = (
    # `Authorization: Bearer abc...` copied into a detail string
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"), "[redacted:bearer]"),
    # a JWT (header.payload.signature, base64url) anywhere in the value
    (
        re.compile(r"eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{4,}"),
        "[redacted:jwt]",
    ),
    # provider-style keys that are safe to recognise by prefix
    (re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{8,}"), "[redacted:key]"),
)
MAX_DETAIL_STRING = 200
MAX_DETAIL_ITEMS = 50
MAX_DETAIL_DEPTH = 3
MAX_DETAIL_BYTES = 4096
# The correlation id is bounded by the request-id pattern, so a preserved copy stays small.
MAX_REQUEST_ID_DETAIL = 64


def _redact_secret_values(value: str) -> str:
    """Replace credential-shaped substrings inside a value before any truncation happens."""
    for pattern, replacement in SENSITIVE_VALUE_PATTERNS:
        value = pattern.sub(replacement, value)
    return value


def _sanitize(value: Any, depth: int) -> Any:
    if depth > MAX_DETAIL_DEPTH:
        return "[truncated:depth]"
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, nested in value.items():
            if SENSITIVE_KEY_PATTERN.search(str(key)):
                continue
            cleaned[str(key)] = _sanitize(nested, depth + 1)
        return cleaned
    if isinstance(value, (list, tuple)):
        items = [_sanitize(item, depth + 1) for item in value[:MAX_DETAIL_ITEMS]]
        if len(value) > MAX_DETAIL_ITEMS:
            items.append("[truncated:items]")
        return items
    if isinstance(value, str):
        redacted = _redact_secret_values(value)
        if len(redacted) > MAX_DETAIL_STRING:
            return redacted[:MAX_DETAIL_STRING] + "[truncated]"
        return redacted
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    return f"[redacted:{type(value).__name__}]"


def sanitize_audit_details(details: dict[str, Any] | None) -> dict[str, Any]:
    """Return details that are safe to persist and expose through the audit readout."""
    cleaned = _sanitize(details or {}, 0)
    if not isinstance(cleaned, dict):
        return {"value": cleaned}
    encoded = json.dumps(cleaned, default=str)
    if len(encoded.encode("utf-8")) > MAX_DETAIL_BYTES:
        # Dropping everything but the key names would also drop the correlation id, which is how an
        # operator joins a row back to its access-log line and how `?request_id=` finds it.
        fallback: dict[str, Any] = {"truncated": True, "keys": sorted(cleaned)}
        request_id = cleaned.get("request_id")
        if isinstance(request_id, str) and request_id:
            fallback["request_id"] = request_id[:MAX_REQUEST_ID_DETAIL]
        return fallback
    return cleaned


def attach_request_id(details: dict[str, Any]) -> dict[str, Any]:
    """Tag audit details with the correlation id of the request that caused the change."""
    request_id = current_request_id()
    if request_id is None:
        return details
    return {**details, "request_id": request_id}
