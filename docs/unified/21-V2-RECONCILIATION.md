# V2 and existing plan — reconciliation checkpoint

**Owner clarification 2026-12-27:** only this machine and GitHub are currently
in use. References below to a second machine reflect an earlier assumption, not
a current blocker. Preserve local dirty work and compare current GitHub refs;
cross-device handoff remains a future product requirement. See `22-PLAN-AUDIT.md`.

Status: **PARTIAL / proposal alignment**, not a release or comprehensive audit.
The V2 proposal was subsequently published to main at `bdb071a`; the paragraph
below records the earlier import snapshot. Check current Git history for later
integration of the API, register and reports.
As inspected on 2026-12-27, V2 proposal and companion prompt were on GitHub branch
`docs/video-upgrade-plan-20261227` at `a210eda0b9e09ae63e401cab917721b7811427c3`,
not on `main` at `08f2f46cbead3e986c9865bbb0df30c48ff39359`. The two proposal
files were imported from that revision, preserving content; the source branch
remains intact. Local uncommitted API work and batches
024–045 were not on `main` at this checkpoint. Another machine's unpushed work
and claims are unknown. Recheck Git before acting.

## One direction, not another task engine

`01-MASTER-PLAN.md` remains canonical; owner decisions, project instructions and
authorization gates apply. V2 packages UPG-01–30 are candidate groupings, not
new execution tasks or evidence of completion. `19-MASTER-TASK-REGISTER.json`,
when available, is preliminary and incomplete. Map requirements to existing
work and unique execution IDs before adding tasks; keep source provenance and
do not add package counts to phase/backlog counts. A candidate mapping below is
not a verified one-to-one relationship or proof of non-overlap across all work.

| V2 candidate | Existing area / evidence | Direction / remaining acceptance |
| --- | --- | --- |
| UPG-01–04 | Phase 0, P00-T001, P08-T001/002, batches 042–045 | Reuse prior inventory and focused checks; target identity, full baseline, defect triage and isolated browser gates remain open. |
| UPG-05–07 | P01-T001, P02-T001, `04-AUTHORITY-DECISION.md`, `07-IDENTITY-SESSION-DECISION.md`, `08-BFF-REHEARSAL-CONTRACT.md` | Reuse owner-selected No7 authority and BFF direction; provider/session details, accepted contracts, sandbox and real IdP tests remain open. |
| UPG-08, 11 | P03-T001, TASK-01/03 in `03-INTEGRATION-MATRIX.md`, `central_tasks.py` and migration | Extend existing task foundation rather than create another authority. Check current Git state; SQLite evidence is not PostgreSQL concurrency or UI integration. Check migration application history before any modification or deployment. |
| UPG-09–15 | P04-T001, P05-T001, P07-T001, P08-T002, `05-WORKER-CONTRACT-PROPOSAL.md` | Worker and execution are not established. Require sandbox, atomic claim/lease/fencing, bounded policy, cancellation and verified recovery before real pilot; retain existing worker-script prohibition. |
| UPG-16–23 | P09-T001, P04-T001 and existing local advisory/metadata | Reuse existing scope and policy; memory, model routing, cross-machine handoff and real multi-agent runtime require separate design/evidence. No cloud fallback without authorization; optional vector work is not assumed necessary. |
| UPG-24–25 | P03-T001, P06-T001, `06-INTEGRATION-SEAM-INVENTORY.md` | Kanbo and Lamplark remain views; no second task authority, legacy data cutover, or simulation presented as live. Shared identity and authorized worker telemetry are prerequisites. |
| UPG-26–30 | P10-T001, P11-T001, P12-T001, browser plan and target gates | Existing deployment, monitoring, restore and E2E work must be reconciled rather than duplicated. Actual ingress, deployment, DB writes and recovery require separate target-specific approval. |

### Package-level starting map — candidates, not task assignments

The P08 register and local implementation below may be absent from a clean `main`
checkout until separately reviewed and integrated. P00–P12 denote plan phases;
they are not evidence that an execution task exists or is ready. For each line,
find existing fine-grained IDs and claims before creating a subtask. Status is
UNKNOWN unless a current, scoped evidence source proves otherwise.

