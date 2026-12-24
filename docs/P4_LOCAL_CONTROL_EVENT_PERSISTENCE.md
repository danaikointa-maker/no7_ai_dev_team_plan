# P4.1 — Local Control-Event Persistence Contract

> **Status:** implemented locally as a bounded control-plane persistence seam. It is not a worker runtime,
> queue, scheduler, WebSocket service, source/artifact reader, model/shell/test interface, Kanbo mutation,
> external dispatcher, host action, deployment action, or external-service integration.

## 1. Scope and deliberate separation

P4.1 persists a small, authenticated event ledger for existing U14 Unified Work runtime-task **control
records**. A U14 record is still fixed at `registered_not_enqueued`; the P4.1 `run_id` is only a logical
metadata stream identifier and must never be interpreted as a worker run or execution authorization.

Three contracts remain distinct:

| Contract | Boundary | P4.1 treatment |
| --- | --- | --- |
| `config/event-schema.json` | future worker-event-v1 producer contract | **Not wired** to a route, queue, worker, or runtime by P4.1. |
| `config/cross-project-event-envelope.schema.json` | signed, allow-listed Kanbo projection transport | Existing Phase A boundary; not reused or broadened. |
| `config/local-control-event-envelope.schema.json` | human-authenticated local control-plane ledger | The only new P4.1 write contract. |

The P4.1 namespace is finite: `control.run.opened`, `control.review.recorded`,
`control.approval.requested`, `control.approval.resolved`, and `control.run.closed`. Payloads are exact,
small state maps. They accept no free text, source reference, artifact/log reference, command, credential,
agent ID, worker data, test result, URL, network instruction, or dispatch instruction.

## 2. Identity, idempotency, and order

Each submitted envelope contains a producer UUID `event_id`, a locally bounded `ucr_…` stream ID, an existing
`urt_…` U14 task identity, a correlation UUID, a client `occurred_at` timestamp, and a non-negative `sequence`.
The server validates the JSON Schema and typed payload, normalizes the timestamp to UTC, canonicalizes the
safe envelope, and stores its SHA-256 digest.

| Invariant | Enforced result |
| --- | --- |
| `event_id` already exists with the same tenant/project and canonical digest | `200` / `storage_state: duplicate`; no second event, cursor advance, snapshot update, or audit row. |
| `event_id` is reused with a different digest or scope | `409 local_control_event_conflict`. |
| First event of a `(tenant, project, run_id)` stream | Must be sequence `0` and `control.run.opened`. |
| Later event | Must be exactly `last_sequence + 1`; earlier values are stale and later values are a gap. |
| Run binds to a different U14 task | `409 local_control_event_run_binding_conflict`. |
| Run has a persisted `control.run.closed` event | New event IDs are refused; exact retries still deduplicate. |

The write handler locks the scoped project row and commits the immutable event, cursor update, current snapshot,
and one redacted audit row in the same database transaction. Therefore a validation/sequence/RBAC refusal has no
partial ledger state; a duplicate never creates an extra audit transition. The design intentionally favors
contiguous, retryable local streams over accepting a missing sequence and silently pretending history is complete.

## 3. Durable tables and bounded checkpoint

Migration `20261202_11_local_control_events` creates these project/tenant-scoped tables:

| Table | Role | Bounded rule |
| --- | --- | --- |
| `local_control_events` | Immutable, ordered safe history; UUID primary key is the idempotency key. | Canonical envelope is capped at 4 KiB; `(tenant, project, run_id, sequence)` is unique. |
| `local_control_run_cursors` | Last accepted sequence/event, stream binding, contiguous event count and open/closed stream marker. | One row per project/run; `event_count = last_sequence + 1`. |
| `local_control_run_snapshots` | Latest server-generated checkpoint metadata, digest and last safe event identity. | One row per project/run, updated in the same transaction; it contains no event body or executable state. |

