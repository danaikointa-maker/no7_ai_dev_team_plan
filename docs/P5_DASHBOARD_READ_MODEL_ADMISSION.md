# P5 — Dashboard Read-Model Extension Admission

> **Status:** local, blocked-only design contract. It records the missing source, scope/RBAC,
> privacy/refusal, query/freshness, evidence, and Owner/Admin prerequisites for any dashboard surface beyond
> the P5.1/P5.2 persisted checkpoint page. It is **not** a source selection, data model, API response,
> route, database migration, materialized view, UI, poller, subscription, WebSocket service, runtime action,
> or approval result.

## 1. Purpose and fail-closed boundary

P5.1/P5.2 already expose exactly one project-scoped page of persisted P4.1 checkpoint metadata. The
admission contract makes the boundary around any *different* dashboard surface explicit before code can
silently widen it.

| Item | Role | What it cannot do |
| --- | --- | --- |
| `config/dashboard-read-model-admission.schema.json` | Defines the exact JSON shape of a versioned, blocked-only design record. | It cannot select a source, configure a query, or contain an implementation, event, payload, credential, route, or approval. |
| `no7_api.dashboard_read_model_admission` | Performs pure semantic checks, canonical SHA-256 binding, and returns the one blocked admission state. | It has no FastAPI router, database access, migration, query, materialization, UI, polling, subscription, WebSocket, worker, or dispatch import. |
| `validate_dashboard_read_model_admission` | Combines JSON Schema validation with the semantic validator. | It cannot grant a role, make an Owner/Admin decision, collect evidence, or promote a dashboard capability. |

A valid in-memory record can return only
`blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence`. That value is not a capability token,
a data-access result, or evidence that any future panel is safe to build.

The schema uses `additionalProperties: false` throughout. The semantic layer repeats exact nested-field,
canonical-order, fixed-state, opaque-reference, and digest checks so callers that invoke the pure helper
directly also fail closed rather than treating a Python-only or expanded structure as a valid JSON contract.

## 2. Existing P5/P4 authority remains unchanged

The admission design is not an additional authoritative read model. It fixes the current P5 binding to:

| Current boundary | Fixed value |
| --- | --- |
| Existing board data | `local_control_run_snapshots` only |
| Existing board scope | one project per HTTP request |
| Existing board output | persisted local-control metadata only |
| Existing board transport | HTTP read-only |
| WebSocket and live progress | unavailable |
| P4.2/P4.3 design records | not authoritative dashboard data |

Therefore it cannot turn a P4.2/P4.3 design requirement, a `stream_state` marker, a P4.1 `run_id`, a U14
control record, an approval label, or the absence of a row into task execution, worker liveness, queue state,
activity, assignment, approval outcome, or a live stream.

The existing `GET /api/v1/projects/{project_id}/control-events/board` response and its P5.2 bounded
`limit`/`offset` page behavior remain unchanged. This contract adds no query parameter, cursor, retry loop,
poller, subscriber, remote search, or inferred freshness/lifecycle claim.

## 3. Six surfaces deliberately remain blocked

Every record must contain exactly these six entries in this order. For every one, authoritative source,
scope/RBAC, safe projection, refusal behavior, and implementation are fixed to `not_selected` or
`not_implemented`.

| Blocked surface | Why the existing board is insufficient |
| --- | --- |
| `campus_or_tenant_aggregate` | P5 has no cross-project or aggregate authority, aggregate scope rule, or non-disclosure policy. |
| `task_or_worker_inspector` | P5/P4 do not provide task/worker runtime facts or an inspector-safe projection. |
| `activity_or_log_timeline` | The checkpoint page is not an activity log and raw event/log data is not an approved dashboard source. |
| `remote_search_or_alerts` | No remote filter/search, alert source, query semantics, or notification policy is selected. |
| `roles_or_assignment_view` | Existing read access does not define a display-safe role or assignment model. |
| `approval_console` | Stored local-control event kinds do not expose a decision result or authorize a console. |

The contract does **not** choose a candidate source on behalf of a later implementation. A later proposal must
name one separately reviewed *persisted* authoritative source and its materialization/retention semantics; a
future route or UI must not use a runtime, WebSocket, browser, worker, source tree, log stream, or P4.2/P4.3
design record as a shortcut.

## 4. Scope, privacy, query, and refusal prerequisites

The currently valid record carries only fixed missing-contract states. It sets the following requirements and
non-claims:

