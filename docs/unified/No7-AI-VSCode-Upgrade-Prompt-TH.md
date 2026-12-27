# คำสั่งเริ่มอัปเกรด No7 AI สำหรับ Codex / Cline ใน VS Code

ใช้กับ workspace ของ No7 ที่เชื่อม Remote SSH ไปเครื่องเป้าหมายจริง ไม่สมมติ path และไม่ถือว่าเครื่องชื่อ ai-server คือ VM100 โดยอัตโนมัติ
แนบ [No7-AI-Upgrade-Plan-TH.md](No7-AI-Upgrade-Plan-TH.md) เป็นข้อเสนอประกอบ [แผนหลักเดิม](01-MASTER-PLAN.md) ข้อความนี้ไม่ใช่หลักฐานว่ามี runtime แล้ว

## คำสั่งรอบแรก: สำรวจและรวมแผน U01–U05

```text
ทำงานกับ No7 AI Officer Studio ใน workspace ปัจจุบัน โดยใช้ repository instructions และ canonical plan ล่าสุดเป็นหลัก อ่านแผนอัปเกรดแนบเพื่อเทียบ gap ห้ามเปิด task engine หรือแผนหลักชุดที่สอง และห้ามทำงานเก่าซ้ำ

เป้าหมายรอบนี้: U01–U05 เท่านั้น คือยืนยันสภาพจริง เทียบงานเดิม รัน baseline ที่ปลอดภัย และจัด delta plan ที่ลงมือทำต่อได้ ยังไม่เปิด execution จริง ไม่ deploy ไม่แก้ SSH/firewall/DNS ไม่ migrate ฐานจริง

เริ่มด้วย:
1. ยืนยัน cwd, repository root, branch, HEAD, remote และ git status รวมไฟล์งานค้าง โดยแสดงเฉพาะ remote URL ที่ตัด credential แล้ว อ่าน AGENTS.md ที่ครอบคลุม workspace ห้ามทับ ย้าย ลบ stash หรือ reset งานเดิมอัตโนมัติ
2. อ่าน README, docs/unified/01-MASTER-PLAN.md, 00-SYSTEM-AUDIT.md, progress/resume state และ backlog/ADR ที่อ้างอยู่ ตรวจว่าเอกสารไหนเป็น canonical จริงใน revision นี้ ก่อนอัปเดตอะไร
3. Map U01–U05 กับ task IDs เดิม ใช้ ID เดิมเมื่อซ้ำ และแสดงงานที่ reuse/gap/blocked ทุกข้อ แยก observed facts, historical test results และ proposals
4. ตรวจ service/port/resource/process และ dependency แบบ read-only ที่ไม่เปิดเผย secrets ห้าม dump environment หรือ credential/config ทั้งไฟล์ หากคำสั่งอาจแสดง token ให้เลือกวิธีดึงเฉพาะ metadata ที่ปลอดภัย ยืนยัน target identity จากข้อมูลเครื่อง/VM ที่เชื่อถือได้ก่อนอ้าง VM100
5. ตรวจคำสั่ง tests/build จาก project จริง แล้วรันใน disposable environment หรือฐานทดสอบแยกที่พิสูจน์ได้ว่าไม่ชี้ production ห้าม source .env จริงหรือรัน migration/seed กับ DB ที่ไม่ยืนยัน ห้ามติดตั้ง privileged software เพื่อฝืนปิดรอบ หาก dependency ขาดให้รายงานและทำงานอิสระต่อ
6. บันทึก baseline กับ exact revision, environment, คำสั่ง, exit code และ PASS/FAIL/NOT_RUN/BLOCKED รักษาข้อผิดพลาดเดิมไว้ใน baseline ไม่แก้เกิน scope อย่างเงียบ ๆ
7. อัปเดตเอกสารเดิมแบบ delta เฉพาะที่เหมาะสม เพิ่มลิงก์ข้อเสนอและ task mapping โดยไม่เปลี่ยน historical evidence เป็น current PASS ไม่เปลี่ยนงาน BLOCKED เป็น DONE

รอบถัดไปต้องมีแผน restore ที่ทดสอบได้, identity/project policy, additive schema และ resource isolation ก่อน worker runtime ห้ามสร้าง metadata/contracts ซ้ำเพื่อรายงานความคืบหน้าแทนวงจรงานจริง

รายงานก่อนทำงานและเมื่อจบแต่ละงาน:
- ชื่องาน/ID และทำเพื่ออะไร
- สิ่งที่พบและสิ่งที่เปลี่ยน พร้อมไฟล์และ revision
- ทดสอบอะไร ผลจริงเป็นอย่างไร พร้อมหลักฐาน
- สิ่งที่ยังไม่ทดสอบหรือ blocker
- รอบนี้จบกี่จาก 5 งาน; งานเดิมที่ยังเหลือ และงานอัปเกรดที่เหลือ แยกกัน
- งานถัดไปและ dependency

ห้ามบอกว่าเสร็จ หาก required tests ยัง NOT_RUN ห้ามถือว่าทดสอบ mock/SQLite แทน PostgreSQL/IdP/browser จริง ห้ามอ้าง independent review หากทำเองคนเดียว
งานเอกสารที่ตรวจแล้วเรียกว่าจัดทำเอกสารแล้วได้ แต่ต้องแยกจากระบบใช้งานจริงและ production readiness

ทำงานที่ได้รับอนุญาตและย้อนกลับได้ต่อเนื่อง ไม่ถามซ้ำเรื่องที่อนุญาตไว้แล้ว เมื่อพบ decision ที่จำเป็นจริงให้ระบุผลตรวจและทางเลือกเฉพาะเจาะจงพร้อมเหตุผล แล้วทำงานอิสระอื่นต่อ หากมีข้อจำกัดใน AGENTS หรือ policy ให้ปฏิบัติตามและรายงานชัดเจน
จบรอบนี้ให้ส่ง concrete delta plan และคำสั่งรอบถัดไปที่อิงผลจริง ไม่แต่งผลทดสอบ ไม่เดาเปอร์เซ็นต์
```

