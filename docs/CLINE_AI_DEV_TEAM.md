# คู่มือชุด Skills ทีมพัฒนา AI สำหรับ Cline

## สิ่งที่เพิ่ม
ชุดนี้มี 8 project skills ใน `.cline/skills/` สำหรับใช้ Cline สลับบทบาทตามลำดับ
ไม่ใช่ระบบหลาย agent รันพร้อมกัน ไม่เพิ่ม runtime worker, login, queue, sandbox หรือ deployment
สกิล bootstrap เดิมใน `.agents/skills/project-bootstrap/SKILL.md` ถูกเก็บไว้ ไม่คัดลอกทับ

| Skill | ใช้เมื่อ |
| --- | --- |
| `no7-team-lead` | เริ่มงาน แบ่งงาน เลือกบทบาทและตรวจ handoff |
| `no7-business-analyst` | เก็บ requirements / user stories / acceptance criteria |
| `no7-system-architect` | ออกแบบ contract, architecture และ ADR Proposed |
| `no7-backend-dev` | เขียน Python/FastAPI และ tests |
| `no7-frontend-dev` | เขียน React/TypeScript UI และ tests |
| `no7-qa-engineer` | ตรวจรับงาน ไม่แก้ implementation ระหว่าง review |
| `no7-security-review` | ตรวจ trust boundaries แบบ read-only |
| `no7-release-docs` | คู่มือและเอกสารส่งมอบ ไม่ deploy |

ไฟล์อ้างอิงสำคัญ (สัมพันธ์กับ project root):
- `.cline/skills/no7-team-lead/docs/team-policy.md`: permissions, approval, retry/budget และ evidence policy
- `.cline/skills/no7-team-lead/docs/project-context.md`: source of truth และคำสั่ง Windows/Linux
- `.cline/skills/no7-team-lead/templates/task-handoff.md`: ใบงาน/ใบส่งต่อ/acceptance matrix

## เริ่มใช้ใน VS Code
1. เปิด project root ที่มี `.cline/skills/` ไม่ใช่โฟลเดอร์ย่อยชื่อคล้ายกัน
2. เปิด Cline → เมนู Rules/Skills (ไอคอนตาชั่งตามเอกสาร Cline) → Skills ตรวจว่าแสดงชื่อทั้ง 8 และเปิดใช้งาน
3. ถ้ายังไม่แสดง ให้เปิด session ใหม่หรือใช้ VS Code `Developer: Reload Window` แล้วตรวจอีกครั้ง
4. ขอให้ Cline เรียกสกิลด้วยชื่อโดยตรง หรือเลือก `/no7-team-lead` จาก slash suggestions หากเวอร์ชันที่ใช้รองรับ
5. ตรวจว่า Cline โหลดสกิลจริง ไม่ใช่เพียงตอบว่ากำลังสวมบทบาท ถ้ารายการใน session ยังไม่อัปเดต อย่าอ้างว่า invoke สำเร็จ

อ้างอิงรูปแบบจากเอกสารทางการ: https://github.com/cline/cline/blob/main/docs/customization/skills.mdx
เอกสารระบุ `.cline/skills/`, frontmatter name ตรงกับโฟลเดอร์ และ description ไม่เกิน 1024 ตัวอักษร
Global skill ชื่อเดียวกันอาจมี precedence จึงตรวจชื่อซ้ำใน `~/.cline/skills/` หากเนื้อหาที่โหลดไม่ตรง
การตรวจไฟล์อัตโนมัติไม่ได้ยืนยัน discovery/trigger ของ Cline UI ต้อง smoke test ใน session ใหม่

## ตัวอย่างคำสั่งใช้งาน
เริ่มจาก Plan เมื่อยังไม่ชัดเรื่อง requirement:
```text
ใช้ no7-team-lead ร่วมกับ no7-business-analyst วิเคราะห์ฟีเจอร์ค้นหาโปรเจกต์
ตรวจ source ที่มีจริงก่อน แล้วเสนอ acceptance criteria และแผนทดสอบ
ยังไม่แก้ไฟล์ ไม่ติดตั้ง dependency และไม่รันบริการ
```

