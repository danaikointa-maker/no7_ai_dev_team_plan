# Batch063 — project filter / registry authorization UX — locally verified

2026-12-29. Owner reported registry denial and disappearing projects over SSH forwarding.

## Evidence and diagnosis

- Existing preview `/preview` HTTP200 confirmed before edits.
- New real Chromium regression `tools/browser-runner/project-filter-smoke.mjs`
  obtained synthetic credential in memory, confirmed projects200 and platform
  registry403 `super_admin_required`. No credential printed or committed.
- RED: `/tmp/no7-b063-red.txt`, EXIT1: choosing active sent no status instead
  of active. Existing onChange updated React state then immediately called a
  callback closing over the previous status.
- Task selector shared the filtered project page: filtering removed the chosen
  option. Empty text incorrectly implied no visible projects globally.
- Preview user is a tenant/project owner, not platform super admin; registry403
  is expected RBAC, not a demonstrated tunnel failure. Backend RBAC unchanged.

## Implementation

- Pass selected status explicitly; include loadProjects in applyToken dependencies.
- Preserve selected task project option outside current filtered page.
- Explain filtered empty states and that status dropdown is not a lifecycle edit.
- Fetch identity independently of registry success; explain registry403 scope.
- Sequence-guard project/registry responses and invalidate on token clearing;
  start independent registry/project loads together.

## Resume evidence — five-task window

Owner requested five bounded follow-on tasks in the existing scope, not five new
parent packages. Execution SOLO, same-session QA/security review, budget unknown.

| Local task | Acceptance / evidence | State |
| --- | --- | --- |
| 1 runner/state reconciliation | Read late green log and current git/process capture; no duplicate running smoke observed in capture | Verified at inspection; runner subsequently blocked again |
| 2 filter correctness | New status sent on first change, real API status200; red/green evidence | Verified |
| 3 selected project / authorization UX | Option survives four filters; identity visible with registry403; token clear removes selector | Verified in original smoke; security review is self-review only |
| 4 integration and delayed-response regressions | Node64/build/original filter smoke/main browser pass; newly extended race checks have no execution evidence | PARTIAL |
| 5 delivery and exact-SHA CI | Evidence checkpoint updated; final validation/commit/push/CI cannot proceed without execution evidence | BLOCKED |

Recovered `/tmp/no7-b063-green.txt`: NODE_EXIT0,64passed/0failed;
BUILD_EXIT0 (tsc/Vite); FILTER_EXIT0; SMOKE_EXIT0, no page errors and widths
1920/1600/1366/768/390. These commands finished after the previous session's
missing-file checks, superseding the earlier GREEN NOT_VERIFIED checkpoint.
No post-green implementation edits were made; only browser regression extension.

`/tmp/no7-b063-resume.txt` confirms only six intended Batch063 paths modified or
untracked, synchronized branch before delivery, preview PID85930, no smoke
process in that capture. Reviewed App.tsx diff. No backend/RBAC/storage/network
changes. Selected option is display metadata, not an authorization bypass.

Extended filter smoke now holds real API responses for old-filter ordering and
pending me/registry/projects responses across token clear/reapply/clear. This
extension is NOT_VERIFIED, not a claimed pass. Same-session read-only QA/security
review found no new confirmed issue in the scoped implementation; independent
review and live Windows acceptance remain pending.

## Current verification blocker / handoff

- Initial register validation: 14 packages,11 WAITING/2 BLOCKED/1 IMPLEMENTED,
  0 DONE, no unblocked packages/errors. No parent gate closed.
- Runner stalled again: race-smoke command and separate final register/diff check
  each returned after300seconds. `/tmp/no7-b063-races.txt` and
  `/tmp/no7-b063-final-check.txt` absent at last read. Do not repeat blindly:
  inspect terminal and queued command state first. No terminal/process kill used.
- Current extended test, final diff/register validation, commit/push and new-SHA
  CI remain BLOCKED. Full Python suite NOT_RUN in this frontend-only window.
- Resume: recover command execution; inspect queued outputs and complete current
  diff; run extended filter smoke, register/diff checks; repeat build/main smoke
  if implementation changes; then scoped commit, normal push and exact-SHA CI.
  Never print synthetic token. Do not report all five tasks DONE.
- No backend restart, network/firewall/Tailscale configuration or database edits.
  Windows/client18765 demo and independent QA remain unverified.

## 2026-12-29 recovery and delivery handoff (supersedes runner blocker above)

Resumed existing five-task window, not a new batch or new parent package. Git
fetch succeeded with branch ahead/behind0/0, preserving all six pending paths.
Observed an interactive Git pager blocking one inspection; subsequent commands
use `git --no-pager`, bounded execution and private output capture. No service or
unrelated process was killed. `gh` is absent; public GitHub API returned baseline
ae62f73 CI52431396953 completed/success. No dependency installation.