| Package | Reuse or extend first | Specific gap / gate to reconcile |
| --- | --- | --- |
| UPG-01 | Phase 0 audit and resume | Verify current Git/workspace; VM100 identity remains unknown. |
| UPG-02 | Preliminary register, backlog and this map | Map each requirement to unique task/owner/evidence; incomplete. |
| UPG-03 | Phase 0 authorized inventory | Revalidate target and resource ownership within approved scope. |
| UPG-04 | Existing CI and QA, P08 | Reproduce relevant baseline defects; current required gates remain open. |
| UPG-05 | Phase 1, authority and identity decisions | Identify remaining sandbox, provider and data-policy decisions. |
| UPG-06 | Existing backup and recovery work, P11 | Approve isolated restore scope and verify invariants. |
| UPG-07 | Existing No7 RBAC, P02 | Implement/test approved BFF/session and cross-view identity. |
| UPG-08 | Existing task metadata and migration work, P03 | Review schema compatibility and migration history before changes. |
| UPG-09 | Existing workspace/worker proposals, P05/P07 | Approve and test sandbox and resource isolation. |
| UPG-10 | Existing security/gateway contracts, P01/P07 | Prove authorized tool/network controls; no presumed access. |
| UPG-11 | Existing task API foundation, P03 | Complete authoritative UI/persistence after identity and schema gates. |
| UPG-12 | Existing worker/control proposals, P04/P05 | Design and verify actual claim/fence/cancel/recovery, not metadata alone. |
| UPG-13 | Existing advisory adapter, P04/P05 | Separate authorized execution adapter; advisory is not a worker. |
| UPG-14 | Existing review metadata, P08 | Verify actual review provenance and independent review where required. |
| UPG-15 | Existing QA and browser plan, P08 | Real isolated runner and evidence tied to tested revision. |
| UPG-16 | Existing memory scope, P09 | Scoped ingestion, authorization and provenance contract. |
| UPG-17 | Existing event/queue inventory, P04/P09 | Verify existing capabilities before summary/outbox or retention changes. |
| UPG-18 | Existing memory scope, P09 | Benchmark scoped keyword retrieval using approved synthetic fixtures. |
| UPG-19 | UPG-18 evidence, P09 | Optional vector/hybrid only if measurable need and approval exist. |
| UPG-20 | Cross-machine handoff and client integration, P07/P09 | Validate authorization, revocation and safe offline behavior. |
| UPG-21 | Existing advisory/capability metadata, P09 | Provider policy, budget and real adapters; no automatic cloud fallback. |
| UPG-22 | Existing worker/workspace proposals, P04/P07 | Real resource locks and safe merge coordination before parallel writers. |
| UPG-23 | UPG-14/20/21/22 | Bounded collaboration only after real runtime and provider gates. |
| UPG-24 | Kanbo seam and task authority, P03 | Single-writer adapter and shared identity; preserve existing data. |
| UPG-25 | Lamplark seam and worker proposal, P06 | Real authorized projection and stale/replay behavior. |
| UPG-26 | Existing ingress work, P11 | Separate approval and allow/deny tests; no public exposure by proposal. |
| UPG-27 | Existing monitoring/QA, P10 | Real scoped measurements after relevant functionality exists. |
| UPG-28 | Existing security/worker test proposals, P08 | Failure, revocation and recovery tests against implemented behavior. |
| UPG-29 | Existing recovery/deployment work, P11 | Approved backup, isolated canary, rollback and upgrade compatibility. |
| UPG-30 | Existing acceptance/release work, P12 | Reconcile evidence and operator acceptance on actual target. |

## Sequencing and defect gates

1. Preserve local changes; identify branch, dirty state and task scopes.
   Adopt `main` as shared integration baseline, but do not infer synchronization
   from a push. Follow `20-CROSS-MACHINE-SYNC.md`.
2. Inventory existing requirement IDs, pending work and V2 candidate mappings,
   then record unique task IDs and measurable acceptance in the existing register.
   Its 14 packages are not a complete project denominator; do not fabricate totals.
3. V2 reports historical CI failures **BASE-DB** (PostgreSQL migration CHECK) and
   **BASE-DOC** (README collected test count), on the revisions it names. Treat
   them as reported, not reproduced or fixed here. Reproduce BASE-DOC with the
   full collection on the relevant revision; do not guess counts or disable tests.
   For BASE-DB verify migration deployment history and use an approved disposable
   PostgreSQL target with fresh and upgrade-path regressions before selecting a fix.
4. For existing functionality, inventory compatibility and dependent callers;
   retain feature behavior, use additive versioning/flags where applicable, and
   require isolated regression plus denied/failure cases. Independently review
   security-sensitive changes. No broad rewrites just to match the proposal.
5. Before actual migration or cutover: verify target identity, approved backup
   and restore drill, consistent data and artifacts, version compatibility,
   rollback or forward recovery, owner/stop conditions and authorization. No
   dual-writer cutover or replay of protected work without explicit contract.
6. M0–M4 in V2 are proposed acceptance milestones, not claims of readiness.
   Windows UI/API/DB/IdP remains LIVE_BROWSER_PENDING; no target was started here.

## Verification limits and next action

This is a scoped document/source review, not independent QA, comprehensive code
audit, test of the other machine, CI verification or target deployment. V2's
historical CI figures apply only to its named commits. Before implementation,
compare actual other-machine work and the relevant GitHub refs, complete the
task-level map, and select a bounded dependency-ready defect or implementation
slice. Escalate unresolved identity, authority, migration and data-policy decisions
instead of silently choosing them. No guarantees of bug-free operation are made.