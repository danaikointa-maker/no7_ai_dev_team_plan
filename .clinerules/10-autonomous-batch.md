# Autonomous batch execution

- Execution/reporting source: `docs/unified/24-DEVELOPMENT-EXECUTION-V5.md`.
  Target M0 First Working Preview; revisit dependency-unblocked skipped work first.
  Report phase/purpose/outcome/remaining before work and Thai evidence/URL/counts/
  next five tasks after work. Update register and resume every batch. Avoid duplicate
  systems or documentation not blocking current work. Keep existing safety gates.
- CONTINUOUS: batch reports are progress updates, not session completion. Recheck
  Git/CI and newly ready/deferred work, then continue immediately while safe work
  remains. Use only V5's valid stop conditions, never batch or phase count alone.

- Resume existing workspace and latest checkpoint; never restart completed Phase 0.
- Plan dependency-ordered batches of five tasks by default, up to ten small tasks;
  a blocked or interrupted batch may contain fewer, explicitly marked PARTIAL.
- For each batch evaluate planning, implementation, static analysis, build, unit,
  integration, browser, UI/UX, bugfix, regression, QA/QC, evidence, progress and
  scoped Git commit. Mark non-applicable, NOT_RUN or BLOCKED with reason; never
  claim a skipped gate passed. Continue independent safe work without waiting.
- Preserve unrelated changes. Commit only reviewed authorized scope; a checkpoint
  commit is not acceptance or permission to push/deploy. Stop when safety, access,
  environment, dependency or approval gates prevent meaningful safe work.
- These rules do not create a background process or agent when the session ends.
- Governance V3: use `docs/unified/19-MASTER-TASK-REGISTER.json` for current task
  status; historical trackers are evidence/checkpoints, not independent counts.
  Before each batch and after relevant transitions, check dependencies and waiting
  work with `python scripts/check_task_register.py docs/unified/19-MASTER-TASK-REGISTER.json`.
  Its current validation is partial: review scope completeness, evidence, approvals,
  acceptance and unblocking manually; it does not execute work or mutate status.
  Only DONE counts complete; unknown project totals and percentages remain preliminary.