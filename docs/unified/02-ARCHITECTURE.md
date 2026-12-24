# Unified architecture — current evidence and proposed boundaries

Snapshot 2026-12-24, baseline `1151c52`. This is **PROPOSED**, not an accepted
ADR, deployed topology, API specification, or migration authorization. The canonical
plan is [01-MASTER-PLAN.md](01-MASTER-PLAN.md).

## Observed boundaries

- No7 FastAPI has tenant/project membership and project records in
  [`models.py`](../../apps/api/no7_api/models.py), scoped routes in
  [`projects.py`](../../apps/api/no7_api/projects.py), and OIDC verification in
  [`auth.py`](../../apps/api/no7_api/auth.py). Source presence is not target acceptance.
- Unified Work runtime-task records and local control events are bounded control
  metadata, not an executing queue, real worker status, or general mutable task store.
  See [`P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md`](../P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md).
- Local advice uses opt-in loopback 4B inference after project authorization and
  a requested audit; it is not a worker or approval. See
  [`LOCAL_OLLAMA_ADAPTER.md`](../../apps/api/no7_api/LOCAL_OLLAMA_ADAPTER.md).
- Existing gateway contract routes `/api/v1` to No7 and other `/api` paths to
  Kanbo; `/ws` is intentionally denied. This is not evidence of a running gateway.
  See [`UNIFIED_GATEWAY_CONTRACT.md`](../UNIFIED_GATEWAY_CONTRACT.md).
- Local Kanbo has its own app/storage; local Lamplark has a scripted world. Neither
  is proven integrated, licensed for redistribution, or authoritative for live work.
  See [scoped template seams](06-INTEGRATION-SEAM-INVENTORY.md) for source evidence.

## Target responsibilities (proposal)

| Boundary | Proposed responsibility | Required before implementation |
| --- | --- | --- |
| Browser shell and views | One user/project context; Kanbo management and Lamplark office render permitted server state | license/provenance, session design, cross-view UX/accessibility tests |
| No7 API / policy | Enforce actor, tenant and project access for reads, mutations and subscriptions | accepted role mapping, RBAC denial/isolation tests, audit failure policy |
| Authoritative data | One owner for projects, mutable tasks, agents, approvals and audit; all views refer to canonical IDs | ownership decision, schema/version and persistence contract, data migration and rollback |
| Worker execution | Isolated approved project workspace and limited tools; workers report verifiable state | sandbox, atomic claim/lease/fencing, budgets, cancellation/expiry, recovery and approval |
| Realtime | Project-authorized events and snapshot/replay from a consistent durable source | delivery semantics, ordering, transactional publication, subscription and reconnect tests |
| Models | Project policy chooses permitted provider/data; advice remains untrusted | retention, local-model trust/network policy, distributed concurrency and rate limits |

These are logical responsibilities, **not** a decision to combine all components
into one process. A shared database must not turn separate stores into conflicting
task engines. User-provided text can contain secrets despite heuristic filtering.

## Decision conflict requiring owner/architect review

The current [`UNIFIED_GATEWAY_CONTRACT.md`](../UNIFIED_GATEWAY_CONTRACT.md) describes
Kanbo as owner of command/project/approval state and serves Kanbo's existing task
API. The current master request says shared data and **no separate task engine or
registry**. These cannot be treated as already reconciled. Propose No7 as canonical
authority, but do not modify routing or delete Kanbo storage until source/license,
existing data ownership, migration, dual-write avoidance, rollback, and approvals
are understood. Existing namespace mapping remains a gateway contract only; it
does not establish data ownership or authorization by itself.
The [owner decision preparation](04-AUTHORITY-DECISION.md) compares authority
options and outlines cutover/recovery gates; it remains a proposal.

## Unresolved options and failure behavior

1. **Browser identity:** OIDC-backed server session vs browser token strategy.
   Server session needs CSRF/origin/session lifecycle; token strategy needs secure
   storage and renewal. Both need server authorization, expiry/revocation behavior
   and no identity bypass between views. No choice is approved.
2. **Event delivery:** SSE fits server-to-browser updates; WebSocket supports
   bidirectional interaction but expands session/origin and subscription risks.
   Neither is selected. A disconnect requires authenticated snapshot + ordered replay;
   expired cursor must request a fresh snapshot, never silently claim completeness.
3. **Data transfer:** one-time import/cutover vs reversible adapter coexistence.
   Any coexistence must define single-write ownership and reconciliation; rollback
   after new writes requires an approved recovery plan, not an assumed schema downgrade.
4. **Agent presence:** absent heartbeat or unconfirmed assignment must not appear as
   active work. Freshness thresholds, OFFLINE versus UNKNOWN and permitted details
   need contract and tests; do not infer status from the current control ledger.
   See the unapproved [worker contract proposal](05-WORKER-CONTRACT-PROPOSAL.md).

## Verification gates

Use synthetic data in an isolated target: exercise allowed/denied/cross-project
requests; database persistence and transaction failures; duplicate/conflicting event
and reconnect behavior; stale workers; audit failures; session expiry; startup and
restore. Browser, API, DB, security and independent review evidence must be recorded
separately. No percentages or production readiness follow from this document.