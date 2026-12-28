# Batch061 — suspended tenant task-write regression

2026-12-28; one bounded bugfix under P08-T002/P03 rehearsal, not five invented
tasks. Source: GitHub PR159 comment5067245250. Its reviews cover older commits,
not BFF baseline071b698; independent identity review/setup gates remain open.

## Contract and outcome

SOLO; scope central task writes and disposable SQLite/ASGI regression. No service,
dependency, real database, migration, worker, template or ingress change. Reject
super-admin create/update with409 tenant_suspended and no task/audit mutation;
resume writes after activation. Preserve role checks before status disclosure.

Root cause: project-role super-admin override bypasses tenant filtering;
_lock_project locks but does not validate tenant status. Both task mutations now
check status under the existing tenant lock before writing. Read behavior unchanged.

## Evidence

- Red: both new cases failed, POST201/PATCH200 instead of409.
- Focused task/project/route suite:44passed. Other PR159 finding on pinned routes
  is already addressed in current source; route-surface regression passes.
- Initial full run:632passed/7skipped/1failed (README638 vs640 collected).
  Updated existing README count; no assertions removed.
- Final full run:633passed/7skipped,640collected,29.28s,exit0.
- Scoped Ruff lint/format and diff check pass after formatting two long lines.
- QA/security are same-session self-review only. SQLite does not prove PostgreSQL
  concurrent suspension behavior. CI of new SHA must be checked after push.
- Build/UI/live browser NOT_RUN: backend-only patch; no changed UI. Existing
  preview HTTP200 is availability only, not acceptance of new code or live demo.
- Raw local evidence: /tmp/no7-061-red.txt, /tmp/no7-061-finaltests.txt,
  /tmp/no7-github-review-discovery.txt, /tmp/no7-pr159-review-scope.txt.

Register remains14preliminary packages,0DONE; P08-T002 parent blocked. Next:
verify exact-SHA CI, then actual independent review071b698, P00 ownership/acceptance,
separate isolated setup/rollback approval and IdP/browser/DB acceptance. No more
ready findings identified; no background work or production-readiness claim.