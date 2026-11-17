# No7 AI Dev Team × AI Trading Pro — Parallel Integration Plan

> Status: **DESIGN / NON-EXECUTING** (2026-11-17). No production bridge, job execution, or MT5 integration is enabled by this change.
> The authoritative source for trading behavior is [Ai-Trading-Pro](https://github.com/danaikointa-maker/Ai-Trading-Pro). Its existing source, VS Code workspace, VM100, and MT5 components remain untouched.

## Source-backed baseline

| Boundary | Existing code | Responsibility |
| --- | --- | --- |
| Development control plane | `apps/api/no7_api/`, `apps/dashboard/` | Tenant/project registry, OIDC, audit, status; **no orchestrator or worker** |
| Trading API | `Ai-Trading-Pro/services/api_gateway/` | JWT, market data, analysis, trading readouts, WebSocket; separate identity model |
| Trading quant/risk | `Ai-Trading-Pro/services/ai_forecast/`, `services/risk_engine/`, `services/execution_gateway/` | Market/forecast/risk/order authority **stays in Trading Pro** |
| MT5 | `Ai-Trading-Pro/bridge/No7BridgeEA.mq5`, `integrations/brokers/` | Windows terminal/bridge; Demo acceptance still pending |
| Trading UI | `Ai-Trading-Pro/apps/web-dashboard/` | Vue 3 and existing chart components |
| Dev Team UI | `apps/dashboard/` | React operator UI; planned office/agent presentation |

Verified source routes in Trading Pro include `GET /api/system/health`, `/api/market/symbols`, `/api/market/candles`, `/api/market/ticker`, `/api/analysis/{symbol}`, `/api/trading/live`, `/api/trading/performance`, and streaming `/ws/live`. These are **not yet deployment-verified cross-project contracts**. The current Dev Team client allowlist uses only health, symbols, candles, ticker and single-symbol analysis. The live/performance routes and websocket are excluded because their scope and payload authorization have not been approved. All routes still need compatibility, response-schema, tenant, authorization and rate-limit evidence before live use.

Note: `Ai-Trading-Pro/services/api_gateway/routes/teams.py` manages **human team membership**, not AI agent orchestration. Do not reuse its team rows as worker identities.

## Three connected systems, with separate authority

The product presents one authenticated Dashboard with three work areas. The Dashboard is a navigation and presentation layer; it does not merge the systems' databases, credentials, or execution authority.

| System | Owns | Dashboard surface |
| --- | --- | --- |
| **AI Development Team** (this repository) | Development projects, task plans, isolated coding jobs, reviews, CI evidence and operational status | Dev workspace: projects, task queue, worktree/PR status, approvals and audit trail |
| **AI Gold Trading Team** (research capability inside Trading Pro) | Gold market analysis, independent strategy reviews, risk observations and advisory insight proposals | Trading Desk and Gold Virtual Office; all agent outputs cite the same source snapshot and remain advisory |
| **AI Trading Pro** (separate repository/runtime) | Price/chart/indicator data, portfolio, account and broker connectivity, deterministic Risk Engine, MT5 and order execution | Existing Trading Pro screens remain authoritative; the unified Dashboard links or renders approved read-only views |

The two AI teams have different identities, queues, permissions and audit records. Development agents never appear as trading officers. Gold Trading officers are visual representations of real research roles and task states; they do not receive development tools or broker execution permissions. Trading Pro remains the sole source of truth for market and portfolio state and the only system allowed to make risk or execution decisions.

### Dashboard and Virtual Office behavior

- Dashboard navigation has **Overview**, **Development Team**, **Gold Trading Desk**, and **Gold Virtual Office** areas. The office is a view within the trading area, not a separate agent runtime.
- The Trading Desk shows approved market snapshots, chart links, indicators, portfolio/risk readouts and proposed insights. Every displayed value carries source, timestamp and freshness state.
- Gold officer roles are Market Analyst, Technical Analyst, Quant Reviewer, Strategy Reviewer, Risk Observer and Team Lead. They read only the inputs explicitly granted to their role. The Risk Observer reports Trading Pro risk status; it cannot change limits or approve orders.
- Office characters change state only from persisted, replayable events such as `queued`, `analyzing`, `review_required`, `completed`, `failed` and `offline`. Each state links to the task, evidence and source snapshot. No animation may imply that a task ran when no event exists.
- An insight is a proposal with rationale and evidence. Any later execution flow must be a distinct Trading Pro feature, pass its deterministic Risk Engine, and follow the existing human approval policy. This plan adds no such flow.

### Bounded data flow

```text
Trading Pro market / analysis / portfolio read APIs
                 │ scoped, validated, timestamped read data
                 ▼
AI Gold Trading Team ── advisory insight + task events ──► Trading Desk / Virtual Office
                 │                                          │
                 └──────────── no order/write path ─────────┘

VS Code / developer ─► AI Development Team ─► isolated worktree ─► PR + CI ─► human review
```

The unified Dashboard may compose these views through versioned APIs, but the services retain separate storage and identity boundaries. Any shared overview is derived data with provenance, not a shared writable trading database.

### First event contracts (v1)

The initial machine-readable contracts are `config/trading/task-event-v1.schema.json` and `config/trading/insight-proposed-v1.schema.json`; synthetic examples live in `examples/trading-office-v1/events.synthetic.json` (an offline wrapper containing task-state events) and `examples/trading-insight-proposed-v1.json`. Task events carry an explicit tenant, project and trading-workspace scope, a monotonic per-run sequence and an allowlisted office state. Insight proposals require the same scope, a source snapshot ID plus the SHA-256 of its immutable artifact, and evidence. The snapshot manifest at `config/trading/market-snapshot-v1.schema.json` pins the shared synthetic API response fixture; task, insight, chart and manifest now reference the same snapshot. Offline validators check the file digest and compare the manifest's symbol, timeframe, broker, candle count/window and capture time against the pinned artifact, then cross-check the record's snapshot ID, digest and scope against its manifest. These files remain synthetic, not market data. The strict schemas reject unknown properties, so fields such as order tickets, lot size, execution commands and risk-limit overrides cannot be smuggled into these event shapes.

These schemas define payload shape only. `no7_api.contracts.validate_trading_event()` validates an event against the bundled contract allowlist without network or runtime integration. They do not imply that an event broker, agent worker, live API connection or dashboard consumer exists. Persisted events must additionally be authorized, tenant-scoped, timestamped by the service, and deduplicated by `event_id` before a future office view may consume them.

## Two independent lanes under one future control plane

**Lane A — Development:** VS Code/Cline/Codex → isolated worktree in `Ai-Trading-Pro` → scoped task → tests/QA → PR → human review. Never write into the currently open developer worktree. The AI Team must not force-push, auto-merge, change running VM services, alter secrets or run MT5 orders.

**Lane B — Trading research:** authorized read-only adapter → market snapshots/candles/analysis → bounded quant/research tasks → structured insights → Trading Desk/Virtual Office. It cannot call `/api/trading/order`, `/api/trading/close`, `/api/trading/close-all`, `/api/trading/mode`, model-approval endpoints, or account/credential modification routes. Risk and execution remain exclusively in the existing Trading Pro runtime.

The lanes communicate only through **versioned contracts** and permission-scoped events, not a shared writable database, cloned live SQLite file, shared broker credentials or direct shell access.

## Planned module ownership (add incrementally, not present today)

```text
no7_ai_dev_team_plan/
  config/trading-team.example.yaml          # documentation-only agent policies
  apps/api/no7_api/integrations/trading/    # FUTURE: read-only client, DTOs, auth mapping
  apps/api/no7_api/trading_office.py         # current: pure, scoped office-state projection
  apps/api/no7_api/orchestration/            # FUTURE: task DAG, leases, retries, approvals
  apps/dashboard/src/features/trading/       # FUTURE: React read-only Trading Desk
  apps/dashboard/src/features/office/        # FUTURE: event-driven virtual office
  packages/contracts/trading/                # FUTURE: versioned schemas
  docs/PARALLEL_TRADING_INTEGRATION.md       # this plan
Ai-Trading-Pro/                               # SEPARATE REPOSITORY; unchanged
  services/api_gateway/                      # future scoped service-identity read adapter only
  apps/web-dashboard/                        # retain existing authoritative Vue trading UI
  services/risk_engine/                       # no external AI overrides
  services/execution_gateway/                 # no external AI access
```

**Visualization plan:** embed or deep-link to the existing trading chart in an authenticated same-site integration where practical; do not assume a cross-origin iframe works with its security headers. Prefer a new React trading view consuming *read-only normalized OHLC data* if single sign-on/embedding is not supported. A virtual office reflects auditable agent task/events; a click opens symbol/timeframe/snapshot and the Trading Pro chart. Clearly mark simulated, stale, disconnected and not-yet-implemented sources.

## Identity and contract requirements

1. Never reuse a Trading Pro human login JWT as the Dev Team identity or as a machine credential. The Dev Team OIDC verifier authenticates provisioned human users; it is not an OAuth token issuer for service clients.
2. Proposed machine identity: OAuth 2.0 `client_credentials` with mutual-TLS client authentication and certificate-bound access tokens, if the selected authorization server and Trading Pro resource server both support it. This follows [RFC 6749 §4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4) and [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html). Do not implement the exchange until the actual issuer, token endpoint and certificate lifecycle are confirmed.
3. Audience is exactly `ai-trading-pro-read`; the initial request asks only for `market:read` and `analysis:read`, with a maximum five-minute token kept in process memory. Trading Pro must independently validate issuer, audience, expiry, scope and certificate binding. TLS is required to both token and resource endpoints.
4. Bind each machine `client_id` to at most one workspace using a Trading Pro server-side allowlist. The allowed workspace and scopes come from the authenticated client record, never caller-supplied tenant/workspace headers. Missing, wildcard or ambiguous mappings are denied. If another workspace is needed, provision a separate client identity after review; the user/project-to-workspace association is explicitly approved on the Trading Pro side before a binding is installed.
5. Initial token cannot read portfolio or risk endpoints. Adding those requires separately reviewed `portfolio:read` / `risk:read` scope support on both sides. All trade, order, account-write and risk-write permissions remain denied. The machine policy example is `config/trading/service-identity.example.json`; its schema is `config/trading/service-identity-policy-v1.schema.json`. `no7_api.contracts.validate_trading_service_identity_policy()` checks it without enabling requests. It contains no credentials, has no workspace bindings and cannot enable requests.
6. Read-only endpoint allowlist, payload size limits, timeouts, circuit breakers, rate limits, UTC timestamps, source provenance, explicit stale threshold, response schema validation and secret redaction are required.
7. The agent insight event is **advisory**: `trading.insight.proposed.v1` with `event_id`, `run_id`, `agent_id`, `symbol`, `timeframe`, `source_snapshot_id`, `occurred_at`, `model_version`, `summary`, `evidence`; no executable broker command or lot/permission token.
8. Use Postgres for Dev Team tasks and events when implemented; Trading Pro retains its own DB. Never point Dev Team migrations at the Trading Pro DB.

## VM100 and VS Code collision prevention

- **No VM100 actions in this PR.** Trading Pro is currently being installed/verified; do not start a second authoritative trading core or MT5 execution process.
- VM100 integration is **read-only first**, after owner/operator checks running services, memory/CPU/disk, port bindings and live networking.
- If co-located, use distinct Compose project names, ports, volumes, DB roles, Redis prefixes/instances, environment files, healthchecks, service accounts and resource limits.
- CPU/RAM and model gateway scheduling must prioritize Trading Pro market/risk/execution services over background Dev Team coding/research tasks. Local LLM request latency must never block deterministic risk decisions.
- Keep the existing VS Code worktree and uncommitted files unchanged. New automation uses a separate clone or `git worktree`, explicit base commit, branch-specific PR, independent virtual environment and tests. Never run checkout/reset/clean against the working directory.
- Prefer a one-writer-per-branch lock; detect upstream changes before PR; conflicts require human review.
- The Trading Pro source says actual VM/MT5/restart/Redis/Demo acceptance remains separate. No local CI result counts as live-trading approval.

## Incremental integration gates

| Gate | Scope | Evidence required |
| --- | --- | --- |
| P0 | VM100/trading process inventory, ports, resource and Git worktree status | Read-only operator report; no secret disclosure |
| P1 | Versioned read DTOs, mock API client, advisory event schemas and pure office projection (Dev Team repo only) | Offline contract checks, negative auth and stale-data checks |
| P2 | Scoped authentication and read-only adapter (both repos with separate PRs) | Unauthorized/cross-tenant rejection, no write routes |
| P3 | Trading Desk / chart links and state feed | Data provenance, reconnect, no fabricated prices, UI tests |
| P4 | Task orchestration with separate dev and research queues | Lease/idempotency/crash recovery, quota/priority tests |
| P5 | Trading research agents + virtual office | Paper/replay evidence, adversarial evaluation, task-state replay |
| P6 | Dev coding automation via isolated worktrees | Independent CI, PR only, blocked direct-write/credential tests |
| P7 | Demo evaluation and operational hardening | Real Demo/VM reconciliation, backup restore, risk gates, owner approval |

**Current sequence:** the read-only client, offline chart projection, event-schema validator and pure office-state projection exist as opt-in modules. Its allowlist is now limited to health, symbols, candles, ticker and analysis; live account/performance reads are excluded until separately scoped. The Trading Desk chart imports synthetic candles from `examples/trading-api-v1/responses.synthetic.json`; the snapshot manifest, task and advisory example pin the same artifact hash, and the dashboard shows that shared snapshot reference. The Gold Virtual Office replay comes from `examples/trading-office-v1/events.synthetic.json`. These are not deployment recordings. The office defaults to no activity and offers explicit synthetic-event replay for UI review only. A disabled v1 machine-identity policy records the selected Keycloak + Vault PKI stack and default-workspace target, but has no deployment endpoint, certificate mount/role or concrete tenant/project/workspace/broker binding. The counterpart Trading Pro route/scope proposal is in [draft PR #34](https://github.com/danaikointa-maker/Ai-Trading-Pro/pull/34); it is documentation only and does not enforce service identity at runtime. P4 groundwork now includes a strict disabled Gold research task envelope with snapshot digest, lease contract and offline state-transition guard; no scheduler or worker is implemented. Next, obtain operator-approved sanitized Trading Pro responses, confirm Keycloak certificate-bound `client_credentials` behavior and the Vault certificate lifecycle, then implement token acquisition and the matching Trading Pro verifier as separate reviewed changes. Do not enable live requests while either side lacks the matching policy.

The source review in [`TRADING_PRO_AUTH_READINESS.md`](TRADING_PRO_AUTH_READINESS.md) found that the inspected Trading Pro revision currently authenticates human HS256 users and has no OAuth client-credentials/mTLS service identity or non-default trading tenant isolation. Treat that as an explicit P2 prerequisite, not a setting to work around from this repository.

**Not in scope:** automated trading from LLM output, direct broker execution, changes to Trading Pro main, VM100 deployment, or unreviewed changes in an active VS Code workspace.

## Integration first task

Replace or supplement `examples/trading-api-v1/responses.synthetic.json` with operator-approved, sanitized response fixtures from the intended Trading Pro deployment. The typed client remains offline at test time. Confirm actual auth and tenant mapping with the Trading Pro maintainer before adding live connectivity. Keep both current production branches untouched until their individual PRs pass review.