| Local task | Current acceptance evidence | Result |
| --- | --- | --- |
| 1 runner/state reconciliation | Captured checks complete; current register errors0,14remaining/unblocked0 | PASS |
| 2 filter correctness | Chromium first-change status and real API200 across four filters | PASS |
| 3 selected project / authorization UX | Selected project retained; me visible despite expected registry403; clear removes identity/selection | PASS, self-review only |
| 4 integration and response races | Current build,64Node,9API; extended delayed-response regression and full synthetic browser flow | PASS locally |
| 5 evidence/delivery | Current docs/register/checkpoint reviewed; commit/push/exact-SHA CI recorded in subsequent delivery checkpoint | See delivery checkpoint |

Verification from `/home/danai/no7_ai_dev_team_plan`, existing Node24.22.3,
npm11.6.2, project Playwright and existing extracted browser libraries:

- `/tmp/no7-b063-verify-current.txt`: workspace Node tests64passed/0failed,
  NODE_EXIT0; TypeScript/Vite BUILD_EXIT0. Initial root npm script invocation
  failed127 because nested `npm` was not on PATH; direct existing npm CLI with
  `--workspace @no7/dashboard run test` / `run build` succeeded. No scripts or
  dependencies were changed to hide that environment failure.
- `/tmp/no7-b063-api-current.txt`: existing Python environment, focused
  `test_preview.py` and `test_central_task_regressions.py`,9passed3.00s,API_EXIT0.
- `/tmp/no7-b063-browser-final.txt`: post-build extended project-filter smoke
  FILTER_EXIT0 and preview smoke SMOKE_EXIT0. Held real API responses prove older
  filter results and pending me/registry/projects results cannot repopulate state
  after a newer filter or clear/reapply/clear token sequence.
- Main browser: synthetic CRUD/conflict409/refresh/persistence/51-row paging,
  malformed/aborted response recovery, lost-write response with one persisted row,
  no automatic write retry, token clearing and no browser storage; pageErrors[].
  Viewports1920/1600/1366/768/390; inspected actual390/1600 screenshots. Token
  input remains usable and registry permission error is explicitly explained.
- Same-session read-only QA/security: no new confirmed finding in scoped diff;
  request counters invalidate cleared/older results, preserved selection is display
  metadata only, backend RBAC unchanged. Not independent acceptance.
- Full Python rerun NOT_RUN in this frontend-only recovery; prior Batch062 full
  result is historical, not a new run. Windows/noVNC LIVE_BROWSER_PENDING; real
  IdP/target PostgreSQL and workstation tunnel acceptance remain BLOCKED.

Preview retained: PID85930, `http://127.0.0.1:8765/preview`, HTTP200. Synthetic
credential only on preview page/in memory; refresh clears dashboard token, data
persists for this instance. No restart/DB/network/worker changes. Operator stop
only after verifying PID85930 still belongs to this isolated preview. Raw logs
and screenshots remain private under `/tmp`, not staged.

Next five dependency-gated actions: exact-SHA delivery CI; independent review of
071b698 via existing review handoff; P00 scoped service/data ownership acceptance;
separate isolated BFF/IdP setup/rollback approval after review; actual Windows or
approved visible-demo evidence. Do not implement blocked runtime or invent UI
features to fill another batch. Register remains preliminary14packages0DONE.

## Final delivery and dependency recheck

- Six-file implementation commit e6bc4f4e2ac4034bdb11f572357952a9c66569a7
  normal-pushed to checkpoint/team-baseline-20261227. Exact-SHA CI52468600037
  completed SUCCESS; dashboard/python jobs success. No main merge.
- Additional full Python run633passed/7skipped29.05s,FULL_EXIT0 in
  /tmp/no7-b063-full-current.txt supersedes NOT_RUN above. Skips remain skips.
- Post-delivery fetch0/0; register errors0/unblocked0,14remaining/0DONE. Current
  PR159 reviews/comments refer to older commits; prior route/suspended-tenant
  findings addressed, no new independent071b698 acceptance or ready work found.
- Xvfb/x11vnc/websockify processes now present; historical absent-tool notes are
  stale. Ownership/isolation/authentication/approved lifecycle unknown; no
  connection, listener change or reuse attempted. Windows/noVNC pending.
- Five local recovery tasks delivered with local checks and exact-SHA CI, not
  parent acceptance. Independent review/scoped setup/target gates prevent further
  meaningful implementation. No artificial Batch064 or background work created.
- Next five: independent071b698 review; reconcile findings; P00 scoped service/
  data ownership acceptance; separate BFF/IdP setup/rollback approval; approved
  visible-demo target evidence. Resume when a real gate changes.