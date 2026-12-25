# Autonomous batch execution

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