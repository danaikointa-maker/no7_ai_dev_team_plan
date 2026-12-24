# Progress tracker — resume checkpoint

Updated 2026-12-24. This file is a checkpoint, not a worker queue or approval system.

## Phase 0 / Batch 1

| Task | State | Evidence / next |
| --- | --- | --- |
| P0-1 Git + template/license inventory | CODE_COMPLETE | `00-SYSTEM-AUDIT.md`; source license/provenance still needs owner confirmation |
| P0-2 host + Ollama inspection | CODE_COMPLETE | 9B synthetic probe passed; no production mutation; performance/WAN not assessed |
| P0-3 source/gap audit | BLOCKED | scoped checklist recorded; actual target identity, DB, ingress and user data not inspected |
| P0-4 focused checks | CODE_COMPLETE | Python 50 passed, scoped Ruff clean; frontend/DB/live browser not run |
| P0-5 durable plan/instructions | CODE_COMPLETE | docs links checked; README/docs tests 25 passed, 1 skipped (partial collection: 4/73 modules); self-review only |

Batch follow-on: corrected historical security scope text to acknowledge the opt-in
Ollama advisory. Independent QA/security review remains pending; no release claim.

## Phase 0 / Batch 2 — advisory negative-case regression

- Added an isolated SQLite/mock regression: a model failure gives a coarse 503,
  retains the pre-inference requested audit, and the next request can acquire the
  process-local lock. It does not prove multi-process control or real Ollama recovery.
- Focused advisory/adapter/probe/route tests: 31 passed. Initial Ruff run found
  unsorted imports; corrected, and final verification is recorded in the handoff.
- QA/security inspection is self-review in this session, not independent review.
- No production API behavior, dependencies, services, database or model policy changed.

## Phase 1 / Batch 3 — architecture and acceptance preparation

- Recorded observed and proposed boundaries in `02-ARCHITECTURE.md` and initial
  measurable checks in `03-INTEGRATION-MATRIX.md`; no ADR decision is accepted.
- Identified conflict: legacy gateway describes Kanbo-owned command/project/approval
  state, while master prompt requires a shared engine. Ownership, cutover and
  rollback must be decided before integration; no existing route was changed.
- No production behavior changed. Independent architecture/security and target
  acceptance reviews remain pending. Documentation tests: 25 passed, 1 skipped
  (partial collection 4/73); relative links in five unified documents all resolve.

## Phase 0 / Batch 4 — scoped closeout audit

- Refreshed Git, host/service/port, dependency, migration and template-license inventory;
  found `cloudflared.service` active but its ownership and routing remain unknown.
- Detected Ruff I001 on `main.py`; changed import order only. Final Ruff check and
  format across API/scripts passed (137 files); `pip check` passed.
- Focused API, advisory and disposable SQLite/migration tests: **44 passed**. No
  PostgreSQL target, frontend, browser, ingress, live IdP or full suite verification.
- Phase 0 remains **BLOCKED**, not DONE: full host/DB/ingress audit and template
  provenance need owner-confirmed scope/rights. No independent QA/security review.

## Batch 5 — offline advisory checks and resume checkpoint

1. Rechecked Git at `1909e68`, working tree clean and remote main matched.
2. Inspected current local adapter and tests before editing; production behavior unchanged.
3. Added mock-only negative coverage for malformed/oversize HTTP bodies, invalid
   generation state/output and duplicate model names. No Ollama endpoint was called.
4. Focused advisory/adapter/probe/route tests: **40 passed**; scoped Ruff check and
   format passed. Local mocked tests are not real service or security acceptance.
5. Created `17-RESUME-STATE.md` and `18-CHANGELOG.md`. Phase 0 and subsequent
   dependency gates remain blocked as listed below; QA/security was self-review only.

## Batch 6 — strict advisory confirmation

1. Checked Git/source/test scope at `2eab2cb`; working tree and remote matched.
2. Reproduced a validation defect: JSON `1` and `1.0` were accepted by
   `Literal[True]` and reached model invocation, despite requiring confirmation.
3. Added pre-validation requiring actual boolean `true`; invalid confirmation
   returns the existing private 422 error, before audit/model. This tightens the
   API contract; clients sending numeric 1 must send JSON true instead.
4. Isolated SQLite/mock regression initially failed for 1 and 1.0, then focused
   tests passed (45); scoped Ruff lint/format passed. No real Ollama was called.
5. Updated documentation/checkpoint; QA/security review was self-review, not
   independent. Confirmation does not prove consent or protect against secrets.

## Batch 7 — local control metadata project isolation

- At start `3bc0288` was clean and matched remote main. Added a same-tenant,
  two-project regression for the existing non-executing local control ledger.
- In-memory SQLite/ASGI test covers an authorized tenant owner seeing an empty
  other-project board, missing task binding and hidden run, plus an unauthorized
  viewer's 404; refused requests do not add ledger/cursor/snapshot/audit rows.
- Focused local-control, schema, registry and SQLite migration tests: 16 passed;
  changed test Ruff lint/format passed. The new test passed against existing code;
  no production behavior was changed and no red/green bug fix is claimed.
- QA/security inspection is self-review, not independent. No cross-tenant test,
  target identity, PostgreSQL concurrency, worker execution or unified target
  acceptance follows from this result. Phase 0 remains blocked.

