# Batch 046 — M0 First Working Preview (2026-12-27)

SOLO / self-review only. Five subtasks under existing P08-T002; reuses P03 central
task authority, not another engine or accepted Phase 2/3 integration. V5 process
was first committed/pushed separately at f51bee6; no Phase 0 restart.

| Subtask | Purpose / usable result | Local evidence | Status |
| --- | --- | --- | --- |
| 1 | Isolated loopback SQLite rehearsal; synthetic identity explicitly NOT shared login | test_preview.py; live /status; Host refusal | IMPLEMENTED |
| 2 | Choose project, list tasks, fetch detail from existing API | Chromium and task API regression | IMPLEMENTED |
| 3 | Create task and version-checked title update; refresh persistence | Chromium POST/GET/PATCH; SQLite restart test | IMPLEMENTED |
| 4 | Denied/invalid token/project, 409, network recovery, memory-only session | focused API + browser; no page exceptions | IMPLEMENTED |
| 5 | Build/browser/responsive verification and retained preview | TS/Vite, five actual screenshots | IMPLEMENTED |

## Verification

- `.venv-linux311/bin/python -m pytest -q`: **615 passed, 7 skipped**, 24.53s,
  622 collected. Redis/PostgreSQL opt-ins and PowerShell lifecycle not run.
- Node v24 installed VS Code runtime, `--experimental-strip-types --test
  apps/dashboard/src/*.test.ts`: **62 passed**, zero skipped/failed.
- TypeScript `tsc -p apps/dashboard/tsconfig.json` and Vite build: PASS (36 modules).
- Scoped Ruff check/format and Git diff whitespace: PASS at verification.
- `tools/browser-runner/preview-smoke.mjs`: Chromium PASS, zero page errors,
  create/detail/update/409/refresh/persistence/clear; missing/invalid token 401,
  unknown project 404, foreign Host 403; network abort shown then recovery.
- Viewports: 1920x1080, 1600x900, 1366x768, 768x1024, 390x844. Actual screenshots
  `/tmp/no7-m0-{width}.png`; mobile screenshot visually inspected. These are not
  comprehensive accessibility or visual-baseline acceptance.
- Private artifacts: `/tmp/no7-m0-browser-result.json`, `/tmp/no7-m0-browser.log`,
  `/tmp/no7-m0-node-tests.log`, `/tmp/no7-m0-full-pytest-final.log`. Not committed.

## Problems and fixes

- Existing dashboard contract prohibited all writes. Regression reproduced;
  narrowed allowance only to Central task metadata through existing auth/version
  API; all other dashboard panels still read-only. No production auth changed.
- README test count drift 621→622 corrected at all four current claims.
- Ruff formatting/B008 corrected to existing Annotated dependency conventions.
- Chromium lacked Thai font fallback; reused existing temporary fontconfig,
  installed nothing. Final screenshot shows Thai.
- Ordinary synthetic user is intentionally denied super-admin registry (403),
  but authorized project/task flow works. This refusal is expected, not a bug.

## Try it / lifecycle

URL: `http://127.0.0.1:8765/preview` on this host, or VS Code forward port 8765
privately to the owner's browser. Copy synthetic credential, open Dashboard,
paste Bearer token, apply, choose SYNTHETIC project, create/select/update task.
Refresh browser clears credential; retrieve again from /preview. This is NOT
OIDC/Keycloak, no real account, no worker, no production DB or deployment.

Process 85930 at handoff; verify `/tmp/no7-m0-preview.pid` and command before
stopping with SIGTERM. Data: `/tmp/no7-m0-preview-3fil0l_u/preview.sqlite`, private
directory, FK enabled. Token rotates on process restart. Data has no backup or
durability guarantee beyond retained temp directory; normal standalone launcher
creates a fresh temp directory. Retained instance has no automatic restart.

## Incomplete / deferred

- Independent QA/security: unavailable; same-session skill review is self-review.
- Windows headed/noVNC: LIVE_BROWSER_PENDING (no noVNC/websockify/Xvfb available).
  Headless Chromium is real browser testing, not a visible owner live demo.
- Shared BFF/Keycloak session: blocked on isolated identity/session/lifecycle
  contracts. Synthetic preview does not satisfy or replace this dependency.
- PostgreSQL simultaneous update/audit/migration acceptance: return when isolated
  CI resource/connection and required coverage ready; SQLite is not proof.
- Kanbo, workers, Lamplark, target deployment: retain current master dependencies.
- Task list limited to 50; no pagination/search/status-edit/assignment in this slice.

## Counts and next five

Batch: 5 implemented/local verified, **0 DONE**, 5 await required review/live
acceptance. Local implementation coverage 5/5 = 100% for this slice ONLY, not M0
or project completion. Register remains 14 coarse packages, 0 DONE, 14 remaining;
whole-project percentage N/A because inventory is preliminary. Architecture/
session blocked; core task API + native dashboard preview locally functional;
Kanbo/Lamplark/worker unchanged and not accepted; QA rehearsal partial.

1. Independent review of this diff — required before acceptance.
2. PostgreSQL same-version concurrent update/audit regression — closes real DB gap.
3. BFF/IdP issuer/client/session/revocation isolation agreement — unlock shared login.
4. Shared login project/task browser slice once 3 ready — replace rehearsal identity.
5. Windows/noVNC owner demo when approved runtime available — closes visible UX gate.

Stop after this batch; no deployment, worker, installation or public listener.