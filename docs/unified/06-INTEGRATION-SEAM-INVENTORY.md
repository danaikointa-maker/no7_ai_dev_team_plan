# Authorized template integration seam inventory

**Scoped source inspection, not deployment acceptance.** The owner identified the
local Kanbo and Lamplark directories as canonical and permitted inspection,
modification, build and project deployment, but did not authorize redistribution
of source or assets. This document paraphrases observations and contains no
template source/assets. Independent license review and target-specific deployment
approval remain open. No application, worker, model or database was run here.

## Observed seams

| Area | Source observation | Integration implication / open question |
| --- | --- | --- |
| Kanbo identity | `resource/07-kanbo/lib/auth.ts` implements its own cookie-backed session, users and workspace membership lookups. | No shared No7 identity/session mapping has been established. A common gateway alone does not merge identities or roles; choose and test a server-side mapping. |
| Kanbo project writes | `resource/07-kanbo/app/api/projects/route.ts` authorizes workspace membership and inserts a Kanbo project. | Existing project creation is not No7 project creation; define identity mapping, authority and migration before redirecting or disabling writes. |
| Kanbo task writes | `resource/07-kanbo/app/api/tasks/route.ts` checks project access, advances a project task sequence, writes task-related records and produces activity/notifications. | It is an independent mutable task path, not a No7 API adapter. Preserve semantics and assess transaction/recovery before any cutover; no live data was inspected. |
| Office state | `resource/134-lamplark/lib/office/world.ts` advances a local world, while `lib/office/runtime.ts` selects a scripted plan. | This is simulation, not worker telemetry. A real projection must not treat its local task progress or animation as authoritative. |
| Office persistence | `resource/134-lamplark/lib/storage.ts` uses browser storage; `lib/store.tsx` loads/saves the local world. | Replacing storage alone would not remove simulation or establish project authorization. Migration, privacy and view/session boundaries need separate design. |
| Office demo | `resource/134-lamplark/lib/app.config.ts` currently enables autoplay. | Must explicitly separate demo from live mode before any production-facing presentation; switching a flag alone does not implement live mode. |
| Office gateway path | `resource/134-lamplark/next.config.ts` has no configured `/office` base path. | Existing gateway contract requires that base path; assets, navigation, APIs and direct/deep links require build/browser acceptance before use. |

These observations reflect source files inspected on 2026-12-24, not an audit of
all write paths, runtime configurations, deployed services or data. In particular,
do not infer that a route is active or that other task/worker write paths are absent.

## Proposed sequence; no implementation authorization implied

1. Decide task/project authority and read-only coexistence/cutover strategy using
   [04-AUTHORITY-DECISION.md](04-AUTHORITY-DECISION.md); inventory **all** writers,
   including existing worker/automation paths, before fencing or migration.
2. Select identity/session and tenant/project mapping; verify expiry, revocation,
   CSRF/origin where relevant, authorized and cross-project reads/writes end-to-end.
3. Define an authorized No7 read model with explicit freshness, unavailable and
   simulation states; keep controls disabled until a separately accepted worker
   contract and host sandbox exist. Do not relabel synthetic office state as live.
4. Design the Kanbo adapter against the chosen canonical API, preserving transaction,
   audit and error semantics and mapping IDs with a documented rollback. No dual
   authoritative task writes. Real data migration requires separate approval.
5. Prepare `/office` path integration and browser/build checks in an isolated setup.
   Node/npm were not found in PATH and office dependencies were absent during this
   inspection; installation and script execution need their own safe environment
   review. No network install or application start was performed.

Acceptance remains the [integration matrix](03-INTEGRATION-MATRIX.md); every
target/browser/real-identity/worker check is NOT_RUN until evidenced separately.

## Batch 077 — First Kanbo adapter slice (proposed)

Render the original Kanbo Board and Task Detail as UI-only components beneath
the existing No7 shell. Inject project selection, read state and mutation
callbacks. Do not mount Kanbo setup/login, its mutable API, or its worker.
Reuse the existing No7 client contract instead of a separate task service:

| UI action | No7 contract | Scope |
| --- | --- | --- |
| Open board | `GET /api/v1/projects/{project_id}/tasks?limit=50&offset=…` | Server order; show pagination, not a complete-board total. |
| Open task | `GET /api/v1/projects/{project_id}/tasks/{task_id}` | Match the returned project/task IDs; ignore a late result after project change or token clear. |
| Create | `POST` to the collection with `{title}` | Use the response and reload the first page; do not invent IDs or retry an uncertain write automatically. |
| Rename | `PATCH` to the detail route with `{title, version}` | Use the returned version; on conflict, reload before retrying. Keep RBAC and audit in No7. |
| Move, reorder, delete, assign, show Timeline | No supported mutation/metadata in this slice | Keep controls unavailable; do not maintain a parallel browser/DB state. The current central-task model permits `backlog` only. |

Preview tests should cover project switch and token clear while a read is in
flight, read-only roles, wrong-project denial, stale version, failed-save
recovery and persisted reload. Existing API regressions are not evidence that
the original Kanbo UI is integrated. Keep the current No7 Dashboard available
as rollback; this slice needs no schema changes or real-data migration.