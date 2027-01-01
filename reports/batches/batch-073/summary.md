# Batch 073 — Template integration readiness

2027-01-01 · M0 PARTIAL · Dashboard checkpoint `ea3596c`.

1. GitHub Actions run `53075936111` completed successfully for exact SHA
   `ea3596c5c88c8d874aa8e06006b2d038cbcb5442`.
2. Chromium project-filter smoke passed against synthetic No7: projects 200,
   tenant registry 403 with the preview role, selected project retained, and
   stale responses ignored across filter changes and token clearing.
3. The central task and preview regression suites passed 22/22. The preview
   regression verified create, update, conflict and persistence across app
   restarts in temporary SQLite. No task DELETE route or real DB was exercised.
4. Kanbo's local Board, Timeline and TaskDialog were identified. Its current
   entrypoint checks its own setup/login and its create routes write through
   its own DB. Do not mount the complete template as a second task engine.
   Prefer an adapter to No7 project/task APIs inside the shared shell. Source
   provenance was not established by the static audit; no Kanbo build or
   live data access was attempted.
5. Lamplark built in a private temporary copy without workspace credentials or
   install lifecycle scripts. The build manifest uses `/office`; generated
   JS/CSS/font paths use that prefix and generated 404 navigation points back
   to `/office`. Intercepted-request Chromium with software WebGL showed the
   original 3D scene on desktop. The 390px capture showed controls but no
   scene; a WebGL context is not proof of successful mobile rendering. No
   production origin or template server was started. `/office` remains 404 on
   the existing gateway. No assets or screenshots were committed.

Next: reproduce mobile canvas readiness without letting the test create the
renderer's context; verify camera/meeting controls, then prepare a gated
shared-shell Office demo. In parallel, define the Kanbo UI adapter boundary
for project/task reads and versioned mutations; keep local-source, setup,
and worker handlers out of the public preview. Real database writes, Windows
browser, AI worker execution and live agent mapping remain unverified.
Register unchanged: 1 DONE / 11 WAITING / 2 BLOCKED / 0 READY.