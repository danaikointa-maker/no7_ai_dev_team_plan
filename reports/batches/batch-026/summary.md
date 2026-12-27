# Batch 026 — signed identity to task API (PARTIAL)

One dependency-ready integration test added; not five tasks. It signs synthetic
RS256 tokens, replaces only JWKS retrieval and OIDC settings, uses the real No7
authentication dependency, disposable in-memory SQLite and ASGI transport.
It exercises owner creation and audit, cross-project membership denial, unknown
subject, wrong audience and missing bearer. It checks task state and absence of
update audit after denied operations. No Keycloak, HTTP server or real database.

Focused auth/task/project/migration suite: 65 passed in 6.49s, exit 0. New test
scoped Ruff and format passed; an initial line-length failure was formatted.
Dashboard tests: 60 passed, 0 failed (Node test runner; no UI/browser). No runtime
bug demonstrated, no production code changed. No independent QA/security review.

Frontend build remains BLOCKED (npm/dependencies absent); Windows runner absent;
browser/UI/console/screenshots and PostgreSQL NOT_RUN, LIVE_BROWSER_PENDING.
No install, target service, old data, worker, deployment or network listener used.
Test and earlier task implementation remain uncommitted together; they cannot
be checkpointed independently without including/reviewing the existing changes.