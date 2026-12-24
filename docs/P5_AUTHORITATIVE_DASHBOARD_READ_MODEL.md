# P5.1/P5.2 — Authoritative Persisted Dashboard Read Model

> **Status:** P5.1 implements one bounded, project-scoped, HTTP-only index of persisted P4.1 checkpoint
> metadata. P5.2 adds only manual bounded page controls, local current-page filtering, a Thai/English
> panel-language fixture, and responsive/accessibility markup around that same index. The separate
> [P5 dashboard read-model extension admission](P5_DASHBOARD_READ_MODEL_ADMISSION.md) and
> [P5.3 demo/E2E pilot admission](P5_DASHBOARD_DEMO_E2E_ADMISSION.md) are blocked-only prerequisite
> contracts; neither selects a source/pilot nor adds dashboard capability. No P5 slice is a worker/task runtime
> board, activity feed, approval console, event subscription, WebSocket service, or evidence that P4.2/P4.3
> transport or acceptance work exists.

## 1. Narrow purpose

P5.1 adds exactly one read model:

```text
GET /api/v1/projects/{project_id}/control-events/board
```

It makes the existing P4.1 one-latest-checkpoint-per-local-logical-run rows available as a single
project page. The route is intended to let a dashboard say only what is durable and safe to say:
which P4.1 checkpoint rows exist for this project, and the metadata already projected by those rows.

It does **not** aggregate a campus or tenant board, join opaque U14 documents, read raw event bodies,
construct a task lifecycle, infer a worker's progress, or turn a control-ledger `run_id` into an
executing run. There is no demo fallback. A successful empty response is a real statement only about
this table and this scoped page; it is not a statement that the project is idle or has no work.

## 2. Authoritative source and response contract

The handler reads only project- and tenant-scoped `local_control_run_snapshots` records created by
P4.1. It does not query P4.2/P4.3 design records, a WebSocket, a queue, a worker, a browser session,
a host, a gateway, a source tree, or an external system. It returns the existing
`LocalControlRunSnapshotRead` safe projection unchanged under `snapshots`.

```json
{
  "board_state": "persisted_local_control_metadata_only",
  "source_state": "local_control_run_snapshots",
  "transport_state": "http_read_only",
  "websocket_state": "not_available",
  "live_progress_state": "not_available",
  "total_persisted_snapshots": 0,
  "limit": 25,
  "offset": 0,
  "snapshots": []
}
```

The values are intentional safety assertions:

| Field | Meaning | It does **not** mean |
| --- | --- | --- |
| `board_state` | This is persisted local-control metadata only. | A task/worker board, queue state, or lifecycle authority. |
| `source_state` | The page came from P4.1 checkpoint rows. | A subscription, log stream, P4.2/P4.3 result, or external projection. |
| `transport_state` | The request/response was ordinary authenticated HTTP. | A stream that can resume, subscribe, reconnect, or fan out. |
| `websocket_state` | WebSocket is unavailable. | That a future `/ws` design is implemented or authorized. |
| `live_progress_state` | Live progress is unavailable. | Idle, active, complete, failed, queued, assigned, or executing. |
| `total_persisted_snapshots` | Count of scoped checkpoint rows at this read. | Count of worker jobs, task completion, or all project activity. |

Each nested snapshot is the P4.1 redacted safe checkpoint. In particular, `stream_state: open` means
only that no `control.run.closed` metadata envelope has been persisted for that **local control
stream**; it is not an open worker process. `last_event_type: control.approval.resolved` names a
persisted event kind only. It does not expose the payload's approved/rejected value, authorize any
risk, or indicate that execution is permitted.

## 3. Bounds, ordering, and empty pages

The route uses the standard collection limits: `limit` is `1..200`, `offset` is `>= 0`, and the P5.1
default is `25`. Rows are ordered by persisted checkpoint `updated_at` descending, then checkpoint
UUID descending for a deterministic tie-breaker. `total_persisted_snapshots` is calculated within the
same tenant/project scope as the page.

