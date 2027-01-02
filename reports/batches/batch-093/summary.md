# Batch 093 — Redis auth-failure limiter expiry regression / PARTIAL

2027-01-01 · M0 local backend hardening; not parent-phase acceptance.

## Tasks and outcome

1. **Bounded auth review:** inspected the existing Redis/in-process failure limiter and its fake-client tests only. No Redis, IdP, credentials, real data, worker, service, or network configuration was accessed.
2. **Regression first (RED):** added a deterministic fake Redis whose `EXPIRE` returns `False`; the test reproduced that repeated failures were not throttled (`retry_after` returned `None`).
3. **Minimal fix:** check the expiry result, attempt cleanup, and keep the limiter on its bounded in-process fallback after a refused expiry so later requests do not return to the unbounded Redis counter.
4. **Related regression guard:** the new test exposed a stale root README test count (644 versus 645 collected). Updated the four corresponding count references; did not weaken the count guard.
5. **Verification:** focused Redis/auth suite **11 passed**; full API suite **638 passed, 7 skipped**; scoped Ruff check and format check **PASS**; `git diff --check` **PASS**. The 7 skips remain skips (optional services/platform checks), not passes.

## Scope and gates

- Changed files: `apps/api/no7_api/rate_limit.py`, `apps/api/tests/test_rate_limit_redis.py`, `README.md`.
- Build: **N/A** (Python-only backend patch). Browser/UI/UX: **N/A**. Real Redis/PostgreSQL integration: **NOT_RUN**; no live service was contacted.
- Windows live browser: **LIVE_BROWSER_PENDING**, unchanged. Gateway 8082 was not changed; no preview URL claims new code.
- Task register checker: **PASS**, 14 provisional records; 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY. No parent status promoted: this bounded limiter regression is not BFF/IdP acceptance.
- Existing dirty `tools/preview/server.py` diagnostics and its two backup files were preserved and excluded.
- Git commit/push and CI for this patch: **PENDING** at report authoring; previous CI success applies only to SHA `4d541d7de2db2d845a93ca103ab006b6b9af41b3`.

## Remaining / next

Recheck the scoped diff and commit/push only these reviewed files plus this checkpoint. Then verify CI for the exact new SHA. Continue with dependency-unblocked local work; do not implement BFF/provider setup or touch suspended network work without the existing gates.