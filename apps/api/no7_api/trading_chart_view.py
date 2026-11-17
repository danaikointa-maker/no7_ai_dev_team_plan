"""Pure, non-executing chart view model for the future Trading Desk.

No network calls, database access, service startup, MT5, or broker commands.
Consumers must provide an explicit authorized workspace binding.
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from no7_api.trading_readonly import CandleSnapshot, TradingReadError

# Only presentation: never an input to order or risk decisions.
TIMEFRAME_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
}


@dataclass(frozen=True)
class TradingWorkspaceBinding:
    """Identity is supplied by a future authenticated mapping layer; never inferred."""

    tenant_id: str
    project_id: str
    trading_workspace_id: str
    broker_id: str

    def __post_init__(self) -> None:
        fields = (self.tenant_id, self.project_id, self.trading_workspace_id, self.broker_id)
        if any(
            not isinstance(value, str)
            or not value.strip()
            or value != value.strip()
            or len(value) > 128
            or any(ord(char) < 32 or ord(char) == 127 for char in value)
            for value in fields
        ):
            raise TradingReadError("trading_scope_missing")


class ChartBar(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class ChartView(BaseModel):
    schema_version: int = 1
    source: str = "ai-trading-pro"
    tenant_id: str
    project_id: str
    trading_workspace_id: str
    broker_id: str
    symbol: str
    timeframe: str
    bars: list[ChartBar] = Field(min_length=1, max_length=2000)
    latest_bar_at: int
    observed_at: int
    freshness: str
    warnings: list[str] = Field(default_factory=list)
    trading_enabled: bool = False


def build_chart_view(
    snapshot: CandleSnapshot,
    *,
    binding: TradingWorkspaceBinding,
    observed_at: int,
    stale_after_seconds: int = 120,
) -> ChartView:
    """Produce a bounded, provenance-tagged chart; never invent missing candles.

    A bar can remain the last bar over closed markets, so the UI reports stale,
    rather than falsely claiming an active feed. A caller's timestamp is explicit
    to allow deterministic offline tests and auditable replay.
    """
    if type(observed_at) is not int or observed_at <= 0:
        raise TradingReadError("trading_observation_time_invalid")
    if type(stale_after_seconds) is not int or not 1 <= stale_after_seconds <= 3600:
        raise TradingReadError("trading_freshness_policy_invalid")
    if snapshot.timeframe not in TIMEFRAME_SECONDS:
        raise TradingReadError("trading_timeframe_invalid")
    if not snapshot.symbol or len(snapshot.symbol) > 32:
        raise TradingReadError("trading_symbol_invalid")
    if snapshot.broker_id is not None and snapshot.broker_id != binding.broker_id:
        raise TradingReadError("trading_broker_mismatch")

    bars: list[ChartBar] = []
    previous: int | None = None
    for candle in snapshot.candles:
        if not candle.valid_ohlc():
            raise TradingReadError("trading_candle_invalid")
        if previous is not None and candle.t <= previous:
            raise TradingReadError("trading_candle_order_invalid")
        if candle.t > observed_at + 60:
            raise TradingReadError("trading_future_candle_invalid")
        bars.append(
            ChartBar(
                time=candle.t,
                open=candle.o,
                high=candle.h,
                low=candle.low,
                close=candle.c,
                volume=candle.v,
            )
        )
        previous = candle.t

    # Latest *open* may be current for a whole timeframe, not just a few seconds.
    last = bars[-1].time
    stale = observed_at - last > TIMEFRAME_SECONDS[snapshot.timeframe] + stale_after_seconds
    warnings = ["market_data_stale"] if stale else []
    return ChartView(
        tenant_id=binding.tenant_id,
        project_id=binding.project_id,
        trading_workspace_id=binding.trading_workspace_id,
        broker_id=binding.broker_id,
        symbol=snapshot.symbol,
        timeframe=snapshot.timeframe,
        bars=bars,
        latest_bar_at=last,
        observed_at=observed_at,
        freshness="stale" if stale else "recent",
        warnings=warnings,
    )


def build_bound_chart_view(
    snapshot: CandleSnapshot,
    *,
    binding: TradingWorkspaceBinding,
    observed_at: int,
    stale_after_seconds: int = 120,
) -> ChartView:
    """Build a chart only when the upstream snapshot proves its broker binding.

    Use this for Trading Pro reads. ``build_chart_view`` remains available for
    offline legacy fixtures that intentionally omit broker provenance.
    """
    if snapshot.broker_id is None:
        raise TradingReadError("trading_broker_binding_missing")
    if snapshot.broker_id != binding.broker_id:
        raise TradingReadError("trading_broker_mismatch")
    return build_chart_view(
        snapshot,
        binding=binding,
        observed_at=observed_at,
        stale_after_seconds=stale_after_seconds,
    )
