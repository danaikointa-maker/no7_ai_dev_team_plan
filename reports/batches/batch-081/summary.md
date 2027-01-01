# Batch 081 — No7 project-scoped task detail read

2027-01-01 · M0 PARTIAL · baseline `632c6ac`.

- Scope: local No7 Dashboard UI only. Did not modify or run Kanbo template
  source, worker/model scripts, the preview server, Cloudflare, network, database
  configuration or gateway artifacts.
- Added a fail-closed detail parser that checks project ID, selected task ID,
  creator UUID and timestamp before presentation. Added an accessible read-only
  detail panel (status, version, creation time and creator) with close/reload
  invalidation; detail reads use GET without a request Content-Type header.
- TDD RED reproduced missing `taskDetailFrom`; after implementation the focused
  parser test passed. Browser fixture verifies GET-only behavior, correct detail,
  wrong-project rejection, reload invalidating a pending detail response, and no
  uncaught page exceptions.
- Verification: Dashboard Node suite **70 passed**; TypeScript **PASS**; Vite
  build **PASS** to `/tmp/no7-batch081-final2`; isolated Chromium smoke **PASS**
  (exit 0); Python central task/preview/runtime tests **26 passed**; browser
  script syntax and scoped `git diff --check` **PASS**.
- Integration with original Kanbo UI is **NOT_RUN**. Its proposed file paths in
  prior checkpoints did not match the actual tree; the observed Kanbo board
  component is coupled to Kanbo data/session and includes mutable task moves and
  planner actions. It was not mounted, copied, run, or modified. Shared identity
  and the separately gated template/runtime integration remain unresolved.
- The new artifact is only in `/tmp`; gateway `127.0.0.1:8082` was not updated.
  Windows live demo is **LIVE_BROWSER_PENDING**. Register remains 1 DONE / 13
  remaining and no parent task was promoted.
- No commit, push or GitHub CI was attempted because unrelated preview Access
  diagnostics and prior Motion changes remain in the dirty worktree. The staged
  allowlist was checked: only Dashboard source/tests/browser smoke, tracker,
  resume state and Batch 080/081 reports are staged. `tools/preview/server.py`
  and its two backups are unstaged. The server diff was inspected only at the
  owner-authorized scope boundary and was found to print an unverified JWT
  issuer claim; it was not edited. The owner subsequently authorized commit and
  normal push of only the staged allowlist. No destructive Git operation was used.
- Next: inspect deferred/partial M0 local steps for another independent,
  testable UI/backend task; keep gateway publication, shared IdP and Kanbo
  template integration behind their existing safety/acceptance gates.