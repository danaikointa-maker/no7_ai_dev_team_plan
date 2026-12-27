# No7 AI Officer Studio — canonical integration master plan

Owner-requested target: native Ubuntu VM100, one login/operating plane, No7 as
authoritative core, Kanbo management view, Lamplark 3D view. This is a plan,
not a declaration that any component is deployed or integrated.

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

`PASS` requires a named test or observable target result. `NOT_RUN`, `BLOCKED`, and
historical evidence are not passes. Do not compute percentages until each category
has a complete, measurable acceptance denominator and evidence; report `N/A` rather
than guessing. See [integration matrix](03-INTEGRATION-MATRIX.md),
[proposed architecture](02-ARCHITECTURE.md), `14-PROGRESS-TRACKER.md` and existing `../IMPLEMENTATION_BACKLOG.md`,
`../ARCHITECTURE_DECISIONS.md`, `../UNIFIED_OPERATING_MODEL.md` for detailed history.

## ข้อเสนออัปเกรดจากวิดีโอ — v2, 27 ธันวาคม 2026

เจ้าของขอทบทวนแผนเดิม ข้อเสนอใหม่ และสิ่งที่ขาด โดยคง No7 เป็นแกนกลาง รักษางานเดิม และต้องมีผลทดสอบจริงก่อนอ้างว่าเสร็จ:

- [แผนอัปเกรด v2 และ acceptance](No7-AI-Upgrade-Plan-TH.md) — 30 work packages รหัส UPG-01 ถึง UPG-30 แยกจาก Unified Work U1–U17 เดิม ต้อง map/deduplicate กับ registry เดิมก่อนนับงาน ไม่เพิ่ม engine หรือ registry คู่ขนาน
- [คำสั่ง VS Code v2 สำหรับ Codex/Cline](No7-AI-VSCode-Upgrade-Prompt-TH.md) — ตรวจเฉพาะ gap ที่ยังไม่มี current evidence, ลงมือ slice ที่มีพฤติกรรมจริง, browser/URL, checkpoint และเดินงานต่อสูงสุด 5 งานต่อ batch ตาม dependency

Milestones: M0 smoke/หน้าเว็บพื้นฐาน → M1 pilot agent วงจรแรก → M2 หลาย provider/ความจำข้ามเครื่อง → M3 integrated private canary → M4 release readiness; แต่ละจุดมี gate แยก ไม่รับประกัน “อีก 15 งาน/3 รอบ” เป็นจำนวนงานใหม่หรือเวลาถึงการทดสอบ

v2 แก้ retry/dependency/ID collision, แยก local metadata จาก runtime, เพิ่ม side-effect fencing/cancel recovery, provider/data/budget policy และ reuse rights ตาม AGENTS ล่าสุด ทั้งสองไฟล์เป็นข้อเสนอประกอบ canonical plan นี้ ไม่เปลี่ยนสถานะ phase/accepted decisions หรือ historical evidence และไม่ปลดล็อก worker scripts, real-data access หรือ target deployment โดยตัวเอกสาร

Backend/frontend suite, VM100/browser/DB/IdP, real multi-agent/providers, restore/rollback และ clean-machine installer ยัง NOT_RUN ในรอบทบทวนเอกสาร GitHub/CI review ให้รายงานเฉพาะผลของ commit ที่ตรวจจริง ไม่ใช่ production acceptance; ไม่เผยแพร่ template source/assets

