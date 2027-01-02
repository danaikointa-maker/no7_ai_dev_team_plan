# Batch 097 — local M0 browser/build verification / PARTIAL

2027-01-02 · P08-T002 isolated local rehearsal slice; no parent acceptance.

## Work and evidence

- **Tool recovery:** `node` was absent from the interactive PATH, but the existing
  VS Code Server Node v24.22.1 executable was found and used by absolute path. No
  packages were installed.
- **Dashboard unit tests:** 70 passed, 0 failed/skipped using Node's built-in test
  runner (`apps/dashboard/src/*.test.ts`).
- **Build:** TypeScript project build passed; Vite production build passed to
  `/tmp/no7-batch097-build` (existing workspace binaries, no npm script/install).
- **Browser:** isolated synthetic task-detail smoke passed at 1920×1080, 1600×900,
  1366×768, 768×1024 and 390×844. It validates GET-only detail, wrong-project
  rejection, pending cancellation, project/token invalidation, stale-response
  precedence, 503/retry and focus restoration. Requests are intercepted fixtures;
  this is not live authenticated API, Kanbo or gateway acceptance.
- **Initial failure and recovery:** first smoke omitted `NO7_DASHBOARD_DIST`; the
  runner defaulted to stale `/tmp/no7-batch081-build` and failed the focus assertion
  at 1920×1080. No source was changed. Rerunning the same script with
  `NO7_DASHBOARD_DIST=/tmp/no7-batch097-build` passed all five viewports. Root cause
  was stale artifact selection in the invocation, not a reproduced current-source
  defect.
- No application/browser-runner source change was justified. API/integration tests
  were **NOT_RUN** in this frontend-only verification slice.

## Scope and gates

- Existing branch head at start: `576b36e425b6c76214ed117543d406b82d024fc0`.
- CI run `53290628527` for exact SHA `576b36e…` remained **in_progress** at last
  poll; no CI pass is claimed for it yet.
- Register checker remained **PASS** with no errors/unblocked work: 14 provisional
  packages, 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY.
- Gateway 8082, preview processes/artifacts, DB, identity provider, worker, Kanbo/
  Lamplark sources/assets, network and domain configuration were not changed.
- Existing preview diagnostics/backups remain preserved and excluded. Windows
  headed/live demo remains **LIVE_BROWSER_PENDING**.

## Next five checks/tasks

1. Poll CI run `53290628527` for exact SHA `576b36e…`; investigate only if it fails.
2. Recheck register/dependencies and preserve all owner-suspended network tasks.
3. Continue an evidence-backed local M0 slice only; do not repeat passed detail
   assertions or invent a source fix.
4. Keep the local build in `/tmp`; do not publish/restart gateway 8082 without the
   existing gateway/artifact safety scope.
5. Preserve unrelated diagnostics/backups and keep Windows live acceptance marked
   pending until actual Windows evidence exists.