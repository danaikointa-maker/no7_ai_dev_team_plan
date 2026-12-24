# Real worker lifecycle and evidence — proposal only

**PROPOSED / BLOCKED.** This document does not authorize implementation, a
worker, source access, a sandbox, execution, host tests or deployment. It refines
[architecture](02-ARCHITECTURE.md) and acceptance IDs AGT-01, AGT-02 and QA-01 in
the [integration matrix](03-INTEGRATION-MATRIX.md). Decisions and target evidence
remain with the owner and independent reviewers.

## Existing boundaries, not a runtime

- U14 and the local control-event ledger record non-executing metadata; an
  `approved` control payload is not authorization to execute. See
  [P4.1](../P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md).
- [U5/U8 host-acceptance preparation](../ISOLATED_EXECUTION_HOST_ACCEPTANCE.md)
  remains blocked-only: one worker and zero retry are ceilings in that older
  preparation, not permission to run one. Its Windows/Docker/WSL evidence slots
  do not establish a Linux VM100 sandbox. Nothing here modifies U5/U8.
- `config/event-schema.json` describes a future worker-event-v1 envelope; its
  existence does not implement a producer or enforce worker authority. This
  proposal does not assert compatibility with that schema or reuse P4 events.

## Required decisions and trust boundaries

Human owner sets approved work scope, environment and data/tool policy; No7's
future server must enforce tenant/project authorization, durable admission and
audit. A distinct scoped worker identity runs only in an independently accepted
sandbox; model output and all repository material are untrusted inputs. Office
and board are projections, never authority for authorization or execution.

Before design becomes implementation, choose the authoritative task/run owner,
database and transaction strategy, worker identity and credential lifecycle,
sandbox/egress/secret and workspace policy, approval expiry/revocation, limits,
retry policy, artifact retention and cleanup. Owner must approve the pilot scope,
host and resources separately. All are **unknown**, not inferred from this file.

## Proposed minimum lifecycle and lease semantics

1. **Admission:** a server verifies human authorization, immutable work scope,
   project membership, policy and resource budget before creating an eligible
   run and an audit record atomically. Missing policy, unavailable authority or
   failed audit means no admission. Neither a planning record nor a model response
   is an execution grant.
2. **Claim:** one eligible worker atomically claims one eligible run, obtaining
   a bounded lease and monotonically increasing fencing generation. The durable
   authority's clock governs expiry; concurrent claims yield at most one winner.
   Lease credentials are scoped, short-lived and never shown in UI/log output.
3. **Run/renew:** authenticate the worker and validate project, run, current lease,
   generation and state on every renewal and accepted transition. Renewal cannot
   revive an expired or cancelled lease. Failure to renew stops authorized work;
   loss of coordinator is not proof that a process has stopped.
4. **Fence side effects:** rejecting stale completion reports alone is insufficient.
   Every protected write/dispatch/artifact promotion must check the current fence
   at its authority boundary, or use an isolated attempt whose results cannot be
   promoted after lease loss. Irreversible external actions that cannot enforce a
   fence require a separate approved idempotent protocol or are prohibited.
5. **Cancel and recovery:** a human-authorized cancel records intent durably and
   prevents new claims/renewals; a worker is asked to stop, and sandbox termination
   and cleanup are separately verified. `cancel_requested` is not `cancelled`.
   If termination cannot be verified, mark outcome unknown and quarantine the
   workspace; do not retry or declare the process stopped. Lease expiry alone is
   not evidence that old side effects ceased. Retry only after verified isolation
   and a separately approved bounded retry policy; the existing U5 preparation
   remains zero retry.
6. **Completion:** accept terminal result only for the current valid attempt,
   with bounded evidence references and auditable outcome. Execution success is
   not QA acceptance, owner approval, delivery, merge or deployment. Partial or
   unavailable evidence remains unknown/blocked, not fabricated success.

This is a conceptual contract, not a selected transport, schema, database,
security proof or guarantee of exactly-once execution.

## Truthful status projection

The future server must expose provenance and freshness of authorized run evidence.
Only a confirmed current run/lease and sufficiently fresh server-observed worker
evidence may be shown as **active**; freshness thresholds are owner policy, not
chosen here. Unreachable coordinator, absent evidence, stale heartbeat, revocation,
ambiguous termination and simulation must not be rendered as active. Distinguish
unknown/unavailable from offline only when a separately defined observation
justifies offline; do not equate a missed heartbeat with verified process exit.
The UI must offer a non-animated, accessible representation and never invent
worker names, actions, progress, logs or approvals.

## Synthetic acceptance matrix — all NOT_RUN

| ID | Scenario | Expected evidence before enabling pilot |
| --- | --- | --- |
| W-01 | Two workers contend for one run | Exactly one committed claim; no duplicate admission or inconsistent audit on the selected real transaction engine. |
| W-02 | Expired worker attempts renewal, result, artifact promotion or protected write after a newer generation | Refused at each authority boundary; no stale side effect or terminal state overwrite. |
| W-03 | Disconnect, coordinator outage or worker process hangs | No false completion/stop; workspace quarantined until termination/isolation verified. |
| W-04 | Cancel races claim/renew/result | Authorized intent is durable; no new claim/renewal after cancellation wins; final status reflects observed termination rather than request alone. |
| W-05 | Unauthorized or cross-project worker/human requests action | Refused without disclosing another project's work or creating partial admission/audit state. |
| W-06 | Timeout, resource limit or disallowed tool/network/secret access | Accepted sandbox enforces deny-by-default, bounded cleanup and redacted evidence; failures do not grant retry. |
| W-07 | Duplicate event, delayed event, restart and reconnect | Idempotent ordered durable history, scoped replay and honest stale/unknown display; no invented live state. |
| W-08 | Test/QA evidence missing or approval revoked | Run cannot be presented as accepted delivery; approval is rechecked at each separately gated action. |

Sandbox controls need host-specific independent security review and authorized
isolation tests. SQLite tests, mocked identities and static schemas do not prove
PostgreSQL concurrency, host isolation, process termination or real IdP behavior.