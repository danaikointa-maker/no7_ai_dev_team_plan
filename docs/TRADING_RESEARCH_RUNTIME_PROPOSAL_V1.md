# Gold research runtime proposal v1 — review required

**Status: proposal only; not approved or implemented.** This proposal advances the
disabled research contracts into a concrete implementation plan. It adds no
migration, queue, worker, model call, API route, service identity, or Trading Pro
request. Do not enable it until the gates below are approved.

## Recommendation

Use PostgreSQL as the authoritative task, run, event, insight, and outbox store. Use
the existing Redis service only for best-effort event fanout/wakeup after a database
commit. Workers claim tasks from PostgreSQL with short transactions and row leases;
they never treat a Redis message as authority to run or publish. This keeps durable
state and idempotency in one transaction domain while leaving the existing Redis
service available for the separate realtime pipeline.

This is a candidate for ADR-002, which currently leaves the queue/event transport
decision open. Review it against `docs/01_MASTER_BLUEPRINT.md` before implementation;
the master blueprint's Redis Streams processor flow is not silently replaced by this
proposal.

### ADR-002 reconciliation required

The proposal narrows the task-lane flow to **PostgreSQL commit/outbox first, then
Redis Streams delivery**. PostgreSQL owns accepted task state, leases, ordered event
history and idempotency; a stream message is a retryable notification and fan-out
transport, never permission to execute or proof that an event was durably accepted.
This makes task acceptance atomic with its first `queued` event and lets a worker
recover from duplicate, delayed, or missing stream notifications by querying durable
PostgreSQL state.

The master blueprint currently draws a more general
`Collector → Redis Streams → processor → PostgreSQL event history` flow, while
ADR-002 permits Redis Streams as queue/fan-out transport. These diagrams do not yet
settle which event classes may be buffered before persistence, how consumer
acknowledgment relates to the database transaction, or the recovery behavior after a
processor crash. Before implementation, the owner must either approve this
PostgreSQL-first task-lane exception and update the blueprint/ADR, or revise this
proposal to match a reviewed Redis-first ingestion contract with an equivalent
durable replay guarantee. Until then, neither flow is an accepted architecture.

## Transaction and worker flow

1. The API verifies the machine identity, exact route/scope policy, active workspace
   mapping, approved task type/agent, snapshot manifest and SHA-256 before accepting a
   submission. Identity and workspace requirements are defined in
   `docs/TRADING_PRO_AUTH_READINESS.md` and `docs/TRADING_RESEARCH_ORCHESTRATION_V1.md`.
2. In one PostgreSQL transaction, insert the task under a unique
   `(tenant_id, project_id, idempotency_key)` constraint and append its first durable
   `queued` event. If the key already exists, compare the canonical request digest:
   identical input returns the original task; different input returns conflict.
3. A worker claims one eligible task in a short transaction using row locking
   (`FOR UPDATE SKIP LOCKED`) and writes a fresh run ID, attempt number, worker ID,
   unguessable lease/fencing token, and `lease_expires_at`. Commit before calling a
   model. Only classified transient failures can be retried; `max_attempts` counts the
   initial attempt and caps the total at three.
4. Heartbeats extend a lease only when task ID, run ID, fencing token, and current
   unexpired lease all match. A reclaimed task gets a new run ID and fencing token.
   A worker with a stale lease cannot write an insight or terminal event.
5. Before each model call and before publication, check cancellation, expiry, attempt
   budget, per-tenant concurrency/token/runtime quota, workspace binding, and the
   snapshot artifact digest. Model output is advisory and must pass the strict
   `trading.insight.proposed.v1` validator and match the task's snapshot ID/hash.
6. In one transaction, persist the validated insight, terminal task/run state, and
   event/outbox rows. Commit before acknowledging work. If the worker crashes before
   commit, the lease expires and another worker can reclaim. If it crashes after
   commit, duplicate delivery resolves to the same durable terminal result.
7. A cancel request sets a durable cancellation marker and emits a state event. The
   worker checks it at heartbeat and publication boundaries. A provider call that
   cannot be interrupted may finish, but its result is discarded after cancellation
   or lease loss.

