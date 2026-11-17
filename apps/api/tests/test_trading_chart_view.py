"""Offline, source-backed chart normalization tests; no VM or Trading Pro calls."""

from __future__ import annotations

import pytest
from no7_api.trading_chart_view import (
    TradingWorkspaceBinding,
    build_chart_view,
)
from no7_api.trading_readonly import CandleSnapshot, Tick, TradingReadError

NOW = 1_700_000_900
BAR = {"t": NOW - 300, "o": 2450.0, "h": 2455.0, "l": 2447.0, "c": 2452.5, "v": 12.0}
TICK = {"t": NOW - 1, "bid": 2452.0, "ask": 2452.2, "spread_points": 20.0, "last": 2452.1}


def binding():
    return TradingWorkspaceBinding(
        tenant_id="tenant-a",
        project_id="project-a",
        trading_workspace_id="trading-workspace-a",
        broker_id="demo-broker",
    )


def snapshot(*bars, timeframe="M5"):
    return CandleSnapshot.model_validate(
        {
            "symbol": "XAUUSD",
            "timeframe": timeframe,
            "ticker": TICK,
            "candles": list(bars) or [BAR],
        }
    )


def test_normalized_bar_uses_real_trading_pro_short_keys():
    view = build_chart_view(snapshot(BAR), binding=binding(), observed_at=NOW)
    assert view.bars[0].low == 2447.0
    assert view.bars[0].close == 2452.5
    assert view.source == "ai-trading-pro"
    assert view.trading_enabled is False
    assert view.freshness == "recent"


def test_scope_is_explicit_not_taken_from_upstream_ticker():
    payload = snapshot(BAR)
    payload.ticker = Tick.model_validate(
        {**payload.ticker.model_dump(), "tenant_id": "other-tenant"}
    )
    view = build_chart_view(payload, binding=binding(), observed_at=NOW)
    assert view.tenant_id == "tenant-a"
    assert view.project_id == "project-a"
    assert view.trading_workspace_id == "trading-workspace-a"
    assert view.broker_id == "demo-broker"
    assert "ticker" not in view.model_dump()


def test_stale_data_is_flagged_not_hidden():
    old = {**BAR, "t": NOW - 2000}
    view = build_chart_view(snapshot(old), binding=binding(), observed_at=NOW)
    assert view.freshness == "stale"
    assert view.warnings == ["market_data_stale"]


def test_longer_timeframe_does_not_falsely_mark_open_bar_stale():
    view = build_chart_view(snapshot(BAR, timeframe="H1"), binding=binding(), observed_at=NOW)
    assert view.freshness == "recent"


def test_exact_staleness_boundary():
    bar = {**BAR, "t": NOW - 420}
    view = build_chart_view(snapshot(bar), binding=binding(), observed_at=NOW)
    assert view.freshness == "recent"


def test_duplicate_or_out_of_order_bars_are_refused():
    other = {**BAR, "t": BAR["t"] - 300}
    for bars in ((BAR, BAR), (BAR, other)):
        with pytest.raises(TradingReadError, match="trading_candle_order_invalid"):
            build_chart_view(snapshot(*bars), binding=binding(), observed_at=NOW)


def test_future_bar_is_refused():
    future = {**BAR, "t": NOW + 61}
    with pytest.raises(TradingReadError, match="trading_future_candle_invalid"):
        build_chart_view(snapshot(future), binding=binding(), observed_at=NOW)


def test_invalid_price_is_refused():
    malformed = {**BAR, "h": 2400.0}
    with pytest.raises(TradingReadError, match="trading_candle_invalid"):
        build_chart_view(snapshot(malformed), binding=binding(), observed_at=NOW)


def test_missing_scope_fails_closed():
    with pytest.raises(TradingReadError, match="trading_scope_missing"):
        TradingWorkspaceBinding(
            tenant_id="",
            project_id="p",
            trading_workspace_id="w",
            broker_id="b",
        )


@pytest.mark.parametrize("observed,stale_after", [(0, 120), (NOW, 0), (True, 120)])
def test_invalid_freshness_settings_fail_closed(observed, stale_after):
    with pytest.raises(TradingReadError):
        build_chart_view(
            snapshot(BAR),
            binding=binding(),
            observed_at=observed,
            stale_after_seconds=stale_after,
        )


def test_unknown_timeframe_is_refused():
    with pytest.raises(TradingReadError, match="trading_timeframe_invalid"):
        build_chart_view(snapshot(BAR, timeframe="W1"), binding=binding(), observed_at=NOW)
