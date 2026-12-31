# No7 AI Officer Studio — project operating instructions

- Project root: `/home/danai/no7_ai_dev_team_plan`. Inspect current source, Git status,
  relevant instructions, and `docs/unified/14-PROGRESS-TRACKER.md` before changes.
- The owner authorizes appropriate scoped commits and normal pushes after review and
  verification. Preserve unrelated work; never force-push, reset hard, clean user
  files, include credentials, or treat permission to commit as permission to deploy.
- Main delivery goal: integrate No7, Kanbo and Lamplark through one authoritative,
  project-isolated operating plane; do not fabricate worker state or duplicate engines.
  Follow the canonical plan in `docs/unified/01-MASTER-PLAN.md` and record evidence.
- Work in dependency-aware batches of five bounded tasks by default, up to ten small
  tasks where appropriate; if blocked, record a smaller partial batch honestly. Continue
  unblocked work; record actual
  checks and blockers, not invented progress. `DONE` requires acceptance evidence.
- Follow `docs/unified/24-DEVELOPMENT-EXECUTION-V5.md` for the owner-approved
  execution/reporting process and M0 First Working Preview. Inspect deferred work
  before scheduling, update register/resume every batch, and preserve safety gates.
  Use its single-origin gateway rule for all development preview links.
- Execution is CONTINUOUS per the owner's 2026-12-27 instruction: report/checkpoint
  after each batch, then select and execute the next ready work in the active
  session. Batch/phase completion is not a stop condition. Valid safety/access/
  resource stops remain in V5; no claim of background work after session ends.
- Native VM100 is the target; do not start/stop services, alter network/production,
  access real data, migrate/restore a database, or install dependencies without the
  necessary scope, rollback and authorization. No Docker is required.
- Treat local model and all external inputs as untrusted. No cloud fallback or source
  disclosure without project policy; preserve RBAC, isolation, audit and fail-closed.
- Owner confirmed `resource/07-kanbo` and `resource/134-lamplark` as canonical and
  authorized inspection, modification, build and deployment for this project; source
  and asset redistribution was not authorized. Do not commit or distribute them.
  Preserve applicable license obligations and require separate target-specific
  approval, rollback and safety gates before actual deployment. Do not run worker scripts.
- The 3D office's scripted state is not real AI execution. Mark unknown/stale/offline
  honestly, and never infer worker activity from metadata or visual animation.
- Protect secrets and customer data; avoid printing environment values, tokens,
  credentials, private payloads, or database contents. No destructive Git operations.
- Report in Thai. Tests not run are not passes; QA/security review in one session is
  self-review, not an independent agent. Do not claim background work after stopping.

## Owner instruction 2026-12-31 — continuous development

This supersedes earlier independent-review, Draft PR and handoff waits for development in all plans, reports and checkpoints. Self-review plus recorded passing checks against functional, security and integration criteria suffice for development DONE. Never claim external review. PR creation, GitHub authentication, merge reviews and owner feedback on a preview do not block local work. Keep actual repository merge requirements, release approvals, data isolation and production protections separate and intact.

After a failure reproduce, fix, rerun the failing check and relevant regression tests, then resume the interrupted task immediately. Revisit newly unblocked work before new tasks. When READY is empty, inspect IMPLEMENTED, FAILED and partial tasks for testable steps, including isolated M0 preview work. Report each batch in Thai and immediately continue. Stop only on completion, owner request or exhaustion of safe actionable work.

As soon as a preview is testable, send the owner a clickable verified URL in chat, prerequisites or SSH forwarding using actual ports, numbered actions, expected results and known limitations. Distinguish VM verification from Windows access and synthetic data from real flows. Keep the isolated preview available and continue without waiting for feedback. Never expose secrets or publish internal ports.
