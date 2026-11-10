# COMMAND — Execute one approved phase

Execute **Phase {PHASE_NUMBER}** from `docs/02_PHASE_PLAN.md`.
Read master blueprint, existing phase report, code and test suite.
1. Scope the smallest implementation slice.
2. Create isolated branch/worktree if code is modified.
3. Implement coherent changes with comments only where needed.
4. Run lint/typecheck/unit/integration/E2E relevant to change.
5. Obtain independent review if subagents are available.
6. Record commands, results and limitations in `docs/PHASE_{PHASE_NUMBER}_REPORT.md`.
7. Update architecture/backlog and stop when acceptance criteria are met, or blocker/approval is required.
Never pretend missing tools ran successfully. Never deploy to production automatically.
