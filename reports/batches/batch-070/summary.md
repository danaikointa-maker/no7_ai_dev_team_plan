# Batch 070 — Preview gateway port configuration

2026-12-31 · M0 PARTIAL · base `482f78a`.

- Confirmed that 8082 was already owned by No7. Left NetBird TCP 8080/8081
  and UDP 3478 alone. The Python preview can read `NO7_PREVIEW_PORT`, defaults
  to 8082, and retains `--port` as an explicit override. The user unit uses
  the same setting for the listener and health check. Backed up the installed
  unit, restarted only No7, and verified active/enabled and local liveness.
- Loopback `/`, `/preview`, `/dashboard`, JS/CSS and `/api/v1/status`: 200.
  Projects API: 401 without and 200 with the synthetic credential. Unmounted
  UI, API root, WebSocket and SSE routes returned 404, not fallback pages.
  Direct requests with the Officer Host returned 403 by design.
- Latest observed Officer tunnel origin is HTTP 127.0.0.1:8082; anonymous
  HTTPS redirects to Access. The observed rule lacks a loopback Host override
  and connector-side Access requirement. No Cloudflare changes; signed-in
  flow remains unverified. Chromium executable unavailable; no browser or
  WebGL acceptance. Template audit still flags Kanbo provenance and the
  Lamplark base-path check. No production data, worker or network changes.
- Preview/README tests: 8 passed, 1 skipped; Ruff and unit validation passed.
  Register: 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY. Next: validate the protected
  Officer route, obtain browser evidence, and resume isolated template work.