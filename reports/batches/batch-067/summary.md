# Batch 067 — Officer Tunnel diagnosis

2026-12-31 · M0 PARTIAL · development base `51fdefa`.

- VM100: the existing `cloudflared.service` is running and enabled. Filtered
  journal evidence showed four edge registrations and a remotely managed
  Officer route to `https://localhost:8080`. Four Officer origin errors
  matched `first record does not look like a TLS handshake`; direct HTTPS
  to loopback port 8080 reproduced a TLS protocol error.
- At 12:22 UTC the connector received a remote configuration update to
  `http://localhost:8080`. Officer then returned HTTP 200 with the NetBird
  Dashboard title, with no Access login challenge on anonymous requests.
  Officer `/dashboard`, `/preview` and `/api/v1/status` returned 404.
- The existing No7 synthetic preview remains on `127.0.0.1:8082`. Dashboard,
  JS/CSS assets, preview, liveness and status returned 200. A synthetic
  credential allowed reads from `/api/v1/me` and `/api/v1/projects`; without
  credentials `/api/v1/me` returned 401. The public Host returned 403, and
  an origin Host of `127.0.0.1:8082` returned the dashboard. Readiness reports
  synthetic SQLite and no IdP. Preview API tests: 2 passed. Browser runner
  unit tests: 10 passed; Chromium launch blocked by missing executable.
- No DNS/Tunnel/systemd or application runtime changes. Do not repurpose
  8080. Use the existing SSH forward to 8082 for testing. The Cloudflare
  owner must configure hostname-wide Access with an explicit allow policy
  and enable connector Access JWT validation before changing only Officer's
  existing route to HTTP `127.0.0.1:8082`, with loopback HTTP Host Header.
  Verify anonymous requests cannot reach any preview path, then test an
  authorized browser and API separately. Keep a rollback of the Officer
  rule; do not alter other routes.
- Systemd persistence for No7, Windows browser, shared IdP, Kanbo,
  Lamplark and realtime remain open. Register: 1 DONE, 11 WAITING, 2 BLOCKED,
  0 READY. No Phase 0 restart.