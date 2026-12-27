# Batch 024 — task API regression coverage

Status: PARTIAL; build BLOCKED; LIVE_BROWSER_PENDING. Five bounded test cases
were added against the existing uncommitted central task API, not new features:

1. Invalid creation leaves no task or creation audit.
2. Unknown task read/update returns 404 and no update audit.
3. Cross-project task update is denied and leaves task/audit unchanged.
4. Stale version returns 409 and preserves accepted database state and audit.
5. Invalid pagination is rejected.

Evidence: in-memory SQLite, ASGI and overridden authentication; no real database
or IdP. Focused auth/task/migration/project test command: 64 passed in 6.40s,
exit 0. New test file Ruff check and format check: exit 0. Initial Ruff check
found six overlong lines; formatting corrected them, rerun passed. No runtime
bug was demonstrated and no production code was changed.

Node 24.22.1 exists inside a VS Code server installation, but npm, Chromium,
Playwright and PowerShell were not found in PATH; root node_modules is absent.
This does not establish global absence. Frontend build NOT_RUN/BLOCKED; no
browser, screenshot, console, actual Windows runner, real API integration or
PostgreSQL test was available. Independent QA/security NOT_RUN; this is self-review.
No service, worker, old data, install, deployment or target DB was touched.
Execution time beyond recorded pytest run was not measured. Full acceptance is
not claimed. Git checkpoint must include the uncommitted task implementation or
remain uncommitted; do not commit tests that depend on absent HEAD files alone.