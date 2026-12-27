# Batch 038 — reusable offline dashboard smoke (PARTIAL)

Added `tools/browser-runner/offline-dashboard-smoke.mjs` and an npm script.
The built dashboard is served to headless Chromium by Playwright request routing,
not an HTTP server; other routed requests are aborted. The test checks the Thai
unavailable notice, initial and post-refresh requests for four endpoints, and
absence of uncaught page errors. It writes a local screenshot. This is not a
network sandbox or a substitute for validating browser/host isolation.

Evidence: dashboard build passed in the preceding continuation; on 2026-12-25
the smoke script passed with eight aborted endpoint requests and zero page errors;
Node dashboard/validator suite reported 69 passed, zero failed/skipped. Screenshot:
`/tmp/no7-offline-dashboard-smoke.png` (ephemeral). Temporary Chromium libraries,
browser and font configuration are environment-specific and may disappear.
Existing behavior passed; no failing pre-change test or production fix is claimed.

One bounded task, not five. QA/security were self-review only, independent review
NOT_RUN. No Windows browser, real API/database/IdP, console-wide checks or live
integration was tested; LIVE_BROWSER_PENDING. No service, real data, deployment,
commit or push. Preserve all uncommitted changes.