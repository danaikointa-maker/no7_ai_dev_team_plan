# Batch 092 — Local Dashboard M0 regression verification and scoped checkpoint

2027-01-01 · M0 PARTIAL · five bounded verification tasks.

1. **Scope review:** inspected dirty files and Batch 082–091 evidence. Kept `tools/preview/server.py` diagnostics and its two backups outside the Dashboard scope; no gateway/service mutation.
2. **Fresh build:** direct installed TypeScript CLI project build **PASS**; direct Vite production build **PASS** to `/tmp/no7-batch092-build`, fingerprints `index-DvxY38vp.js` / `index-Dz3XovVL.css`.
3. **Unit regression:** direct Node test runner on `apps/dashboard/src/*.test.ts` **70/70 PASS**, 0 skipped.
4. **Task-detail browser regression:** `node --check` and isolated Chromium smoke against the exact Batch 092 artifact **PASS** at 1920x1080, 1600x900, 1366x768, 768x1024, 390x844. Covers pending cancel and late response, focus restoration, project/token invalidation, wrong-project denial, stale response precedence, 503/retry, GET-only requests, overflow and uncaught page errors.
5. **Existing gateway baseline:** read-only `http://127.0.0.1:8082/api/v1/status` returned 200 `synthetic-preview`; baseline five-viewport smoke **PASS** at `/tmp/no7-dashboard-shell-wxreow`. Gateway serves older fingerprints and is not evidence that current local features are published. Full latest-feature gateway smoke remains **BLOCKED** pending artifact scope; no install/restart.

The workspace `npm` executable is unavailable; npm scripts are **NOT_RUN**. Existing local Node, TypeScript, Vite and Playwright binaries were used directly. Windows headed demo remains **LIVE_BROWSER_PENDING**. Register remains 1 DONE / 11 WAITING / 2 BLOCKED / 0 READY; no parent acceptance was changed. No production data, database, worker, network, Domain/Cloudflare/VPN, Kanbo/Lamplark assets or service lifecycle was touched.

Scoped source/test/report files from Batch 082–092 are eligible for local checkpoint review; preview diagnostics/backups are excluded. CI evidence applies only after an actual push and exact-SHA workflow result; no CI result is claimed here.