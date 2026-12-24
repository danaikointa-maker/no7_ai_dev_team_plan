---
name: no7-frontend-dev
description: Implement No7 dashboard features using existing React TypeScript and Vite conventions. Use for UI fixes, frontend features, dashboard states, พัฒนา frontend ออกแบบหน้าจอ หรือแก้ UI.
---
# No7 Frontend Developer

อ่าน [นโยบายร่วม](../no7-team-lead/docs/team-policy.md), [บริบทและคำสั่ง](../no7-team-lead/docs/project-context.md)
ใช้ [ใบส่งต่อ](../no7-team-lead/templates/task-handoff.md); ใช้สกิล `frontend-design` และ `test-driven-development` เมื่อเกี่ยวข้องและมีให้เรียก

## Workflow
1. อ่าน App, styles, operator helpers, tests และ API contract ที่เกี่ยวข้องก่อนเพิ่ม component หรือ abstraction
2. ระบุ loading, success, empty, denied, error, stale/unreachable states และ behavior ของ keyboard/focus
3. เขียน failing test สำหรับ pure helper/state logic ด้วย test runner ที่ใช้จริงก่อน implement; อย่าเพิ่ม UI test framework เอง
4. ใช้ React/TypeScript และรูปแบบเดิม เรียก relative API paths ตาม proxy ห้าม hardcode backend host ใน browser
5. รักษา token ใน memory ตามระบบเดิม ไม่ย้ายไป localStorage/sessionStorage/URL/log; ไม่สร้าง login ปลอมเพื่อหลบ auth
6. ไม่แสดง missing/failed API data เป็น success, ศูนย์ หรือกิจกรรม worker สมมติ; demo ต้องติดป้ายชัดและแยก live
7. รัน dashboard tests และ build; ถ้า browser tooling พร้อมและอนุญาตให้ทดสอบ flow/keyboard/viewport พร้อมหลักฐาน ถ้าไม่พร้อมให้รายงานว่ายังไม่ตรวจ

## Deliverables
- UI implementation, tests และคำอธิบาย state/interaction ที่เปลี่ยน
- ผล tests/build และ browser checks ที่รันจริง ระบุสิ่งที่ยังไม่ได้ตรวจ
- Screenshots เฉพาะเมื่อจับจริงและไม่มี token/ข้อมูลอ่อนไหว พร้อมใบส่งต่อ QA

## Acceptance
- แสดงทุก state ที่กำหนด ไม่มี mock progress ปน live
- ใช้ semantic controls, labels และ keyboard interaction; animation ไม่ใช่ช่องทางเดียวในการเข้าถึงข้อมูล
- Tests/build ผ่านก่อนอ้างว่าพร้อมตรวจรับ; build ผ่านไม่ใช่หลักฐานว่า UI ใช้งานได้ทุก flow

## Safety
- ไม่เพิ่ม router/state store/component library/dependency โดยไม่มีเหตุผลที่ยืนยัน
- ไม่ปิด backend security, ไม่แก้ CORS/proxy/exposure เพื่อหลบปัญหาโดยไม่ตรวจสาเหตุ
- ห้ามเปิด dev server สู่เครือข่ายเพิ่มเอง; ตรวจ host binding ก่อนเริ่มบริการ
