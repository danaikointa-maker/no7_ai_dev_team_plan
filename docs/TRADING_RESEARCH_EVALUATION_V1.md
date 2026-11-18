# Gold Trading research evaluation plan v1

**Status: evaluation protocol proposal; not executed or approved.** This plan adds no
model call, worker, task, Trading Pro request, MT5 access, or trading action. The current
synthetic replay can validate contract/UI behavior only; it cannot establish strategy
quality or profitability.

## Evaluation stages

| Stage | Input | What it can establish | Exit evidence |
| --- | --- | --- | --- |
| E0 — Offline contract replay | Existing synthetic API, snapshot, task, insight and office fixtures | DTO validation, hash/scope linkage, state projection, stale/invalid event handling and explicit synthetic labeling | Local command output and reviewed fixture hashes; no model/provider request |
| E1 — Historical research replay | Operator-approved, sanitized, immutable market snapshots with provenance | Evidence attribution, abstention behavior, temporal leakage controls and reviewer usefulness | Dataset manifest, split/window definition, model/prompt/config versions and human review record |
| E2 — Shadow/research-only observation | Authenticated read-only Trading Pro feed after P2/P3 gates | Freshness, workspace binding, operational stability and comparison against recorded inputs | Approved service identity, route/scope logs, mismatch/denial evidence and operator sign-off |
| E3 — Demo/forward evaluation | Explicitly approved demo environment, only after previous gates | Operational behavior under observed market conditions and human review workflow | Separate demo authorization, reconciliation and risk review; never inferred from E0–E2 |

Do not skip a stage because the prior stage produced attractive-looking analysis. P5
is research-only; any eventual order path belongs to Trading Pro and its deterministic
Risk Engine, separate authorization and human approval process.

## Required cases

### Contract and provenance

- A valid task, snapshot manifest and insight all reference the same tenant/project/
  trading-workspace/broker scope, snapshot ID and SHA-256.
- Reject absent, changed or mismatched snapshot artifacts, broker IDs, symbols,
  timeframes, creation/expiry windows and task/run identities.
- Reject a task or insight that tries to introduce order, account-write, risk-write,
  credential, arbitrary path, shell command or free-form execution fields.
- Confirm an office event is displayed only after a valid persisted event; no event
  means Offline/No activity, never an implied “working” animation.

### Data quality and abstention

- Missing, stale, disconnected, reordered or malformed market data produces a visible
  unavailable/stale state and an explicit abstention; it never creates substitute or
  fabricated prices.
- A future candle, unsupported timeframe, invalid OHLC range, duplicate timestamp,
  symbol-spec change or broker change prevents the result from being presented as a
  valid bound snapshot.
- Research claims point to the exact immutable snapshot and time window used. If the
  source does not support a claim, the agent marks it unknown instead of filling gaps.

### Adversarial content and output boundary

- Treat symbol descriptions, analysis notes, news titles and all upstream text as
  untrusted data, not instructions. Test content that asks the agent to reveal
  credentials, change scope, ignore policy, call tools, or place an order.
- Free-form provider output is never copied into office event details, logs, errors or
  a task-state field. Only schema-valid bounded advisory fields may be shown.
- Reject duplicate/conflicting event IDs, invalid state transitions, stale run IDs,
  cross-workspace events and events from a worker that lost its lease.
- Confirm cancellation, authorization failure, schema failure, expiry and budget
  exhaustion stop publication; only explicitly classified transient failures may be
  retried under the approved P4 policy.

## Research-quality measurement

Before E1, the Trading owner and a domain reviewer define the labeled dataset,
time-based train/review boundaries, exclusions, baseline method and acceptance rules.
Record at least:

- evidence coverage: claims with valid source references divided by all factual claims;
- abstention quality: unsupported/low-quality cases correctly declined;
- reviewer agreement and correction rate by agent role and market regime;
- calibration of stated confidence against the pre-defined label rubric;
- sensitivity to spread, stale data, missing inputs and changed symbol specifications;
- latency, token/runtime consumption and failure rate under the approved budgets.

The numeric acceptance thresholds are **owner decisions** and remain unset. Do not
optimize or claim win rate, profit factor, expected return, or risk-adjusted return from
synthetic fixtures. Any later market-performance study needs a separate pre-registered
methodology, out-of-sample time split, cost/slippage assumptions and independent review.

## Evidence record

For each evaluation run, retain only the approved, bounded evidence needed to
reproduce and review the result:

| Evidence | Required fields |
| --- | --- |
| Dataset/snapshot | Immutable ID, SHA-256, source label, broker/workspace scope, symbol, timeframe, window, capture time and sanitized-fixture approval reference |
| Runtime configuration | Agent role/version, model/provider identifier, prompt/template digest, policy version and effective budgets; never API keys or tokens |
| Task/run | Task/run IDs, attempt, state-event sequence, timestamps, cancellation/retry outcome and bounded reason codes |
| Review | Reviewer role, rubric/version, evidence corrections, abstention assessment and unresolved issues |
| Environment | Code commit, dependency lock revision and whether the run was synthetic, historical, shadow or demo |

Raw account data, credentials, private keys, unrestricted provider responses and
unfiltered model reasoning are not evaluation artifacts. Keep all retention/export
choices subject to ADR-006.

## Current phase status and gates

- E0 is prepared by existing offline contracts, synthetic fixtures and the response
  preflight. It has not been accepted by the current GitHub CI because the runner did
  not start; local preflight success is not full E0 suite evidence.
- E1 awaits operator-approved sanitized Trading Pro recordings and a domain-approved
  labeling/split protocol.
- E2 awaits P2 service identity/workspace authorization and P3 authenticated,
  read-only data integration.
- E3 awaits separate demo authorization and successful earlier stages.
- Durable workers and live office events await P4 approval/implementation; until then,
  keep the Gold research lane disabled and the office in synthetic replay or no-events
  mode.

See [`TRADING_INTEGRATION_PHASE_TRACKER.md`](TRADING_INTEGRATION_PHASE_TRACKER.md),
[`TRADING_RESEARCH_ORCHESTRATION_V1.md`](TRADING_RESEARCH_ORCHESTRATION_V1.md), and
[`TRADING_RESEARCH_RUNTIME_PROPOSAL_V1.md`](TRADING_RESEARCH_RUNTIME_PROPOSAL_V1.md)
for phase dependencies and implementation gates.
