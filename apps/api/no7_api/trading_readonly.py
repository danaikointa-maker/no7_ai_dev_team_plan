"""Opt-in, read-only Trading Pro API client.

This module is intentionally not mounted as an API route or started in lifespan.
It must never gain an arbitrary URL/path forwarding method or mutating HTTP verb.
"""

from __future__ import annotations

import ipaddress
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    field_validator,
    model_validator,
)

MAX_RESPONSE_BYTES = 1_048_576
SYMBOL_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")
BEARER_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9._~+/-]+=*$")
TRADING_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
TIMEFRAMES = frozenset({"M1", "M5", "M15", "M30", "H1", "H4", "D1"})
PUBLIC_HEALTH = "/api/system/health"
READ_ROUTES = frozenset(
    {
        PUBLIC_HEALTH,
        "/api/market/symbols",
        "/api/market/candles",
        "/api/market/ticker",
        "/api/analysis/{symbol}",
    }
)
ANALYSIS_RESPONSE_FIELDS = (
    "snapshot",
    "structure_bias",
    "bias_confidence",
    "alignment",
    "alignment_notes",
    "supports",
    "resistances",
)
ANALYSIS_SNAPSHOT_FIELDS = frozenset(
    {
        "symbol",
        "timeframe",
        "broker_id",
        "price",
        "server_time",
        "spec",
        "trend",
        "structure",
        "swings",
        "sr_flips",
        "fibonacci_band",
        "stochastic",
        "zones",
        "supports",
        "resistances",
        "regime",
        "indicators",
        "pivots",
        "session_high",
        "session_low",
        "news_lockout",
        "data_quality",
    }
)


class TradingReadError(Exception):
    """Stable, non-sensitive refusal for a read-only integration."""


class Candle(BaseModel):
    model_config = ConfigDict(extra="allow")

    t: StrictInt
    o: FiniteFloat
    h: FiniteFloat
    low: FiniteFloat = Field(alias="l")
    c: FiniteFloat
    v: FiniteFloat

    @field_validator("o", "h", "low", "c", "v", mode="before")
    @classmethod
    def reject_boolean_prices(cls, value: Any) -> Any:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("candle values must be JSON numbers")
        return value

    def valid_ohlc(self) -> bool:
        return (
            all(math.isfinite(value) for value in (self.o, self.h, self.low, self.c, self.v))
            and self.low <= min(self.o, self.c) <= max(self.o, self.c) <= self.h
            and self.v >= 0
        )


class Tick(BaseModel):
    # Tick is nested in the scoped Trading Desk response. Reject unexpected
    # upstream fields instead of allowing them to flow through serialization.
    model_config = ConfigDict(extra="forbid")

    t: FiniteFloat
    bid: FiniteFloat
    ask: FiniteFloat
    spread_points: FiniteFloat
    last: FiniteFloat

    @field_validator("t", "bid", "ask", "spread_points", "last", mode="before")
    @classmethod
    def reject_boolean_quotes(cls, value: Any) -> Any:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("quote values must be JSON numbers")
        return value

    def valid_quote(self) -> bool:
        values = (self.t, self.bid, self.ask, self.spread_points, self.last)
        return all(math.isfinite(value) for value in values) and (
            self.t > 0 and self.bid > 0 and self.ask >= self.bid and self.spread_points >= 0
        )


class CandleSymbolSpec(BaseModel):
    """Core contract fields included by Trading Pro's /api/market/candles route."""

    model_config = ConfigDict(extra="allow")

    symbol: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,32}$")
    digits: StrictInt = Field(ge=0, le=12)
    point: FiniteFloat = Field(gt=0)
    tick_size: FiniteFloat = Field(gt=0)
    contract_size: FiniteFloat = Field(gt=0)
    min_lot: FiniteFloat = Field(gt=0)
    max_lot: FiniteFloat = Field(gt=0)
    lot_step: FiniteFloat = Field(gt=0)
    spread_typical_points: FiniteFloat = Field(ge=0)

    @model_validator(mode="after")
    def validate_lot_limits(self) -> CandleSymbolSpec:
        if self.min_lot > self.max_lot or self.lot_step > self.max_lot:
            raise ValueError("symbol lot limits are inconsistent")
        return self


