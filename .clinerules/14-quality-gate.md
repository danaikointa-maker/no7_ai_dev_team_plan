# Quality gate

- Report PASS, FAILED, BLOCKED, PARTIAL or LIVE_BROWSER_PENDING per applicable
  gate, and also explicitly identify NOT_RUN and N/A rather than treating them as
  passes. Full acceptance needs relevant build, tests, integration, browser and,
  for UI, evidenced Windows live demo; no unresolved critical bug or regression;
  evidence and tracker updated. Backend-only work uses API/integration evidence.
- Review real Kanbo features and No7 modules only when implemented and isolated;
  do not claim agent execution, realtime or end-to-end acceptance without a real
  authorized worker, actual backend evidence and independent QA/security.
- Respect production/DB/worker/deploy and secret-handling approvals in AGENTS.md.
  Self-review is not independent review. Reports and checkpoint commits do not
  imply deployment readiness. Do not commit private test artifacts.