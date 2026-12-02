# Local Source Mode (v1) — ออกแบบการรับโปรเจกต์จากเครื่องเดียวกัน

**สถานะ:** Milestone 1 implemented — Windows local-development intake (register → read-only scan → destination-specific draft plan → Owner/Admin approval → Backlog tasks)  
**ขอบเขต:** เครื่องเดียวกันก่อน; ยังไม่เชื่อม Google Drive, GitHub, cloud storage หรือ online runner  
**ยังไม่เปิด:** Docker/WSL2 AI code workers, source writes, command execution, online connectors  
**Windows + reviewed AI worker decisions:** ดู `docs/local-source-windows-ai-worker-design.md`

## เป้าหมาย

ให้ Owner/Admin ที่รัน Kanbo บนเครื่องเดียวกับ source project ระบุ path ของโฟลเดอร์โค้ดเก่าเพียงครั้งเดียว จากนั้น Kanbo สามารถ:

1. ตรวจสอบว่า path เป็นโฟลเดอร์โปรเจกต์ที่อ่านได้และปลอดภัย
2. สแกนแบบ read-only เพื่อทำ inventory ของเทคโนโลยี โครงสร้างไฟล์ เอกสาร TODO งานค้าง และคำสั่งทดสอบที่ “ตรวจพบ”
3. สร้างรายงานสภาพโปรเจกต์และแผนงาน/การแบ่งงานเป็นข้อเสนอ
4. แนะนำผู้รับผิดชอบตามบทบาทและภาระงานปัจจุบันของสมาชิก
5. เมื่อ Owner/Admin อนุมัติแผนครั้งเดียว สร้างงานและการมอบหมายใน Kanbo แบบ atomic
6. ให้ทีมเริ่มทำงานจากรายการงานใน Kanbo และสแกนซ้ำเพื่อเห็นการเปลี่ยนแปลงของ source

คำว่า **ไม่ต้องกำหนดค่าเพิ่ม** ใน v1 หมายถึงไม่ต้องตั้งค่า environment variable, GitHub, Drive, runner หรือ command policy ล่วงหน้า — ผู้ใช้ให้เพียง path ผ่านหน้า Kanbo และกดอนุมัติแผนเท่านั้น

## ข้อจำกัดและหลักความปลอดภัย

- v1 ใช้ได้เมื่อ **Kanbo server และ source folder อยู่บน OS เครื่องเดียวกัน** เท่านั้น เช่น รัน `npm run dev` บนเครื่องที่มี source อยู่จริง
- Browser อ่านไฟล์ในดิสก์ของผู้ใช้โดยตรงไม่ได้; การอ่านเกิดที่ Next.js server บนเครื่องเดียวกันหลัง Owner/Admin ระบุ path
- ไม่ให้ browser, สมาชิกทั่วไป หรือ AI ได้สิทธิ์เข้าถึง filesystem ทั้งเครื่อง
- สแกนครั้งแรกเป็น **read-only** และไม่รัน `npm install`, build, test, shell script, migration หรือ executable ใด ๆ
- Kanbo อาจตรวจพบคำสั่งจาก `package.json`, `pyproject.toml`, `Makefile`, `go.mod`, `Cargo.toml` ฯลฯ แต่เป็นเพียง “คำแนะนำ” ไม่ใช่คำสั่งที่จะรันเอง
- AI สามารถเสนอการแบ่งงานและผู้รับผิดชอบได้ แต่จะไม่สร้าง/มอบหมายงานจริงจนกว่า Owner/Admin จะอนุมัติ
- สถานะเริ่มต้นหลังอนุมัติคือ **Ready/To do** ไม่ใช่ `In progress`; งานจะเริ่มจริงเมื่อคนรับผิดชอบกดเริ่มหรือ Owner/Admin ดำเนินการ
- ไม่มีการแก้ source, รัน code agent, push, PR หรือ merge อัตโนมัติใน v1
- การเชื่อม GitHub, Drive, remote path, Docker mount และ online source connector ถูกพักไว้ตามขอบเขตนี้

แนวทางนี้รักษากติกาเดิมของ Kanbo: ทุก mutation ที่ AI เสนอ รวมถึงการสร้างงานและการมอบหมาย ต้องผ่าน Owner/Admin review/approval เสมอ

## ประสบการณ์ใช้งานที่เสนอ

### 1. ลงทะเบียน Local Source

หน้าใหม่: **Workspace → Sources → Local sources → Add local source**

Owner/Admin กรอกเพียง:

- `Source path` — absolute path เช่น `/Users/me/work/legacy-app` หรือ `C:\work\legacy-app`
- `Display name` — ไม่บังคับ; ถ้าไม่กรอกใช้ชื่อโฟลเดอร์