class CandleSnapshot(BaseModel):
    model_config = ConfigDict(extra="allow")

    symbol: str
    timeframe: str
    broker_id: str | None = Field(default=None, pattern=TRADING_IDENTIFIER_PATTERN.pattern)
    candles: list[Candle] = Field(min_length=1, max_length=2000)
    ticker: Tick
    spec: CandleSymbolSpec | None = None


class TickerSnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tick: Tick
    stale: StrictBool
    source: str


class AnalysisZoneEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family: StrictStr = Field(min_length=1, max_length=64)
    label: StrictStr = Field(max_length=128)
    weight: FiniteFloat = Field(ge=0, le=1)
    detail: StrictStr = Field(max_length=512)

    @field_validator("weight", mode="before")
    @classmethod
    def reject_boolean_weight(cls, value: Any) -> Any:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("zone evidence weight must be a JSON number")
        return value


class AnalysisZone(BaseModel):
    """Bounded allowlist for support/resistance records forwarded to the UI."""

    model_config = ConfigDict(extra="forbid")

    id: StrictStr = Field(min_length=1, max_length=128)
    kind: Literal["support", "resistance"]
    low: FiniteFloat
    high: FiniteFloat
    mid: FiniteFloat
    strength: FiniteFloat = Field(ge=0, le=1)
    quality: Literal["high", "medium", "low"]
    status: Literal["confirmed", "candidate"]
    families: list[StrictStr] = Field(max_length=64)
    evidence: list[AnalysisZoneEvidence] = Field(max_length=128)
    touches: StrictInt = Field(ge=0)
    distance_points: FiniteFloat = Field(ge=0)
    distance_atr: FiniteFloat = Field(ge=0)
    created_t: StrictInt = Field(ge=0)
    last_tested_t: StrictInt | None = Field(default=None, ge=0)
    note: StrictStr = Field(max_length=512)

    @field_validator(
        "low", "high", "mid", "strength", "distance_points", "distance_atr", mode="before"
    )
    @classmethod
    def reject_boolean_zone_values(cls, value: Any) -> Any:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("zone values must be JSON numbers")
        return value

    @model_validator(mode="after")
    def validate_price_range(self) -> AnalysisZone:
        if self.low > self.mid or self.mid > self.high:
            raise ValueError("zone price range is inconsistent")
        return self


def _validated_analysis_zones(value: Any) -> list[AnalysisZone]:
    if not isinstance(value, list) or len(value) > 512:
        raise TradingReadError("trading_contract_mismatch")
    try:
        return [AnalysisZone.model_validate(item) for item in value]
    except ValidationError as exc:
        raise TradingReadError("trading_contract_mismatch") from exc


