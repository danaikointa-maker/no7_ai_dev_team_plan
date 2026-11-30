# Architecture Decision Records — No7 AI Dev Team V2

เอกสารนี้เป็นผล Phase 0. Target deployment ที่เจ้าของยืนยันคือ **hybrid/Proxmox**; รายละเอียด ADR ทั้งหมดยังคง **Proposed — Pending Owner Approval** และห้ามถือว่าเป็นการอนุมัติ production deployment หรือการเปิดสิทธิ์ worker.

## ADR-001: Backend API และ orchestration

- **สถานะ:** Proposed
- **บริบท:** ระบบต้องมี API, project scoping, task orchestration, approvals, audit และ worker state machine; แผนระบุ FastAPI.
- **ข้อเสนอ:** ใช้ Python + FastAPI สำหรับ API/orchestrator แยก service boundary; สำหรับ target hybrid/Proxmox ให้รัน workload ใน Linux VM แยก (ไม่ลงบน hypervisor host โดยตรง) และให้ API ทำงานใน private network และรับ traffic จาก Windows/VS Code ผ่าน secure tunnel/reverse proxy ที่มี TLS/auth เท่านั้น; validate request/response ด้วย contracts; enforce RBAC, project scope, idempotency และ audit ที่ server-side ทุก mutation.
- **ทางเลือก:** Node backend; เลือกแยก runtime หลายภาษา; VS Code extension ทำหน้าที่ backend.
- **เหตุผล:** สอดคล้อง phase plan; ให้ Python เป็น orchestration/runtime หลัก และลดการกระจาย logic/policy. Dashboard ใช้ TS แยกได้.
- **ผลกระทบ:** ต้องรักษา generated/shared API contracts และกำหนด Python dependency locking. API ไม่เรียก shell/LLM โดยไม่มี policy gate.
- **คำถามก่อนรับรอง:** ใครเป็น API operator, authentication boundary อยู่ที่ใด, ต้องรองรับ deployment target ใด.

## ADR-002: Durable data กับ queue/event transport

- **สถานะ:** Proposed
- **บริบท:** Event delivery เป็น at-least-once; UI ต้อง replay/reconnect; Redis Streams เหมาะสำหรับ transport แต่ state/history ต้อง durable.
- **ข้อเสนอ:** PostgreSQL เป็น authoritative store สำหรับ projects/tasks/runs/events/approvals/audit/usage; Redis Streams ใช้ queue/fan-out เท่าที่จำเป็น. Unique `event_id`, per-run sequence, transaction/outbox หรือกลไก equivalent, cursor snapshot/replay. เก็บ artifact ใน filesystem/object storage แยกจาก DB.
- **ทางเลือก:** Redis เป็นแหล่งข้อมูลหลัก; PostgreSQL polling อย่างเดียว; เพิ่ม Kafka ตั้งแต่ MVP.
- **เหตุผล:** สอดคล้อง blueprint และง่ายต่อ local MVP; แยก persistence guarantee จาก transport; ไม่เพิ่ม Kafka ก่อน load evidence.
- **ผลกระทบ:** ต้องออกแบบ retention, backup/restore, idempotency, dead-letter, replay และ migrations. Redis failure ห้ามทำให้ event ที่ยืนยันแล้วหาย. สำหรับ hybrid/Proxmox ให้รัน DB/Redis ใน Linux VM แยกและ private container network; ไม่ publish database/cache ports สู่ WAN หรือ Proxmox host interface.
- **คำถามก่อนรับรอง:** DB/Redis จะอยู่ local หรือ remote; recovery objectives/retention/data residency คืออะไร.

## ADR-003: Dashboard และ Virtual Office

