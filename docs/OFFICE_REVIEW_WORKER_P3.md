# P3 slice 2 — bounded metadata review worker

2026-11-28 · source only · depends on unmerged Office approval PR #155.

## Implemented

The existing approval row now stores review worker identity, generation/fence, 30-second lease, at most two claim attempts, cursor, state and a metadata-only report. No second queue/database/service is introduced. PostgreSQL migration `20261128_08` adds columns with defaults for older records; downgrade refuses when any review attempts exist.

A reviewer identity can invoke the project's review endpoint with only the expected fingerprint. Claim and every checkpoint recheck active tenant/project roles, requester and approver identity/roles, independent reviewer identity, project repository, manifest hash, expiry and cancellation. Only the existing `reviewer` project role may perform review; being owner or super admin does not grant reviewer access here. A one-time reviewer decision is recorded on the same approval row after the metadata check and a fresh verification of patch/evidence/rollback bytes against their manifest hashes. `changes_requested` makes the intent terminal; `accepted` remains an audit record and does not authorize execution, merge or deployment.

Generation/fence rejects late workers after lease recovery; cursor compare-and-set rejects repeated/out-of-order checkpoints. A fresh database session resumes after lease expiry from the saved cursor. Two expired claim attempts exhaust the review; no unbounded retry or paid model use. HTTP/DB failure cannot trigger an operational action because this adapter has no such capability.

## What the worker actually checks

It validates declared manifest fields and authority/scope, then checkpoints progress across the declared paths. It does **not** read repository files, run tests, inspect artifact content, call an LLM or generate code. Reports always say `kind=manifest_consistency_only`, `artifact_content_verified=false`, `execution_enabled=false`. This is groundwork for the worker lifecycle, not an autonomous coding team.

The project approval dialog exposes the bounded metadata check, artifact previews and one-time reviewer decision. The server rechecks artifact hashes when the reviewer records a decision and enforces the `reviewer` role. A reviewer must assert they inspected the artifacts; the API cannot prove human attention. The metadata report itself does not inspect source or verify artifact contents.

## Bounded polling client

`scripts/office_review_worker.py` reads an operator-supplied API origin from `NO7_OFFICE_REVIEW_API_ORIGIN` and scoped reviewer bearer from `NO7_OFFICE_REVIEW_BEARER`. Supply these through approved local secret injection; do not put a token in a command, URL, chat, repository or log. No credentials were read/configured during this implementation.

The existing Office OIDC/user/project membership must already be provisioned. This does not create service identities or a new auth provider. Real service-principal acceptance is NOT TESTED. Use an ordinary OS account; no sudo or Administrator required.

The client polls only the specified project, requests at most ten candidate records per round, and sends only the fingerprint to the review endpoint. Default one round; explicit maximum 300 rounds, interval 1–30 seconds. HTTPS required; `--allow-loopback-http` permits only localhost/loopback during isolated development. Redirects and environment proxies are disabled. Any ambiguous POST transport failure stops the client without retry; inspect server state before restarting. Repeated safe reviews are fenced by the server.

No daemon/service was installed or started; no Cloudflare route or VM runtime was changed. The public Office URL still needs its independent identity/ingress acceptance. Do not route this worker to Trading Pro APIs or MT5.

## Verification

Exact latest local results are appended below. Tests cover API role isolation, duplicate claim/checkpoint, lease expiry and generation fencing, resume through fresh sessions, revoked worker/requester/approver memberships, cancellation/expiry/repository/manifest changes, retry cap, file database reopen, migration rollback refusal and mocked HTTP ambiguity handling.

