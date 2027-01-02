# Batch 094 — persistent Redis counter fail-closed recovery / PARTIAL

2027-01-01 · M0 local backend hardening; follow-up regression to Batch 093, not parent-phase acceptance.

## Tasks and outcome

1. **Reproduce remaining edge case (RED):** a Redis fake retained a threshold counter with no TTL and refused `DELETE`; `retry_after()` returned `None`, reproducing fail-open behavior.
2. **Fix locally:** distinguish Redis `TTL=-2` (missing/expired) from `TTL=-1` (persistent). For a threshold counter with no expiry, attempt cleanup, switch this process to the bounded local fallback seeded to the configured threshold, and return a blocking delay even if cleanup fails. A repeated-request assertion caught and fixed an initial one-count seed that allowed the next request through.
3. **Keep regular outage semantics:** ordinary command exceptions continue through the pre-existing temporary fallback/log-throttle path; only evidence of a persistent counter or refused expiry selects fallback-only mode.
4. **README count:** added one regression; updated the root README collected-test count from 645 to 646 so its existing guard remains active.
- **Verification:** focused Redis/auth tests **12 passed**; full API suite **639 passed, 7 skipped**; Dashboard unit tests **70/70**; TypeScript/Vite production build **PASS** to `/tmp/no7-batch095-build`; task-detail Chromium smoke **PASS** at 1920x1080, 1600x900, 1366x768, 768x1024 and 390x844; scoped Ruff lint and format checks **PASS**; `git diff --check` **PASS**. Dashboard/browser checks were read-only synthetic local artifact tests and made no UI code changes.

## Scope and gates

- Files changed for this batch: `apps/api/no7_api/rate_limit.py`, `apps/api/tests/test_rate_limit_redis.py`, `README.md`.
- RED was observed for the new TTL-less counter case. During GREEN, an initial adjustment changed general outage fallback behavior and failed an existing warning-throttle test; that scope regression was corrected and the focused suite then passed.
- Real Redis/PostgreSQL integration **NOT_RUN**; fake-client/unit evidence only. No service, DB, network, worker, IdP, or gateway was contacted or changed.
- Build/UI/browser: **N/A** for this backend-only patch. Windows live browser remains **LIVE_BROWSER_PENDING**.
- Register validation **PASS**, still 14 provisional tasks: 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY. No parent acceptance/status changed.
- Batch 093 commit `55ec0a5eefece76eb4611267f285ba8fcd0c98c6` CI is **SUCCESS** (run 53274848915). Batch 094 checkpoint `45fd4d977d28fc181f72bc94df71ccc5f5a35cb1` is pushed; exact-SHA CI run 53276240072 was **SUCCESS** before the final repeated-request seed correction, so the corrected tree still needs a new exact-SHA CI result.
- Unrelated dirty preview diagnostics/backups remain preserved and excluded.

## Remaining / next

Commit and push the final repeated-request seed correction with this evidence update; verify CI for its exact SHA. Continue with local safe work; do not infer provider, live Redis, cross-process or deployment acceptance from these fake-client tests.