- **สถานะ:** Proposed
- **บริบท:** ต้องมี dashboard ที่ใช้งานได้โดยไม่พึ่ง animation และ 2.5D office ต้องสะท้อนสถานะจริง.
- **ข้อเสนอ:** React + TypeScript สำหรับ Data View/Task Board/Inspector; Phaser เป็น presentation layer ของ Office View. ทั้งสองอ่าน state เดียวจาก API/event stream; Phaser ไม่เป็น worker runtime หรือ source of truth. แสดง demo/stale/unreachable ชัด; รองรับ keyboard, reduced motion และ static worker markers.
- **ทางเลือก:** Phaser เป็นทั้ง app; Three.js/3D scene; dashboard อย่างเดียว.
- **เหตุผล:** ตรงตาม blueprint; ลดการพึ่ง GPU และแยก UX/operation. Phaser เหมาะกับ sprite-based 2D/isometric scene.
- **ผลกระทบ:** ต้องมี state reducer ที่ deterministic จาก event; office animation ห้ามอนุมานว่ามี AI activity ขณะ idle; ทดสอบ FPS บน target hardware.
- **คำถามก่อนรับรอง:** ต้องรองรับ mobile/low-power ระดับใด; assets/branding/license ของ sprite จะมาจากไหน.

## ADR-004: Authentication, RBAC และ tenant/project boundary

- **สถานะ:** Proposed
- **บริบท:** มี human roles และ service agents; ทุก REST/WebSocket และ artifact ต้อง enforce project-level authorization.
- **ข้อเสนอ:** ใช้ OIDC provider เมื่อ deployment target รองรับ หรือ secure server-side session สำหรับ local MVP; human roles ตาม blueprint; service agent มี short-lived scoped identity แยกจาก human. ทุก mutation มี audit/idempotency; cookie auth ใช้ CSRF/Origin controls; WebSocket ตรวจ auth และ project permission ตอน connect/subscription.
- **ทางเลือก:** API key ร่วมสำหรับทุกคน; trust client-side UI; inherit user session โดยไม่แยก service identity.
- **เหตุผล:** หลีกเลี่ยง shared identity/privilege escalation; ไม่ล็อก provider ก่อนรู้ target.
- **ผลกระทบ:** ต้องเลือก provider/issuer, key rotation, session expiry, MFA policy, role mapping และ DB/service-layer isolation tests.
- **คำถามก่อนรับรอง:** ใครเป็น user กลุ่มแรก; ใช้ Google/องค์กร/บัญชี local; internet exposure หรือ local-only.

## ADR-005: Worker runtime และ execution safety

- **สถานะ:** Proposed
- **บริบท:** Agent อาจอ่าน/เขียน repository และสั่งเครื่องมือได้; มีความเสี่ยง prompt injection, shell abuse, secret leakage และ concurrent writes.
- **ข้อเสนอ:** Phase 1–3 ไม่มี arbitrary shell/production execution. เริ่ม read-only planner/reviewer. สำหรับ hybrid/Proxmox ให้ Windows workspace เชื่อมผ่าน outbound-initiated, project-scoped bridge/tunnel; ไม่เปิด inbound shell/SSH endpoint ให้ worker agent และไม่ mount host drives ทั้งหมดเข้า server. งานเขียนต้อง scoped task, isolated worktree/container/process sandbox, explicit allowed tools/paths, bounded timeout/retries/cost และ approval สำหรับ delete, secret, DB destructive migration, network egress, deployment. Mount เฉพาะ worktree ที่อนุญาต; production deploy deny โดย default.
- **ทางเลือก:** unrestricted local shell; mount host filesystem ทั้งหมด; ให้ LLM เป็นตัวอนุมัติเอง.
- **เหตุผล:** สอดคล้อง security requirements และลด blast radius.
- **ผลกระทบ:** ต้องทดสอบ sandbox escape/permissions, cancellation, cleanup, rollback และ evidence mapping; บน Windows ต้องใช้ isolated explicit mounts.
- **คำถามก่อนรับรอง:** worker host (Windows/Proxmox/Linux), sandbox technology ที่ติดตั้งได้ และ command policy ที่ project อนุญาต.