def _validated_analysis_spec(value: Any, *, symbol: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TradingReadError("trading_contract_mismatch")
    if not isinstance(value.get("symbol"), str):
        raise TradingReadError("trading_contract_mismatch")
    fields = CandleSymbolSpec.model_fields
    selected = {key: value[key] for key in fields if key in value}
    for key in fields.keys() - {"symbol", "digits"}:
        if key in selected and (
            isinstance(selected[key], bool) or not isinstance(selected[key], (int, float))
        ):
            raise TradingReadError("trading_contract_mismatch")
    try:
        spec = CandleSymbolSpec.model_validate(selected)
    except ValidationError as exc:
        raise TradingReadError("trading_contract_mismatch") from exc
    if spec.symbol != symbol:
        raise TradingReadError("trading_contract_mismatch")
    result = spec.model_dump()
    description = value.get("description")
    if description is not None:
        if not isinstance(description, str) or len(description) > 256:
            raise TradingReadError("trading_contract_mismatch")
        result["description"] = description
    return result


def _safe_news_event(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise TradingReadError("trading_contract_mismatch")
    timestamp = value.get("t")
    currency = value.get("currency")
    impact = value.get("impact")
    if (
        isinstance(timestamp, bool)
        or not isinstance(timestamp, int)
        or timestamp <= 0
        or not isinstance(currency, str)
        or not re.fullmatch(r"[A-Z]{3,8}", currency)
        or not isinstance(impact, str)
        or impact not in {"high", "medium", "low"}
    ):
        raise TradingReadError("trading_contract_mismatch")
    return {"t": timestamp, "currency": currency, "impact": impact}


def _safe_news_lockout(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or type(value.get("active")) is not bool:
        raise TradingReadError("trading_contract_mismatch")
    if value["active"] and "event" not in value:
        raise TradingReadError("trading_contract_mismatch")
    result: dict[str, Any] = {
        "active": value["active"],
        "reason_code": "high_impact_news" if value["active"] else "none",
    }
    for key in ("event", "next_event"):
        if key in value:
            result[key] = _safe_news_event(value[key])
    minutes = value.get("minutes_to_event")
    if minutes is not None:
        if (
            isinstance(minutes, bool)
            or not isinstance(minutes, (int, float))
            or not math.isfinite(minutes)
        ):
            raise TradingReadError("trading_contract_mismatch")
        result["minutes_to_event"] = minutes
    window = value.get("window")
    if window is not None:
        if (
            not isinstance(window, list)
            or len(window) != 2
            or any(type(timestamp) is not int or timestamp <= 0 for timestamp in window)
            or window[0] > window[1]
        ):
            raise TradingReadError("trading_contract_mismatch")
        result["window"] = window
    return result


def _safe_data_quality(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or type(value.get("ok")) is not bool:
        raise TradingReadError("trading_contract_mismatch")
    health = value.get("health")
    if not isinstance(health, str) or health not in {
        "connected", "degraded", "disconnected", "stale"
    }:
        raise TradingReadError("trading_contract_mismatch")
    if value["ok"] and health not in {"connected", "degraded"}:
        raise TradingReadError("trading_contract_mismatch")
    result: dict[str, Any] = {"ok": value["ok"], "health": health}
    for key in ("staleness_seconds", "spread_points"):
        number = value.get(key)
        if number is not None:
            if (
                isinstance(number, bool)
                or not isinstance(number, (int, float))
                or not math.isfinite(number)
            ):
                raise TradingReadError("trading_contract_mismatch")
            if number < 0:
                raise TradingReadError("trading_contract_mismatch")
            result[key] = number
    gaps = value.get("gaps_last_10")
    if gaps is not None:
        if type(gaps) is not int or gaps < 0:
            raise TradingReadError("trading_contract_mismatch")
        result["gaps_last_10"] = gaps
    feed = value.get("feed")
    if feed is not None:
        if not isinstance(feed, str):
            raise TradingReadError("trading_contract_mismatch")
        feed_labels = {
            "simulate": "simulated",
            "simulated": "simulated",
            "mt5": "mt5-live",
            "mt5-live": "mt5-live",
            "replay": "replay",
        }
        result["feed"] = feed_labels.get(feed, "unknown")
    if value["ok"]:
        result["reason_code"] = "ok"
    elif health not in {"connected", "degraded"}:
        result["reason_code"] = "broker_unavailable"
    else:
        result["reason_code"] = "market_data_issue"
    return result


def _safe_analysis_snapshot(snapshot: dict[str, Any], *, symbol: str) -> dict[str, Any]:
    projected: dict[str, Any] = {}
    for key, value in snapshot.items():
        if key not in ANALYSIS_SNAPSHOT_FIELDS:
            continue
        if key in {"zones", "supports", "resistances"}:
            projected[key] = [zone.model_dump() for zone in _validated_analysis_zones(value)]
        elif key == "spec":
            projected[key] = _validated_analysis_spec(value, symbol=symbol)
        elif key == "news_lockout":
            projected[key] = _safe_news_lockout(value)
        elif key == "data_quality":
            projected[key] = _safe_data_quality(value)
        else:
            projected[key] = value
    return projected


class MarketSymbol(BaseModel):
    """The bounded symbol metadata exposed by Trading Pro's /api/market/symbols."""

    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,32}$")
    description: str = Field(max_length=256)
    digits: StrictInt = Field(ge=0, le=12)
    point: FiniteFloat = Field(gt=0)
    contract_size: FiniteFloat = Field(gt=0)
    spread_typical_points: FiniteFloat = Field(ge=0)
    value_per_point_per_lot: FiniteFloat = Field(gt=0)


class MarketSymbolsSnapshot(BaseModel):
    """Validated broker and symbol metadata; does not include account information."""

    model_config = ConfigDict(extra="forbid")

    broker_id: str = Field(pattern=TRADING_IDENTIFIER_PATTERN.pattern)
    symbols: list[MarketSymbol] = Field(min_length=1, max_length=512)

    @model_validator(mode="after")
    def require_unique_symbols(self) -> MarketSymbolsSnapshot:
        names = [item.symbol for item in self.symbols]
        if len(names) != len(set(names)):
            raise ValueError("duplicate symbols")
        return self


@dataclass(frozen=True)
class TradingReadConfig:
    base_url: str
    token: str | None = dataclass_field(default=None, repr=False)
    timeout_seconds: float = 3.0

    def __post_init__(self) -> None:
        parsed = urllib.parse.urlsplit(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("trading_url_invalid")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("trading_url_invalid")
        if parsed.path not in {"", "/"}:
            raise ValueError("trading_url_invalid")
        if parsed.port is not None and not (1 <= parsed.port <= 65535):
            raise ValueError("trading_url_invalid")
        if parsed.scheme == "http":
            # Remote connections require TLS. Never infer that a private address is trustworthy.
            try:
                loopback = ipaddress.ip_address(parsed.hostname).is_loopback
            except ValueError:
                loopback = parsed.hostname.lower() == "localhost"
            if not loopback:
                raise ValueError("trading_https_required")
        if not 0 < self.timeout_seconds <= 10:
            raise ValueError("trading_timeout_invalid")
        if self.token is not None and (
            not isinstance(self.token, str)
            or len(self.token) > 8192
            or not BEARER_TOKEN_PATTERN.fullmatch(self.token)
        ):
            raise ValueError("trading_token_invalid")


# Transport injection is exclusively for deterministic, offline contract tests.
Transport = Callable[[str, dict[str, str], float], dict[str, Any]]


def _get_json(url: str, headers: dict[str, str], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(url, headers=headers, method="GET")

    # Do not follow redirects: a 3xx must not forward bearer credentials to another host.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as response:
            if response.status != 200:
                raise TradingReadError("trading_upstream_unavailable")
            if response.headers.get("Content-Length"):
                try:
                    if int(response.headers["Content-Length"]) > MAX_RESPONSE_BYTES:
                        raise TradingReadError("trading_payload_too_large")
                except ValueError as exc:
                    raise TradingReadError("trading_invalid_content_length") from exc
            data = response.read(MAX_RESPONSE_BYTES + 1)
            if len(data) > MAX_RESPONSE_BYTES:
                raise TradingReadError("trading_payload_too_large")
    except TradingReadError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise TradingReadError("trading_upstream_unavailable") from exc
    try:
        value = json.loads(data)
    except (UnicodeDecodeError, ValueError) as exc:
        raise TradingReadError("trading_invalid_json") from exc
    if not isinstance(value, dict):
        raise TradingReadError("trading_invalid_payload")
    return value


class TradingReadOnlyClient:
    """Allowlisted GET calls; no dynamic path passthrough or order methods."""

    def __init__(self, config: TradingReadConfig, *, transport: Transport | None = None) -> None:
        self.config = config
        self._transport = transport or _get_json

    def _read(self, route: str, *, query: dict[str, str] | None = None) -> dict[str, Any]:
        if route not in READ_ROUTES and not route.startswith("/api/analysis/"):
            raise TradingReadError("trading_route_denied")
        if route.startswith("/api/analysis/"):
            symbol = route.removeprefix("/api/analysis/")
            if not SYMBOL_PATTERN.fullmatch(symbol):
                raise TradingReadError("trading_symbol_invalid")
        headers = {"Accept": "application/json"}
        if route != PUBLIC_HEALTH:
            if self.config.token is None:
                raise TradingReadError("trading_identity_required")
            headers["Authorization"] = f"Bearer {self.config.token}"
        url = self.config.base_url.rstrip("/") + route
        if query:
            url += "?" + urllib.parse.urlencode(query)
        try:
            response = self._transport(url, headers, self.config.timeout_seconds)
        except TradingReadError:
            raise
        except Exception as exc:
            raise TradingReadError("trading_upstream_unavailable") from exc
        if not isinstance(response, dict):
            raise TradingReadError("trading_invalid_payload")
        return response

    def health(self) -> dict[str, Any]:
        return self._read(PUBLIC_HEALTH)

    def symbols(self) -> dict[str, Any]:
        payload = self._read("/api/market/symbols")
        try:
            snapshot = MarketSymbolsSnapshot.model_validate(payload)
        except ValidationError as exc:
            raise TradingReadError("trading_contract_mismatch") from exc
        return snapshot.model_dump()

    @staticmethod
    def _validate_expected_broker_id(expected_broker_id: str) -> None:
        if not isinstance(expected_broker_id, str) or not TRADING_IDENTIFIER_PATTERN.fullmatch(
            expected_broker_id
        ):
            raise TradingReadError("trading_broker_binding_invalid")

    def _bound_symbol_metadata(
        self, *, expected_broker_id: str, symbol: str
    ) -> tuple[MarketSymbolsSnapshot, MarketSymbol]:
        self._validate_expected_broker_id(expected_broker_id)
        before = MarketSymbolsSnapshot.model_validate(self.symbols())
        if before.broker_id != expected_broker_id:
            raise TradingReadError("trading_broker_mismatch")
        symbol_spec = next((item for item in before.symbols if item.symbol == symbol), None)
        if symbol_spec is None:
            raise TradingReadError("trading_symbol_unavailable")
        return before, symbol_spec

    def _confirm_bound_symbol_metadata(
        self,
        *,
        expected_broker_id: str,
        before: MarketSymbolsSnapshot,
        symbol: str,
        symbol_spec: MarketSymbol,
    ) -> None:
        after = MarketSymbolsSnapshot.model_validate(self.symbols())
        if after.broker_id != expected_broker_id or after.broker_id != before.broker_id:
            raise TradingReadError("trading_broker_changed")
        after_spec = next((item for item in after.symbols if item.symbol == symbol), None)
        if after_spec != symbol_spec:
            raise TradingReadError("trading_symbol_spec_changed")

    def candles(
        self, symbol: str = "XAUUSD", timeframe: str = "M5", limit: int = 400
    ) -> CandleSnapshot:
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise TradingReadError("trading_symbol_invalid")
        if timeframe not in TIMEFRAMES:
            raise TradingReadError("trading_timeframe_invalid")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 20 <= limit <= 2000:
            raise TradingReadError("trading_limit_invalid")
        payload = self._read(
            "/api/market/candles",
            query={"symbol": symbol, "timeframe": timeframe, "limit": str(limit)},
        )
        try:
            snapshot = CandleSnapshot.model_validate(payload)
        except ValidationError as exc:
            raise TradingReadError("trading_contract_mismatch") from exc
        if snapshot.symbol != symbol or snapshot.timeframe != timeframe:
            raise TradingReadError("trading_contract_mismatch")
        if snapshot.spec is not None and snapshot.spec.symbol != symbol:
            raise TradingReadError("trading_contract_mismatch")
        if not all(bar.valid_ohlc() for bar in snapshot.candles):
            raise TradingReadError("trading_candle_invalid")
        if not snapshot.ticker.valid_quote():
            raise TradingReadError("trading_quote_invalid")
        return snapshot

    def market_snapshot(
        self,
        *,
        expected_broker_id: str,
        symbol: str = "XAUUSD",
        timeframe: str = "M5",
        limit: int = 400,
    ) -> CandleSnapshot:
        """Read and bind candle data to the broker selected by server-side policy.

        Symbols and candles are separate Trading Pro routes. Read the broker
        metadata on both sides of the candle request, reject a broker switch,
        and compare the returned candle specification to the same-symbol entry.
        """
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise TradingReadError("trading_symbol_invalid")
        if timeframe not in TIMEFRAMES:
            raise TradingReadError("trading_timeframe_invalid")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 20 <= limit <= 2000:
            raise TradingReadError("trading_limit_invalid")

        before, symbol_spec = self._bound_symbol_metadata(
            expected_broker_id=expected_broker_id, symbol=symbol
        )

        snapshot = self.candles(symbol=symbol, timeframe=timeframe, limit=limit)
        if snapshot.spec is None:
            raise TradingReadError("trading_contract_mismatch")
        if (
            snapshot.spec.digits != symbol_spec.digits
            or not math.isclose(snapshot.spec.point, symbol_spec.point, rel_tol=0, abs_tol=1e-12)
            or not math.isclose(
                snapshot.spec.contract_size,
                symbol_spec.contract_size,
                rel_tol=0,
                abs_tol=1e-9,
            )
            or not math.isclose(
                snapshot.spec.spread_typical_points,
                symbol_spec.spread_typical_points,
                rel_tol=0,
                abs_tol=1e-9,
            )
        ):
            raise TradingReadError("trading_symbol_spec_mismatch")

        self._confirm_bound_symbol_metadata(
            expected_broker_id=expected_broker_id,
            before=before,
            symbol=symbol,
            symbol_spec=symbol_spec,
        )
        return snapshot.model_copy(update={"broker_id": expected_broker_id})

    def ticker(self, symbol: str = "XAUUSD") -> TickerSnapshot:
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise TradingReadError("trading_symbol_invalid")
        payload = self._read("/api/market/ticker", query={"symbol": symbol})
        try:
            snapshot = TickerSnapshot.model_validate(payload)
        except ValidationError as exc:
            raise TradingReadError("trading_contract_mismatch") from exc
        if not snapshot.tick.valid_quote():
            raise TradingReadError("trading_quote_invalid")
        return snapshot

    def bound_ticker(
        self, *, expected_broker_id: str, symbol: str = "XAUUSD"
    ) -> TickerSnapshot:
        """Read a quote bracketed by stable symbol metadata for one broker."""
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise TradingReadError("trading_symbol_invalid")
        before, symbol_spec = self._bound_symbol_metadata(
            expected_broker_id=expected_broker_id, symbol=symbol
        )
        snapshot = self.ticker(symbol)
        self._confirm_bound_symbol_metadata(
            expected_broker_id=expected_broker_id,
            before=before,
            symbol=symbol,
            symbol_spec=symbol_spec,
        )
        return snapshot

    def analysis(self, symbol: str = "XAUUSD") -> dict[str, Any]:
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise TradingReadError("trading_symbol_invalid")
        payload = self._read(f"/api/analysis/{urllib.parse.quote(symbol, safe='')}")
        for field in ("snapshot", "structure_bias", "supports", "resistances"):
            if field not in payload:
                raise TradingReadError("trading_contract_mismatch")
        snapshot = payload["snapshot"]
        if not isinstance(snapshot, dict):
            raise TradingReadError("trading_contract_mismatch")
        if snapshot.get("symbol", symbol) != symbol or not isinstance(
            payload["structure_bias"], str
        ):
            raise TradingReadError("trading_contract_mismatch")
        for field in ("supports", "resistances"):
            _validated_analysis_zones(payload[field])
        safe_snapshot = _safe_analysis_snapshot(snapshot, symbol=symbol)
        for field in ("bias_confidence", "alignment"):
            value = payload.get(field)
            if field in payload and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise TradingReadError("trading_contract_mismatch")
        notes = payload.get("alignment_notes")
        if notes is not None and (
            not isinstance(notes, list)
            or len(notes) > 64
            or any(not isinstance(note, str) or len(note) > 500 for note in notes)
        ):
            raise TradingReadError("trading_contract_mismatch")
        result: dict[str, Any] = {"snapshot": safe_snapshot}
        for field in ANALYSIS_RESPONSE_FIELDS:
            if field == "snapshot" or field not in payload:
                continue
            if field in {"supports", "resistances"}:
                result[field] = [
                    zone.model_dump() for zone in _validated_analysis_zones(payload[field])
                ]
            else:
                result[field] = payload[field]
        return result

    def bound_analysis(
        self, *, expected_broker_id: str, symbol: str = "XAUUSD"
    ) -> dict[str, Any]:
        """Read an analysis result only when it names the bound broker and symbol."""
        if not SYMBOL_PATTERN.fullmatch(symbol):
            raise TradingReadError("trading_symbol_invalid")
        before, symbol_spec = self._bound_symbol_metadata(
            expected_broker_id=expected_broker_id, symbol=symbol
        )
        result = self.analysis(symbol)
        snapshot = result.get("snapshot")
        if not isinstance(snapshot, dict) or snapshot.get("symbol") != symbol:
            raise TradingReadError("trading_contract_mismatch")
        if snapshot.get("broker_id") != expected_broker_id:
            raise TradingReadError("trading_broker_mismatch")
        if snapshot.get("timeframe") not in TIMEFRAMES:
            raise TradingReadError("trading_contract_mismatch")
        self._confirm_bound_symbol_metadata(
            expected_broker_id=expected_broker_id,
            before=before,
            symbol=symbol,
            symbol_spec=symbol_spec,
        )
        return result
