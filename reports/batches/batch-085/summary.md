# Batch 085 — Fresh-build verification of task-detail race regressions

2027-01-01 · M0 PARTIAL · continuation from Batch 084; no commit reference.

- Closed the prior verification gap by building from current uncommitted source
  into `/tmp/no7-batch085-final-build` and running the expanded browser smoke on
  that exact artifact.
- Dashboard Node suite: **70 passed, 0 failed**. TypeScript
  `tsc -b apps/dashboard/tsconfig.json`: **PASS**. Vite build: **PASS**.
  `node --check`: **PASS**. Isolated Chromium smoke: **PASS** at 1920x1080,
  1600x900, 1366x768, 768x1024 and 390x844.
- Browser checks include keyboard focus restoration; second task wins while first
  detail request is delayed; delayed older success cannot replace newer detail or
  clear newer 503; error announcement and successful retry; GET-only; wrong-project
  rejection; reload invalidation; no horizontal overflow; zero uncaught errors.
  All API traffic is Playwright-intercepted at a synthetic origin.
- Prior commit `e480b6a16c7634d6919165848e24c6ff6f8e5212` exact-SHA CI run
  53146422090 is **SUCCESS** for dashboard and Python jobs. Batch 082–085 changes
  are local/uncommitted and have no CI result.
- No stage/commit/push, gateway, Cloudflare, network, DB, service or Kanbo template
  operation. Preview diagnostics and two backups are preserved untouched.
- Task register checker: 14 provisional tasks, 1 DONE, 11 WAITING, 2 BLOCKED,
  0 READY, no errors. Shared identity, Kanbo real-data integration, Windows live
  demo and target preview remain gated; no parent task promoted.
- Next safe work is limited to further local synthetic M0 coverage or review.
  Wait for explicit scope authorization before staging/committing these changes;
  resume blocked integration only when dependencies/approvals are recorded ready.
- Follow-on Batch 086 experiment: an attempt to test closing a pending detail was
  withdrawn after the fixture timed out waiting for a nonexistent close control
  during loading. This is a test-design failure, not a reproduced product defect;
  no pending-close acceptance is claimed from that attempt.