## ADR-006: Audit retention และการลบประวัติ

- **สถานะ:** Proposed — ต้องให้เจ้าของระบบอนุมัติก่อนจึงจะเขียนโค้ดลบข้อมูลได้
- **บริบท:** audit trail เก็บทุก mutation และตอนนี้มี readout สามระดับ (tenant/project/platform) กับ index สำหรับการกรองแล้ว แต่ยังไม่มีกลไกลบหรือเก็บถาวร (retention) ทำให้ตารางโตขึ้นเรื่อย ๆ และยังไม่มีคำตอบว่าใครมีสิทธิ์ลบประวัติ
- **ข้อเสนอ:** ยังไม่เพิ่ม delete/prune path จนกว่าจะได้คำตอบเหล่านี้ครบ: (1) เก็บ audit นานเท่าใดและนับจากอะไร (created_at), (2) ใครอนุมัติการลบ (super admin เท่านั้น หรือต้องมีผู้อนุมัติสองคน), (3) จะเก็บสำเนาก่อนลบ (export/archive ที่ลงนามหรือ checksum) หรือไม่ และเก็บที่ใด, (4) จะรายงานผลลัพธ์การลบอย่างไรให้ตรวจสอบย้อนกลับได้ (ต้องมี audit row ของการลบเองหรือไม่), (5) ข้อผูกพันทางกฎหมาย/สัญญาเรื่องระยะเก็บข้อมูล
- **ทางเลือก:** ลบแถวเก่าตรง ๆ ตามอายุ; export แล้วลบ; ไม่ลบเลยและขยาย storage; partition ตามเดือนแล้ว drop partition
- **เหตุผล:** การลบประวัติเป็น irreversible action ที่กระทบข้อพิสูจน์ด้านความปลอดภัย ถ้าเลือกผิดจะสูญเสียหลักฐานถาวร จึงต้องเป็นการตัดสินใจของผู้ดูแล ไม่ใช่ค่าที่เดาในโค้ด
- **ผลกระทบ:** เมื่อได้คำตอบแล้ว งานที่จะตามมาคือ migration สำหรับ partition/archive, คำสั่ง CLI ที่ dry-run ก่อน, audit row ของการลบเอง, และเทสต์ที่ยืนยันว่าแถวที่ยังอยู่ในช่วง retention ไม่ถูกแตะ
- **ข้อมูลประกอบการตัดสินใจ (ทำแล้ว):** `python scripts/db_maintenance.py audit-age --older-than-days 365` ให้สี่ตัวเลข (total · older_than_cutoff · oldest · newest) และ `python scripts/db_maintenance.py audit-retention-plan --older-than-days 365` ให้ภาพรายเดือน × resource_type พร้อมจำนวนแถวที่มี `request_id` — ทั้งคู่อ่านอย่างเดียว ไม่ลบแถวใด และไม่พิมพ์เนื้อหาแถว
  เป็นคำสั่ง **อ่านอย่างเดียว** ที่รายงาน `total`, `older_than_cutoff`, `oldest`, `newest` ของ `audit_logs`
  (ไม่พิมพ์เนื้อหาแถว ไม่ลบอะไร) ใช้ตัวเลขนี้ตอบข้อ (1) และประเมินต้นทุนพื้นที่ก่อนเลือกทางเลือก
- **ข้อเสนอแนะเบื้องต้น (ยังไม่ใช่คำตัดสิน — เจ้าของระบบต้องอนุมัติ):** เก็บออนไลน์ 24 เดือน, export เป็นไฟล์
  ที่มี checksum ก่อนลบทุกครั้ง, เก็บไฟล์ตามระยะที่กฎหมาย/สัญญากำหนด, อนุญาตให้ลบเฉพาะ super admin สองคน
  เห็นชอบ, รันแบบ dry-run ก่อนหนึ่งรอบใน maintenance window และต้องเขียน audit row ของการลบเอง
