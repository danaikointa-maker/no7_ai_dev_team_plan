# Batch 078 — Validate task project context

2027-01-01 · M0 PARTIAL · baseline `592764c`.

- Reproduced a client parser accepting task responses without `project_id`.
  The parser now rejects missing or mismatched project IDs on list, detail,
  create and update responses. Server authorization remains unchanged.
- Dashboard tests 65 passed, TypeScript/Vite build passed, and 22 focused
  Python task/preview tests passed, including isolated SQLite persistence.
- Activated the Dashboard artifact via the existing index on 8082 without a
  service restart. Chromium shell passed at five viewports and the read-only
  project/filter smoke passed. Browser mutation flow and Windows were not run
  in this batch. Previous index: `/tmp/no7-078-rollback.B5yBXI/index.html`.
- Nothing changed in Cloudflare, NetBird, database configuration or templates.
  The dashboard still uses the No7 API backed by synthetic SQLite, not a
  production database. Kanbo and Lamplark are not mounted.

Register: 1 DONE / 11 WAITING / 2 BLOCKED / 0 READY.