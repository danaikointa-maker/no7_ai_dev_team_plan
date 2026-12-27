# Batch 033 — offline dashboard browser check (PARTIAL)

Built the dashboard and used headless Chromium at 1600x900 with request routing:
only local built HTML/JS/CSS were fulfilled, all other requests were aborted,
and service workers were blocked. Dashboard displayed API unavailable; clicking
Refresh status retained the offline state; no `pageerror` events were observed.
Expected blocked paths included `/api/v1/status`, `/health/live`, `/health/ready`
and `/metrics`. This is an intentionally offline UI test, not backend integration.
An ephemeral screenshot was saved to `/tmp/no7-batch033-offline.png`; inspection
showed Thai characters rendered as boxes in this VM browser environment. Cause is
not established and Windows font rendering was not tested. The ad-hoc command
printed success but shell integration did not confirm its process exit code.

Dashboard TypeScript/Vite build passed, 60 dashboard unit tests passed, and 35
SQLite/ASGI task/auth/project tests passed. No real API, database, login, Windows
browser or console-error acceptance checked; no isolated server was started.
One bounded offline UI check, not five development tasks. Independent QA/security
NOT_RUN; LIVE_BROWSER_PENDING. No commit or production data access.