- If a later surface is project-scoped, it must reuse the existing project-RBAC boundary; aggregate scope RBAC
  remains unselected.
- Refusal must be non-disclosing: a caller without the later surface's required scope cannot learn another
  project, tenant, aggregate, task, worker, approval, or log exists.
- The read remains non-mutating. It creates no audit row, approval, task, assignment, materialization, queue,
  worker, subscription, or external action.
- Safe projection is unselected, while raw event payload; actor identity and approval outcome; opaque document,
  source, artifact, command, and credential data; worker/log/identity/test data; and cross-project payload are
  explicitly excluded.
- Server filter, ordering, freshness, empty-result, and pagination/cursor semantics are all unselected. A
  later panel must state those semantics rather than claiming that an empty, stale, or partial result means
  inactive, complete, assigned, approved, or live.

A privacy filter is also `not_implemented`. The design validator is not a runtime redaction layer and cannot
be used as proof that a future implementation enforces these exclusions.

## 5. Evidence and Owner/Admin promotion gate

Each valid record holds five opaque labels for evidence that is still missing. The labels are bounded references,
not host paths, source locations, logs, credentials, or proof that the evidence exists. Every collection state
is fixed at `not_collected`.

| Required future evidence slot | Collection mode | Required later decision/evidence |
| --- | --- | --- |
| `authoritative_persisted_source_and_materialization` | Owner manual policy review | A selected persisted authority, scope, retention/materialization, and why it is safe to project. |
| `scope_rbac_and_non_disclosure_refusal` | Owner manual policy review | Exact project/aggregate scope checks and refusal behavior that does not disclose inaccessible data. |
| `safe_projection_and_privacy_refusal` | Owner manual policy review | Selected safe fields plus negative leakage/refusal cases for excluded data. |
| `query_order_freshness_empty_semantics` | Owner manual policy review | Filter/order/freshness/empty/pagination or cursor semantics without a fabricated live-state claim. |
| `owner_product_browser_accessibility_review` | Owner manual browser/accessibility review | The approved surface's product and browser/accessibility acceptance plan/results. |

The separate authorization gate remains `not_recorded`. `admin` and `owner` only identify who could make a
later scoped decision; neither role receives dashboard data or implementation authority from this record. Its
scope is intentionally one dashboard-extension contract and one persisted authoritative source, preventing a
single generic approval from silently covering a new surface or source.

## 6. Deliberately absent capability

The implementation constraints remain fixed to these states:

- route registration, database migration, read-model materialization, and polling/subscription are not created;
- WebSocket and live progress are unavailable;
- worker/runtime and source/model/shell/test capability are disabled; and
- external dispatch is disabled.

No admission record is persisted by this work. No OpenAPI operation, API handler, response schema, database
table, migration, dashboard component, request, background process, evidence artifact, or authorization action
is added. In particular, a SHA-256 digest binds the proposed blocked design and opaque future-review labels; it
does not bind a selected source, collected evidence, or approval.

## 7. Local test scope and promotion barrier

`apps/api/tests/test_dashboard_read_model_admission.py` checks a fully blocked record, the canonical digest,
canonical surface/evidence/Owner ordering, direct-call JSON-shape refusal, source/completion/evidence/route
claim rejection, and the absence of an admission route. The CI JSON parsing gate includes the schema.

Those tests do **not** prove that a campus/tenant aggregate, worker/task inspector, activity/log timeline,
remote search/alert, roles/assignment view, approval console, privacy filter, authoritative persisted source,
RBAC policy, browser, or Owner/Admin approval exists. They do not collect any evidence or turn P4.2/P4.3 into
live-state input.

Before one of the six surfaces can be proposed for implementation, a separate versioned contract must first
record its persisted authority and materialization scope, scoped RBAC plus non-disclosing refusal behavior,
safe projection/privacy exclusions and negative tests, query/order/freshness/empty semantics, retained review
evidence, and a scoped Owner/Admin decision. That later contract needs its own implementation, route/UI,
security/refusal tests, and independently authorized acceptance work; this blocked admission design does not
satisfy any of those gates.

The downstream [P5.3 demo/E2E pilot admission](P5_DASHBOARD_DEMO_E2E_ADMISSION.md) records only that
P5.3's model/pilot/truthfulness/workflow prerequisites are also absent; it does not promote this record or
create a demo. See [the current P5 persisted board boundary](P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md),
[P4.2 transport design](P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md),
[P4.3 verification design](P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md), and
[security notes](SECURITY_NOTES.md) for the adjacent contracts this record does not override.
