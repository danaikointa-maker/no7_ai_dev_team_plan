# Local Source + Reviewed AI Workers on Windows — แนวทางที่เลือก

**สถานะ:** Milestone 1 intake implemented; Milestone 2–4 (Docker/WSL2 reviewed AI code workers) remain design-only and disabled  
**อ้างอิง:** `docs/local-source-mode-design.md`  
**การตัดสินใจจาก Owner:**

- Host หลัก: **Windows**
- เลือก project Kanbo ปลายทาง **ทุกครั้งที่ scan**
- ใช้ **AI workers** เพื่อแก้และทดสอบโค้ดได้
- Sandbox: **Docker Desktop + WSL2**
- การเริ่ม execution: **Owner/Admin อนุมัติเป็น batch ที่มีขอบเขต**
- ยังพัก Google Drive, GitHub, remote repository และ online source creation ไว้

---

## ข้อสรุปสำคัญ

การสแกน/สร้างแผนจาก `C:\...` ทำให้ใช้งานแบบไม่มี project configuration เพิ่มได้: Owner/Admin กรอก path เพียงครั้งเดียวและเลือก project ปลายทางตอนสร้างแผน

แต่การให้ AI รันโค้ดเก่าบน Windows อย่างปลอดภัย **ไม่สามารถใช้ “ไม่ต้องติดตั้งอะไรเลย” ได้**. ต้องมี Docker Desktop + WSL2 เป็น prerequisite ระดับเครื่องหนึ่งครั้ง เพื่อให้ worker ทำงานใน environment ที่แยกจาก Windows และไม่มี fallback เป็น `cmd.exe`, PowerShell, Node หรือ shell ที่รันตรงบนเครื่องจริง. หาก Docker/WSL2 ไม่พร้อม Kanbo ต้อง fail closed: ยัง scan/วางแผนได้ แต่ห้ามเริ่ม code worker

AI workers ไม่แก้ canonical source folder โดยตรง. พวกเขาแก้เฉพาะสำเนา disposable ต่อ task, ส่ง patch/test evidence กลับมา และ Owner/Admin review ก่อน **Apply patch** เข้าสู่ source จริงเสมอ.

---

## ประสบการณ์ใช้งานเป้าหมาย

### A. Local Source Onboarding (zero project config)

1. Owner/Admin เปิด **Sources → Add local Windows source**
2. กรอก path เช่น `C:\work\legacy-crm`
3. Kanbo ตรวจสอบ path แบบ read-only และลงทะเบียน source
4. กด **Scan** เพื่อสร้าง inventory/fingerprint
5. เลือก project Kanbo ปลายทางในหน้าสร้าง plan ทุกครั้ง
   - เลือก project เดิม; หรือ
   - เลือก “เสนอสร้าง project ใหม่” ซึ่งยังต้อง Owner/Admin อนุมัติ
6. สร้าง **draft work plan**: backlog, dependency, priority, assignee/AI worker role ที่แนะนำ
7. Owner/Admin ตรวจและกด **Approve plan** เพื่อสร้าง Kanbo tasks แบบ atomic

ไม่มี `.env` สำหรับ source path, ไม่มี GitHub/Drive credential และไม่ต้องประกาศ build/test command ตั้งแต่ต้น

### B. Prepare an execution batch

หลังมี tasks แล้ว Owner/Admin เลือกงานที่อนุญาตให้ AI ทำได้ และกด **Create reviewed batch**. หน้าจอแสดง immutable manifest ก่อนยืนยัน:

- task IDs และ source scan/fingerprint ที่อ้างอิง
- agent role ต่อ task: `implementer`, `tester`, `reviewer`
- command ที่ตรวจพบและจะอนุญาตให้รัน (ถ้ามี)
- time, CPU, memory, disk, token และจำนวน patch limits
- egress policy: `none`
- data/privacy summary สำหรับเนื้อหาที่อาจส่งให้โมเดล
- ลำดับ dependency และ maximum parallel workers

เมื่อกด **Approve batch**, scheduler เริ่มได้เฉพาะ task ที่อยู่ใน immutable batch นี้เท่านั้น. AI สร้าง task ใหม่, เปลี่ยน assignee นอก batch, เพิ่ม command, เพิ่ม network access หรือขยาย budget เองไม่ได้

### C. AI work loop

สำหรับแต่ละ task ที่ dependency พร้อม:

1. Host service ทำ source snapshot read-only จาก fingerprint ที่อนุมัติ
2. สร้าง disposable task workspace เช่น
   `C:\Users\<user>\.kanbo\workspaces\<source-id>\<batch-id>\<task-id>`