The API supports `offset` so a bounded HTTP reader never needs an unbounded response. P5.2 keeps the
server `limit` fixed at `25`: the first selection sends `?limit=25`; a manually selected later page adds
a non-negative integer `offset`. The browser derives **previous** and **next** only from the parsed page
and its scoped `total_persisted_snapshots`: it cannot move below zero and disables next when the current
returned rows already reach that total. It does not probe a speculative empty successor.

That total is still only the total observed in this individual HTTP response. A concurrent durable append
or removal can change a later response; P5.2 creates no cursor, snapshot-consistency, stream, retry loop,
or live-update promise. The API parameters remain exactly `limit` and `offset`—P5.2 does not invent a
remote search, marker, task, lifecycle, approval, or activity filter.

The P5.2 search text and `open`/`closed` selector are deliberately **browser-local filters over the safe
snapshots already returned in the current page**. They neither fetch another page nor change the URL or
request query. `open`/`closed` remains a stored local-control marker, not a task, worker, queue, approval,
or execution state.

| Result | Meaning |
| --- | --- |
| `200` with `snapshots: []` and total `0` | No persisted P4.1 checkpoint exists in the project. No activity/runtime conclusion follows. |
| `200` with an empty page and nonzero total | The requested offset currently has no scoped rows. It is not a live-state conclusion. |
| `422` | The UUID path or pagination query does not satisfy the declared shape/bounds. |
| `404 project_not_found` | The project does not exist **or** the caller is not entitled to learn that it exists. |

There is no `has_more` promise, cursor, stream marker, long-poll, retry loop, or subscription. The
response is a bounded observation of durable records, not a coherent live monitoring snapshot.

## 4. RBAC, privacy, and refusal boundary

The route reuses P4.1's read boundary on every request:

- Direct active Project Owner, Developer, Reviewer, and Viewer may read safe checkpoint metadata.
- A tenant Owner, Admin, or Super Admin without a direct project role inherits read access.
- A direct project role takes precedence; its members can read but do not gain a write privilege from
  this GET route.
- Non-members and ordinary tenant members without a direct project membership receive non-disclosing
  `404 project_not_found`.
- The route has no POST/PATCH/PUT/DELETE counterpart. A read neither writes an audit row nor changes
  an event, cursor, snapshot, task, approval, queue, worker, or external system.

All SQL predicates include both the route project's tenant ID and project ID. The output does not
include event `payload`, `recorded_by`, requester/approval identity, opaque U14 `document`, source or
artifact data, command, credential, URL, agent/worker identity, worker log, test result, browser or
host information. The fixed P4.1 deny-state fields remain visible only as fixed metadata:
`not_authorized`, `registered_not_enqueued`, `not_admitted`, `not_created`, `disabled`,
`not_granted`, `not_reserved`, and `not_allocated`.

## 5. Dashboard behavior

`apps/dashboard/src/App.tsx` leaves the token in component memory and loads this route only after the
operator clicks **Checkpoints** on a project returned by their existing scoped Projects list. The panel
validates the project UUID before composing the path, accepts only the exact persisted-only response
state, and renders only a narrowed selection of safe checkpoint fields. A response whose `limit` or
`offset` does not match the requested bounded page is malformed. A sequence guard ignores an older
response after an operator selects a different page/project or clears/replaces the token. A malformed,
refused, or unavailable response is an error panel, not an empty board or invented progress. Clearing
or replacing the token clears the displayed board and local filter.

The panel is intentionally not tied to the 30-second readiness poll. It labels the stored
`open`/`closed` marker as a marker, shows `LIVE PROGRESS · NOT AVAILABLE`, and states that it has no
WebSocket, worker progress, execution status, activity log, or approval decision. It does not replay
raw events and sends no mutation request.

P5.2 presents a labelled fieldset for the page-local filter, visible previous/next buttons, a polite
page/result announcement, a table caption, column scopes, and a focusable labelled horizontal table
viewport. At narrow widths the table remains horizontally reachable instead of silently dropping
columns; focus-visible styling and the existing reduced-motion rule are retained. The small Thai/English
selector changes **this persisted-board panel's fixture labels only**. It is not a claim that the entire
dashboard is localized, that assistive-technology/browser acceptance has been collected, or that a task
state is available in either language.

## 6. Local test evidence and explicit non-claims

