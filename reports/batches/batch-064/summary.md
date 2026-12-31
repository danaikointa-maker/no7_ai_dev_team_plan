# Batch 064 — P08-T001: ข้อมูลสำหรับรับช่วงงานที่พักไว้

2026-12-31 · M0 · PARTIAL (หนึ่งงานที่พร้อมจริง) · ฐาน `4918d81`.

- RED: `pytest apps/api/tests/test_task_register_governance.py -q -k paused_tasks`
  exit 1 เพราะ CLI เดิมคืน 0 แม้ `BLOCKED` ขาด `blocker`.
- GREEN: schema v1 บังคับเหตุผลให้ตรงสถานะ (`blocker` หรือ `deferred_reason`)
  และ `resume_condition` สำหรับ `BLOCKED`/`DEFERRED`. Regression ตรวจทั้งข้อมูลครบ
  และแต่ละช่องที่เป็น null; legacy graph-only ไม่เปลี่ยน ไม่มีการรับรองหลักฐานจาก schema.
- Python 3.11: focused 26 passed; full 634 passed / 7 skipped จาก 641 collected
  โดยไม่เปิด Redis/PostgreSQL opt-in; Ruff lint/format และ register check ผ่าน.
- QA/security เป็นการตรวจใน session เดียว; no new UI/browser build, live test,
  service or target DB operation. Live Windows remains pending.
- Register 14 preliminary: READY 0, DONE 0, WAITING 11, BLOCKED 2,
  IMPLEMENTED 1. P08-T001 ยังรอ independent QA. P00 target scope, P01/F-01
  reviewed remediation, isolated setup approval และ P08-T002 live evidence ยังเปิด.