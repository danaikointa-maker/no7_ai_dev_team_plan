"""Offline virtual office contract tests; no workers, broker or network."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from no7_api.contracts import validate_trading_event
from no7_api.trading_chart_view import TradingWorkspaceBinding
from no7_api.trading_office import GOLD_AGENT_IDS, build_virtual_office
from no7_api.trading_readonly import TradingReadError

NOW = datetime(2026, 11, 17, 10, 0, tzinfo=timezone.utc)


def binding():
    return TradingWorkspaceBinding(
        tenant_id="test-tenant", project_id="test-project",
        trading_workspace_id="test-trading", broker_id="test-demo-broker"
    )


def event(*, seq=1, agent="gold_market_analyst", offset=0, **changes):
    result = {
        "event_id": str(uuid4()),
        "event_type": "trading.agent_task.state_changed",
        "schema_version": 1,
        "tenant_id": "test-tenant",
        "project_id": "test-project",
        "trading_workspace_id": "test-trading",
        "task_id": "research-task",
        "run_id": "run-one",
        "agent_id": agent,
        "seq": seq,
        "occurred_at": (NOW + timedelta(seconds=offset)).isoformat(),
        "status": "analyzing",
        "symbol": "XAUUSD",
        "timeframe": "M15",
        "source_snapshot_id": "synthetic-only",
        "detail": "Offline test; not real market analysis",
    }
    result.update(changes)
    return result


def test_valid_persisted_event_creates_an_agent_card():
    value = event()
    validate_trading_event(value, "task-state-v1")
    result = build_virtual_office([value], binding=binding(), observed_at=NOW)
    card = next(x for x in result.agents if x.agent_id == value["agent_id"])
    assert card.status == "analyzing"
    assert card.freshness == "recent"
    assert card.source_snapshot_id == "synthetic-only"
    assert result.trading_enabled is False
    assert result.tenant_id == "test-tenant"


def test_missing_events_are_offline_not_fabricated():
    view = build_virtual_office([], binding=binding(), observed_at=NOW)
    assert len(view.agents) == len(GOLD_AGENT_IDS)
    assert all(item.status == "offline" for item in view.agents)
    assert all(item.freshness == "no_events" for item in view.agents)
    assert all(item.run_id is None for item in view.agents)


def test_latest_timestamp_wins_for_agent():
    first = event(seq=0, offset=-60)
    second = event(seq=1, offset=-10, status="review_required")
    view = build_virtual_office([second, first], binding=binding(), observed_at=NOW)
    card = view.agents[0]
    assert card.status == "review_required"
    assert card.run_id == "run-one"


def test_exact_duplicate_is_idempotent():
    record = event()
    view = build_virtual_office([record, record.copy()], binding=binding(), observed_at=NOW)
    assert view.agents[0].status == "analyzing"


def test_conflicting_duplicate_id_is_refused():
    record = event()
    conflict = {**record, "status": "failed"}
    with pytest.raises(TradingReadError, match="trading_event_conflict"):
        build_virtual_office([record, conflict], binding=binding(), observed_at=NOW)


def test_cross_tenant_event_is_refused():
    rogue = event(tenant_id="other-tenant")
    with pytest.raises(TradingReadError, match="trading_scope_mismatch"):
        build_virtual_office([rogue], binding=binding(), observed_at=NOW)


def test_future_event_is_refused():
    with pytest.raises(TradingReadError, match="trading_event_from_future"):
        build_virtual_office([event(offset=1)], binding=binding(), observed_at=NOW)


def test_bad_sequence_cannot_fake_progress():
    first = event(seq=0, offset=-10)
    same = event(seq=0, offset=-5)
    with pytest.raises(TradingReadError, match="trading_event_sequence_invalid"):
        build_virtual_office([first, same], binding=binding(), observed_at=NOW)


def test_old_event_remains_visible_but_marked_stale():
    view = build_virtual_office(
        [event(offset=-3600)], binding=binding(), observed_at=NOW, stale_after_seconds=900
    )
    assert view.agents[0].freshness == "stale"
    assert view.agents[0].status == "analyzing"


def test_disallowed_fields_are_rejected_without_execution():
    evil = event(order={"side": "BUY", "volume": 1.0})
    with pytest.raises(TradingReadError, match="trading_event_invalid"):
        build_virtual_office([evil], binding=binding(), observed_at=NOW)
    assert not hasattr(build_virtual_office, "submit_order")


def test_naive_time_or_invalid_agent_is_rejected():
    invalid_time = event(occurred_at="2026-11-17T10:00:00")
    with pytest.raises(TradingReadError, match="trading_event_time_invalid"):
        build_virtual_office([invalid_time], binding=binding(), observed_at=NOW)
    unknown_agent = event(agent="live_broker_executor")
    with pytest.raises(TradingReadError, match="trading_event_invalid"):
        build_virtual_office([unknown_agent], binding=binding(), observed_at=NOW)