## Proposed durable records

These are logical table shapes, not migration instructions; the database review must
choose exact SQL types, indexes, constraints and partitioning.

| Record | Durable fields and constraints |
| --- | --- |
| `trading_research_tasks` | task ID; tenant/project/workspace/broker IDs; task type, agent, symbol/timeframe; snapshot ID and SHA-256; request digest; idempotency key; priority/status; created/expiry/cancel timestamps; attempt/runtime/token limits; unique tenant/project/idempotency key |
| `trading_research_runs` | run ID; task ID; attempt number; worker ID; fencing token; lease expiry; started/finished timestamps; final state; bounded failure class; usage counters; unique task/attempt and unique run ID |
| `trading_research_task_events` | event ID; task/run IDs; run sequence; scope; status; occurred time; bounded reason/detail; unique event ID and unique run/sequence |
| `trading_research_insights` | insight event ID; task/run IDs; scope; snapshot ID/hash; validated advisory payload; creation time; unique insight per accepted run |
| `trading_research_outbox` | event ID; bounded event envelope; created/delivered timestamps; retry count/next-attempt; unique event ID; no token, certificate, private key, prompt, or raw provider response |

Store only enough information to render and audit approved task activity. Do not store
the source market artifact again inside every run; reference its immutable ID/hash.
Use the task/event contracts as the payload boundary, with `additionalProperties`
rejected. Logs contain IDs, transition and reason codes only, not credentials or
unfiltered model text.

## State, retry and recovery rules

- The database is authoritative. Redis loss, duplicate notifications, or reordered
  fanout must not change task state; clients replay from the durable event cursor.
- Persist a state transition and its event atomically. Allocate sequence numbers under
  the task/run row lock so two workers cannot write the same sequence.
- Retry only transient provider/worker failures. Authorization, schema/snapshot
  mismatch, expiry, cancellation, quota exhaustion, and invalid output are terminal.
- On lease expiry, a recovery scanner either makes the task eligible for a fresh
  attempt or marks it failed/dead-lettered when the attempt budget is exhausted. The
  Virtual Office continues to use `failed` as the visible terminal event; a
  dead-letter reason is an operator-only queue disposition, never an extra agent
  activity state.
- Redis publication is an outbox consumer concern. Delivery is at least once and
  idempotent by event ID. A failed fanout cannot roll back the committed task event.
- Keep per-tenant queue depth, concurrent runs, token use, runtime, and priority caps;
  reserve capacity for market/risk services and the separate development lane.

## Retention and operations

Retention durations and deletion authority remain unset until ADR-006 is approved.
Until then, add no automatic task/event/insight deletion or pruning job. A future
operator interface must support cancel, inspect, retry disposition and dead-letter
review with audited actor/reason, but no operator action may bypass identity, workspace
scope, idempotency, attempt limits, or the advisory-only output boundary.

Operational signals should include queue depth/oldest age, expired leases, retries by
failure class, cancellation latency, dead-letter count, outbox lag, per-tenant budget
use, and worker heartbeat freshness. Metrics must not include tenant secrets, tokens,
private data, or free-form model output as labels.

## Approval gates before implementation

1. Keycloak + Vault PKI are provisioned and the certificate-bound client-credentials
   flow passes the acceptance checklist. The API verifies token issuer/audience/scope,
   certificate binding, service-account status, and the exact workspace mapping.
2. Concrete tenant/project/trading-workspace/broker IDs are approved for the `default`
   target. The word `default` alone is never an authorization binding.
3. Operator-approved sanitized Trading Pro responses and a provenance-checked snapshot
   artifact replace synthetic-only fixtures for the target environment.
4. ADR-002 approves the queue/event technology and transaction/replay boundary; ADR-006
   approves retention, export and deletion authority.
5. A separate implementation change provides reversible migrations, concurrent claim
   and lease-recovery behavior, cancellation/fencing behavior, outbox replay, audit
   filtering and failure-injection evidence. It must not connect to a broker or submit
   an order as an acceptance test.

Until every gate is recorded with evidence, keep the Gold research lane disabled and
the Virtual Office in explicit synthetic replay or no-events mode.