The snapshot derives every runtime-facing state as fixed deny-by-default metadata: `runtime_authorization_state`
is `not_authorized`, queue admission is `not_admitted`, queue/assignment are `not_created`, worker/execution/
external dispatch are `disabled`, and source access is `not_granted`. A payload value such as
`approval_state: approved` is only a recorded human metadata observation; it cannot alter these fixed fields.

P4.1 adds **no delete, prune, archive, or retention job**. Durable event history remains append-only. The one-row
checkpoint avoids unbounded snapshots, while a future retention/export decision remains subject to ADR-006 and
Owner approval.

## 4. Read, replay, and cursor semantics

P4.1 exposes ordinary authenticated HTTP reads only:

| Route | Semantics |
| --- | --- |
| `POST /api/v1/projects/{project_id}/control-events` | Append one validated local envelope atomically. Request shape is `{ "event": { … } }`. |
| `GET /api/v1/projects/{project_id}/control-events/board` | P5.1-only bounded project index of the existing safe checkpoint rows; it writes neither audit nor state and explicitly has no live-progress claim. |
| `GET /api/v1/projects/{project_id}/control-events/runs/{run_id}/snapshot` | Read the current bounded checkpoint; it writes neither audit nor state. |
| `GET /api/v1/projects/{project_id}/control-events/runs/{run_id}/replay?after_sequence=-1&limit=…` | Read a bounded ascending page strictly after the supplied sequence (default `-1` starts at the opening event). |

A response returns a server-derived cursor triplet: `run_id`, `after_sequence`, and `after_event_id`. It is
**positional metadata, not a bearer token or authorization grant**. Every request rechecks tenant/project RBAC,
scopes SQL queries to the route's project, verifies that an anchor sequence exists, and refuses a cursor beyond
the current checkpoint. No data is selected from a client-supplied project, source, artifact, or actor reference.

The replay response also says `transport_state: http_read_only` and `websocket_state: not_available`. The
[P4.2 blocked-only transport design](P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md) now records the still-unresolved
authentication/session, exact-origin, project/run subscription-RBAC, snapshot/subscription atomicity, privacy, and
reconnect evidence gates. It does not register a WebSocket route or select a credential/session/origin policy.
The [P4.3 blocked verification design](P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md) now records the unexecuted
replay/reconnect/order/privacy/isolation/backpressure/load matrix; separately authorized acceptance remains required
beyond these local persistence tests. P5.1 may index the already-safe checkpoint rows through ordinary
HTTP, but its [authoritative dashboard read model](P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md) is deliberately
separate from P4.2/P4.3: it has no WebSocket, live activity, worker progress, or transport-acceptance claim.

## 5. RBAC and privacy

- **Append:** direct project Owner, or inherited tenant Owner/Admin/Super Admin only. Direct Developer,
  Reviewer, and Viewer receive `403 local_control_event_role_insufficient`.
- **Read:** direct active project members may read the deliberately safe event/checkpoint metadata; inherited
  tenant Owner/Admin/Super Admin may read. Everyone else receives non-disclosing `404 project_not_found`.
- **Binding:** every event must reference a U14 task in the same tenant/project. The implementation checks the
  task identity without loading or echoing its opaque document.
- **Output:** event history excludes `recorded_by`; the checkpoint contains only fixed state, IDs, timestamps,
  event type, count, and digest. The separate audit row stores only safe envelope identity/digests and passes
  through the existing redactor.
- **Writes:** suspended tenants and archived projects are refused before event persistence.

## 6. Tested local evidence

`apps/api/tests/test_local_control_events.py` verifies atomic event/cursor/snapshot/audit persistence, exact
idempotency, inherited-manager append, reader visibility, ordered paged replay, P5.1 bounded persisted-board
index/empty-page/privacy/project-isolation/read-only behavior, closed-stream refusal, stale/gap refusal, global
event-ID conflict, outsider concealment, no write route, and no partial rows on refusal.
`test_local_control_event_contract.py` verifies schema separation and rejection of worker/source/command fields;
`test_local_control_events_migration_sqlite.py` smoke-tests disposable SQLite upgrade/downgrade and PostgreSQL DDL
compilation.
