# Batch 066 — Single-origin M0 gateway

2026-12-31 · M0 PARTIAL · base `6990aaa`. Review of existing runtime and ports,
implementation of the No7 gateway, and same-origin smoke preparation completed;
Kanbo and Lamplark original templates not yet mounted.

- Ports 8080 and 8081 had unverified listeners. Chose `127.0.0.1:8082`; no existing
  listener, public ingress or production service was changed. The new preview
  uses a fresh private SQLite directory; no earlier synthetic data was moved.
- VM HTTP 200: `/`, `/dashboard`, `/preview`, dashboard JS and `/api/v1/status`.
  Same-origin task create (201) and read-back passed. Restricted/unimplemented
  routes are absent, including `/testing/live`; no production proxy or mock
  template fallback. Original preview infrastructure, no new framework.
- Dashboard 64 tests and TypeScript/Vite build passed; the staged build output
  matched the served files. Preview pytest: 2 passed after regression test RED;
  browser-runner unit tests: 10 passed. Full Python regression: 635 passed,
  7 skipped after correcting the README count (642 collected). Playwright reached
  launch but was blocked by missing Chromium; Windows forwarding/WebGL not verified.
- Kanbo needs a separate synthetic DB/runtime with existing agent/external
  integration actions disabled, and prefix-safe redirects, assets and API paths.
  Lamplark has no installed workspace dependencies or build; preserve its
  scripted demo label and verify 3D on an isolated runtime. Do not publish source
  or assets from either restricted resource tree.
- P08-T002 remains BLOCKED for parent acceptance. No change to P00 or merge gates.
  Owner uses only one SSH forward on 8082 for all available preview paths.