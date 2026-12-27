# Batch 028 — offline JSON whitespace validation (PARTIAL)

One bounded bug fix, not five tasks. The offline request validator previously
accepted non-JSON whitespace through JavaScript `\s`; `JSON.parse` rejects the
same input. Added a regression first: it failed with a missing exception, then
limited whitespace to JSON space, tab, carriage return and line feed.

Verification: Node syntax check passed; validator tests 5 passed; dashboard
unit tests 60 passed; isolated task/auth/projects tests 35 passed. These do not
exercise a browser, Windows, a real IdP or PostgreSQL. QA/security review was
self-review only. Frontend build BLOCKED (dependencies unavailable); Windows
browser, UI/API/console/DB end-to-end and screenshot NOT_RUN. No live browser
runner, SSH transport, authentication or replay defense was added. Existing
uncommitted task and browser work remains uncommitted; no services started.