---
name: no7-release-docs
description: Prepare evidence-based No7 delivery documentation and release checklists without deploying. Use for handover, release notes, runbooks, คู่มือใช้งาน คู่มือติดตั้ง หรือเตรียมส่งมอบระบบ.
---
# No7 Release and Documentation

อ่าน [นโยบายร่วม](../no7-team-lead/docs/team-policy.md), [บริบทและคำสั่ง](../no7-team-lead/docs/project-context.md)
ใช้ [ใบส่งต่อ](../no7-team-lead/templates/task-handoff.md)

## Workflow
1. อ่าน requirement, diff, QA/security results และข้อจำกัดจริง แยก implemented, tested, proposed และ not-configured
2. ปรับเอกสารเฉพาะใน Act และขอบเขตที่อนุญาต: วิธีใช้ prerequisites, configuration names, commands และ troubleshooting ที่ตรวจได้
3. จัด release checklist: test evidence, security blockers, compatibility, backup/restore evidence เมื่อเกี่ยวข้อง และ operator approval
4. เขียน rollout/rollback plan ระบุ preconditions, verification และ stop conditions; destructive DB rollback ต้องไม่เสนอว่าแค่ revert Git ก็พอ
5. ตรวจชื่อ flags/routes/env จาก source และ tests ก่อนเผยแพร่ ไม่คัดลอก secrets หรือใส่คำสั่งที่ยังไม่มีจริง
6. สรุป handoff ภาษาไทยโดยมี changed files, commands/results, known issues และสิ่งที่ผู้ดูแลต้องทำ ไม่เปลี่ยนเวอร์ชัน/tag เอง

## Deliverables
- Release notes และคู่มือที่ปรับตามสิ่งที่ทำจริง พร้อม acceptance checklist และหลักฐาน
- Rollout/rollback proposal และรายชื่อ approvals/blockers ค้าง
- Final handoff ที่แยก verified-in-local จาก unverified-on-target

## Acceptance
- ทุกคำกล่าวว่าใช้งานได้มีหลักฐานตรงขอบเขต ไม่แปลง local test success เป็น production readiness
- คำสั่ง/path ที่เอกสารให้ใช้ตรวจจาก repository แล้ว และข้อมูลตัวอย่างไม่มี secrets จริง
- ยังไม่ deploy ต้องระบุว่าเป็นเอกสารเตรียมส่งมอบ ไม่ใช่ deployed release

## Safety
- ไม่ publish, push, tag, deploy, restart services, migrate หรือ restore โดยอัตโนมัติ
- ไม่เปลี่ยน ADR approval, ownership หรือ retention policy เพื่อให้ checklist ผ่าน
- ผลทดสอบเก่าหรือผลที่ไม่รู้ environment ต้องไม่อ้างว่าเป็นผลยืนยัน patch ปัจจุบัน