3. เริ่ม Docker/WSL2 worker ด้วย input ที่ fix แล้ว
4. Worker วิเคราะห์/แก้เฉพาะ workspace copy และใช้ tools ที่อนุญาต
5. หาก batch อนุญาต Worker รันเฉพาะ command argv ที่ Owner/Admin review แล้ว
6. Worker ส่ง unified patch, changed-file manifest, test result, resource usage และ summary กลับ Kanbo
7. Kanbo แสดง **Patch ready for review**; canonical source ยังไม่ถูกแตะ
8. Owner/Admin review diff และเลือก:
   - **Apply patch** — local host agent apply แบบ atomic หลังตรวจ fingerprint อีกครั้ง
   - **Reject patch** — ลบ workspace/patch หรือเก็บ audit ตาม retention policy
   - **Request revision** — สร้าง task/batch ใหม่ที่ต้องอนุมัติอีกครั้ง

เมื่อ patch ถูก apply แล้ว Kanbo rescan source และทำให้ plan/patch อื่นที่ stale ต้อง review ใหม่

---

## Built-in AI team (ไม่ต้องตั้งค่า agent ทีละตัว)

v1.5 สร้าง virtual roles เป็น default ภายใน workspace แทนการบังคับให้ Owner ตั้ง agent profile:

| Role | สิทธิ์ใน source workspace | หน้าที่ |
|---|---|---|
| `local_scanner` | read-only, ไม่มี model/tool execution | สร้าง manifest, fingerprint, tech detection, TODO inventory |
| `planner` | read-only, จำกัด context | สร้าง draft work plan และ dependency |
| `implementer` | write เฉพาะ disposable task workspace | แก้โค้ดตาม approved task และผลิต patch |
| `tester` | execute เฉพาะ approved argv ใน sandbox | รันทดสอบ, ไม่แก้ canonical source |
| `reviewer` | read-only patch/test report | ตรวจ scope, policy และสรุปความเสี่ยง |

Kanbo สามารถ assign task ให้ virtual role อัตโนมัติภายใน batch ที่ Owner/Admin อนุมัติแล้ว. งานที่ต้องอาศัย business decision, credential, payment, production access หรือความมั่นใจต่ำ จะไม่ถูกส่งให้ worker และถูกทำเครื่องหมาย `needs_human_decision`.

หากมีสมาชิกมนุษย์ใน Kanbo ระบบยังสามารถเสนอ assignee ตาม load/skill ได้ แต่ต้องแสดงใน draft และผ่าน Owner/Admin review ก่อนสร้าง assignment เช่นเดิม.

---

## Windows source safety

### สิ่งที่รับได้ใน v1.5

- local fixed-drive path เช่น `C:\work\my-project`
- โฟลเดอร์ที่ process ของ Kanbo อ่านได้จริง
- source ที่มีหรือไม่มี Git ได้

### สิ่งที่ต้องปฏิเสธ/พักไว้ก่อน

