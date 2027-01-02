# Batch 082 — Isolated task-detail responsive regression

2027-01-01 · M0 PARTIAL · continuation from Batch 081; no commit reference.

- Scope: extend the existing synthetic task-detail browser smoke to five required
  viewport sizes, assert no horizontal overflow, and exercise keyboard activation
  and close in addition to existing GET-only, wrong-project and stale-response
  checks. No gateway, service, network, Cloudflare, database or Kanbo template
  changes. No real data or credentials used.
- Changed in this batch: `tools/browser-runner/task-detail-smoke.mjs`,
  `reports/batches/batch-082/summary.md`, `docs/unified/14-PROGRESS-TRACKER.md`,
  and `docs/unified/17-RESUME-STATE.md`. The latter three are checkpoint/report
  updates; none is included in commit `e480b6a`.
- Runtime: Node v24.22.3 from the existing VS Code Server absolute path; no
  dependency installation. Browser traffic was intercepted by Playwright and
  restricted to a synthetic origin and in-memory fixtures.
- Verification: Node Dashboard suite **70 passed, 0 failed**; TypeScript
  `tsc -b apps/dashboard/tsconfig.json` **PASS**; Vite production build **PASS**
  to `/tmp/no7-batch082-build`; browser smoke against that artifact **PASS** at
  1920x1080, 1600x900, 1366x768, 768x1024 and 390x844. Each viewport exercised
  keyboard open/close, no horizontal overflow, GET-only detail request,
  wrong-project rejection, ignored late response after reload and zero uncaught
  page errors. `node --check` and scoped `git diff --check` **PASS**.
- This is isolated headless VM verification, not a Windows headed/live demo.
  Gateway URL/artifact was not changed; gateway and Windows verification remain
  **LIVE_BROWSER_PENDING**. Integration with original Kanbo UI remains **NOT_RUN**
  behind existing identity/data integration gates.
- Task register validation still reports 14 provisional tasks: 1 DONE, 11 WAITING,
  2 BLOCKED, 0 READY, 0 errors. This batch does not change parent acceptance.
- Existing Dashboard/checkpoint/report allowlist remains staged. The Batch 082
  smoke-script change is unstaged and has not been added to the prior authorization
  scope; no commit, push or CI was attempted. `tools/preview/server.py` and its two
  backups remain untouched and outside this batch.
- Next five candidates, dependency-aware: (1) seek owner-approved path to a
  testable single-origin preview without touching paused Cloudflare/domain scope;
  (2) resume shared identity contract only after P00 inventory/dependency clears;
  (3) resume Kanbo authority integration only after shared session and preserved
  target data are available; (4) resume isolated IdP/provider interoperability
  after explicit setup/lifecycle authorization; (5) resume Windows live demo only
  when the authorized forwarding/runtime is available. These are candidates, not
  started work or newly marked READY tasks.