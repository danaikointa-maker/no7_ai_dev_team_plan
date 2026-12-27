# Batch 027 — offline request syntax gate (PARTIAL)

One bounded implementation task, not five: strict offline validation for a
proposed Windows-runner request. It accepts a canonical UUID v4 and one fixed
suite name in a narrowly ordered JSON-like wire format; unknown fields, command,
path-like IDs, malformed/oversized and duplicate keys are rejected. The suite
name is reserved only; no suite or execution exists. No IO or network is added.

TDD: first node test run failed because validator was absent; four tests passed
after implementation. Node syntax check passed. Task/project SQLite regressions:
36 passed in 5.56s. No Windows, browser, frontend build, PostgreSQL or real IdP
test ran. Build BLOCKED, LIVE_BROWSER_PENDING. No screenshot available.

The validator is not transport authentication, authorization, replay prevention,
an SSH runner or evidence of security acceptance. Independent QA/security NOT_RUN;
self-review only. No install, production data, worker, server or deployment.