- UNC paths เช่น `\\server\share\...`, mapped/network drives และ cloud-synced virtual locations
- `\\?\` device paths, Windows system folders, drive root, user home root ทั้งก้อน
- junction, symlink และ reparse point ที่หลบออกนอก source root
- encrypted/locked path ที่ canonicalize ไม่ได้
- source ที่เกิน file/byte/depth/time limits ของ scanner

Implementation ต้องใช้ Windows-native canonical path (`realpath.native`), case-insensitive containment check, `lstat` ตรวจ reparse point และไม่เดินตาม symbolic link. Server เก็บ canonical path ฝั่ง server-only และไม่ส่ง raw path ให้ member ที่ไม่มีสิทธิ์.

---

## Docker Desktop + WSL2 worker contract

### Host prerequisites (หนึ่งครั้งต่อเครื่อง)

- Windows 10/11 ที่รองรับ WSL2
- Docker Desktop ใช้ WSL2 backend และ Docker Engine ทำงานได้
- Kanbo local server รันบนเครื่องเดียวกับ source
- ผู้ใช้ Windows ที่รัน Kanbo มีสิทธิ์อ่าน source และสร้าง workspace ใต้ `%USERPROFILE%\.kanbo\workspaces`

Kanbo มีหน้า **Local worker health check** เพื่อตรวจ Docker/WSL2/image version/disk space. หากไม่ผ่านจะแสดงขั้นตอนติดตั้ง แต่ไม่ execute installer หรือเปลี่ยน system setting เอง.

### Container hardening

ทุก task worker ต้องใช้ image ที่ pin digest และมี contract fix ไม่รับ arbitrary image/entrypoint จาก task/model:

- Docker network `none`; ไม่ส่ง Docker socket เข้า container
- `--read-only` root filesystem และ dropped Linux capabilities
- mount เฉพาะ disposable task workspace ที่เขียนได้; **ห้าม mount canonical source path แบบ write**
- tmpfs bounded สำหรับ `/tmp`; CPU/memory/pids/disk/time limits
- fixed non-root UID/GID; no privileged container; no host PID/IPC/user namespace sharing
- command เป็น validated argv allowlist เท่านั้น, ไม่ใช้ `sh -lc`, PowerShell หรือ command string ที่มาจาก model
- output/event size caps, token budget, cancellation lease และ kill switch
- ห้าม network install/download package ใน v1.5

หาก Docker cannot satisfy any one of these conditions local code execution ต้องถูกปิด ไม่อนุญาตให้ fallback ไป run command บน Windows host

### Dependency rule

เพราะ worker ไม่มี network, Kanbo จะไม่สั่ง `npm install`, `pip install`, `go get`, `cargo fetch` หรือ command ที่ดึง dependency เอง. Test execution ทำได้เฉพาะเมื่อ source snapshot มี environment ที่ reproducible และ command ถูก Owner/Admin allow แล้ว. หาก dependency ไม่พร้อม planner สร้าง task `Prepare offline test environment` สำหรับมนุษย์ แทนการเดาคำสั่งหรือเปิด egress.

---

## Source write contract

1. Canonical source ถูกใช้เพื่อ scan/snapshot/apply patch เท่านั้น
2. Worker ไม่เห็น canonical path และไม่สามารถ write ลง path นั้นได้
3. Worker return patch ต้องผ่าน limits: file allowlist, file count, bytes, no binary/secret path, no symlink/reparse point
4. Owner/Admin review patch ทุกครั้งก่อน apply
5. Host agent re-check current fingerprint ก่อน apply; หาก source เปลี่ยน, patch กลายเป็น stale และต้อง rebase/review ใหม่
6. Apply ใช้ fixed patch engine/API พร้อม backup/rollback journal; ห้าม model ส่ง shell command ไป execute บน host
7. ทุก stage รวมถึง snapshot, worker start/finish, patch result, approve/reject/apply ถูก audit log

สำหรับ source Git ใน local folder, v1.5 ยังไม่ push/commit/branch อัตโนมัติ. สามารถสร้าง diff/patch เท่านั้น. GitHub/PR/merge ยังอยู่นอกขอบเขต.

---

## What “automatic” means here

| การทำงาน | อัตโนมัติได้หลัง Owner/Admin batch approval | ต้อง Owner/Admin action เสมอ |
|---|---:|---:|
| scan ที่ owner สั่ง | ใช่ | เริ่ม scan ใหม่ |
| สร้าง draft plan / suggested assignments | ใช่ | approve plan ก่อนสร้าง Kanbo tasks |
| เลือก next ready AI task ใน batch | ใช่ | approve batch ก่อน scheduler เริ่ม |
| เรียก model / แก้ workspace copy | ใช่ ภายใน budget และ policy | เพิ่ม scope/command/network/budget ไม่ได้ |
| run approved test argv | ใช่ ภายใน sandbox | เพิ่ม command ใหม่ต้อง batch ใหม่ |
| apply patch ลง source จริง | ไม่ได้ | review + Apply patch ทุกครั้ง |
| สร้าง task/assignment ใหม่ | ไม่ได้ | review/approve plan ใหม่ |
| Git commit/push/PR/merge | ไม่ได้ | นอก scope ทั้งหมด |

ดังนั้นระบบตอบโจทย์ “Kanbo แบ่งงานและให้ทีม AI เริ่มงานต่อได้” หลัง approval ครั้งเดียวต่อ batch แต่ไม่เปลี่ยน source จริงหรือขยายอำนาจของตัวเองโดยไม่มีมนุษย์ review.

---

## Privacy and model access

- Static scan ทำในเครื่องก่อนและ redaction `.env`, key, token, credential, database/large binary paths
- หากใช้ ChatGPT planner/worker ต้องมี ChatGPT OAuth connection ที่พร้อมใช้งาน และ Owner/Admin ยอมรับ privacy summary ของ batch
- ส่งเท่าที่จำเป็น: task brief, allowed file excerpts/diffs และ test evidence ที่ผ่าน redaction; ไม่ส่ง source ทั้งโฟลเดอร์โดยปริยาย
- หาก OAuth ยังไม่พร้อม local scan/planning heuristic ทำงานได้ แต่ AI code workers ต้องไม่เริ่ม
- ไม่มี Google Drive/GitHub credentials ถูกใช้ใน flow นี้

---

## องค์ประกอบที่จะเพิ่มใน Kanbo

### UI

- **Local Sources** — register, scan, source health, scan history/diff
- **Scan → destination selection** — เลือก project ทุกครั้งก่อน create plan
- **Work Plan Review** — task/dependency/assignee draft พร้อม confidence/risk
- **Reviewed Batches** — task set, policy, budget, worker queue, stop button
- **Patch Review** — diff, test output, policy findings, Apply/Reject
- **Local Worker Health** — Docker/WSL2 readiness โดยไม่แก้ host เอง

### Server/local host modules

- `local-source-registry` — Windows path validation, path ownership, audit
- `local-source-scanner` — bounded read-only manifest/fingerprint
- `local-source-planner` — draft-only tasks/assignment suggestions
- `local-batch-policy` — immutable approval manifest, limits, kill switch
- `windows-local-worker` — fixed Docker Engine adapter, no raw shell fallback
- `patch-review` / `patch-apply` — validate, stale check, atomic journaled apply

### Persistence (ข้อเสนอ)

- `local_sources`, `local_source_scans`, `local_source_plans`, `local_source_plan_applications`
- `local_execution_batches`, `local_execution_batch_tasks`, `local_worker_attempts`
- `local_patch_artifacts`, `local_patch_applications`
- `member_work_preferences` (optional; no data means leave human assignee blank)

ทุก approved mutation ใช้ role re-check, idempotency record, compare-and-swap/lease และ immutable audit history เช่นเดียวกับ approval flow ที่มีอยู่

---

## ลำดับการสร้างที่แนะนำ

### Milestone 1 — Windows local intake (ไม่มี execution)

- local-only runtime gate
- register `C:\...`, path/reparse protection, bounded scanner
- scan report, destination picker every scan, draft plan
- Owner/Admin atomic plan approval → tasks/assignments
- scan diff, E2E and security tests

**ผลลัพธ์:** ใช้งานจริงเพื่อย้ายงานเก่าเข้าบอร์ด Kanbo ได้ แม้ Docker/ChatGPT ยังไม่พร้อม

### Milestone 2 — Worker health + reviewed batch

- Docker Desktop/WSL2 detection only
- batch model, policy limits, stop/kill switch, audit
- no execution until sandbox hardening contract passes

**ผลลัพธ์:** กำหนดงานที่ AI ทำได้อย่างตรวจสอบได้ แต่ยังไม่ mount/execute source

### Milestone 3 — Disposable sandbox worker + patch review

- snapshot/copy, fixed container runner with network none
- model context redaction, approved argv test execution
- patch artifact, review, atomic apply/rollback
- browser E2E for cancellation, stale source, policy violation and patch rejection

**ผลลัพธ์:** AI workers ทำงานต่อใน source เก่าได้โดยไม่แก้ source จริงจน Owner/Admin review

### Milestone 4 — Optional offline/reproducible test setup

- explicit human-approved base images/dependency cache only
- no open network or automatic package installation
- source-specific policy remains reviewed and versioned

---

## Acceptance/security tests required

1. Windows path traversal, junction/symlink escape, UNC/device/system-path denial
2. Scanner cap/timeout/secret redaction and proof it executes no project command
3. Scan must choose project destination every new plan
4. Member, webhook and model callback cannot approve plan/batch/patch
5. Batch cannot mutate task set, command argv, budget or egress after approval
6. No Docker unavailable → no host command fallback
7. Container has no network, no Docker socket, no canonical source write mount, runs non-root
8. Worker can modify only disposable copy and returns a bounded patch
9. Source change before apply causes fail-closed stale patch result
10. Apply is Owner/Admin-only, atomic, idempotent and rollback/audit capable
11. Kill switch stops queued/running work and prevents future worker starts
12. No GitHub, Drive, PR, merge or remote source integration is enabled by this feature

---

## Explicit non-goals

- Unattended arbitrary shell execution on Windows
- Automatic writes to the original source folder
- Auto-merge or GitHub operations
- Automatic access to all paths on a Windows machine
- Opening an arbitrary source folder to remote Kanbo members
- Background scan/watch of disks without an Owner/Admin action
- Online source connectors

This design intentionally keeps the user’s local-first goal while preserving a human-reviewed boundary around source modification and code execution.