At the time this slice was first recorded, the PostgreSQL race test had not yet run in hosted CI. Hosted CI later passed the PostgreSQL integration suite on heads `96b0dbb` (#841) and `b9e3712` (#843); this is CI evidence, not a local target-host PostgreSQL acceptance test. SQLite tests alone are not PostgreSQL concurrency proof. Authenticated browser visual interaction, real OIDC/worker identity, VM100 rollout and any source-code analysis/dispatch remain NOT TESTED.

## Rollback and next scope

Keep approval and review audit evidence when reverting API/client code. Non-empty review migration downgrade deliberately refuses; archive under separate authorization first. Do not clear review state automatically to get rollback to pass.

The Approval dialog renders unified-diff structure as escaped text with file/hunk/add/delete/context line styling and persists reviewer `accepted` / `changes_requested` outcomes. Next P3 work: recorded CI proof and PR draft; dedicated worker principals and grant lifecycle; isolated repository reader and test runner with OS sandbox/resource budgets, lease fencing at the actual tool boundary. Any later dispatch must recheck authorization immediately before side effects and reconcile ambiguity. No source-code executor or operational dispatch exists here.

## Latest local evidence — 2026-11-28

- `pytest apps/api/tests/test_office_review.py apps/api/tests/test_office_review_worker.py apps/api/tests/test_office_approvals.py -q`: **41 passed** in 6.50s; includes the four final endpoint elevation/unapproved-job tests.
- Windows-compatible broad regression before those four additive tests: **326 passed, 7 skipped** in 15.96s; explicit exclusions are the unchanged POSIX-only backup, shell and preflight modules recorded in slice 1. No security assertion was weakened to pass Windows.
- Full source collection is 404 tests; README count updated. Ruff lint and formatting checks pass across API/scripts and the new migration; `git diff --check` passes.
- PostgreSQL concurrency/CI, actual worker identity, authenticated browser and VM100 rollout remain NOT TESTED. PR stays Draft; no merge/deployment is claimed.

### Final queue fairness recheck

- Polling uses `review_candidates=true&limit=10`, filters queued/non-expired review work on the server and selects oldest first. Completed history remains visible through the ordinary list; it cannot starve pending reviews.
- Latest Windows-compatible regression including all final endpoint/fairness tests: **330 passed, 7 skipped in 16.97s** (same explicit POSIX exclusions above). Ruff checks pass. This supersedes the earlier 326-test run.
- Hosted CI for commit `0cc30e3` (run `46158218242`) remains FAILURE; no PostgreSQL PASS is claimed. Keep Draft and investigate runner evidence before merge.

### Reviewer UI follow-up — 2026-11-28

- Added a reviewer action in the existing approval detail dialog for the metadata-only manifest check and displays its persisted report.
- The UI validates the response shape and refuses reports claiming artifact-content verification or execution. API authorization remains authoritative; non-reviewers receive the existing refusal.
- Dashboard contract test now allows only the decision and bounded metadata-review POST adapters.
- Hosted CI for current PR head `50852073` (run `46158346420`) again failed both jobs before reporting any steps; the GitHub log endpoint returned `BlobNotFound`. Root cause remains unknown; do not infer a source failure or a runner outage from absent logs. Recheck CI after this commit.

### Immutable store foundation — 2026-11-28

- Added `apps/api/no7_api/artifact_store.py`: absolute operator-configured root, project/approval/kind/SHA256 addressing, create-only writes, UTF-8 text and 64 KiB bounds, digest verification on both write and read, symlink/traversal refusal below the configured root, and denial of common private-key/provider-token markers. This marker check is not a complete secret scanner.
- Added project-scoped upload/read routes. Upload requires an active project owner/developer, a pending unexpired approval, `application/octet-stream`, and content matching the manifest's expected digest; read requires active project membership and verifies bytes against the manifest hash. Upload writes an audit event without recording content.
- Development Compose mounts `no7-artifact-data` at `/var/lib/no7/artifacts`; without `NO7_ARTIFACT_ROOT`, routes fail closed with 503. This does not provision any target or production storage.
- Added isolated storage and API tests for idempotent content addressing, digest mismatch/tamper, size, text, common secret markers, kind, relative root, symlink refusal, scope, upload role, missing artifacts and audit.
- Added Dashboard preview controls for patch/evidence/rollback. The client checks the response media type and SHA256 header; React renders content as escaped plain text in a bounded scrolling `<pre>`, never as HTML. No syntax-aware diff or automatic approval gate is implied.
- ADR-007 records the storage contract as Proposed. No separate metadata table, mandatory all-artifact approval gate, syntax-aware diff viewer, backup/restore, retention or production acceptance exists yet.
- Hosted CI for commit `f26474b` (run `46159097210`) failed both jobs without job steps/logs. Latest run status must be rechecked for the current PR head; root cause remains unknown.

### Cross-PR integration reconciliation — 2026-11-29

- Integrated this approval/review branch as a dependency of the Office task/lease branch. Approval migrations remain `20261128_07` and `_08`; the task backlog, worker credentials and fenced leases were renumbered to `_09`, `_10` and `_11` to form one linear Alembic history. `alembic heads` reports only `20261128_11`; PostgreSQL offline SQL generation reaches that head.
- Combined Windows-compatible API suite: **351 passed, 7 skipped**; the three pre-existing POSIX-only modules were excluded. Dashboard: **58 tests passed** and production build passed. Ruff lint/format and `git diff --check` passed.
- Actual PostgreSQL migration/concurrency execution remains **NOT TESTED** on this Windows host (no PostgreSQL endpoint configured). Hosted CI for the integrated head must provide that evidence before either Draft PR is ready; no VM100 deployment or worker execution occurred.

### One-shot task expiry client — 2026-11-29

- Added `scripts/office_task_expirer.py` as a single-batch caller for the existing project-scoped `POST .../office-tasks/expire` route. An external cron/Task Scheduler may invoke it periodically; this change does not install or start a scheduler.
- Reads only `NO7_OFFICE_TASK_API_ORIGIN` and `NO7_OFFICE_TASK_WORKER_TOKEN` from operator-provided environment/secret injection, plus a required project ID argument. It sends the existing `X-No7-Office-Worker` credential, forces HTTPS (loopback HTTP only with an explicit development flag), disables redirects and environment proxies, validates the result is within the 100-task contract, and makes exactly one POST per invocation.
- A timeout or malformed response stops without replay because the original request may have committed. The next scheduled invocation can safely check for remaining expiry work. Output and errors omit credentials.
- Unit coverage checks exact project scope, one-request behavior, HTTPS and loopback policy, invalid responses, non-success status and ambiguous timeout. Windows local run: **15 passed**. Real endpoint/credential injection and scheduled operation remain **NOT TESTED**.

### Office task audit event version — 2026-11-29

- Added `details.event_version=1` to newly written task lifecycle audit events while reusing the existing `audit_logs` records; no table or migration was added.
- Event `action` names and payload fields remain intact. Historical task audit rows are immutable; a missing `event_version` is interpreted as legacy v0 and is not backfilled.
- Regression assertions cover human queue/cancel, worker claim/completion/unblock, release/dead-letter and expiry audit records. These version fields describe the event payload contract only; they do not certify that worker-reported execution or code quality was verified.

### Proposed systemd expiry schedule — 2026-11-29

- Added per-project `no7-office-task-expirer@.service` and `.timer` templates under `infra/systemd/`. Each tick runs exactly one API batch, starts one-shot under a systemd dynamic user, and uses a root-managed per-project `0600` EnvironmentFile. The timer uses a one-minute boot/active interval with 15-second accuracy window and up to 10-second randomized delay; it does not tight-loop through `has_more`.
- The service is read-only (`ProtectSystem=strict`), hides home directories, uses a private temporary directory/device view, removes ambient capabilities and requires explicit worker credential injection. Proposed unit files and the operator rollback sequence are documented in `docs/OPERATOR_RUNBOOK.md`.
- Static contract tests cover per-project scope, schedule bounds, hardening directives and the operator secret/rollback steps. Hosted Linux CI runs `systemd-analyze verify` against disposable paths and a placeholder environment file; this checks unit definitions without starting the timer or calling the API. Local Windows timer execution is unavailable. VM100 installation, secret permissions, actual cadence, journal behavior and rollback remain **NOT TESTED**. This is a template only, not an installed service.

### P3-02 completion report and dependency release — 2026-11-29

- Added migration `20261128_12`: task completion timestamp, `completed` state and normalized same-project dependency edges. Existing `depends_on` arrays are copied into the edge table during PostgreSQL migration. Downgrade refuses while any completion report or edge remains.
- Added migration `20261128_13`: persisted attempt count, conservative backfill from fencing generations, and the `dead_letter` state. `limits.max_attempts` caps worker claims; an exhausted lease release is dead-lettered immediately, while an expired final lease is dead-lettered on the next poll.
- Added migration `20261128_14` and worker-authenticated `POST .../office-tasks/expire`: at most 100 overdue queued/blocked/leased tasks are expired per call; active lease generations are fenced and the response indicates whether another batch remains. An external scheduler still needs to call the endpoint periodically.
- Formalized the queue's implemented fairness baseline: equal-priority FIFO by `(created_at, id)` within a single project; concurrent claims skip locked rows. A worker token cannot claim across projects, so cross-project scheduling/rotation remains outside this API.
- Added worker-only `POST .../office-tasks/{task_id}/complete`, requiring the current unexpired credential and lease generation. It consumes the lease, increments the fence, records an audit event and releases dependent tasks only when all prerequisites have a worker completion report, in the same transaction. New task reads can filter by `completed` and expose `completed_at`.
- A completion is an unverified worker report. It does not assert artifact integrity, code quality or that a task executed; there is still no source-code execution worker. Human review/approval remains the separate canonical process.
- Retry-cap and expiry unit tests cover claim counts, expired final leases, release at the cap, bounded sweep response, stale-lease fencing and audit evidence. PostgreSQL migration/backfill and integration checks run in hosted CI; local PostgreSQL is not configured.
- Dependency submission locks parent tasks and caps fanout at 100 dependents per prerequisite, bounding completion-time unblocking work. A regression test pins the cap and refusal code.
- Python suite collects **456** tests; Windows-compatible local regression (excluding three POSIX-only modules): **382 passed, 7 skipped**. Worker scope/rate-limit, README contract and API startup checks: **57 passed**. The budget is 120 requests per credential per 60 seconds, shared through Redis when configured and bounded per process as fallback; archived projects and suspended tenants reject worker operations. Dashboard: **60 tests and production build passed**. Hosted CI for source head `96b0dbb` (#841) and report-only head `b9e3712` (#843) passed Python/PostgreSQL and Dashboard jobs, including worker-scope, Redis limiter and final report checks. Focused expiry/template/operator/docs checks: **51 passed**. Expiry tests confirm a 101-row queue drains in bounded batches of 100 then 1. Ruff lint/format and `git diff --check` passed. Redis multi-instance and VM100 runtime acceptance remain NOT TESTED. Older 351/7 figures above predate this slice.

### Independent reviewer decision — 2026-11-29

- Migration `20261129_15` adds nullable reviewer decision/actor/time fields to the existing approval record and permits terminal `changes_requested`; downgrade refuses to discard either decision records or that terminal state.
- `POST .../approvals/{approval_id}/review-decision` requires an active `reviewer` role, the same scope/authority/fingerprint revalidation as metadata review, completed manifest review, explicit artifact-inspection assertion and a fresh digest check of all three immutable artifacts. An atomic conditional update makes the decision one-time under concurrent requests.
- `accepted` is recorded without changing queued state. `changes_requested` closes that approval intent. Both outcomes are audited and neither enables code execution, merge, deployment or trading.
- Dashboard presents the decision actions only after metadata review completion and requires the operator checkbox; server-side role and content checks remain authoritative.
- Focused API/route/access tests: **61 passed, 1 skipped**; the Windows-compatible backend regression is **385 passed, 7 skipped** with three POSIX-only modules excluded. Dashboard: **62 tests passed**, production build passed. Ruff lint/format, `alembic heads` (single head `20261129_15`), offline PostgreSQL SQL generation and `git diff --check` passed. Hosted CI for head `dacabad` (push run `46221093854`, PR run `46221097755`) passed both Python/PostgreSQL migration/concurrency and Dashboard jobs. VM100 rollout remains NOT TESTED.
