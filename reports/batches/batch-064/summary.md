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

## Delivery and PR handoff

- Implementation `1a0773015689240baa7ae86f3c4a22fbdccac98a` was pushed to
  `checkpoint/team-baseline-20261227`. GitHub Actions run `52951930791` completed
  successfully for that exact SHA (`python` and `dashboard`).
- At delivery review, `origin/main` was `b0f6bed`; the implementation branch was
  30 commits ahead and 0 behind. The combined diff passed `git diff --check`.
  A path-name inspection found no restricted resource tree or private artifact
  paths among the outgoing commits; this is not a comprehensive secret scan.
- No open PR from this branch was found. `gh` and API authentication via the
  standard environment variables were unavailable in this session; no PR was
  created and no merge or auto-merge was attempted.
- Reviewer handoff: open a draft PR with base `main` and compare
  `checkpoint/team-baseline-20261227`. Review the entire branch diff, not only
  Batch 064: it also includes the synthetic M0 preview, scoped task API guard,
  PostgreSQL CI coverage, and planning/evidence changes. Retain required checks
  and independent reviews; this is not M0 target or deployment acceptance.