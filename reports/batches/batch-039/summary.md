# Batch 039 — offline retry and console evidence (PARTIAL)

One bounded test task: extended the existing offline dashboard smoke to click
the Thai retry button, verify each of four requests occurs after that click, and
record/assert console error messages as well as uncaught page errors. No app
behavior changed and no red/green product bug fix is claimed. The console check
matches messages and counts, not per-request causal attribution.

- Dashboard TypeScript/Vite build: PASS.
- Dashboard and validator Node tests: 69 passed, zero failed/skipped.
- Central task/project ASGI tests with synthetic identity and in-memory SQLite,
  including SQLite migration: 36 passed. Not PostgreSQL or a live IdP.
- Linux headless offline smoke: PASS, 12 aborted endpoint requests, 12 matching
  `net::ERR_FAILED` console messages, zero page errors, no other console errors
  observed. Screenshot `/tmp/no7-batch039-offline.png`, visually inspected;
  ephemeral and not Windows evidence. Playwright routing is not a network sandbox.
- `git diff --check`: PASS before checkpoint edits. Self-review only; independent
  QA/security NOT_RUN. No server, real DB, deployment, Windows runner or commit.

Five requested tasks are not complete; next batch not started. Live Windows browser,
real UI/API/DB workflow, target console and PostgreSQL remain NOT_RUN/BLOCKED;
LIVE_BROWSER_PENDING. Need verified Windows host/interactive access and an
explicitly isolated, reviewed test service, disposable DB and synthetic identity.