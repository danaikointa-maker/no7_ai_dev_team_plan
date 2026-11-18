# Gold research orchestration v1 — disabled design

This document defines the next queue contract only. It does **not** add a scheduler,
worker, queue connection, database table, API route, agent call, or live Trading Pro
request. The example is synthetic. Development automation and Gold research must use
different identities, queues, storage permissions, event streams, and quotas.

## Work item

`config/trading/research-task-v1.schema.json` defines a strict task envelope; the
offline helper `no7_api.contracts.validate_trading_research_submission()` validates
the task schema and its source-snapshot binding without queueing or executing work.
The validator also requires timezone-qualified creation and expiry timestamps, with
expiry strictly later than creation; it does not compare against the local clock.
`validate_trading_snapshot_fixture()` checks the synthetic manifest, hashes the
referenced repository artifact, and compares its symbol, timeframe, broker, candle
count/window and capture time with the pinned data. `validate_trading_snapshot_reference()`
requires a task or insight to match the manifest ID, digest and scope. A task
names one tenant/project/trading-workspace binding, one approved Gold officer, one
task type, and one source snapshot ID plus the SHA-256 of its immutable data artifact.
The worker must resolve the snapshot manifest and require the task digest to equal
`source.sha256` before analysis; an ID without a matching artifact is terminally
rejected. Free-form prompts, repository paths, shell
commands, credentials, broker commands, order fields, and risk overrides are not
accepted. The output is advisory and must use the existing
`trading.insight.proposed.v1` contract.
For insight output, `validate_trading_insight_proposal()` combines the strict event
schema and snapshot binding checks without publishing the proposal.

The task-state event contract records `queued`, `analyzing`, `review_required`,
`completed`, `failed` or `cancelled`. `offline` is a Virtual Office projection for an
agent with no event; it is not a persisted task state and must never be accepted as an
event. The optional event `detail` is restricted to fixed safe messages; it cannot
carry free-form model output, credentials, provider responses or operator text into
the dashboard. Tenant, project, workspace, task, run and snapshot identifiers are
limited to 1–128 ASCII letters, digits, dots, underscores, colons or hyphens before
they reach the dashboard.

Each `run_id` is globally unique and stays bound to one tenant/project/workspace,
task and agent. Within that run, allowed state changes are `queued → analyzing`,
`analyzing → review_required|completed`, and `review_required → completed`; any
non-terminal state may instead end as `failed` or `cancelled`. `completed`, `failed`
and `cancelled` are terminal for that run. When present, `detail` must match its
status (for example, `Analysis completed` is only valid with `completed`); failed
events use one of the fixed failure reasons in the schema. Retries use a new run ID
and start a new sequence.

`config/trading/market-snapshot-v1.schema.json` and
`examples/trading/market-snapshot-v1.synthetic.json` define the bounded snapshot
manifest. The manifest pins the SHA-256 of the shared synthetic API response fixture.
The task and insight examples reference that same ID and digest. These synthetic
tenant, workspace, broker and snapshot identifiers do not refer to a real deployment.
Task, insight, snapshot, Virtual Office fixture and disabled service-identity contracts use the same 1–128 character ASCII identifier
allowlist (`A–Z`, `a–z`, `0–9`, `.`, `_`, `:` and `-`) for tenant, project, workspace,
broker, task, run and snapshot IDs.

## Queue and lease contract

- Gold tasks route only to a dedicated `gold_research` queue/consumer group. Never
  publish them to the development task queue or allow cross-lane transfers.
- Resolve the workspace from the authenticated server-side identity binding. Reject
  caller-supplied tenant/workspace headers and mismatched task scope before enqueue.
- Enforce idempotency on `(tenant_id, project_id, idempotency_key)`. Repeated identical
  submissions return the original task; reuse with a different payload is a conflict.
- A worker claims a task with a time-bounded lease and a unique attempt/run ID. A
  heartbeat extends only its own unexpired lease. Expired leases may be reclaimed,
  but every attempt gets a new run ID and monotonic event sequence.
- Retry only classified transient failures, at most twice, before moving to a
  non-executing dead-letter state. `max_attempts` counts the initial attempt, so a
  value of 3 allows two retries. `max_runtime_seconds` is the per-attempt runtime cap;
  the attempt limit bounds total runtime to at most three times that cap. Expiration,
  authorization failure, schema failure, and budget exhaustion are terminal.
  Acknowledgment follows durable task/event
  persistence so a restart cannot silently erase confirmed activity.
- Cancel stops future model work and prevents publication. A worker that loses its
  lease cannot publish a completed insight. Outputs require evidence linking to the
  original immutable snapshot and remain proposals for human review.
- Apply per-tenant concurrency, token, runtime, and priority limits. Gold research
  cannot consume reserved capacity for deterministic Trading Pro market/risk services
  or the separate development queue.

## Enablement gates

Implementation remains disabled until P2 service identity and workspace mapping are
reviewed, P3 approved response fixtures and data provenance are available, and a
separate reviewed implementation proposal covers durable schema/migrations, queue
technology, lease recovery, audit retention, privacy filtering, and operator
cancellation. The current candidate is
[`TRADING_RESEARCH_RUNTIME_PROPOSAL_V1.md`](TRADING_RESEARCH_RUNTIME_PROPOSAL_V1.md);
it remains unapproved and does not authorize implementation. The
Virtual Office continues to display only persisted validated task events; synthetic
preview events never enter this queue.