- **สถานะการนำไปใช้:** ยังไม่มีโค้ดลบ/prune ในระบบ และจะไม่มีการลบข้อมูลใด ๆ ก่อนเจ้าของระบบอนุมัติ
  ข้อ (1)–(5) ข้างต้นและมีขั้นตอน export ที่ออกแบบแล้ว — `audit-age` เป็นเพียงเครื่องมือวัด

## ADR-007: Immutable review artifacts (implementation foundation)

- **สถานะ:** Proposed — storage root, backup/retention, deployment mount และ operational owner ยังไม่ผ่าน acceptance; ห้ามถือว่า API หรือ production storage พร้อม
- **บริบท:** Approval manifest อ้าง patch/evidence/rollback ด้วย SHA256 แต่ยังไม่มีหลักฐาน byte content ให้ reviewer ตรวจ ขณะที่แผนกำหนด artifact แยกจาก PostgreSQL
- **ข้อเสนอ:** ใช้ persistent filesystem volume ที่ operator กำหนด แยกจาก DB; จัดเก็บตาม project UUID / approval UUID / artifact kind / SHA256; create-only, ไม่เขียนทับ, ตรวจ digest ตอนอ่าน และไม่ยอมรับ path จาก caller. Slice แรกจำกัดเป็น UTF-8 text ไม่เกิน 64 KiB ต่อ artifact เพื่ออยู่ใต้ request-body guard เดิม. API ชั้นถัดไปต้องตรวจ OIDC และ project role ก่อนอ่าน/เขียน และต้อง audit ทุก mutation
- **ขอบเขตความปลอดภัย:** Storage primitive ไม่ทำ authorization, ไม่ตีความ/execute content และไม่รับรอง signature. Diff viewer ต้อง escape text, จำกัดการแสดงผลและคืน `nosniff`; artifact endpoint ต้องผูก metadata กับ project/approval, เทียบ digest manifest ก่อน approve และ fail closed เมื่อ root ไม่ได้ provision
- **ทางเลือก:** เก็บ bytes ใน PostgreSQL; เพิ่ม object-storage service ใหม่; อ้าง external URLs. ยังไม่เลือก external service เพราะใน repo ไม่มี provider, credentials, backup หรือ data-retention contract ที่ตรวจสอบแล้ว
- **ผลกระทบ:** ต้อง provision volume, backup/restore test, retention/cleanup policy และ migration/API/UI integration ก่อนใช้งานจริง. Orphan content-addressed files อาจเกิดหาก DB commit ล้มเหลว; ห้ามเพิ่ม garbage collection จนมี retention/approval rule ที่อนุมัติ
- **สถานะการนำไปใช้:** มี filesystem primitive และ project-scoped upload/read API ที่เทียบ digest กับ approval manifest; Compose development มี named volume `no7-artifact-data`; approval completeness gate และ escaped unified-diff preview ทำงานแล้ว; reviewer decision ตรวจ digest ซ้ำก่อนบันทึก. ยังไม่มี metadata table แยก, backup/restore drill, retention, production mount หรือ deployment. VM100 acceptance ยังไม่ทดสอบ

## Cross-cutting invariants

1. Backend เป็น source of truth; animation เป็น visualization เท่านั้น.
2. project/task/run/agent/correlation IDs ใช้ end-to-end; event ID unique; timestamps UTC.
3. ไม่มี secret ใน repo, prompt, browser, log หรือ streamed event.
4. งาน parallel ใช้ isolated worktrees; reviewer เป็น read-only.
5. ทุกผลสำเร็จมีหลักฐาน: test result, PR/patch, commit หรือ immutable artifact.
6. Demo/live แยกชัด; unreachable/stale ไม่แสดงว่า active.
7. ข้อเสนอ ADR จะเปลี่ยนเป็น Accepted เมื่อผู้ดูแลระบบยืนยัน target, security และ operation requirements.
