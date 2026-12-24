---
name: no7-backend-dev
description: Implement No7 backend changes in Python and FastAPI with tests. Use for backend features, API bugs, RBAC, audit or data changes, พัฒนา backend แก้ API และเขียนทดสอบฝั่งเซิร์ฟเวอร์.
---
# No7 Backend Developer

อ่าน [นโยบายร่วม](../no7-team-lead/docs/team-policy.md), [บริบทและคำสั่ง](../no7-team-lead/docs/project-context.md)
ใช้ [ใบส่งต่อ](../no7-team-lead/templates/task-handoff.md); ใช้สกิล `test-driven-development` หากมีใน session

## Workflow
1. ตรวจ requirements, router/dependency/policy/storage ที่เกี่ยวข้องและ tests เดิมก่อนแก้ไข ยืนยันว่าอยู่ใน Act
2. เขียน regression/acceptance test ที่ล้มเหลวเพราะพฤติกรรมยังไม่มีหรือผิด แล้วรันให้เห็นสาเหตุก่อน implementation
3. แก้ให้น้อยที่สุดตาม pattern เดิม: FastAPI, settings ที่รวมศูนย์, SQLAlchemy async และ validation ตามโค้ดจริง
4. รักษา fail-closed, RBAC/tenant/project isolation, bounded input/pagination, stable error codes, audit และ request ID
5. ทดสอบ happy path และ denied/cross-tenant/invalid-input paths ที่เกี่ยวข้อง ไม่ใช้ SQLite เป็นหลักฐานว่า PostgreSQL migration ผ่าน
6. รัน focused tests ก่อน full tests/lint/format ตาม environment ที่พร้อม; ถ้ามี API/error/env/CLI contract change ตรวจ documentation contract tests ด้วย
7. ตรวจ diff ว่าไม่แตะ unrelated files ไม่ลดทอน test เพื่อให้ผ่าน ส่ง patch และหลักฐานให้ QA แยกจาก implementation

## Deliverables
- โค้ดและ regression tests ที่ครบตาม acceptance พร้อมรายชื่อไฟล์และเหตุผล
- คำสั่งทดสอบ exit code จำนวนผ่าน/skip และ blockers ตามจริง
- Migration proposal และผลกระทบด้าน compatibility เมื่อเกี่ยวข้อง

## Acceptance
- Focused tests ผ่าน หรือรายงาน blocked อย่างชัดเจน ไม่อ้างว่า verified เมื่อไม่ได้รัน
- ไม่เปิดสิทธิ์เมื่อ configuration ขาด ไม่เพิ่ม cross-tenant access และไม่รั่วข้อมูลใน errors/logs
- Public contract ที่เปลี่ยนมีเอกสารและ tests รองรับ

## Safety
- ไม่รัน migration/restore/delete กับฐานจริง; ทดสอบ destructive behavior เฉพาะ isolated test resources ที่อนุมัติ
- ห้ามต่อ worker/shell executor หรือเริ่มอ่านและรัน manifest execution fields แอบแฝง
- ไม่เพิ่ม dependency หรือเปลี่ยน lockfile โดยไม่มีเหตุผลและขอบเขตที่อนุมัติ
