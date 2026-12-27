# Development Execution V5.0

ข้อกำหนดกระบวนการพัฒนาใหม่ของเจ้าของโปรเจกต์ วันที่ 2026-12-27
ใช้ร่วมกับ [Master Plan](01-MASTER-PLAN.md), [Task Register](19-MASTER-TASK-REGISTER.json),
[Progress Tracker](14-PROGRESS-TRACKER.md), [Resume State](17-RESUME-STATE.md)
และ `/home/danai/no7_ai_dev_team_plan/AGENTS.md` ไม่ใช่หลักฐานว่าระบบพัฒนาเสร็จแล้ว

## เป้าหมายและลำดับงาน

- เป้าหมายปัจจุบันคือ **M0 First Working Preview**: เจ้าของเปิดเว็บไซต์และทดลอง
  ฟังก์ชันที่มีจริงได้ แยก synthetic rehearsal จากระบบจริงอย่างชัดเจน
- ทำงานครั้งละ **5–10 bounded tasks** ค่าเริ่มต้น 5; หากติด safety/dependency/tool
  ให้รายงาน PARTIAL พร้อมเหตุผล ห้ามสร้างงานเพิ่มเพื่อให้ครบจำนวน
- ตรวจ Git, โค้ด/สัญญา API/เทสต์/เครื่องมือเดิม, Master Plan, Register, Tracker,
  Resume State และงานที่ข้ามก่อนพัฒนา ห้ามเริ่ม Phase 0 ใหม่โดยไม่มีเหตุจำเป็น
- ทำตาม Master Plan และ dependency: กลับมาทำงานที่ข้ามเมื่อเงื่อนไขพร้อมก่อนเลือก
  งานถัดไป บันทึกเหตุผล เงื่อนไขกลับมาทำ และหลักฐาน dependency ทุกครั้งที่ข้าม
- ห้ามสร้างงานนอกขอบเขตโดยไม่มีเหตุผล ห้ามพัฒนาซ้ำกับระบบเดิม ใช้ No7 เป็น
  authority เดียว ไม่สร้าง engine/validator/เอกสารซ้ำที่ไม่ใช่ blocker ของงานปัจจุบัน
- เน้นฟังก์ชันที่ใช้งานได้จริง; rehearsal ที่แยกได้ไม่ถือว่าปลดล็อก acceptance
  ของ shared login, Kanbo, worker หรือ production โดยอัตโนมัติ

## Development และ verification

- พัฒนา → build → automated tests → ตรวจ UX/UI, API และ database ที่เกี่ยวข้อง
  → แก้ bug → ทดสอบซ้ำ โดยใช้ stack เดิมและระบุคำสั่ง/ผลจริง
- เปิด Development Website ให้เจ้าของทดลองและรักษา instance ที่อนุญาตไว้หลัง batch;
  ตรวจ host/port ก่อนเริ่ม ใช้ loopback และข้อมูลสังเคราะห์เป็นค่าเริ่มต้น
  รายงาน PID, URL, อายุข้อมูล/token และวิธีหยุด ไม่เปิด LAN/public หรือเปลี่ยน ingress
  โดยถือว่าคำสั่งเปิด development website เป็นสิทธิ์ deploy ไม่ได้
- ใช้ Playwright ทดสอบ browser จริงเมื่อ UI เกี่ยวข้อง พร้อม screenshot และ
  console/network/API evidence ที่ไม่เปิดเผย secrets; build ผ่านไม่เท่ากับ flow ผ่าน
- รองรับ Live Browser ผ่าน noVNC **เมื่อเครื่องมือและสิทธิ์พร้อม** ไม่ติดตั้งหรือ
  expose network เอง Windows headed/noVNC acceptance ที่ทำไม่ได้ต้องระบุ
  `LIVE_BROWSER_PENDING` ไม่ใช่นับ headless เป็น live demo ที่เจ้าของมองเห็น
- ใช้ isolated DB เท่านั้น SQLite ไม่พิสูจน์ PostgreSQL concurrency/migrations;
  ห้ามแตะฐานจริง ติดตั้ง dependency เปิด worker หรือ deploy โดยไม่มี scoped approval
- ห้ามรายงาน `DONE` โดยไม่มี acceptance evidence และ review ที่งานนั้นกำหนด
  `IMPLEMENTED`, `DEV_READY`, `STAGING_VERIFIED`, `RELEASED` ไม่ใช่สถานะเดียวกัน
  การใช้ skill ภายใน session เป็น self-review ไม่ใช่ independent QA/security

## รายงานก่อนเริ่ม (ภาษาไทย)

1. Phase ปัจจุบัน และขอบเขต milestone/rehearsal ที่ไม่ใช่การยอมรับทั้ง Phase
2. กำลังทำอะไร ทำเพื่ออะไร และผลลัพธ์ที่คาดหวังของแต่ละ task
3. งานคงเหลือทั้งหมดจาก register ที่ตรวจจริง แยกจากงานย่อยใน batch
4. Dependency ที่พร้อม งานข้ามที่ย้อนกลับมาได้ และสิ่งที่ยังถูกบล็อก

## รายงานหลังจบ (ภาษาไทย)

- งานที่ดำเนินการ วัตถุประสงค์แต่ละงาน และผลลัพธ์ที่ใช้งานได้จริง
- URL และวิธีทดลองด้วยตัวเอง พร้อมข้อจำกัด/runtime lifecycle
- ผล build/tests/browser/UX/API/DB และหลักฐานจริง; แยก PASS, FAILED, BLOCKED,
  PARTIAL, NOT_RUN, N/A และ LIVE_BROWSER_PENDING
- ปัญหาที่พบและวิธีแก้ งานยังไม่เสร็จ งานข้ามและเงื่อนไขกลับมาทำ
- จำนวนงานทั้งหมด เสร็จแล้ว คงเหลือ และความคืบหน้าแยกตามระบบ
- เปอร์เซ็นต์ใช้เฉพาะ denominator ที่ตรวจสอบได้ ระบุขอบเขตชัดเจน;
  register ชั่วคราวไม่ใช่ทั้งโครงการ ให้ใช้ N/A สำหรับเปอร์เซ็นต์รวมที่ยังไม่ทราบ
- งานถัดไป 5 งานพร้อมเหตุผล โดยคง dependency และไม่สร้างงานนอกขอบเขต
- อัปเดต Register, Tracker และ Resume State ทุก batch รวม evidence, blockers,
  deferred/resume conditions และ Git reference โดยไม่ลบประวัติเดิม
- ตรวจ diff/references และรัน verification ก่อน scoped commit/normal push ตามสิทธิ์;
  ห้าม force push/reset/clean ห้าม commit credentials, private artifacts หรือ resource assets
- จบ batch แล้วหยุดรอคำสั่ง ไม่อ้างว่ามี agent ทำงานต่อเบื้องหลัง

## การรวมกฎเดิม

V5 เป็น workflow/reporting contract ส่วน Master Plan เป็นลำดับงาน และ Register เป็น
สถานะงานปัจจุบัน; `.clinerules/11-automated-testing.md`–`14-quality-gate.md`
เป็นรายละเอียด verification ที่ยังใช้ร่วมกัน หาก runtime/approval ไม่พร้อมให้บันทึก
ข้อจำกัด ไม่ลบ safety gate เพื่อให้ preview ดูผ่าน ไม่มีการให้สิทธิ์ production ใหม่