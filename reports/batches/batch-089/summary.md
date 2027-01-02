# Batch 089 — Cancel-loading keyboard focus regression

2027-01-01 · M0 PARTIAL · regression-only continuation from Batch 088.

- Added an assertion that cancelling a pending task-detail read returns keyboard focus to the invoking detail button, matching the existing completed-detail close behavior.
- `node --check tools/browser-runner/task-detail-smoke.mjs` **PASS**; isolated Chromium smoke against `/tmp/no7-batch087-final2` **PASS** at 1920x1080, 1600x900, 1366x768, 768x1024 and 390x844. Includes cancel/late response, project-switch and clear-token invalidation, focus restoration, wrong-project rejection, stale-response precedence, retry/error, GET-only and overflow checks.
- Build, TypeScript and 70/70 Dashboard unit results remain Batch 087 evidence; they were not rerun for this test-only assertion. Windows live demo **LIVE_BROWSER_PENDING**.
- No product/API/backend, gateway/service/network/database or Kanbo/Lamplark source changes. No staging, commit, push or CI. Preserve earlier dirty diagnostics/backups.
- Register remains preliminary: 14 tasks, 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY, no errors. No parent acceptance promoted.
- Follow-on read-only gateway check: `/api/v1/status` returned 200 and `synthetic-preview`; `/dashboard` and its two fingerprinted assets returned 200. Gateway fingerprints (`index-DUVZyGX-.js`, `index-Cga0s_8m.css`) differ from local artifact `/tmp/no7-batch087-final2` (`index-DvxY38vp.js`, `index-Dz3XovVL.css`). No live browser flow was run against the older artifact and no artifact install/restart was attempted; do not claim current gateway includes Batches 087–089.