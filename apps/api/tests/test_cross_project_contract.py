from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_cross_project_event
from no7_api.cross_project import (
    CrossProjectEnvelope,
    _validate_payload,
    expected_signature,
    receiver_state,
    verify_signature,
)
from no7_api.settings import Settings


def envelope(event_type: str = "kanbo.task.created") -> dict:
    task_id = "tsk_abc123"
    payload = {
        "task": {
            "key": "KAN-1",
            "column": "backlog",
            "priority": None,
            "points": 2,
            "assignee_ids": ["usr_member"],
        }
    }
    if event_type == "kanbo.project.created":
        task_id = None
        payload = {"projection_scope": "work_state"}
    if event_type == "kanbo.project.mapped":
        task_id = None
        payload = {"no7_tenant_id": str(uuid4()), "no7_project_id": str(uuid4())}
    if event_type == "kanbo.local_source.plan_approved":
        task_id = None
        payload = {"plan_id": "lsp_abc123", "task_count": 2, "projection_scope": "work_state"}
    return {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "schema_version": "1.0",
        "producer": "kanbo",
        "platform_workspace_id": "wsp_abc123",
        "platform_project_id": "prj_abc123",
        "platform_task_id": task_id,
        "run_id": None,
        "agent_id": None,
        "correlation_id": str(uuid4()),
        "sequence": None,
        "occurred_at": "2026-12-02T00:00:00Z",
        "recorded_at": "2026-12-02T00:00:00Z",
        "payload": payload,
    }


def test_valid_event_has_a_separate_cross_project_contract() -> None:
    raw = envelope()
    validate_cross_project_event(raw)
    parsed = CrossProjectEnvelope.model_validate(raw)
    assert _validate_payload(parsed)["task"]["key"] == "KAN-1"


def test_worker_event_contract_is_not_replaced() -> None:
    worker_event = {
        "event_id": "evt-1",
        "event_type": "task_started",
        "project_id": "project-1",
        "task_id": "task-1",
        "run_id": "run-1",
        "agent_id": "agent-1",
        "timestamp": "2026-12-02T00:00:00Z",
        "payload": {},
    }
    # The cross-boundary contract has different required fields and therefore
    # rejects the internal worker schema rather than silently accepting it.
    with pytest.raises(ValidationError):
        validate_cross_project_event(worker_event)


def test_payload_registry_rejects_free_text_secrets_and_source_paths() -> None:
    raw = envelope()
    raw["payload"]["task"]["title"] = "C:\\private\\source SUPER_SECRET"
    parsed = CrossProjectEnvelope.model_validate(raw)
    with pytest.raises(HTTPException) as error:
        _validate_payload(parsed)
    assert error.value.status_code == 422


def test_event_shape_rejects_source_paths_in_platform_identifiers() -> None:
    raw = envelope()
    raw["platform_project_id"] = "C:/private/source"
    with pytest.raises(ValidationError):
        validate_cross_project_event(raw)


def test_hmac_covers_timestamp_and_exact_raw_body() -> None:
    secret = "test-only-secret-with-at-least-thirty-two-characters"
    timestamp = "2026-12-02T00:00:00.000Z"
    body = b'{"event_id":"example"}'
    signature = expected_signature(secret, timestamp, body)
    assert verify_signature(secret, timestamp, body, signature)
    assert not verify_signature(secret, timestamp, body + b" ", signature)
    assert not verify_signature(secret, "2026-12-02T00:00:01.000Z", body, signature)


def test_receiver_defaults_to_disabled_and_needs_a_long_secret() -> None:
    assert receiver_state(Settings()) == "disabled"
    assert receiver_state(Settings(cross_project_events_enabled=True)) == "misconfigured"
    assert (
        receiver_state(
            Settings(
                cross_project_events_enabled=True,
                cross_project_kanbo_hmac_secret="test-only-secret-with-at-least-thirty-two-characters",
            )
        )
        == "configured"
    )
