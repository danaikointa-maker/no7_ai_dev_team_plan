# Batch 083 — Restore keyboard focus from task detail

2027-01-01 · M0 PARTIAL · continuation after Batch 082; no commit reference.

- Purpose: close a verified keyboard-navigation gap in the No7 task-detail panel.
  The close action now returns focus to the detail trigger that opened the panel.
- TDD evidence: added a browser assertion, ran against `/tmp/no7-batch082-build`,
  and observed expected failure at 1920x1080 (`focus not restored`). Added a ref to
  the invoking detail button and restore focus on close; the same assertion then
  passed at all five configured viewport sizes.
- Changed: `apps/dashboard/src/Tasks.tsx` and
  `tools/browser-runner/task-detail-smoke.mjs` for the focus fix/regression;
  `reports/batches/batch-083/summary.md` for this checkpoint. Existing unstaged
  Batch 082 edits in the smoke and checkpoint files are preserved.
- Verification: TypeScript `tsc -b apps/dashboard/tsconfig.json` **PASS**;
  Vite build **PASS** to `/tmp/no7-batch084-build`; isolated Chromium smoke
  **PASS** at 1920x1080, 1600x900, 1366x768, 768x1024 and 390x844, including focus
  restoration, GET-only, wrong-project rejection, reload race, no horizontal
  overflow and zero page exceptions. Dashboard Node suite **70 passed, 0 failed**;
  scoped `git diff --check` **PASS**.
- Exact-SHA CI for predecessor commit `e480b6a16c7634d6919165848e24c6ff6f8e5212`
  completed **success** (run 53146422090; dashboard and Python jobs success).
  Batch 083 changes are uncommitted and have no CI evidence.
- No gateway/service/network/Cloudflare/DB/Kanbo changes. No files staged, no
  commit/push attempted. Preview diagnostics and two backups remain outside scope.
- Register remains provisional: 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY, no errors.
  This local UX regression does not promote parent integration acceptance.
- Next candidates: (1) finish read-only QA of focus behavior and refresh edge
  cases; (2) inspect accessible status/error transitions for task detail in the
  same synthetic smoke; (3) inspect task list keyboard semantics and responsive
  control layout; (4) inspect waiting/deferred M0 dependencies for an authorized
  single-origin preview route; (5) resume Kanbo/identity only after their recorded
  dependencies and approvals clear. These are candidates, not READY register tasks.