`apps/api/tests/test_local_control_events.py` verifies an empty valid page, bounded/default paging,
P4.1 viewer read access, project isolation, outsider concealment, output redaction, refusal of invalid
pagination, method absence, and zero persistence/audit side effects from reads.
`apps/dashboard/src/localControlBoard.test.ts` pins UUID/path construction, offset normalisation,
previous/next boundaries based on the scoped total, strict persisted-only response parsing, safe-field
narrowing, page-local safe-field filtering, Thai/English copy completeness, empty-versus-invalid
distinction, fixed deny-state checks and timestamp rendering. `test_dashboard_endpoints.py` pins the
browser's only board query parameters (`limit`/`offset`) to OpenAPI and checks the source-level local
filter/language/focus/table-viewport fixture; `test_route_surface.py` pins the GET route.

Those local tests do not prove a worker exists, a task executed, a human approved an action, a live
stream works, an origin/session policy was selected, a gateway/browser/host accepted traffic, or a
P4.3 scenario/evidence/measurement was run. P4.2 and P4.3 remain blocked design records and `/ws`
remains unregistered.

## 7. Post-P5.2 extension admission is blocked

The [dashboard read-model extension admission contract](P5_DASHBOARD_READ_MODEL_ADMISSION.md) records the
preconditions for a *different* dashboard surface without widening this route or panel. It has one valid
state only: `blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence`.

It lists campus/tenant aggregate, task/worker inspector, activity/log timeline, remote search/alerts,
roles/assignment view, and approval console as six canonical blocked surfaces. None has a selected source,
RBAC scope, safe projection, refusal behavior, query/freshness semantics, implementation, collected evidence,
or Owner/Admin decision. P4.2/P4.3 designs remain explicitly non-authoritative dashboard data.

The contract creates no route, database migration/materialization, poller/subscription, WebSocket/live state,
worker/runtime, source/model/shell/test path, external dispatch, persisted evidence, or UI. Before any one
surface can proceed, a separate versioned persisted-authority/RBAC/privacy/refusal contract and scoped
Owner/Admin evidence/decision are required; see the admission document for its exact promotion barrier.

## 8. P5.3 demo and E2E admission is blocked

The [P5.3 dashboard demo/E2E pilot admission](P5_DASHBOARD_DEMO_E2E_ADMISSION.md) keeps the next roadmap
item equally fail-closed. It records no authoritative persisted event/approval model, no pilot tenant/project/
repository, no demo label/copy, no synthetic fixture, and no browser or E2E result. A demo may never be inferred
from the existing P5 board or presented as live state.

The P5.3 preparation fixes demo UI/fixture, route, migration/materialization, E2E runner, browser automation,
polling/subscription, WebSocket/live progress, worker/runtime, source/model/shell/test, and external dispatch to
not-created/disabled states. Before a demo or E2E workflow can be proposed, the selected persisted model, pilot,
truthfulness labeling/refusal behavior, scoped RBAC/privacy, workflow/test-data/cleanup design, evidence, and
Owner/Admin decision must all be separately recorded and authorized.

## 9. P6.1/P6.2 virtual-office admissions are blocked

The [P6.1 scene-architecture admission](P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md) records that the
frontend source/provenance/license, asset/derivative permission, build/base-path, and scene architecture remain
unselected; the future `/office` map is contract-only and not host-accepted. It cannot import source, install a
dependency, build a frontend, or create a scene, asset, UI, route, or browser runtime.

The [P6.2 virtual-office projection admission](P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md) prevents the P5 board
from becoming a worker/task visualization by implication. It fixes P4.1 local control data and P4.2/P4.3 designs
as non-authoritative for office state, while persisted worker/task authority, ordered input, safe visual
projection, mapping, stale/unavailable behavior, source/assets, evidence, and Owner/Admin approval remain
unselected.

Neither record creates a reducer, Phaser scene, asset, marker, UI, route, browser, poller/subscription,
WebSocket, live progress, worker/runtime, or dispatch. No visual may infer activity or let a demo silently
substitute for live state. A separate versioned and authorized persisted-state/source/asset/projection contract
is required before P6 code or browser acceptance can be proposed.
