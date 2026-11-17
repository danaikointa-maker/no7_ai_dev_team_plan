"""Offline read-only Trading Pro integration contract and refusal tests.

No connection to VM100, MT5, broker, or trading process is made by these tests.
"""

from __future__ import annotations

import urllib.error
from unittest.mock import patch

import pytest
from no7_api.trading_readonly import (
    MAX_RESPONSE_BYTES,
    TradingReadConfig,
    TradingReadError,
    TradingReadOnlyClient,
    _get_json,
)

BAR = {"t": 1_700_000_000, "o": 2450.0, "h": 2454.0, "l": 2448.0, "c": 2451.5, "v": 12.0}


def client(token: str | None = "test-only", response: dict | None = None):
    calls = []

    def stub(url, headers, timeout):
        calls.append((url, headers, timeout))
        return response if response is not None else {}

    return TradingReadOnlyClient(
        TradingReadConfig("http://127.0.0.1:8005", token=token), transport=stub
    ), calls


def test_remote_http_is_forbidden():
    for url in ("http://trading.example", "http://10.0.0.5:8000", "ftp://localhost"):
        with pytest.raises(ValueError):
            TradingReadConfig(url)


def test_embedded_credentials_or_url_query_are_forbidden():
    for url in ("https://user:pass@trading.example", "https://trading.example?token=123"):
        with pytest.raises(ValueError):
            TradingReadConfig(url)


def test_health_is_anonymous_but_protected_reads_require_token():
    c, calls = client(token=None)
    c.health()
    assert calls[0][1] == {"Accept": "application/json"}
    with pytest.raises(TradingReadError, match="trading_identity_required"):
        c.live()
    assert len(calls) == 1


def test_no_mutating_or_arbitrary_route_exists():
    c, calls = client()
    for path in (
        "/api/trading/order",
        "/api/trading/close",
        "/api/trading/mode",
        "/api/forecast/train",
        "/api/trading/../../order",
    ):
        with pytest.raises(TradingReadError, match="trading_route_denied"):
            c._read(path)
    assert not hasattr(c, "order")
    assert not hasattr(c, "post")
    assert calls == []


def test_candles_contract_matches_trading_pro_and_uses_get():
    c, calls = client(
        response={
            "symbol": "XAUUSD",
            "timeframe": "M15",
            "candles": [BAR],
            "ticker": {"bid": 2451.0},
        }
    )
    snapshot = c.candles("XAUUSD", "M15", 100)
    assert snapshot.candles[0].c == 2451.5
    assert calls[0][0].endswith("/api/market/candles?symbol=XAUUSD&timeframe=M15&limit=100")
    assert calls[0][1]["Authorization"] == "Bearer test-only"


@pytest.mark.parametrize(
    "symbol,timeframe,limit",
    [
        ("../../api/trading/order", "M5", 20),
        ("XAUUSD", "BAD", 20),
        ("XAUUSD", "M5", 2001),
        ("XAUUSD", "M5", True),
    ],
)
def test_invalid_candle_requests_do_not_hit_transport(symbol, timeframe, limit):
    c, calls = client()
    with pytest.raises(TradingReadError):
        c.candles(symbol, timeframe, limit)
    assert not calls


def test_reject_candles_with_invalid_shape_or_invalid_prices():
    for bad_bar in (
        {"t": 1, "open": 1},
        {**BAR, "l": 2500},
        {**BAR, "c": float("nan")},
        {**BAR, "v": -1},
    ):
        c, _ = client(
            response={"symbol": "XAUUSD", "timeframe": "M5", "candles": [bad_bar], "ticker": {}}
        )
        with pytest.raises(TradingReadError):
            c.candles()


def test_candle_contract_rejects_wrong_symbol_or_missing_candles():
    for payload in (
        {"symbol": "EURUSD", "timeframe": "M5", "candles": [BAR], "ticker": {}},
        {"symbol": "XAUUSD", "timeframe": "M5", "candles": [], "ticker": {}},
    ):
        c, _ = client(response=payload)
        with pytest.raises(TradingReadError, match="trading_contract_mismatch"):
            c.candles()


def test_typed_analysis_requires_core_fields():
    c, _ = client(
        response={"snapshot": {}, "structure_bias": "bullish", "supports": [], "resistances": []}
    )
    assert c.analysis()["structure_bias"] == "bullish"
    c2, _ = client(response={"snapshot": {}})
    with pytest.raises(TradingReadError, match="trading_contract_mismatch"):
        c2.analysis()


def test_live_requires_live_frame():
    c, _ = client(response={"type": "live", "symbols": []})
    assert c.live()["type"] == "live"
    c2, _ = client(response={"type": "unknown"})
    with pytest.raises(TradingReadError, match="trading_contract_mismatch"):
        c2.live()


def test_transport_errors_are_non_sensitive():
    def boom(url, headers, timeout):
        raise RuntimeError("secret token=do-not-leak")

    c = TradingReadOnlyClient(
        TradingReadConfig("https://trade.example", token="secret"), transport=boom
    )
    with pytest.raises(TradingReadError, match="^trading_upstream_unavailable$") as err:
        c.live()
    assert "secret" not in str(err.value)


def test_redirect_is_not_followed():
    class RedirectOpener:
        def open(self, req, timeout):
            raise urllib.error.HTTPError(req.full_url, 302, "redirect", {}, None)

    with patch("urllib.request.build_opener", return_value=RedirectOpener()):
        with pytest.raises(TradingReadError, match="trading_upstream_unavailable"):
            _get_json("https://trading.example/api/trading/live", {}, 1)


def test_response_size_is_bounded():
    class Response:
        status = 200
        headers = {}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, limit):
            assert limit == MAX_RESPONSE_BYTES + 1
            return b"x" * (MAX_RESPONSE_BYTES + 1)

    class Opener:
        def open(self, req, timeout):
            return Response()

    with patch("urllib.request.build_opener", return_value=Opener()):
        with pytest.raises(TradingReadError, match="trading_payload_too_large"):
            _get_json("https://trading.example/api/trading/live", {}, 1)
