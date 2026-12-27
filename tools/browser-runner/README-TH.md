# Browser runner — ส่วนตรวจคำขอแบบ offline เท่านั้น

ยังไม่มี Windows runner, SSH transport หรือ live integration suite/test server
ห้ามใช้ validator นี้เป็น authorization หรือเปิดรับคำขอ
จากเครือข่าย รายการ `dashboard-smoke` เป็นชื่อที่สำรองไว้ ไม่ใช่ suite ที่มีจริง

`request-validator.mjs` รับ string ขนาดไม่เกิน 1024 bytes โดยกำหนดรูปแบบ
ตายตัว: `request_id` เป็น UUID v4 ตัวเล็กตามด้วย `suite` ที่อยู่ใน allowlist
เท่านั้น ไม่รองรับ JSON escapes หรือสลับลำดับ field และปฏิเสธ field เพิ่มเติม
validator ไม่ตรวจ sender, replay, atomicity, อายุ request หรือ filesystem
ต้องมี security review แยกก่อนเชื่อมต่อสิ่งเหล่านั้น
ช่องว่างที่อนุญาตเฉพาะ JSON whitespace (space, tab, CR, LF) เท่านั้น

มี `offline-dashboard-smoke.mjs` สำหรับตรวจ dashboard build แบบ offline เท่านั้น
ต้อง build dashboard ก่อน แล้วเรียก `npm run dashboard:offline-browser` จาก root
สคริปต์ fulfill เฉพาะ `dist/index.html` และ assets ในเครื่อง; request อื่นถูก abort
ไม่มี test server, API หรือ database ถูกเปิดโดยสคริปต์; routing ไม่ใช่ network sandbox
Screenshot เริ่มต้นอยู่ที่
`/tmp/no7-offline-dashboard-smoke.png` และเปลี่ยนได้ด้วย
`DASHBOARD_OFFLINE_SCREENSHOT` ผลนี้ไม่ใช่ Windows/live integration evidence

ทดสอบด้วย Node ที่รองรับ ES modules: `node --test request-validator.test.mjs`
ผลนี้ไม่ใช่การทดสอบ Windows หรือ live browser ดูแผนและ acceptance gates ที่
`../../docs/unified/09-BROWSER-RUNNER-PLAN.md` ใน project root

เจ้าของรายงานว่า Windows มี Node v26.15.0, `npm.cmd` 11.21.3 และ OpenSSH
9.5p2; PowerShell บล็อก `npm.ps1` จึงใช้ `npm.cmd` โดยไม่เปลี่ยน execution
policy ได้ ผลค้นหา browser จาก PATH ว่าง ไม่ได้ยืนยันว่าไม่มี browser ติดตั้ง
และยังไม่ได้ยืนยัน browser, Windows runner, SSH tunnel หรือ test server จริง

เจ้าของตรวจพบไฟล์ Edge และ Chrome ใน Program Files แล้ว แต่ยังไม่ได้ทดสอบ
การเปิด browser, Playwright compatibility, tunnel หรือ isolated test server

ห้ามใช้คำสั่ง dev ของ dashboard แบบค่าเริ่มต้นในการทดลอง: config ปัจจุบัน
bind ทุก interface และ proxy `/api`, `/health`, `/metrics` ไป localhost:8000
ซึ่งอาจเป็น service ที่ใช้งานอยู่ ต้องแยก API/ฐานข้อมูลและตรวจ loopback bind
ก่อนเริ่มบริการหรือ SSH forwarding ดูรายละเอียดในเอกสารแผน browser runner