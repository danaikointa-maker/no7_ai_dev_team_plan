# Task authority and cutover — owner decision preparation

**Status: OWNER SELECTED No7 authority for a separate greenfield system.** The
owner confirmed No7 owns central data and commands and Kanbo/Lamplark are views;
existing Kanbo data is not to be touched or migrated. Detailed contracts and
identity decisions remain open. This is not an approved target migration
plan authorized for execution, or evidence of deployment. It prepares the
decision identified in [architecture](02-ARCHITECTURE.md); target inventory,
template rights and data ownership are not yet established.

**Reading note (2026-12-27):** options, recommendations and owner questions below
are historical decision preparation. The owner selected No7 authority for the
separate greenfield system and project-use rights for the named templates; do not
ask again merely because the historical text says selection is pending. License
obligations, redistribution, target-specific approval, field ownership and
implementation/acceptance remain separate unresolved gates. See `AGENTS.md` at
the repository root and `21-V2-RECONCILIATION.md`.

## Evidence and problem

- The existing [gateway contract](../UNIFIED_GATEWAY_CONTRACT.md) gives Kanbo
  command/project/approval ownership and routes its task APIs to Kanbo. This is
  a repository contract, not proof of a running gateway or existing live data.
- The [master plan](01-MASTER-PLAN.md) requires a shared operating plane without
  two authoritative task engines. No7 has project records, but its Unified Work
  runtime records and [control ledger](../P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md)
  are non-executing metadata, not a general mutable task store or worker.
- Whether Kanbo contains data to preserve, what its deployed version does, and
  whether its source/assets may be modified or redistributed remain **unknown**.
  Do not infer answers from a local template or from the route contract.

## Decision options

| Option | Single task write authority | Benefits | Costs and prerequisites |
| --- | --- | --- | --- |
| A — No7 authority (recommended for consideration) | No7 after an approved cutover; Kanbo is a client/projection | Fits the stated central-core goal; common authorization and audit can be designed once | No7 mutable task model/API does not yet exist; requires licensed integration, compatible clients, migration and rollback design |
| B — Kanbo authority | Kanbo; No7 consumes an authorized projection | Closest to current gateway contract; potentially less initial task migration | Conflicts with the proposed No7-central responsibility unless the owner changes or clarifies the goal; requires verified APIs, permission mapping and projection guarantees |
| C — defer decision | Existing behavior remains unchanged; no new shared task writes | Avoids unapproved assumptions while evidence is gathered | Does not deliver shared task authority or the integrated product |

Recommendation A is **not approval**. Whatever option is selected, a shared
database or matching IDs alone does not prevent two writers. No automatic
dual-write, source deletion or irreversible cutover is authorized here.

## Proposed contract questions and acceptance

For any selected authority, the owner and architect must agree on task identity,
tenant/project scope, mutable fields and state transitions, concurrency/version
conflict semantics, idempotency, authorized roles, audit failure behavior,
retention and deletion, and error/availability behavior. Attachments, comments,
dependencies, approvals and history require explicit inventory and disposition;
do not assume they map losslessly. Neither a UI nor an AI worker can grant its
own access or approval. A stale or unavailable projection must be identified,
not presented as current authoritative state.

| Proposed acceptance | Evidence required before cutover |
| --- | --- |
| One writer for each selected tenant/project and task field | Inventory all writers, disable or fence the former writer, and exercise concurrent conflicting updates in an isolated environment. |
| Permission boundary is consistent across views | Allowed, denied, cross-project/tenant and revoked-access tests through the selected identity/session path. |
| Transfer is complete and traceable | Approved synthetic dataset and field mapping; compare counts, identifiers, relationships and explicitly approved exceptions, including a second idempotent import. |
| No silent overwrite, missing audit or partial mutation | Inject version conflicts, duplicate requests, storage and audit failures; verify observable refusal and atomicity against the chosen DB. |
| Reads recover honestly after outage | Test stale/unavailable projection and recovery; never grant execution from control metadata or simulated presence. |
| Recovery does not lose post-cutover writes | Isolated restore and reconciliation drill, with documented owner-approved recovery point and elapsed recovery objectives. |

These are proposed criteria, **NOT_RUN**, not current product guarantees.

## Phased cutover and rollback proposal

1. **Inventory and authority decision:** after explicit scope/rights approval,
   determine real stores, versions, writers, data owners, classification and
   retention. Produce a redacted mapping and unresolved-data register without
   exporting real content by default. Choose the authoritative owner per field.
2. **Design and isolated rehearsal:** define canonical IDs, versioning, mapping,
   reconciliation, and a tested read-only projection. Establish compatible old
   clients and explicit failure responses. Test synthetic data only in an
   approved isolated environment; no target changes follow automatically.
3. **Pre-cutover gate:** obtain separately approved target window, operator,
   backup and independently verified restore, inventory of all write paths,
   fencing plan, reconciliation thresholds, monitoring and stop criteria.
   Unknown writer, failed restore or unresolved discrepancy means **stop**.
4. **Controlled cutover, only with approval:** quiesce/fence old writes, capture
   the agreed checkpoint, transfer and reconcile, then enable exactly one new
   writer. Verify authorization, audit and cross-view reads before reopening.
   A rollback window and decision owner must be explicit.
5. **Failure handling:** before enabling new writes, rollback can return to the
   previous authority only after confirming the old data and fence state. After
   new writes, simply switching routes or restoring the old snapshot can lose
   data: freeze writes, preserve both histories, and use a separately designed
   and rehearsed reverse transfer/reconciliation or approved forward recovery.
   If neither can preserve accepted writes, keep writes disabled and escalate;
   do not promise a lossless rollback. Schema downgrade alone is not recovery.

This is an outline, **not** executable operator instructions, a retention policy,
or authorization to access target data, migrate, restore, deploy or stop services.

## Owner decisions needed

1. Confirm the permitted canonical Kanbo/Lamplark source and separately the
   rights to inspect, modify, build, deploy and redistribute each source/assets.
2. Choose A, B, C or another authority model; identify the accountable data owner
   and whether existing task/approval/history data must be retained and migrated.
3. Authorize a bounded, redacted read-only inventory: which target environments,
   services, identity/DB/ingress metadata, personnel and time window; expressly
   exclude credentials and content unless separately approved.
4. Decide identity/session and role mapping, data classification/retention, and
   recovery objectives; authorize an isolated rehearsal and its resources separately.

Next dependency-ready work is requirements and contract refinement with synthetic
examples; implementation touching template sources, real data or execution is
blocked until the relevant decisions and approvals are recorded.