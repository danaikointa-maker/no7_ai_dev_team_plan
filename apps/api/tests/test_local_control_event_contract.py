"""Contract separation and privacy bounds for the P4.1 local control ledger."""

from __future__ import annotations

from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import validate_local_control_event
from no7_api.local_control_events import LocalControlEventEnvelope


def envelope(
    event_type: str = "control.run.opened",
    *,
    sequence: int = 0,
) -> dict:
    payloads = {
        "control.run.opened": {"control_state": "registered_not_enqueued"},
        "control.review.recorded": {"review_state": "metadata_reviewed"},
        "control.approval.requested": {"approval_state": "pending"},
        "control.approval.resolved": {"approval_state": "approved"},
        "control.run.closed": {"closure_state": "closed_without_execution"},
    }
    return {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "schema_version": "1.0",
        "runtime_task_id": "urt_control-42",
        "run_id": "ucr_control-42",
        "sequence": sequence,
        "occurred_at": "2026-12-02T00:00:00Z",
        "correlation_id": str(uuid4()),
        "payload": payloads[event_type],
    }


def test_local_control_event_contract_accepts_only_fixed_metadata_payloads() -> None:
    raw = envelope()

    validate_local_control_event(raw)
    parsed = LocalControlEventEnvelope.model_validate(raw)

    assert parsed.event_type == "control.run.opened"
    assert parsed.payload == {"control_state": "registered_not_enqueued"}
    assert parsed.occurred_at.isoformat() == "2026-12-02T00:00:00+00:00"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda raw: raw.__setitem__("agent_id", "agent_should_not_exist"),
        lambda raw: raw["payload"].__setitem__("command", "run source tests"),
        lambda raw: raw.__setitem__("occurred_at", "2026-12-02T00:00:00"),
    ],
)
def test_local_control_event_contract_refuses_worker_source_and_unsafe_fields(mutate) -> None:
    raw = deepcopy(envelope())
    mutate(raw)

    with pytest.raises(ValidationError):
        validate_local_control_event(raw)


def test_local_control_event_contract_does_not_accept_worker_or_kanbo_envelopes() -> None:
    worker_event = {
        "event_id": str(uuid4()),
        "event_type": "worker.heartbeat",
        "schema_version": 1,
        "project_id": "project-1",
        "task_id": "task-1",
        "run_id": "run-1",
        "agent_id": "agent-1",
        "seq": 0,
        "occurred_at": "2026-12-02T00:00:00Z",
        "recorded_at": "2026-12-02T00:00:00Z",
        "correlation_id": str(uuid4()),
        "payload": {},
    }
    kanbo_event = {
        "event_id": str(uuid4()),
        "event_type": "kanbo.task.created",
        "schema_version": "1.0",
        "producer": "kanbo",
        "platform_workspace_id": "wsp_42",
        "platform_project_id": "prj_42",
        "platform_task_id": "tsk_42",
        "run_id": None,
        "agent_id": None,
        "correlation_id": str(uuid4()),
        "sequence": None,
        "occurred_at": "2026-12-02T00:00:00Z",
        "recorded_at": "2026-12-02T00:00:00Z",
        "payload": {},
    }

    with pytest.raises(ValidationError):
        validate_local_control_event(worker_event)
    with pytest.raises(ValidationError):
        validate_local_control_event(kanbo_event)
