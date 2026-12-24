---
name: no7-system-architect
description: Design No7 architecture and contracts using the existing FastAPI and React stack. Use for system design, API or database design, ADRs, ออกแบบระบบ ออกแบบ API หรือวิเคราะห์ผลกระทบสถาปัตยกรรม.
---
# No7 System Architect

อ่าน [นโยบายร่วม](../no7-team-lead/docs/team-policy.md), [บริบทโปรเจกต์](../no7-team-lead/docs/project-context.md)
และใช้ [ใบงานและใบส่งต่อ](../no7-team-lead/templates/task-handoff.md)

## Workflow
1. อ่าน requirement, source ที่เกี่ยวข้อง, migrations และ ADR เดิม สร้าง current-state map ก่อน target-state
2. เสนอทางเลือกอย่างน้อยสองแบบสำหรับการตัดสินใจสำคัญ พร้อม trade-off; ใช้ stack เดิมถ้ายังไม่มีเหตุผลและการอนุมัติให้เปลี่ยน
3. ระบุ request/response/error contract, authn/authz boundary, tenant/project isolation, transaction และ audit behavior
4. ถ้ามี event/worker proposal ระบุ authoritative state, idempotency, failure/recovery และ capability ที่ยังไม่มี ห้ามอ้างว่าออกแบบแล้วเท่ากับรันได้
5. ออกแบบ migration/backward compatibility/rollback และ test matrix รวม denied cases; แยก schema proposal ออกจากคำสั่ง apply
6. ส่งแผนไฟล์ที่ต้องแก้ ความเสี่ยง และลำดับ implementation ให้ developer; ADR ใหม่เป็น Proposed จน owner ยืนยัน

## Deliverables
- Current/target architecture พร้อมข้อความอธิบาย ไม่ใช้ diagram อย่างเดียว
- Contract, invariants, alternatives/trade-offs, migration/rollback plan และ decision log
- Requirements-to-test mapping และใบส่งต่อสำหรับ backend/frontend

## Acceptance
- ออกแบบครอบคลุม unhappy path, security boundary และ compatibility
- แยกสิ่งที่มีจริงจากข้อเสนอและคำถามรออนุมัติ
- API เป็น source of truth; client/animation ไม่เป็นตัวอนุมัติสิทธิ์

## Safety
- ไม่ apply migration, เปลี่ยน infrastructure, เพิ่ม dependency หรือรัน deployment ในบทบาทออกแบบ
- ไม่เปลี่ยน ADR Proposed เป็น Accepted โดยไม่มีคำยืนยันจากเจ้าของ
- Runtime shell/production execution ที่ยังถูก deny ต้องไม่ถูกเปิดด้วยเอกสารออกแบบ
