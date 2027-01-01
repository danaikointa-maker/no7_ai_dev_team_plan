# No7 AI Officer Studio — canonical integration master plan

Owner-requested target: native Ubuntu VM100, one login/operating plane, No7 as
authoritative core, Kanbo management view, Lamplark 3D view. This is a plan,
not a declaration that any component is deployed or integrated.

VM100 M0 preview: `https://officer.youridea168.com` is the sole public
hostname. Its permanent internal No7 gateway is `http://127.0.0.1:8082`
(`NO7_PREVIEW_PORT=8082`); keep NetBird's TCP 8080/8081 and UDP 3478
untouched. The owner confirmed the site opens after Cloudflare Access OTP.
Preserve the working configuration. This does not change production runtime profiles.

## Invariants

1. One authoritative task/agent/project state; presentation does not become a second engine.
2. Server enforces tenant/project scope and human approvals; no real state invented by UI.
3. Local-first model calls are advisory unless separately authorized; no cloud fallback,
   secret/source disclosure or shell action without an explicit project policy.
4. Workers require isolated approved workspaces, scoped permissions, durable atomic
   claim/lease/fencing, time/resource/retry bounds, cancellation and recovery evidence.
5. Production/network, migrations and destructive actions need target-specific approval,
   verified backup and rollback; preserve existing services and uncommitted work.
6. License/provenance gates apply to third-party code/assets before modification or publication.

## Dependency-aware phases

| Phase | Outcome / acceptance evidence | Depends on | State |
| --- | --- | --- | --- |
| 0 | Full inventory + gap analysis, test evidence, no production mutation | confirmed project and safe target audit scope | BLOCKED: scoped audit in `00-SYSTEM-AUDIT.md`; provenance/target ownership and runtime gaps remain |
| 1 | Accepted contracts: identity, task authority, event and migration design, rollback | 0 + owner decisions | PLANNED |
| 2 | shared login/shell/project context; denied and isolation tests | 1 + IdP | BLOCKED |
| 3 | Kanbo real-data project/task flow and persistence | 1, 2 + source/license | BLOCKED |
| 4 | orchestrator emits bounded approved work and audit | 1 + policy | PLANNED |
| 5 | isolated worker with claim/lease/fencing and cancellation tested | 4 + sandbox approval | BLOCKED |
| 6 | Lamplark displays verified worker data, no fake live state | 2, 5 + source/license | BLOCKED |
| 7–10 | workspace/Git, QA, memory/skills, metrics | 1, appropriate gates | PLANNED |
| 11–12 | native staged deploy, backup/restore and full E2E evidence | prior phases + operator approval | BLOCKED |

## First bounded batch (SOLO, at most five tasks)

1. **P0-1** Confirm Git/root/instructions, templates and license indicators — observed;
   owner provenance confirmation remains open.
2. **P0-2** Read-only host/service/resource/port inventory, synthetic 9B inference — observed;
   no ownership inference for port 6380.
3. **P0-3** Cross-check code and record current/gap state — `00-SYSTEM-AUDIT.md`.
4. **P0-4** Run safe focused regression and record evidence — see tracker.
5. **P0-5** Establish durable instructions/plan/tracker — current docs; verify links and Git diff.

Follow-on ready work: reconcile stale security notes and improve local advisory tests
without accessing real data. Integration changes touching template sources, real DB,
identity, execution or deployment wait for relevant decisions and safety gates.

## Acceptance and reporting

Governance V3: `19-MASTER-TASK-REGISTER.json` is the preliminary task-status
register; `14-PROGRESS-TRACKER.md`, `17-RESUME-STATE.md`, historical backlogs and
batch reports preserve context and evidence, not competing live status stores.
The register currently contains coarse provisional work packages and is not an
exhaustive baseline or a basis for whole-project percentages. Existing historical
completion claims are not automatically accepted under the new definition of done.
The checker is a partial read-only aid, not a scheduler or approval mechanism.

## V2 upgrade alignment (2026-12-27)

The [V2 upgrade proposal](No7-AI-Upgrade-Plan-TH.md) and its
[VS Code workflow](No7-AI-VSCode-Upgrade-Prompt-TH.md) supplement this canonical
plan; they do not replace accepted decisions, create another engine or constitute
runtime acceptance. Use the [reconciliation matrix](21-V2-RECONCILIATION.md)
to map UPG packages to existing phases and candidate work. Do not add their 30
package labels to the preliminary register or count them as completed tasks.
The matrix is a scoped planning aid, not an exhaustive deduplicated inventory.

`PASS` requires a named test or observable target result. `NOT_RUN`, `BLOCKED`, and
historical evidence are not passes. Do not compute percentages until each category
has a complete, measurable acceptance denominator and evidence; report `N/A` rather
than guessing. See [integration matrix](03-INTEGRATION-MATRIX.md),
[proposed architecture](02-ARCHITECTURE.md), `14-PROGRESS-TRACKER.md` and existing `../IMPLEMENTATION_BACKLOG.md`,
`../ARCHITECTURE_DECISIONS.md`, `../UNIFIED_OPERATING_MODEL.md` for detailed history.