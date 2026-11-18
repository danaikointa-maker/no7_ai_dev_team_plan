#!/usr/bin/env python3
"""Validate a sanitized Trading Pro response bundle without network access.

The fixture is passed only to the opt-in read client through an in-memory transport.
This command never contacts a server and prints only validation status/counts.
"""

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))

from no7_api.trading_readonly import (  # noqa: E402
    MAX_RESPONSE_BYTES,
    TradingReadConfig,
    TradingReadError,
    TradingReadOnlyClient,
)

FIXTURE_FIELDS = {
    "fixture_status",
    "market_symbols",
    "market_candles",
    "market_ticker",
    "analysis",
}
SAFE_FIXTURE_STATUSES = {"synthetic_not_recorded", "recorded_sanitized"}
FORBIDDEN_KEY_PARTS = {
    "account",
    "authorization",
    "balance",
    "equity",
    "email",
    "order",
    "password",
    "privatekey",
    "position",
    "secret",
    "token",
    "trade",
    "user",
    "userid",
}


def contains_forbidden_key(value: object) -> bool:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = "".join(character for character in str(key).lower() if character.isalnum())
            if any(part in normalized for part in FORBIDDEN_KEY_PARTS):
                return True
            if contains_forbidden_key(child):
                return True
    elif isinstance(value, list):
        return any(contains_forbidden_key(item) for item in value)
    return False


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: trading_api_fixture_preflight.py <fixture.json>")
        return 2

    fixture_path = Path(sys.argv[1]).resolve()
    fixtures_root = (REPO_ROOT / "examples" / "trading-api-v1").resolve()
    try:
        fixture_path.relative_to(fixtures_root)
        raw = fixture_path.read_bytes()
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("fixture_too_large")
        fixture = json.loads(raw)
        if not isinstance(fixture, dict) or set(fixture) != FIXTURE_FIELDS:
            raise ValueError("fixture_bundle_fields_invalid")
        if fixture["fixture_status"] not in SAFE_FIXTURE_STATUSES:
            raise ValueError("fixture_status_invalid")
        if contains_forbidden_key(fixture):
            raise ValueError("fixture_contains_sensitive_field")
        if not all(
            isinstance(fixture[name], dict)
            for name in ("market_symbols", "market_candles", "market_ticker", "analysis")
        ):
            raise ValueError("fixture_response_object_required")
        responses = {
            "/api/market/symbols": fixture["market_symbols"],
            "/api/market/candles": fixture["market_candles"],
            "/api/market/ticker": fixture["market_ticker"],
        }

        def fixture_transport(url: str, _headers: dict[str, str], _timeout: float) -> dict:
            path = urlsplit(url).path
            if path.startswith("/api/analysis/"):
                return fixture["analysis"]
            if path not in responses:
                raise TradingReadError("trading_route_denied")
            return responses[path]

        symbols = fixture["market_symbols"].get("symbols", [])
        broker_id = fixture["market_symbols"].get("broker_id")
        if not isinstance(symbols, list) or not symbols or not isinstance(broker_id, str):
            raise ValueError("fixture_symbol_binding_missing")
        symbol = symbols[0].get("symbol") if isinstance(symbols[0], dict) else None
        timeframe = fixture["market_candles"].get("timeframe")
        if not isinstance(symbol, str) or not isinstance(timeframe, str):
            raise ValueError("fixture_symbol_binding_missing")

        client = TradingReadOnlyClient(
            TradingReadConfig(base_url="https://fixture.invalid", token="offline-fixture"),
            transport=fixture_transport,
        )
        client.market_snapshot(
            expected_broker_id=broker_id,
            symbol=symbol,
            timeframe=timeframe,
        )
        client.bound_ticker(expected_broker_id=broker_id, symbol=symbol)
        client.bound_analysis(expected_broker_id=broker_id, symbol=symbol)
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        ValueError,
        TypeError,
        TradingReadError,
    ) as error:
        reason = str(error) if isinstance(error, TradingReadError) else type(error).__name__
        print(json.dumps({"fixture_contract": "invalid", "reason": reason}, sort_keys=True))
        return 2

    status = (
        "valid_recorded_shape_only"
        if fixture["fixture_status"] == "recorded_sanitized"
        else "valid_synthetic_not_recorded"
    )
    print(
        json.dumps(
            {
                "fixture_contract": status,
                "operator_approval": "not_verified",
                "network_requests": 0,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
