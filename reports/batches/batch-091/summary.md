# Batch 091 — Task-detail regression after gateway smoke fix

2027-01-01 · M0 PARTIAL · regression-only continuation.

- Re-ran the synthetic task-detail smoke after the shell runner correction to ensure unrelated project/token/cancel fixtures remain sound.
- Against local artifact `/tmp/no7-batch087-final2`, runner syntax **PASS** and Chromium smoke **PASS** at 1920x1080, 1600x900, 1366x768, 768x1024 and 390x844. Includes cancel + late response/focus restoration, project switch, token clear, wrong-project rejection, stale-request precedence, error/retry, GET-only, overflow and page-error checks.
- Follow-up verification after the browser run: TypeScript project build **PASS**; Vite production build **PASS** to `/tmp/no7-batch091-build` (asset fingerprints `index-DvxY38vp.js` / `index-Dz3XovVL.css`); Dashboard Node tests **70/70 PASS**. `npm` executable is absent, so workspace npm scripts themselves are **NOT_RUN**; existing local Node/TypeScript/Vite binaries were invoked directly. Gateway smoke evidence remains Batch 090; latest Dashboard features are not served by the older gateway artifact. Windows live demo **LIVE_BROWSER_PENDING**.
- No stage/commit/push/CI or runtime/network/data mutation. Register remains 1 DONE / 11 WAITING / 2 BLOCKED / 0 READY with no checker errors. Keep unrelated diagnostics/backups unchanged.