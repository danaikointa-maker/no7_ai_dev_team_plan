# Batch 098 — require explicit dashboard artifact for task-detail smoke / PARTIAL

2027-01-02 · M0 browser tooling reliability; no parent acceptance.

## Implementation and regression evidence

- Root cause: `tools/browser-runner/task-detail-smoke.mjs` silently defaulted
  `NO7_DASHBOARD_DIST` to `/tmp/no7-batch081-build`. Batch 097's initial invocation
  therefore tested stale assets and failed focus restoration despite the current
  source build being healthy.
- Minimal runner-only correction: require explicit `NO7_DASHBOARD_DIST`; validate
  `index.html`, require referenced JS and CSS assets, and report targeted errors for
  missing build/assets. No dashboard application source changed.
- RED: with the environment variable explicitly unset, runner exited non-zero with
  `NO7_DASHBOARD_DIST must point to the exact Dashboard build under test`.
- GREEN: `node --check tools/browser-runner/task-detail-smoke.mjs` passed; running
  with `NO7_DASHBOARD_DIST=/tmp/no7-batch097-build` passed synthetic Chromium smoke
  at 1920×1080, 1600×900, 1366×768, 768×1024 and 390×844.
- `git diff --check` on the scoped cached change passed (exit 0). Register checker
  passed with 14 provisional records: 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY; no
  errors/unblocked tasks.

## Gates and remaining

- Dashboard unit/build evidence is from Batch 097 and predates this runner-only
  change; not rerun for this batch. API/integration **NOT_RUN**.
- Gateway 8082, services, DB, identity, worker, template source/assets and all
  owner-suspended Network/domain configuration are untouched.
- The staged scope is only `tools/browser-runner/task-detail-smoke.mjs`; dirty
  `tools/preview/server.py` and both backups remain unstaged/untracked.
- Commit/push/exact-SHA CI are **PENDING** at report authoring.
- Windows headed/live acceptance remains **LIVE_BROWSER_PENDING**. Synthetic
  intercepted browser smoke is not live authenticated API or Kanbo acceptance.

## Resume

Commit and normal-push only the staged runner plus this checkpoint/report after
rechecking scope, then poll exact-SHA CI. Preserve unrelated diagnostics/backups;
continue local M0 only where a concrete evidence-backed slice exists.