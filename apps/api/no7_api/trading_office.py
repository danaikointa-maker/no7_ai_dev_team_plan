"""Read-only projection of persisted Gold Trading task events for the Virtual Office."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from no7_api.contracts import validate_trading_event
from no7_api.trading_chart_view import TradingWorkspaceBinding
from no7_api.trading_readonly import TradingReadError

GOLD_AGENT_IDS = (
    "gold_market_analyst",
    "gold_technical_analyst",
    "gold_quant_reviewer",
    "gold_strategy_reviewer",
    "gold_risk_observer",
    "gold_team_lead",
)

TaskEventDetail = Literal[
    "Task queued",
    "Analysis is in progress",
    "Review is required",
    "Analysis completed",
    "Analysis failed",
    "Analysis cancelled",
    "Source snapshot unavailable",
    "Source snapshot invalid",
    "Upstream provider unavailable",
    "Research budget exhausted",
]

TASK_STATUS_TRANSITIONS = {
    "queued": frozenset({"analyzing", "failed", "cancelled"}),
    "analyzing": frozenset({"review_required", "completed", "failed", "cancelled"}),
    "review_required": frozenset({"completed", "failed", "cancelled"}),
    "completed": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
}
TASK_STATUS_DETAILS = {
    "queued": frozenset({None, "Task queued"}),
    "analyzing": frozenset({None, "Analysis is in progress"}),
    "review_required": frozenset({None, "Review is required"}),
    "completed": frozenset({None, "Analysis completed"}),
    "failed": frozenset(
        {
            None,
            "Analysis failed",
            "Source snapshot unavailable",
            "Source snapshot invalid",
            "Upstream provider unavailable",
            "Research budget exhausted",
        }
    ),
    "cancelled": frozenset({None, "Analysis cancelled"}),
}


class _TaskEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    event_type: Literal["trading.agent_task.state_changed"]
    schema_version: Literal[1]
    tenant_id: str
    project_id: str
    trading_workspace_id: str
    task_id: str
    run_id: str
    agent_id: str
    seq: int
    occurred_at: str
    status: Literal["queued", "analyzing", "review_required", "completed", "failed", "cancelled"]
    symbol: str | None = None
    timeframe: str | None = None
    source_snapshot_id: str | None = None
    detail: TaskEventDetail | None = None


class OfficeAgentCard(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str
    status: Literal[
        "queued", "analyzing", "review_required", "completed", "failed", "cancelled", "offline"
    ]
    freshness: Literal["recent", "stale", "no_events"]
    task_id: str | None = None
    run_id: str | None = None
    updated_at: str | None = None
    symbol: str | None = None
    timeframe: str | None = None
    source_snapshot_id: str | None = None
    detail: TaskEventDetail | None = None


class VirtualOfficeSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    tenant_id: str
    project_id: str
    trading_workspace_id: str
    observed_at: str
    agents: list[OfficeAgentCard]
    trading_enabled: Literal[False] = False


def _event_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise TradingReadError("trading_event_time_invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise TradingReadError("trading_event_time_invalid")
    return parsed


def build_virtual_office(
    events: list[dict[str, Any]],
    *,
    binding: TradingWorkspaceBinding,
    observed_at: datetime,
    stale_after_seconds: int = 900,
) -> VirtualOfficeSnapshot:
    """Fold validated state events into one current card per Gold agent.

    This function is pure: callers supply already persisted events and the
    authorized workspace binding. It performs no I/O and exposes no trade action.
    """
    if not isinstance(observed_at, datetime):
        raise TradingReadError("trading_observation_time_invalid")
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        raise TradingReadError("trading_observation_time_invalid")
    if type(stale_after_seconds) is not int or not 1 <= stale_after_seconds <= 86400:
        raise TradingReadError("trading_freshness_policy_invalid")
    if not isinstance(events, list) or len(events) > 10000:
        raise TradingReadError("trading_event_batch_invalid")

    latest: dict[str, tuple[datetime, _TaskEvent]] = {}
    seen: dict[str, dict[str, Any]] = {}
    run_identity: dict[str, tuple[str, str, str, str, str]] = {}
    run_sequence: dict[str, list[tuple[int, datetime, str]]] = {}
    for raw_event in events:
        try:
            validate_trading_event(raw_event, "task-state-v1")
            event = _TaskEvent.model_validate(raw_event)
        except Exception as exc:
            raise TradingReadError("trading_event_invalid") from exc
        if event.detail not in TASK_STATUS_DETAILS[event.status]:
            raise TradingReadError("trading_event_detail_mismatch")
        if (
            event.tenant_id != binding.tenant_id
            or event.project_id != binding.project_id
            or event.trading_workspace_id != binding.trading_workspace_id
        ):
            raise TradingReadError("trading_scope_mismatch")
        previous_event = seen.get(event.event_id)
        if previous_event is not None:
            if previous_event != raw_event:
                raise TradingReadError("trading_event_conflict")
            continue
        seen[event.event_id] = raw_event
        occurred = _event_time(event.occurred_at)
        if occurred > observed_at:
            raise TradingReadError("trading_event_from_future")
        identity = (
            event.tenant_id,
            event.project_id,
            event.trading_workspace_id,
            event.task_id,
            event.agent_id,
        )
        previous_identity = run_identity.setdefault(event.run_id, identity)
        if previous_identity != identity:
            raise TradingReadError("trading_run_identity_conflict")
        run_sequence.setdefault(event.run_id, []).append((event.seq, occurred, event.status))
        current = latest.get(event.agent_id)
        candidate_key = (occurred, event.seq, event.event_id)
        if current is None or candidate_key > (current[0], current[1].seq, current[1].event_id):
            latest[event.agent_id] = (occurred, event)

    for sequence in run_sequence.values():
        ordered = sorted(sequence, key=lambda item: item[0])
        invalid = any(
            left[0] == right[0] or left[1] > right[1]
            for left, right in zip(ordered, ordered[1:], strict=False)
        )
        if invalid:
            raise TradingReadError("trading_event_sequence_invalid")
        if any(
            right[2] not in TASK_STATUS_TRANSITIONS[left[2]]
            for left, right in zip(ordered, ordered[1:], strict=False)
        ):
            raise TradingReadError("trading_event_transition_invalid")

    cards: list[OfficeAgentCard] = []
    for agent_id in GOLD_AGENT_IDS:
        current = latest.get(agent_id)
        if current is None:
            cards.append(
                OfficeAgentCard(agent_id=agent_id, status="offline", freshness="no_events")
            )
            continue
        occurred, event = current
        freshness = (
            "stale" if (observed_at - occurred).total_seconds() > stale_after_seconds else "recent"
        )
        cards.append(
            OfficeAgentCard(
                agent_id=agent_id,
                status=event.status,
                freshness=freshness,
                task_id=event.task_id,
                run_id=event.run_id,
                updated_at=event.occurred_at,
                symbol=event.symbol,
                timeframe=event.timeframe,
                source_snapshot_id=event.source_snapshot_id,
                detail=event.detail,
            )
        )
    return VirtualOfficeSnapshot(
        tenant_id=binding.tenant_id,
        project_id=binding.project_id,
        trading_workspace_id=binding.trading_workspace_id,
        observed_at=observed_at.isoformat(),
        agents=cards,
    )