หลังยืนยันแผนและอยู่ใน Act:
```text
ใช้ no7-team-lead นำงานตาม acceptance criteria ที่ตกลง
ใช้ no7-backend-dev และ no7-frontend-dev เฉพาะส่วนที่จำเป็น
หลังแก้ให้ no7-qa-engineer ตรวจแยกขั้นตอน และ no7-security-review ตรวจเมื่อกระทบสิทธิ์หรือข้อมูล
ไม่เพิ่ม dependency ไม่เปลี่ยน DB จริง ไม่ deploy และรายงาน tests ที่รันจริง
```

ตรวจ patch อย่างเดียว:
```text
ใช้ no7-security-review ตรวจ diff และ tenant/project isolation แบบ read-only
ไม่แก้ไฟล์ ไม่รัน active scan และไม่อ่าน secrets
รายงาน findings พร้อมไฟล์ บรรทัด severity และสิ่งที่ยังพิสูจน์ไม่ได้
```

## สิ่งที่ต้องติดตั้ง
- สำหรับอ่าน Skills: Cline ที่รองรับ Skills และการเชื่อมต่อโมเดลที่พร้อมใช้งาน
- สำหรับตรวจชุดนี้: Python ที่ติดตั้งอยู่ ใช้ standard library เท่านั้น ไม่มี pip/npm install เพิ่ม
- สำหรับพัฒนาแอป: dependencies ตาม lockfiles และ environment ของโปรเจกต์ ดู README; ไม่ติดตั้งให้ด้วย Skills
- Docker/Redis/PostgreSQL ไม่จำเป็นต่อ validator นี้ แต่จำเป็นตามงาน integration/stack เต็มของระบบ
- คู่มือนี้ไม่ตั้งค่า provider, API key, Auto Approve หรือ account ให้ผู้ใช้

## ตรวจไฟล์และ regression tests
ตัวอย่าง PowerShell จาก directory ใดก็ได้ (เครื่องที่สร้างชุดนี้):
```powershell
python -B 'D:\project_backup\no7_ai_dev_team_plan\.cline\skills\no7-team-lead\scripts\validate_skills.py'
python -B -m unittest discover -s 'D:\project_backup\no7_ai_dev_team_plan\.cline\skills\no7-team-lead\tests' -v
```
ถ้าย้ายโปรเจกต์ให้แทนด้วย absolute path จริง หรือรันคำสั่ง relative จาก project root ตาม project-context
ตัวตรวจไม่เขียนไฟล์และไม่รันคำสั่งจากเอกสาร; รองรับเฉพาะ frontmatter แบบเรียบง่ายที่ชุดนี้ใช้ ไม่ใช่ general YAML linter
Test suite ใช้ temporary directory และ subprocess ของ validator ไม่ต่อเครือข่าย/ฐานข้อมูล

## Acceptance / smoke checklist
- [ ] Validator สำเร็จและ regression tests ผ่านใน checkout ปัจจุบัน
- [ ] Skills tab แสดงครบ 8 ชื่อ และทดสอบเรียก `no7-team-lead` ได้จริงใน session ใหม่
- [ ] Plan prompt สร้างแผนและ criteria โดยไม่แก้ไฟล์
- [ ] Review prompt ให้ findings/evidence โดยไม่แก้ implementation
- [ ] งาน Act ขนาดเล็กหนึ่งงานมี diff และผลทดสอบจริง ส่งต่อ QA ได้
- [ ] ไม่มี mock worker activity, ไม่มี runtime permissions หรือ Auto Approve ถูกเปิดเพิ่ม

รายการนี้เป็นเกณฑ์ตรวจรับ ไม่ใช่คำกล่าวว่าทำครบแล้ว โดยเฉพาะ UI/model behavior ต้องตรวจจริงโดยผู้ใช้งาน

## ปรับแต่งและปิดใช้งาน
- แก้คำอธิบาย trigger เมื่อเลือกบทบาทไม่ตรง ทดสอบทั้ง prompt ไทยและอังกฤษ
- เพิ่มขั้นตอนที่ใช้ร่วมกันใน team-policy ไม่ทำสำเนานโยบายหลายแห่ง
- เพิ่ม reference เฉพาะเมื่อจำเป็น ไม่โหลดทุกบทบาทพร้อมกันโดยไม่มีเหตุผล
- ปิดสกิลผ่าน Skills tab ได้; ชุดนี้ไม่ติดตั้ง service หรือ global skill จึงไม่มี service ให้ถอน
- หากนำ `.cline/skills/` ไปโปรเจกต์อื่น ต้องปรับ project-context และตรวจ stack/commands ใหม่ ห้ามถือว่าเป็น FastAPI/React เสมอ
