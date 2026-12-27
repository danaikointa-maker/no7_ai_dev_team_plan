# Plan and implementation reconciliation — scoped audit

Date: 2026-12-27. At the original inspection Git HEAD was `bdb071a` and the
working tree contained uncommitted source, tests, docs and reports; GitHub main
matched that HEAD then. A later coordination-only commit `12daff4` reached main.
All work-tree and publication descriptions below are historical snapshots;
check current Git status and history for the live state. This is a **partial
audit**, not proof every plan, source
file, test or deployed target has been examined. Source presence
is not test or target acceptance. Do not infer a project completion percentage.

## Plan-by-plan inventory and namespace hazards

| Plan | Role / checked scope | Overlap and action |
| --- | --- | --- |
| `01-MASTER-PLAN.md` | Canonical integration outcomes P00–P12 | Drives scope and gates; owner decisions and evidence qualify status. |
| `../02_PHASE_PLAN.md` | Older Phase 0–10 implementation guide | Its Phase 7 memory, 8 QA, 9 monitoring, 10 rollout differ from canonical P07 workspace, P08 QA, P09 memory, P10 monitoring and P11–12 rollout/E2E. Never equate IDs by number. Historical automatic fallback must not override current no-fallback policy. |
| `../IMPLEMENTATION_BACKLOG.md` | Historical detailed P0–P10 and G/TASK-INT entries | P numbering uses the older guide; retain detailed evidence and map by requirement, not number. Old statements that owner must select source/authority are superseded only to extent recorded by current owner decisions. |
| `../CONTINUOUS_ROADMAP_29.md` | Historic G2–G4 and P3–P6 workstreams | P3–P6 here are old roadmap identifiers, not canonical P03–P06. U14–U17 are non-executing metadata slices; 29/24 is not project progress. Actual transport, execution and office acceptance remain open. |
| `No7-AI-Upgrade-Plan-TH.md` | Proposed UPG-01–30 and M0–M4 | Map to existing work using `21-V2-RECONCILIATION.md`; package labels are not additional tasks, scheduler or completion evidence. |
| `No7-AI-VSCode-Upgrade-Prompt-TH.md` | Companion workflow | Follows canonical plan and actual authorization; not an automated worker or grant. |
| `09-BROWSER-RUNNER-PLAN.md` | Isolated browser design | Operator test page is not No7 integration. Windows/demo, target identity, API/DB/IdP and lifecycle still need evidence and approval. |
| `05-WORKER-CONTRACT-PROPOSAL.md` | Future worker safety | Extends existing non-executing controls; do not duplicate engine or infer a worker from metadata. |
| `04-AUTHORITY-DECISION.md`, `07-IDENTITY-SESSION-DECISION.md`, `08-BFF-REHEARSAL-CONTRACT.md` | Authority/session decisions and proposal | No7 greenfield authority and BFF direction selected; provider configuration, actual deployment, data contracts and accepted integration remain open. 07/08 are currently local untracked files. |
| `03-INTEGRATION-MATRIX.md` | Preliminary observable acceptance | Preserve ID-01/02, TASK-01/03, AGT-01/02, QA-01; do not assert PASS from a proposal or SQLite-only test. |
| `19-MASTER-TASK-REGISTER.json` | Local preliminary task status | 14 coarse entries, not exhaustive; validation and counts are incomplete and file is not yet on main. Do not create duplicate task IDs or treat it as an atomic claim mechanism. |

## Evidence-backed capability boundaries

| Area | Source / evidence seen | Still required |
| --- | --- | --- |
| Core project/auth | `apps/api/no7_api/projects.py`, `auth.py`, dashboard source exist | Shared browser session, target IdP, integration and fresh required tests. |
| Control metadata | `unified_work_runtime_tasks.py` explicitly non-enqueued/non-executing; `local_control_events.py` exists | Real worker/claim, protected side-effect fencing and authorized runtime acceptance. |
| Task API | Untracked `central_tasks.py` implements create/list/detail/title update and version checks; untracked migration `20261224_12` exists | Review and integrate as a unit with models/tests/migration; independent QA/security, actual PostgreSQL concurrency and deployment-history checks remain. |
| UI and 3D | Dashboard source and offline smoke exist | Unified shell and real Kanbo task persistence, Lamplark verified state, live Windows/browser and accessibility acceptance. |
| Governance checker | Untracked checker and tests; batch 045 reports nine local focused tests | Full schema, parent/leaf semantics, verified evidence/approval and independent QA; not a scheduler. |
| CI defects | V2 reports BASE-DB and BASE-DOC on named historical commits | Reproduce current revision; PostgreSQL migration changes require deployment-history decision and disposable upgrade-path tests. |