ระบบทำ preflight ทันที:

- ยืนยันว่า local mode เปิดได้เฉพาะ runtime แบบ local/development และไม่ใช่ container/production deployment
- resolve ด้วย `realpath` และยืนยันว่าเป็น directory ที่อ่านได้
- ปฏิเสธ root ของ filesystem, home directory ทั้งก้อน, path system สำคัญ และ path ที่มีความเสี่ยงสูง
- ไม่ตาม symbolic link ที่ออกนอก source root; เก็บ canonical path ฝั่ง server เท่านั้น
- บันทึก source เป็น `registered` พร้อม audit log ว่าใครเลือก path เมื่อใด

ไม่มี source path ใดถูก import จาก Drive หรือส่งไปยัง cloud โดยอัตโนมัติ

### 2. สแกนแบบ read-only

Owner/Admin กด **Scan source**. Scanner สร้าง snapshot manifest โดยมีขีดจำกัดจำนวนไฟล์ ขนาดไฟล์ ระยะเวลา และความลึกของโฟลเดอร์ เพื่อไม่ให้ source ขนาดใหญ่ทำให้ Kanbo หยุดทำงาน

สิ่งที่สแกนได้:

- โครงสร้างระดับสูงและไฟล์ manifest เช่น `package.json`, `README`, `pyproject.toml`, `requirements.txt`, `go.mod`, `Cargo.toml`, `pom.xml`, `Dockerfile`, workflow/test config
- ประเภทภาษา/framework, package manager, ชุดทดสอบและ script ที่ตรวจพบ
- TODO/FIXME/XXX แบบจำกัดจำนวนและตัดข้อมูลลับออกก่อนแสดง
- สถานะ Git แบบ metadata-only หากมี `.git` (branch และ commit SHA ที่อ่านได้) โดยไม่ push/pull/checkout หรือเรียก `git`
- เอกสารงานเก่า เช่น issue export, backlog, changelog, roadmap หากอยู่ใน allowlist
- fingerprint/hash ของไฟล์ที่อนุญาตเพื่อเปรียบเทียบความเปลี่ยนแปลงในการ scan รอบถัดไป

สิ่งที่ต้องไม่อ่านหรือส่งต่อเป็นเนื้อหา:

- `.env`, key/certificate, credential, token, SSH/GPG directory, browser profile, database binary, dependency cache
- `node_modules`, build/output directories, `.git/objects`, vendor/cache, ไฟล์ media หรือ archive ขนาดใหญ่
- symlink, device file, FIFO/socket และไฟล์ที่อยู่นอก canonical source root

รายงาน scan แสดงจำนวนไฟล์ที่อ่าน/ข้าม เหตุผลที่ข้าม เทคโนโลยีที่ตรวจพบ ความเสี่ยง และ source fingerprint โดยไม่มีการรันคำสั่งใด ๆ

### 3. วิเคราะห์งานเก่าและสร้าง Work Plan

จาก snapshot Kanbo สร้าง **Local Source Work Plan** ที่ยังเป็น draft เท่านั้น:

- สรุปสภาพโปรเจกต์และสิ่งที่ยังไม่ชัดเจน
- แยก backlog เป็นงานเล็ก พร้อม title, description, priority, estimate, dependency และจุดอ้างอิงไฟล์
- แยกประเภทงาน เช่น discovery, test coverage, bug, dependency upgrade, documentation, refactor, verification
- Milestone 1 เสนอ assignee จากสมาชิก role `member` ที่มีจำนวนงานเปิดน้อยสุด; skills/capacity profile ยังเป็นงานในอนาคต
- ถ้าไม่มีข้อมูลเพียงพอ ระบบต้องเว้น assignee ไว้แทนการเดา
- ระบุว่าแต่ละข้อเป็น `observed`, `inferred` หรือ `needs human decision` เพื่อให้ตรวจทานง่าย

การใช้ AI เพื่อสร้าง work plan เป็นทางเลือก: ก่อนส่งเนื้อหาที่เลือกไปยัง ChatGPT ต้องมี Owner/Admin ยืนยัน privacy notice และต้องมี ChatGPT connection ที่พร้อมใช้งานจริงก่อนเสมอ. หากยังไม่มี OAuth/connection ระบบใช้ heuristic ภายในเครื่องและสร้าง draft ที่บอกข้อจำกัดอย่างชัดเจน ไม่แอบส่ง source ออกไป

### 4. Review และ batch approval

Owner/Admin เห็นรายการแผนก่อนทำ mutation:

- รายการ project (ถ้าต้องสร้าง), tasks, dependencies และ assignee ที่จะถูกสร้าง
- งานที่ไม่มี assignee และสาเหตุ
- source scan ID/fingerprint ที่แผนอ้างอิง
- ความมั่นใจ/ความเสี่ยงของข้อเสนอ

