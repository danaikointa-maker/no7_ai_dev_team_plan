# Acceptance Criteria, Guardrails and Recommendations

> These are the target criteria, not the current state. What the code enforces **today**, and what is
> still missing, is in [`SECURITY_NOTES.md`](SECURITY_NOTES.md).

## Minimum acceptance cases
- [ ] New project onboarding detects framework and builds an isolated manifest without modifying original.
- [ ] Project A viewer cannot see Project B tasks/logs/events.
- [ ] Every worker event has validated envelope and unique event ID.
- [ ] Duplicate event delivery does not duplicate history or animation transitions.
- [ ] Reconnect gets snapshot + missed events in correct order.
- [ ] UI labels demo data; live mode never fills missing data with fabricated progress.
- [ ] Idle/offline/blocked/waiting-approval distinguishable visually and textually.
- [ ] Worker inspector matches authoritative task record.
- [ ] Approval prevents executing unsafe request until authorized approval.
- [ ] Reviewer agent has no filesystem mutation/shell write capability.
- [ ] Worktrees isolate parallel tasks; merge conflicts are resolved with review.
- [ ] Retry counter and task timeout work; task terminates after retry limit.
- [ ] Costs have attribution and exceed-budget policy.
- [ ] Secret scanning and redaction in logs/events.
- [ ] Backend failure does not silently show workers as active.
- [ ] Critical features accessible without animations; keyboard and reduced-motion support.
- [ ] Load/performance tests meet documented targets in target hardware.
- [ ] Database restore from backup tested, not just backup creation.
- [ ] Status/history survive dashboard refresh and server restart.
- [ ] Integration tests verify one end-to-end project workflow.

## Threats and mitigations
- Prompt injection in repository: treat repo text as untrusted; tool authorization enforced outside LLM.
- Shell abuse: container/process sandbox; command allowlist and read-only default.
- Secret leakage: separate credential vault, redaction, no keys in prompts or browser.
- Repo destructive edits: worktree isolation, protected branches, approval gates and backups.
- Tenant crossover: project_id-based RLS/service validation and automated tests.
- Unbounded agent loop: maximum task depth, retry count, timeout, token and cost budgets.
- Replay attacks: per-request idempotency key, short-lived signed authorization, audited action IDs.
- Event mismatch: durable event store, sequence per run, reconciliation and stale marker.
- Dependency compromise: pinned versions, lockfiles, code/sca checks, SBOM and signed releases when feasible.

## MVP success definition
A user can onboard a test repository; create a safe task; orchestrator plans and delegates read-only review; event collector persists real events; office shows animated worker states from those events; inspector shows logs; QA outcomes are verified; failed/blocked tasks are distinguishable; restart/reconnect restores correct state.

## Highest-value extensions
1. Worker resource/cost scheduling with fairness across projects.
2. Change impact graph and dependency map before editing.
3. Approval inbox (web + optional chat notification) for risky actions.
4. Workspace snapshots and one-click rollback.
5. Continuous regression and flaky-test analysis.
6. Project knowledge provenance and safe learning promotion.
7. Prompt/skill version comparison and A/B benchmark.
8. Plugin/adaptor capability matrix, instead of pretending every integration is identical.
9. Operational SLO monitoring and alert routing.
10. Accessibility and low-power rendering options from the beginning.