## Dependency order to prevent rework

1. **Coordination and inventory:** inspect this workspace, GitHub refs, dirty files,
   active task scopes and base revisions; reconcile existing IDs and decisions.
   Until a real shared claim mechanism exists, use a mutually visible single
   writer agreement. A Git branch or this document does not lock work.
2. **Safe baseline and defect triage:** use existing isolated local tests; keep
   historical CI failures labeled historical until reproduced on the current tree.
   Preserve local work; review the pending API/model/migration/test set together.
3. **Contracts and isolation:** settle remaining session/identity, task fields,
   idempotency, audit, sandbox, provider and data policies; agree test target,
   backup/restore, allowed credentials and stop conditions before real services.
4. **Foundation slices:** extend existing API and auth with backward-compatible,
   focused test-first changes; use disposable resources for DB integration and
   never modify a previously applied migration without an upgrade-path decision.
5. **Real authorized execution:** after policy/sandbox decisions implement and
   validate atomic claim, lease/fencing at side-effect boundaries, bounded retry,
   cancellation and recovery; do not run prohibited worker scripts.
6. **Views and integration:** shared identity and single task writer before Kanbo
   writes; real verified worker state before Lamplark live projection. M0 smoke
   may proceed earlier only where its own isolation/authorization gates pass.
7. **Recovery and release:** isolated acceptance, security/QA, backups and restore
   drill, reviewed canary/rollback, then target-specific release approval. A
   documentation commit or local test does not authorize deployment.

## V2 requirement-level crosswalk — candidate mapping, not new tasks

The source requirements are REQ-01–11 in `No7-AI-Upgrade-Plan-TH.md` §4;
UPG package dependencies are in its §11. Canonical P IDs below refer to the
preliminary register, not old roadmap phases. These links identify overlaps to
investigate, not proof of equivalence, task ownership, completeness or PASS.
Owner clarified on 2026-12-27 that only this machine and GitHub are currently
in use. There is no other-machine inventory to wait for. Future cross-device
handoff remains a product requirement, not a present coordination blocker.

| Requirement | Existing scope to reuse / likely overlap | Observable remaining acceptance and ordering |
| --- | --- | --- |
| REQ-01 handoff | P00-T001/P09-T001; `20-CROSS-MACHINE-SYNC.md`; UPG-16–20 | Preserve project and revision, ownership and blockers; test authorized resume/revocation after memory and client contracts; future cross-device acceptance remains open. |
| REQ-02 multi-agent | P04-T001/P05-T001/P09-T001; U16 structural adapter, UPG-13/14/21/23 | After isolated runtime, demonstrate distinct permitted implementer/reviewer and providers with provenance; metadata and self-review are not proof. |
| REQ-03 efficiency | P09-T001/P10-T001; advisory adapter and UPG-05/21/27 | Agree workload, quality threshold and budget; measure comparable latency/cost and caps after provider policy and implementation. No performance number established here. |
| REQ-04 verifiability | P08-T001/T002, P05-T001; QA-01/W-01–08; UPG-12/14/15/28 | Bind tests/review to exact tree and policy, reject stale/missing evidence; real runner and independent review remain open. |
| REQ-05 preserve existing | P00-T001/P03-T001/P11-T001; TASK-03/OPS-01; UPG-01–12/29 | Map affected writers and versions, test denied/concurrent paths and isolated restore; no migration/deployment on this plan alone. |
| REQ-06 minimal changes | P01-T001/P03-T001/P06-T001; authority decision and seam inventory; UPG-02/05/08/24/25 | Record impact, field ownership and alternatives before changes; reuse existing task/store/adapter contracts where compatible. |
| REQ-07 real browser/URL | P02-T001/P08-T002/P11-T001; ID-01/02, browser runner plan; UPG-04/10/15/24–26 | Verify host and disposable frontend/API/DB/identity, approved URL and cleanup before browser assertions; operator screenshot alone is not acceptance. |
| REQ-08 reporting/continue | P08-T001; tracker/checkpoint and cross-machine coordination | Record task, scope, evidence, blocker and next action; continue only dependency-ready authorized work. Register is not a queue or shared lock. |
| REQ-09 no untested completion | P08-T001/T002; integration matrix and QA-01 | Required tests and independent review where required must be present on the tested revision; NOT_RUN cannot be marked DONE. |
| REQ-10 GitHub/one plan | P00-T001/P08-T001; `01-MASTER-PLAN.md`, `20-CROSS-MACHINE-SYNC.md`, UPG-02/30 | `main` was `bdb071a` at inspection; this audit and other local work are not published. Compare local work and current GitHub refs before integration; no claim that dirty changes are published. |
| REQ-11 reusable install | P11-T001/P12-T001; historical G3/G4 and phase 10, UPG-29/30 | Versioned packaging, preflight, upgrade, rollback and clean-machine test after runtime and approved isolated target; target-specific release approval remains separate. |

