# Office Approvals — P3 slice 1

อัปเดต 2026-11-28 · source implementation only · ยังไม่ติดตั้งบน VM100

## สิ่งที่ทำแล้ว

เพิ่ม inbox/canonical queue record ใน PostgreSQL เดิม (`office_approvals`) ผ่าน additive Alembic revision `20261128_07` และใช้ OIDC, project/tenant roles, locks และ AuditLog เดิม ไม่มี queue/database/auth service ตัวที่สอง

- เจ้าของโครงการหรือ developer ขออนุมัติ โดยระบุ idempotency UUID และ manifest ที่มี task, action, environment, host, base commit, patch/evidence/rollback hashes และไฟล์
- server ผูก fingerprint กับ tenant/project/repository และ manifest; อายุ 15 นาทีจาก server ไม่รับ role/actor/approval จาก browser
- owner คนอื่นหรือ super admin ตัดสินใจได้; ห้ามอนุมัติตัวเอง; ตรวจสมาชิกผู้ขอและ repository ซ้ำ; project archived หรือสิทธิ์ถูกถอนปฏิเสธ
- อนุมัติแล้วเปลี่ยน pending → queued และเขียน audit ใน transaction เดียว; conditional update และ project lock ป้องกันอนุมัติซ้ำ ผู้ขอ/owner ยกเลิก pending หรือ queued ได้
- hash ผิด, idempotency key เดิมกับ scope ใหม่, หมดอายุ, ถูกตัดสินแล้ว และข้าม project ถูกปฏิเสธ
- Dashboard ปุ่ม “คำขออนุมัติ” ที่รายการ project เปิดรายการจริงและ native dialog ให้ตรวจ manifest/checkbox แล้ว POST decision ด้วย token ในหน่วยความจำ

## ขอบเขตความปลอดภัย

`queued` หมายถึงข้อมูลรอ worker **ไม่มีการ execute** API ไม่รับ shell/argv/secret, ไม่รับ production/Live และไม่มี worker claim/dispatch endpoint การกดอนุมัติไม่ deploy, restart หรือเทรด ไม่มีการเพิ่ม sudo/Administrator หรือเปลี่ยน Cloudflare

Artifact hashes เป็นค่าที่ผู้ขออ้างอิง ยังไม่มี artifact viewer/signature verification ใน slice นี้ ผู้อนุมัติต้องตรวจ diff/ผลทดสอบ/rollback จากแหล่งจริงก่อนยืนยัน การคลิกไม่รับรองว่าทดสอบผ่าน

ก่อน worker ทำงานจริงต้องตรวจ expiry, cancellation, requester/approver membership, repository/commit/patch และ host identity ใหม่ใน transaction พร้อม atomic claim, fencing, lease, bounded budget/attempts และ OS sandbox; ต้อง reconcile ผลกำกวมก่อน retry ไม่ใช้รายการ queued หรือ fingerprint เป็น bearer capability

หน้าต่างนี้ใช้สิทธิ์แอป ไม่สามารถข้าม Windows, SSH, Codex หรือ cloud-provider permissions ได้ ไม่มี agent รันเองตลอดเวลาในงานนี้

## ทดสอบ

- Focused approval + migration tests: **17 passed** (SQLite fixtures รวม file DB dispose/reopen และ non-empty downgrade refusal)
- Approval/auth/project/API/dashboard-contract regression ก่อนเพิ่ม migration test: **80 passed**
- README/API/docs/Compose contract tests: **28 passed**
- Dashboard build TypeScript/Vite ผ่าน; dashboard tests **54 passed** รวม adapter จำกัด endpoint, expiry/no retry และ invalid scope
- Ruff lint/format ผ่าน; dependency install ตาม lock ใน isolated Windows venv โดยตัด uvloop ออกจากสำเนา test requirements เท่านั้น; lock เดิมไม่เปลี่ยน
- Full Windows run ครั้งแรก: 340 passed / 33 failed / 6 skipped ก่อนแก้ doc count/refusal codes และปรับกฎ Dashboard ตาม feature ใหม่ หลาย failures อยู่ใน tests POSIX chmod/private backup, POSIX shell และ preflight ซึ่ง Windows ไม่รองรับ; ไม่ลดมาตรการความปลอดภัยเพื่อทำให้ผ่าน
- Windows regression หลังแก้ feature/docs: **306 passed, 7 skipped** โดยยกเว้น test modules เดิม `test_db_maintenance.py`, `test_dev_script.py`, `test_preflight.py` ที่ต้องการ POSIX; ไม่ได้แก้/ลด security assertions ใน modules เหล่านี้
- Windows-compatible regression หลังแก้: **306 passed / 7 skipped** โดย exclude POSIX backup/shell/preflight modules อย่างชัดเจน; ไม่แก้หรือปิดมาตรการความปลอดภัยของ modules เหล่านั้น
- Hosted CI run 46157036714 รายงาน **FAILURE** ทั้ง python/dashboard ก่อนมี step summary; log endpoint ตอบ BlobNotFound จึงยังระบุสาเหตุไม่ได้ และไม่อ้างว่าทดสอบ PostgreSQL/concurrency ผ่าน ต้องแก้ runner/CI หรือได้ log ก่อน merge
- Authenticated browser interaction/accessibility, OIDC/VM100 deployment และ worker execution: **NOT TESTED**

## ทดลองหลัง review

ใช้ isolated test/staging configuration พร้อมฐานข้อมูลและ OIDC ที่ provision แล้ว; อัปเกรด schema บน DB สำเนาที่อนุมัติก่อน เรียก create ผ่าน API ด้วย developer identity จากนั้นใช้ owner identity คนละบัญชีเปิด Dashboard → Projects → คำขออนุมัติ → ตรวจรายละเอียด → อนุมัติครั้งเดียว

ไม่มีการ provision identity, migration หรือ start service ในเครื่องจริงจากงานนี้

## Rollback

ปิดใช้ route/ย้อน code ก่อน โดยเก็บ approval/audit records; downgrade จะปฏิเสธถ้ายังมี approval rows เพื่อป้องกันข้อมูลอนุมัติหาย ต้อง archive และได้รับอนุมัติก่อนลบจริง ไม่ใช้คำสั่งล้างตาราง production

## งานต่อใน P3

เพิ่ม artifact review, worker identities, atomic claim/revalidation/revocation, leases/checkpoints และ read-only sandbox worker ตาม backlog เดิม ก่อนขยายไป code-writing workers และ rollout ที่อนุมัติแยก
