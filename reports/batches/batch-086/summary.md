# Batch 086 — Pending task-detail close regression attempt

2027-01-01 · M0 PARTIAL · continuation from Batch 085; no commit reference.

- Attempted to validate closing a task-detail request while pending. The first
  test approach assumed a close control existed during loading; it does not, so
  the fixture timed out waiting for that control before reaching the behavior
  assertion. This is a **test-design failure**, not evidence of a user-facing
  product failure.
- A cancellation control and request-abort experiment was then tried, but the
  harness did not observe abort as an HTTP response, so `waitForResponse` timed
  out. After bounded attempts, that experiment was reverted. No cancellation
  control or abort behavior is retained in product code.
- Restored the established refresh-invalidation scenario and reran checks from a
  fresh build. TypeScript **PASS**; Vite build **PASS** to
  `/tmp/no7-batch086-final5`; Node Dashboard suite **70 passed, 0 failed**;
  `node --check` **PASS**; isolated Chromium smoke **PASS** at 1920x1080,
  1600x900, 1366x768, 768x1024 and 390x844. Existing cases include close-focus
  restoration, stale task race, stale success after newer 503, error recovery,
  wrong-project rejection, reload invalidation, GET-only, no horizontal overflow
  and zero uncaught page errors.
- No project scope changed beyond the already-local Batch 083/084 dashboard and
  browser-smoke files. No gateway/service/network/Cloudflare/DB/Kanbo action.
  Nothing staged, committed or pushed; preview diagnostics and backups untouched.
- Task register remains preliminary: 14 tasks, 1 DONE, 11 WAITING, 2 BLOCKED,
  0 READY, no errors. No new acceptance state was claimed. Pending-close behavior
  was not covered in this batch; see Batch 087 for the subsequent test-first
  implementation and verified late-response invalidation.