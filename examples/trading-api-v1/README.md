# Trading Pro API v1 shape fixtures

These fixtures document the response shapes used by the opt-in Dev Team read client.
Every value is synthetic. The fixtures are **not** captured from a running Trading Pro
instance and do not verify deployed behavior, authentication, tenant isolation, or MT5.
The authoritative `TradeAi` source revision listed in
`docs/TRADING_PRO_AUTH_READINESS.md` was used to align field names with its route
implementations and shared models. The `Ai-Trading-Pro` mirror was at the same commit
when this contract was reviewed.

The Trading Desk preview imports the same synthetic candles from this fixture. Updating
the example bars therefore updates both the offline API shape and dashboard chart; the
chart remains explicitly synthetic and disconnected until approved deployment data is
available.

The analysis panel can separately reveal the synthetic advisory example at
`examples/trading-insight-proposed-v1.json`. The chart and insight reference the same
offline manifest at `examples/trading/market-snapshot-v1.synthetic.json`, which pins
the SHA-256 of this response fixture and lists both Trading Pro endpoints represented
in the bundle: `/api/market/candles` and `/api/market/symbols`. This proves fixture
linkage only; it is not a recorded market snapshot or an AI analysis.

The initial client scope is limited to the public health route and GET routes for
symbols, candles, ticker, and analysis. It does not expose the Trading Pro live or
performance endpoints because their payloads include account, risk, position, equity,
and trade information that is outside `market:read` and `analysis:read`.

Before live connectivity, replace or supplement these synthetic examples with
sanitized, operator-approved responses from the intended Trading Pro deployment, then
review their fields and tenant binding independently.
