# Batch 084 — Task-detail request race and recovery coverage

2027-01-01 · M0 PARTIAL · continuation from Batch 083; no commit reference.

- Extended the existing synthetic-origin Playwright smoke to open a second task
  while the first detail request is pending, then release the older response and
  assert the second task remains displayed. Added a synthetic HTTP 503 case and
  checked that the error is announced and a later retry succeeds. Also checked a
  slow older success arriving after a newer 503 does not clear that newer error.
- The pending response waiter is registered before releasing the delayed route,
  preventing a race in the test itself.
- No product code changed in Batch 084; the focus-restoration fix remains the
  uncommitted Batch 083 source change. Browser fixture/report/checkpoint files
  remain unstaged.
- Verification: `node --check` **PASS**; TypeScript **PASS**; Vite build **PASS**
  to `/tmp/no7-batch084-final-build`; Chromium smoke **PASS** at 1920x1080,
  1600x900, 1366x768, 768x1024 and 390x844, including focus restore, newer-request
  precedence over stale detail (including old success after newer failure), 503
  alert and retry, wrong-project rejection,
  refresh invalidation, GET-only and no horizontal overflow. Dashboard Node tests
  **70 passed, 0 failed**; scoped `git diff --check` **PASS**.
- No endpoint outside the intercepted synthetic origin was reachable from the
  test; no gateway, Cloudflare, network, DB, service or Kanbo template was changed.
- Register remains preliminary: 14 tasks, 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY,
  no validation errors. Full Kanbo/shared-identity/live-demo acceptance remains
  gated. This batch has no CI result and was not staged/committed/pushed.
- Next: inspect if additional M0 work is dependency-unblocked; preserve all local
  changes and wait for separately approved commit scope before publishing these
  uncommitted Batch 082–084 changes.