### Bounded follow-up contracts — proposals only

1. **Local/GitHub inventory:** compare branch, `git status --short --branch`,
   current task IDs, base revision and GitHub refs without exposing secrets.
   Resolve local overlaps before assigning work. A future additional machine
   requires its own coordination, but is not a current blocker.
2. **Existing central-task slice review:** reconcile TASK-01/03, UPG-08/11 and
   P03-T001 with current untracked API, models, migration and tests. Acceptance:
   enumerate exact contract/authorization and migration gaps, verify negative
   tests and independent security/QA; keep PostgreSQL and UI NOT_RUN until tested.
3. **Governance checker continuation:** reuse P08-T001, not another checker task.
   First agree parent/leaf and evidence-verification semantics, then apply focused
   tests; current nine-test pass does not complete the register or acceptance.
4. **Baseline defects:** compare the cited V2 revisions and current source;
   reproduce documentation count in a safe full collection. Do not use or mutate
   a PostgreSQL target before its isolation, history and scope are approved.

These proposals do not create execution IDs or change register status. Split only
after mapping to existing fine-grained work and reviewing local/GitHub state.

### Local checks in this session

- `.venv-linux311/bin/python -m pytest -q apps/api/tests/test_central_tasks.py apps/api/tests/test_central_task_regressions.py apps/api/tests/test_central_task_auth_integration.py apps/api/tests/test_central_tasks_migration_sqlite.py`: **18 passed**, exit 0. These are local tests, including SQLite migration coverage, not PostgreSQL concurrency, independent review or integration acceptance.
- `.venv-linux311/bin/python -m pytest -q apps/api/tests/test_docs_markdown.py apps/api/tests/test_task_register_governance.py`: **21 passed**, exit 0.
- `.venv-linux311/bin/python -m pytest --collect-only -q`: **621 collected**, exit 0 on the current dirty tree; collection is not execution and does not reproduce the reported historical README failure by itself.
- `git diff --check`: exit 0 for tracked changes; it does not inspect this untracked document. Target acceptance remains unverified.
- Team-baseline preparation: combined central-task, governance and documentation
  tests **39 passed**; scoped Ruff lint and format checks passed on 11 Python
  files. The basic token-pattern scan of 59 changed/untracked paths found no
  matches; it is not a complete secret or provenance audit. Reviews in this
  session are self-review, not independent QA/security.
- Baseline continuation: 78 focused task/auth/project/governance/docs tests
  passed; Ruff lint and formatting passed across API/scripts (144 files). The
  full-collection README count check failed at 549 versus 621 collected, then
  passed after updating the README. Collection is not full-suite execution.

## Execution and evidence quality

- Before dispatch, search all namespaces for the same acceptance outcome, record
  existing ID and unique owner, dependencies, files, tests and evidence; only add
  a task after resolving overlap. Distinguish historical snapshot, local dirty,
  committed main, independently reviewed and deployed target.
- Keep `PASS`, `FAIL`, `NOT_RUN`, `BLOCKED` and historical evidence distinct;
  record tested revision or tree digest, environment, command, exit, skips and
  reviewer. Never use source existence or a test from another commit as acceptance.
- Prioritize one small vertical slice over another blocked-only planning artifact;
  preserve tenant isolation, approval boundaries, audit, retries and observable
  failure semantics. No automatic cloud fallback or production data usage.
- Complete fine-grained task/acceptance mapping remains incomplete; independent
  QA/security and complete plan audit are outstanding.
  No total, schedule, absence of duplication or bug-free guarantee is asserted.