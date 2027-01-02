# Batch 095 — resume recovery and M0 verification / PARTIAL

2027-01-02 · M0 First Working Preview · no parent phase acceptance.

## Purpose and outcome

Resumed from the forward-only Batch 094 recovery commit `3cb5b650824de4952997b54168b09e2f10f5d0ed`. Rechecked repository instructions, V5, register, tracker/resume, upgrade reconciliation, Kanbo seam notes, current source, Git status, and exact branch relationship. Register checker reports 14 provisional work packages: 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY, no errors/unblocked tasks.

No supported Dashboard task-form defect was found: existing `taskTitle` trims and validates titles and the submit button disables invalid values. No speculative source patch was made. Read-only Kanbo inspection reconfirmed that the template Board/TaskDialog depend on Kanbo's independent session and mutable `/api/tasks`/planner routes; mounting that surface is not safe without resolving the existing shared identity and single-authority prerequisites. No template source was changed, run, staged, or redistributed.

## Verification and recovery

- API suite: **639 passed, 7 skipped** (`.venv-linux311/bin/pytest -q`).
- Dashboard unit suite: **70 passed** using the existing Node 24.22.3 toolchain by absolute path; no dependency install.
- TypeScript: **PASS** using the Dashboard workspace `tsconfig.json`.
- Vite build: **PASS**, output `/tmp/no7-batch095-build`.
- Isolated synthetic task-detail Chromium smoke: **PASS** at 1920x1080, 1600x900, 1366x768, 768x1024, and 390x844. It exercises only intercepted synthetic requests, including GET-only detail, wrong-project rejection, stale responses and keyboard focus; it does not prove live authenticated data or Kanbo integration.
- First smoke attempt used stale `/tmp/no7-batch081-build` and failed the focus-restoration assertion, which that old artifact predates. Repointing the same runner at the fresh build above passed all five viewports.
- First Vite invocation from the repository root failed to resolve `index.html`; rerunning from `apps/dashboard` with the existing workspace binaries succeeded. No code fix was indicated by either environment/path failure.
- Scoped Ruff lint/format on the already-committed Redis fix and `git diff` check: **PASS**.
- Loopback gateway `http://127.0.0.1:8082/` returned HTTP 200 on a read-only check; no routes, artifact, process, or data changed. Existing gateway artifact age/current feature acceptance were not established by this check.
- Exact-SHA CI for recovery SHA `3cb5b650824de4952997b54168b09e2f10f5d0ed`: **SUCCESS**, run `53277720588` (push event, exact `head_sha` confirmed). The recovery branch tracks origin at 0/0. This CI result applies to the recovery code commit, not the later checkpoint-only commit in this batch.
- Windows headed demo: **LIVE_BROWSER_PENDING**. Real Redis/PostgreSQL integration: **NOT_RUN**.

## Scope and safety

No application or test source changed in this batch. No DB, service, worker, gateway, network, domain, identity provider, or template runtime was changed or started. The following existing unrelated work remains untouched and unstaged: `tools/preview/server.py`, `tools/preview/server.py.before-access-diag-20270101-085051`, and `tools/preview/server.py.before-issuer-diag-20270101-085408`.

Cloudflare, Tunnel, Access, domain/DNS/SSL, NetBird, firewall, connectivity, and infrastructure work remain suspended by owner instruction. They were not used as blockers for local verification.

## Remaining and resume

- Register is unchanged: 1 DONE / 11 WAITING / 2 BLOCKED / 0 READY (14 provisional packages; not a whole-project denominator).
- P02 shared session/IdP and P03 Kanbo mutable flow remain dependency-gated; no status was promoted.
- Keep the local recovery branch and its normal-pushed commit; exact-SHA CI still needs a supported check when available. Do not rewrite history or touch unrelated diagnostics.
- Continue with a concrete dependency-safe local defect or acceptance slice; do not create a second task engine or claim the synthetic smoke is live Kanbo acceptance.
- No new preview URL is offered: this batch neither published a new artifact nor verified a new feature through the gateway.