ปุ่ม **Approve plan** ต้องทำงานแบบ atomic และ re-check ว่า:

1. ผู้อนุมัติยังมีบทบาท Owner/Admin
2. source ยัง registered และ scan ยังใหม่พอ
3. scan fingerprint ไม่เปลี่ยนหลังจากสร้าง plan
4. ทุก assignee ยังเป็นสมาชิกที่มีสิทธิ์ใน workspace
5. ข้อมูล task ผ่าน schema เดียวกับการสร้างงานปกติ

หลังอนุมัติ Kanbo สร้าง tasks/assignments/audit events พร้อมกัน. หาก source เปลี่ยนระหว่างนั้น ระบบไม่ใช้แผนเก่า แต่ขอ scan/plan ใหม่. ไม่มีการอนุมัติจาก webhook, model callback หรือสมาชิกทั่วไป

### 5. เริ่มทำงานของทีม

หลัง approval:

- Kanbo สร้าง task cards ที่เชื่อมกับ `localSourceId`, `scanId`, file references และ fingerprint
- สมาชิกที่ได้รับมอบหมายเห็น work packet: เป้าหมาย, ขอบเขต, ไฟล์ที่เกี่ยวข้อง, dependency และข้อควรตรวจ
- สมาชิกกด **Start** เองเพื่อเปลี่ยนเป็น `In progress`; Kanbo ไม่แสร้งทำว่างานเริ่มแล้วเพียงเพราะ AI ทำ plan
- เมื่อเสร็จ สมาชิกแนบผลลัพธ์/commit SHA/รายงานทดสอบ แล้ว Owner/Admin review ตาม workflow ปัจจุบัน
- Owner/Admin กด **Rescan** เพื่อเปรียบเทียบกับ snapshot ก่อนหน้าและสร้างงานตกค้างรอบใหม่ได้

## การทำงานกับหลายคนบนเครื่องเดียวกัน

`/path/to/source` เป็น path เฉพาะเครื่องที่รัน Kanbo server ไม่ใช่ path ที่ browser ของสมาชิกทุกคนเข้าถึงได้เอง. v1 จึงรองรับชัดเจนที่สุดสำหรับ:

- Kanbo, source project และผู้ปฏิบัติงานอยู่บนเครื่องเดียวกัน; หรือ
- source อยู่บน shared filesystem ที่ OS ของ Kanbo server mount ไว้ และ Owner/Admin รับผิดชอบสิทธิ์ของ share นั้น

หากสมาชิกอยู่คนละเครื่อง Kanbo ส่ง “งานและบริบท” ได้ แต่ไม่ควรเปิด raw folder บนเครื่อง Owner ให้ดาวน์โหลดอัตโนมัติ. การแก้โค้ดพร้อมกันใน working directory เดียวกันมีความเสี่ยงชนกันสูง. เวอร์ชันต่อไปควรใช้ Git worktree/private repository หรือ source-host agent เพื่อสร้าง snapshot ต่อ task แทนการให้หลายคนแก้โฟลเดอร์เดียวกันโดยตรง.

## สถาปัตยกรรม v1

```text
Browser (Owner/Admin)
    │  ระบุ local path / กด Scan / Review
    ▼
Kanbo Next.js server บนเครื่องเดียวกับ source
    ├─ Local source registry (canonical path อยู่ฝั่ง server)
    ├─ Read-only scanner + redaction + bounded manifest
    ├─ Heuristic/optional approved AI planner
    ├─ Assignment suggester
    └─ Existing Owner/Admin approval + task persistence
              │
              ▼
        Kanbo task board / human team
```

ไม่มี local path หรือ raw source content ถูกเปิดเป็น public API, ไม่มี arbitrary command endpoint และไม่มี worker ที่ execute source โดยตรง

## ข้อมูลและ API ที่จะเพิ่ม

### ตารางข้อมูล (ข้อเสนอ)

- `local_sources` — workspace, display name, canonical server-side path, status, owner; path ไม่ส่งกลับ browser (encryption-at-rest ของ path เป็นงาน hardening ระยะถัดไป)
- `local_source_scans` — source ID, fingerprint, bounded summary/marker metadata, created by/time
- `local_source_plans` — scan ID, destination ที่เลือกทุกครั้ง, proposed tasks/assignments, state (`draft`, `approved`, `stale`, `rejected`)
- `local_source_plan_applications` — durable idempotency/audit record ของ project/tasks หลัง approval
- `member_work_preferences` — deferred; Milestone 1 ใช้เฉพาะจำนวนงานเปิดของสมาชิก role `member` เพื่อแนะนำการกระจายงาน