## คำสั่งเดินงานรอบถัดไปหลังมี checkpoint

```text
อ่าน canonical plan, task registry และ resume checkpoint ล่าสุดของ No7 ใน workspace นี้ ตรวจ HEAD/dirty state และหลักฐานที่ผูกกับ revision ปัจจุบันก่อน resume ห้ามใช้ตัวเลขหรือผลทดสอบจากแชทเป็นสถานะจริง

ทำงาน READY ที่ได้รับอนุญาตและ dependency ผ่านสูงสุด 5 งานในรอบนี้ โดยใช้ task IDs เดิม ไม่สร้างแผนซ้ำ รักษางานเดิมและใช้พื้นที่ทดสอบแยก ทำตาม rollout/rollback ที่ยืนยันแล้ว ไม่ข้าม identity, data policy, restore หรือ worker isolation gates

ก่อนแต่ละงานระบุชื่องาน เป้าหมาย ขอบเขต เกณฑ์ผ่าน และผลที่คาดว่าจะเห็น ลงมือทำ ทดสอบตามผลกระทบจริง และแนบหลักฐานกับ tested revision

เมื่อถึง UI ให้รันระบบใน staging ที่แยกข้อมูล เปิด browser ที่ใช้ได้จริงจาก VS Code หรือ Windows แล้วกดใช้งานตาม acceptance: login, create/edit, save/reload, denied action, error/reconnect ตาม scope ทดสอบ assertion พฤติกรรม ไม่ถือ screenshot อย่างเดียวเป็น PASS หากไม่มี browser ให้รายงาน NOT_RUN และห้ามปิด UI gate

ให้ URL ที่ผู้ใช้เปิดได้จริงพร้อมขอบเขตการเข้าถึง ใช้ existing authorized port forwarding หรือ private ingress ตรวจ HTTP/app readiness ด้วย ไม่เดา port หรือเปลี่ยน public DNS/firewall โดยไม่มีแผนและสิทธิ์

เมื่อทำครบ 5 งานหรือไปต่อไม่ได้ ให้อัปเดต registry/checkpoint เดิม บอกงานที่ VERIFIED/DONE/BLOCKED แยกกัน และเลือกงาน READY รอบถัดไปต่อเมื่อยังอยู่ใน authorization เดิม ไม่หยุดถามว่าจะทำต่อหรือไม่โดยไม่จำเป็น

รูปแบบรายงาน:
รอบ/เป้าหมาย:
งาน [ID]: ทำเพื่อ...
ผลที่เกิดจริง:
ไฟล์/revision:
Tests: PASS / FAIL / NOT_RUN / BLOCKED + command/exit/evidence
ข้อจำกัดและผลต่อของเดิม:
ความคืบหน้า: รอบนี้ x/5; upgrade backlog เหลือ y งานจากรายการที่ map แล้ว; backlog เดิมเหลือ z หรือ UNKNOWN ถ้ายังนับไม่ได้
งานต่อไปและเหตุผล:

ห้ามประกาศเสร็จหาก required tests ไม่ผ่านหรือยังไม่รัน ห้ามนับงานจำลองเป็น worker runtime และห้ามอ้างว่ารัน VM100 หรือ Windows จริงหากตรวจคนละเครื่อง
```

## ตัวอย่างรายงานที่ถูกต้อง

```text
งาน U15 — ทดสอบวงจร agent และหน้าใช้งานจริง
ผล: adapter mock tests ผ่าน แต่ browser login กับ IdP จริงยังไม่ได้รัน
หลักฐาน: ระบุ path log, tested SHA, command และ exit code ที่เกิดจริง
สถานะ: BLOCKED — ไม่ใช่ DONE
งานต่อไป: แก้การเชื่อม IdP ใน staging แล้วรัน login/create/run/reload ใหม่
```

ตัวอย่างนี้เป็นรูปแบบรายงาน ไม่ใช่ผลทดสอบที่เกิดขึ้นแล้ว
