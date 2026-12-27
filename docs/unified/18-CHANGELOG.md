# Unified integration changelog

This log records scoped project changes, not releases or production readiness.
Git is authoritative for revisions. Historical evidence appears in the tracker.

## 2026-12-24

- Batch 27: offline strict browser-runner request syntax validation only;
  no transport, remote execution, browser or Windows test.
- Batch 26: added synthetic signed identity-to-task integration test; no runtime
  policy change or actual Keycloak/browser verification.
- Batch 25: ran existing dashboard and isolated API regression baselines; no
  feature or runtime changes. Browser/build remain blocked.
- Batch 24: five isolated task regression cases; no runtime behavior change.
- Batch 23: persistent autonomous testing rules and proposed runner security plan;
  environment/browser/Windows execution blocked, no runner implementation.
- Batch 22: drafted proposed BFF security/session and isolated rehearsal gates;
  no runtime, authentication policy, provider or application behavior changed.
- Batch 21: added synthetic OIDC audience/authorized-party tests; no auth changes.
- Batch 20: owner selected Keycloak as isolated IdP candidate; no installation or
  integration. Recorded token-audience interoperability gate.
- Batch 19: owner selected server-side session/BFF; identity implementation and
  provider selection remain open.
- Batch 18: added isolated cross-tenant and create-audit rollback checks and
  prepared a shared-identity decision; no UI integration.
- Batch 17: bounded task update version input; isolated regression only.
- Batch 16: added optimistic-versioned task title update and isolated denial and
  audit-failure regression checks; no UI or worker integration.
- Batch 15: added central task detail and isolated project-boundary, archive,
  pagination and migration checks; no UI or worker integration.
- Batch 14: owner selected No7 central authority and separate greenfield data;
  added initial task create/list metadata foundation. Integration remains incomplete;
  verification and limitations are recorded in the progress tracker.
- `ea7ea4a`: published snapshot and opt-in local Ollama advisory, per prior handoff.
- `1151c52`: Phase 0 audit/master plan checkpoint and advisory failure-recovery test.
- `97456a3`: proposed integration architecture and preliminary acceptance matrix.
- `1909e68`: Phase 0 scoped audit blockers and import-order lint correction.
- Current batch: expanded mocked Ollama response validation regression coverage;
  created explicit resume/changelog records. Tests and limitations are in tracker.
- Batch 6: fixed advisory confirmation accepting numeric `1`/`1.0`; requires JSON
  boolean `true`, with isolated regression and unchanged private error handling.
- Batch 7: added local control-event same-tenant project isolation regression;
  no runtime behavior change or worker implementation.
- Batch 8: added isolated cross-tenant ledger and replay membership-revocation
  regression, with simulated identity and no production behavior change.
- Batch 9: prepared unapproved task-authority options and cutover/recovery gates;
  no integration, target access or migration performed.
- Batch 10: recorded authorized redacted local service inventory; host-to-VM100
  identity and service relationships remain unverified.
- Batch 11: prepared unapproved worker lifecycle, fencing and evidence proposal;
  no worker runtime or host test was created or run.
- Batch 12: recorded owner-confirmed canonical templates and project-use scope;
  redistribution remains unauthorized, target deployment separately gated.
- Batch 13: recorded scoped template identity, task, simulation and gateway seams;
  no template source/assets published and no integration executed.