"""Workspace-bound read facade for a future authenticated Trading Desk route.

The caller must resolve ``TradingWorkspaceBinding`` from an authenticated,
server-side principal. This facade performs no authorization itself and must not be
constructed from caller-supplied tenant or broker identifiers.
"""

from __future__ import annotations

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
    ) -> None:
        self.__client = client
        self.__binding = binding

    @staticmethod
    def _validate_observed_at(observed_at: int) -> None:
        if type(observed_at) is not int or observed_at <= 0:
            raise TradingReadError("trading_observation_time_invalid")

    def chart(
        self,
        *,
        observed_at: int,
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
        return build_bound_chart_view(
            snapshot,
            binding=self.__binding,
            observed_at=observed_at,
        )

    def ticker(self, *, observed_at: int, symbol: str = "XAUUSD") -> ScopedTickerView:
        self._validate_observed_at(observed_at)
        quote = self.__client.bound_ticker(
            expected_broker_id=self.__binding.broker_id,
            symbol=symbol,
        )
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

    def analysis(self, *, observed_at: int, symbol: str = "XAUUSD") -> ScopedAnalysisView:
        self._validate_observed_at(observed_at)
        payload = self.__client.bound_analysis(
            expected_broker_id=self.__binding.broker_id,
            symbol=symbol,
        )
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
