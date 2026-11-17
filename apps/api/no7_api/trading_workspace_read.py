"""Workspace-bound read facade for a future authenticated Trading Desk route.

The caller must resolve ``TradingWorkspaceBinding`` from an authenticated,
server-side principal. This facade performs no authorization itself and must not be
constructed from caller-supplied tenant or broker identifiers.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StrictInt

from no7_api.trading_chart_view import (
    ChartView,
    TradingWorkspaceBinding,
    build_bound_chart_view,
)
from no7_api.trading_readonly import Tick, TradingReadError, TradingReadOnlyClient


class _ScopedView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tenant_id: str
    project_id: str
    trading_workspace_id: str
    broker_id: str
    observed_at: StrictInt = Field(gt=0)


class ScopedTickerView(_ScopedView):
    symbol: str
    tick: Tick
    stale: bool
    source: Literal["broker", "persisted"]


class ScopedAnalysisView(_ScopedView):
    symbol: str
    timeframe: str
    snapshot: dict[str, Any]
    structure_bias: str = Field(min_length=1, max_length=64)
    bias_confidence: FiniteFloat | None = Field(default=None, ge=0, le=1)
    alignment: FiniteFloat | None = Field(default=None, ge=0, le=1)
    alignment_notes: list[str] = Field(default_factory=list, max_length=64)
    supports: list[dict[str, Any]] = Field(max_length=512)
    resistances: list[dict[str, Any]] = Field(max_length=512)


class TradingWorkspaceReadOnlyService:
    """Expose only broker-bound, read-only Trading Pro views for one workspace."""

    def __init__(
        self,
        client: TradingReadOnlyClient,
        *,
        binding: TradingWorkspaceBinding,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.__client = client
        self.__binding = binding
        self.__clock = clock if clock is not None else time.time

    def _observed_at(self) -> int:
        now = self.__clock()
        if (
            isinstance(now, bool)
            or not isinstance(now, (int, float))
            or not math.isfinite(now)
            or now <= 0
        ):
            raise TradingReadError("trading_observation_time_invalid")
        observed_at = int(now)
        if observed_at <= 0:
            raise TradingReadError("trading_observation_time_invalid")
        return observed_at

    def chart(
        self,
        *,
        symbol: str = "XAUUSD",
        timeframe: str = "M5",
        limit: int = 400,
    ) -> ChartView:
        self._validate_observed_at(observed_at)
        snapshot = self.__client.market_snapshot(
            expected_broker_id=self.__binding.broker_id,
            symbol=symbol,
            timeframe=timeframe,
            limit=limit,
        )
        observed_at = self._observed_at()
        return build_bound_chart_view(
            snapshot,
            binding=self.__binding,
            observed_at=observed_at,
        )

    def ticker(self, *, symbol: str = "XAUUSD") -> ScopedTickerView:
        quote = self.__client.bound_ticker(
            expected_broker_id=self.__binding.broker_id,
            symbol=symbol,
        )
        observed_at = self._observed_at()
        if quote.source not in {"broker", "persisted"}:
            raise TradingReadError("trading_contract_mismatch")
        if quote.tick.t > observed_at + 60:
            raise TradingReadError("trading_future_quote_invalid")
        return ScopedTickerView(
            tenant_id=self.__binding.tenant_id,
            project_id=self.__binding.project_id,
            trading_workspace_id=self.__binding.trading_workspace_id,
            broker_id=self.__binding.broker_id,
            observed_at=observed_at,
            symbol=symbol,
            tick=quote.tick,
            stale=quote.stale,
            source=quote.source,
        )

    def analysis(self, *, symbol: str = "XAUUSD") -> ScopedAnalysisView:
        payload = self.__client.bound_analysis(
            expected_broker_id=self.__binding.broker_id,
            symbol=symbol,
        )
        observed_at = self._observed_at()
        snapshot = payload["snapshot"]
        server_time = snapshot.get("server_time")
        if type(server_time) is not int or server_time <= 0:
            raise TradingReadError("trading_contract_mismatch")
        if server_time > observed_at + 60:
            raise TradingReadError("trading_future_analysis_invalid")
        return ScopedAnalysisView(
            tenant_id=self.__binding.tenant_id,
            project_id=self.__binding.project_id,
            trading_workspace_id=self.__binding.trading_workspace_id,
            broker_id=self.__binding.broker_id,
            observed_at=observed_at,
            symbol=symbol,
            timeframe=snapshot["timeframe"],
            snapshot=snapshot,
            structure_bias=payload["structure_bias"],
            bias_confidence=payload.get("bias_confidence"),
            alignment=payload.get("alignment"),
            alignment_notes=payload.get("alignment_notes") or [],
            supports=payload["supports"],
            resistances=payload["resistances"],
        )