### API (Owner/Admin only สำหรับ mutation)

- `POST /api/local-sources` — register path หลัง server-side preflight
- `GET /api/local-sources` — list metadata โดยไม่ส่ง canonical path แก่ผู้ไม่มีสิทธิ์
- `POST /api/local-sources/:id/scans` — run bounded read-only scan
- `POST /api/local-sources/:id/plans` — create draft plan จาก scan ที่ระบุ
- `POST /api/local-source-plans/:id/approve` — atomic approved creation of tasks/assignments
- `POST /api/local-source-plans/:id/reject` — retain audit trail but do not mutate work board
- Scan-manifest diff endpoint — deferred; Milestone 1 invalidates a plan when its fingerprint is stale instead

ทุก endpoint ใช้ CSRF/mutation verification, membership check, Owner/Admin role check, rate limit และ audit log เช่นเดียวกับ mutation สำคัญอื่นของ Kanbo

## กติกาการมอบหมายงานอัตโนมัติ

v1 ใช้คำว่า “automatic” ในความหมาย **สร้างข้อเสนอโดยไม่ต้องกรอกงานทีละรายการ** ไม่ใช่ข้ามสิทธิ์ Owner/Admin:

1. Milestone 1 เลือกเฉพาะสมาชิก role `member` และใช้จำนวนงานเปิดน้อยสุดกับ deterministic tie-breaker
2. ไม่ assign Owner/Admin โดยอัตโนมัติ และหากไม่มี member ให้ task เป็น unassigned
3. Owner/Admin ตรวจรายการ, อนุมัติหรือปฏิเสธ draft ได้; หลังอนุมัติยังแก้ task/assignee ผ่านบอร์ด Kanbo ตามปกติ
4. skill/capacity profile และการแก้ draft แบบ inline เป็นงานต่อไป
5. ไม่มี task ใดถูกย้ายเป็น `In progress` หรือสั่งรัน code อัตโนมัติ

## สิ่งที่เลื่อนไปภายหลัง

- Google Drive folder import/sync และ online source connector
- GitHub/GitLab remote clone, PR, push หรือ merge
- local agent สำหรับ source ที่อยู่คนละเครื่องกับ Kanbo
- source upload/download เพื่อแชร์ให้ผู้ใช้ระยะไกล
- automatic build/test/execution และ autonomous AI code edits
- background watcher ที่คอยสแกนทั้งดิสก์หรือทำงานโดยไม่มี Owner/Admin action

## เกณฑ์ยอมรับก่อนเริ่มเขียนโค้ด

1. Local mode ไม่ทำงานบน production/Docker/remote deployment โดยปริยาย
2. Owner/Admin ระบุ path เดียวแล้ว scan โปรเจกต์ Node, Python, Go หรือทั่วไปได้โดยไม่ต้องตั้ง ENV เพิ่ม
3. Scanner ไม่ตาม symlink และไม่อ่าน `.env`/secret directories; มี test สำหรับ traversal, symlink escape, file-count/size/time limits
4. Scanner ไม่ execute command ใด และ test ยืนยันว่า `package.json` scripts เป็น metadata เท่านั้น
5. Plan สร้าง tasks/assignment เป็น draft; member/webhook/model callback ไม่อาจ approve ได้
6. Approval เป็น atomic, idempotent และ fail closed เมื่อ scan stale หรือบทบาทเปลี่ยน
7. ไม่มี GitHub, Drive, network egress, arbitrary shell, source write, PR หรือ merge ถูกเปิดโดย feature นี้
8. มี Node contract test ครอบคลุม register → read-only scan → stale plan → review/approve → atomic task visibility และ browser E2E ยืนยันว่า production UI/API fail closed โดยไม่แตะ filesystem

## การตัดสินใจที่ต้องยืนยันก่อน implement

- “ทีม” ในระยะแรกคือมนุษย์ที่ทำงานบนเครื่องเดียวกัน/แชร์ไฟล์ระบบเดียวกัน หรือหมายถึง AI workers ด้วย
- ให้ planner สร้าง project ใหม่จาก source เสมอ หรือเลือก project Kanbo เดิมก่อน scan
- ต้องการให้ work plan ใช้ heuristic local-only ก่อน หรือรอ ChatGPT OAuth จริงเพื่อวิเคราะห์เชิงลึก
- ต้องการรองรับ source ขนาดสูงสุดเท่าใด และ source อยู่บน macOS, Windows หรือ Linux

จนกว่าจะมีการตัดสินใจเพิ่ม v1 จะคงเป็น read-only intake + reviewed task planning; จะไม่เปิด autonomous code execution, GitHub merge หรือ online integrations.