## Batch 8 — isolated tenant boundary and revocation

- Started at clean `d522888`, matching remote main. Added a regression using
  two tenants and in-memory SQLite/ASGI with overridden authentication.
- Two independently authorized owners use the same run ID; replay and board
  stay scoped, cross-tenant reads/writes return 404, and a previously valid
  replay cursor cannot bypass a viewer's removed project membership. Denials
  do not add ledger, cursor, snapshot or audit rows.
- Focused ledger/contract/registry/SQLite migration plus docs: **29 passed**;
  changed-test Ruff lint/format passed. Existing behavior passed; no production
  code changed. QA/security are self-review, not independent reviews.
- This does not verify real IdP revocation, target PostgreSQL concurrency,
  all tenant endpoints, live transport, workers, or unified target acceptance.

## Batch 9 — authority decision preparation

- At start `32c10ed` was clean and matched remote main. Compared the existing
  gateway contract, non-executing control metadata and owner-requested target.
- Added `04-AUTHORITY-DECISION.md` with alternatives, proposed acceptance,
  explicit owner questions, cutover gates and post-write recovery limitations.
  No architecture decision, data transfer, template access or deployment is approved.
- Documentation/architecture review is self-review only; target inventory,
  independent review and migration/restore rehearsal remain NOT_RUN/BLOCKED.

## Batch 10 — authorized redacted service inventory

- Owner approved read-only redacted service/status/relationship inventory,
  excluding credentials and user data and without service changes.
- Local hostname is `ai-server`; its identity as VM100 remains unverified. The
  filtered systemd and local listener snapshot is summarized in `00-SYSTEM-AUDIT.md`.
  Process ownership, DB/IdP/ingress relationships and tunnel destination remain
  unknown; a missing unit name does not establish absence of a component.
- No real data/configuration, active network probe or service mutation. Phase 0
  remains blocked; security review was self-review, not independent.

## Batch 11 — worker contract preparation

- Started from clean `96f1b45`, matched remote main. Prepared a proposal for
  worker claim/lease/fencing, cancellation, recovery and honest status projection,
  with synthetic acceptance cases in `05-WORKER-CONTRACT-PROPOSAL.md`.
- No worker implementation or host test. Existing U5/U8 remains blocked-only;
  no policy, retry, sandbox, target or source rights were selected or approved.
- Architecture/security review is self-review; actual concurrency, sandbox, IdP,
  termination, independent review and end-to-end evidence remain NOT_RUN.

## Batch 12 — template authorization and initial source inventory

- Owner reports both local Kanbo/Lamplark trees are canonical and authorizes
  inspection, modification, build and deployment for this project; redistribution
  of source/assets was explicitly not granted. This is an owner assertion, not an
  independent license/provenance review or actual target deployment approval.
- Inspected manifests, project instructions and route/module names only. Kanbo has
  separate task and worker-related routes; Lamplark instructions describe a scripted
  simulation. No template source or assets were copied, changed, staged or published.
- Node/npm unavailable in PATH and office dependencies absent; no frontend build,
  integration or worker was run. Git excludes resource trees via local `.git/info/exclude`;
  this is local only, not a portable repository protection. Explicitly stage safe files.
- Shared identity/task authority, target identity and execution sandbox remain open;
  no source edit or deployment should bypass those gates. QA/security self-review only.

## Batch 13 — authorized integration seam inventory

- Started at clean `48c1b7a`, matching remote main. Inspected selected Kanbo
  identity/project/task source and Lamplark demo/runtime/storage/config source.
- Recorded paraphrased observations and a proposed dependency order in
  `06-INTEGRATION-SEAM-INVENTORY.md`; no template source/assets copied to Git.
- No app, worker, model, database, frontend build or live identity test was run.
  Node/npm remain absent from PATH. QA/architecture/security is self-review;
  task authority, identity, target and sandbox decisions remain open.

## Blockers / decisions

- Owner confirms canonical source and project use rights for inspection/modification/
  build/deployment; independently verify applicable license obligations. Redistribution
  is not authorized; do not publish source/assets. Target deployment needs separate approval.
- Select identity provider/session, tenant/project policy, local-model data policy,
  retention and isolated worker sandbox before implementing those trust boundaries.
- Node/npm absent in PATH and root dependencies absent; frontend test/build not run.
- Real database ownership/backup/restore and systemd/ingress target not established;
  no service modifications or live migration authorized by this checkpoint.
- Existing advisory is pinned to 4B; 9B inventory/synthetic test is not model-selection
  or performance acceptance. One lock per process is not a distributed rate limit.

## Evidence-based readiness

No7 Core / Kanbo / Lamplark / Orchestrator / Worker / Database / Realtime / QA-QC /
Security / Deployment / Overall: **N/A — complete acceptance denominators and target
evidence not yet established**. This does not imply zero or any estimated percentage.

## Resume

Read `AGENTS.md`, `00-SYSTEM-AUDIT.md`, `01-MASTER-PLAN.md`, Git status and relevant
source first. Revalidate live host facts. Continue only dependency-ready bounded tasks;
do not copy template source, invoke workers, alter services, or touch real data implicitly.