# VM100 AI Development Office และ Windows MT5 — ขอบเขตการทำงาน V1

วันที่: 2026-11-28  
สถานะ: **เริ่มต้นแบบแผนสถาปัตยกรรม — ยังไม่ใช่ระบบที่ติดตั้งหรือเชื่อมต่อแล้ว**

## เป้าหมาย

แยก AI Development Office ออกจาก Trading Officers อย่างชัดเจน โดยใช้ VM100 เป็นศูนย์กลางจัดคิวและติดตามงาน Office ส่วน Windows เป็นเครื่องที่เป็นเจ้าของ MT5 session และการทำงานของ Trading Pro ตามสิทธิ์ที่อนุญาต ทั้งสองฝั่งพัฒนาและทำงานพร้อมกันได้ โดยไม่มีฐานข้อมูลหรือสิทธิ์สั่งงานเทรดร่วมกัน

เอกสารนี้เติมขอบเขตปฏิบัติการให้ Blueprint เดิม ไม่ได้ประกาศว่า worker, mTLS, Cloudflare, SSO หรือ VM100 runtime พร้อมใช้งานแล้ว สถานะที่ตรวจได้ในโค้ดต้องแยกจากเป้าหมายในเอกสารเสมอ

## ระบบและผู้รับผิดชอบ

| ระบบ/เครื่อง | หน้าที่หลัก | ข้อมูลและอำนาจที่ถือครอง | ห้ามทำ |
| --- | --- | --- | --- |
| VM100 AI Development Office | รับคำขอ, แตกงานและ dependency, จัดคิว, มอบหมายงาน Office, เก็บสถานะ/หลักฐาน, ควบคุม approval, สรุปผล | project/task/run IDs, task artifacts, audit, model budgets, scoped project credentials | ถือ broker password, เปิด MT5 order, เปลี่ยน SL/TP ของบัญชี, เปิด Auto/Live Trading |
| VM100 Office workers | งานเขียนโปรแกรม, ตรวจโค้ด, QA, เอกสาร, งาน office และงานวิดีโอ/คลิป ตามสิทธิ์และ sandbox | เฉพาะ worktree, input และ tools ที่ได้รับอนุญาตต่อ task | เข้าถึงทั้งเครื่อง/ทุก repo โดยปริยาย, อ่าน `.env`/secret, ส่งคำสั่งเทรด |
| Windows Trading Pro + MT5 | กราฟ/ราคาและ session ของ broker, Trading Officers, Signal/Risk/Execution, MANUAL/SEMI/AUTO ตาม policy | broker identity, balance/equity, positions, orders, trade history และ terminal | รับ code-execution task จาก VM100 ผ่าน trading API; ให้ agent ข้าม Risk Engine หรือ authorization |
| Windows Office worker (อนาคต ถ้าติดตั้งแยก) | อาจรับ task เขียนโค้ดใน worktree ที่กำหนด ผ่าน outbound worker client | short-lived Office identity และ path/tool scope แยกจาก MT5 | ใช้ MT5 process, broker credentials, trading DB หรือบัญชี Windows ที่มีสิทธิ์กว้างร่วมกัน |

Trading Officers เป็นส่วนช่วยวิเคราะห์/ตัดสินใจใน Trading Pro; เปิด/ปิดคำสั่งอัตโนมัติได้เฉพาะระบบ Windows ภายใต้โหมด Auto และ policy ของ Trading Pro. AI Development Office เป็นทีมพัฒนาซอฟต์แวร์/สื่อสร้างสรรค์ ไม่ใช่ Trading Officer และไม่จัดการออเดอร์

## ภาพการเชื่อมต่อเป้าหมาย

```mermaid
flowchart LR
    owner["ผู้ใช้ / ผู้ดูแล"] -->|"HTTPS + app auth"| office["VM100 Office API<br/>คิว · policy · audit · approvals"]
    office -->|"task metadata, scoped job"| workers["VM100 Office workers<br/>code · QA · docs · video"]
    workers -->|"patch/evidence ผ่าน hash"| office
    office -->|"ผลลัพธ์และคำขอ review"| review["มนุษย์ตรวจ / อนุมัติ"]
    review -->|"reviewed PR หรือ artifact"| repo["GitHub repository"]
    win["Windows Trading Pro"] -->|"broker session ภายในเครื่อง"| mt5["MT5 terminal / broker"]
    mt5 -->|"ราคาและ account state"| win
    office -.->|"ไม่มี order/MT5 credential channel"| win
```

Office workers ไม่เชื่อม Trading API หรือ MT5. ถ้าต้องมีสถานะข้ามระบบในอนาคต ให้ใช้ contract ใหม่ที่จำกัดเป็น health/version หรือข้อมูลสรุปที่ได้รับอนุญาตเท่านั้น; ห้ามส่ง credentials, raw account history หรือคำสั่งซื้อขายผ่าน event/task queue ของ Office. การอ่านข้อมูลตลาดเพื่อวิจัยต้องมี data contract แยก ระบุแหล่ง/เวลา/สิทธิ์ และไม่มี execution capability

## Task lifecycle และการควบคุม

คิวของ VM100 เป็น source of truth สำหรับงาน Office เท่านั้น:

`draft → planned → queued → assigned → running → review → testing → completed`

สถานะข้างเคียง: `waiting_approval`, `blocked`, `retrying`, `failed`, `cancelled`, `offline`. แต่ละงานมี project/task/run IDs, owner, dependency, allowed paths/tools, budget, timeout, retry cap, artifact hashes และ audit correlation ID. UI/Virtual Office แสดงสถานะจาก backend ไม่ให้ animation เป็นตัวกำหนดสถานะ

| ระดับงาน | ตัวอย่าง | การทำงานที่อนุญาต |
| --- | --- | --- |
| ต่ำ | อ่านเอกสาร, วิเคราะห์ gap, รัน lint/unit tests ใน sandbox ที่กำหนด | ดำเนินต่อได้ในขอบเขต task; เก็บ log/artifact ที่ redact แล้ว |
| ปานกลาง | แก้ source ใน branch/worktree, สร้าง patch/PR draft | ใช้ isolated worktree, review อิสระและ CI; ห้าม auto-merge |
| สูง/มีผลภายนอก | ลบข้อมูล, migration ทำลายข้อมูล, อ่าน/หมุน secret, network egress ใหม่, deploy/merge, เปลี่ยน service หรือ config จริง | หยุดที่ approval gate; ต้องมีผู้ใช้ยืนยันในหน้าต่างที่ระบุ action/target/evidence/rollback |
| Trading/บัญชี broker | เปิด/ปิด order, ปรับ position, เปิด Auto หรือ Live | อยู่นอกอำนาจ Office; ใช้เฉพาะ Trading Pro authorization, Risk Engine และ execution gates ของ Windows |

การกดยืนยันใน Office ไม่สามารถยกระดับ Windows/SSH/Cloudflare/ระบบเทรด หรือแทน approval ของ broker ได้

## สัญญาเชื่อมต่อและการแยกข้อมูล

1. Windows worker (ถ้ามี) ต้องเริ่มการเชื่อมต่อออกไปยัง VM100 ผ่าน HTTPS; ใช้ short-lived service identity/mTLS หลัง provision และ acceptance. ห้ามเปิด remote shell, inbound command listener หรือ mount disk Windows บน VM100.
2. Office API ตรวจ project/task scope ซ้ำตอน claim, heartbeat, artifact upload และ completion. ใช้ lease/fencing/idempotency เพื่อป้องกัน worker เก่าหรือ duplicate task ทำ side effect.
3. Windows Trading Pro ยังคงเป็นผู้เดียวที่เชื่อม MT5 และตัดสินใจ order. Market publisher เป็นช่องทาง data-only แยกจาก Office task dispatch.
4. ฐานข้อมูล Office, Trading Pro และ simulator แยกกัน; ห้าม network-share SQLite หรือคัดลอกข้อมูลบัญชี MT5 ลง Office. ทุก broker row ต้องผูก account identity และผู้ใช้ใน trading domain.
5. GitHub เป็นที่เก็บ source/PR; VM100 ดึงเฉพาะ commit ที่ pin/ผ่าน review สำหรับ staging. ห้ามให้ staging เขียนทับ branch หลักโดยตรง.
6. `agent.youridea168.com` เป็น hostname เป้าหมายของ Office API เท่านั้น จนกว่าจะยืนยัน DNS, Cloudflare Tunnel, Access, TLS, loopback origin และ app RBAC. ห้าม route dev port, debug/metrics ที่ไม่ป้องกัน หรือ MT5 command bridge ออกสาธารณะ.
7. ทุกการเชื่อมต่อข้ามเครื่องต้องมี versioned API/schema, request ID, expiry, replay protection, rate/size limits, redaction และ explicit stale/offline status.

API backlog ใช้ `POST/GET /api/v1/projects/{project_id}/office-tasks`, cancel และ worker-only claim/heartbeat/release/complete/expire endpoints. A worker holding the current lease can upload immutable patch/evidence/rollback text up to 64 KiB with SHA-256 and fencing generation. The task manifest references the artifact in the existing content-addressed store (migration `20261130_17`); authorized project readers can download it after digest/size validation, and audit records metadata only. These artifacts support review and do not authorize patch execution. ผู้ส่งต้องเป็น project owner/developer, key ซ้ำกับเนื้อหาเดิมได้ task เดิม, key เดิมแต่ payload เปลี่ยนจะถูกปฏิเสธ; สมาชิกโปรเจกต์อ่าน backlog ได้. Expiry จำกัดไม่เกิน 7 วันและ dependencies ทำให้งานอยู่ `blocked`. Worker claim มี fencing generation และ `limits.max_attempts`; งานหมดอายุถูกกวาดครั้งละไม่เกิน 100 ผ่าน worker-authenticated endpoint. หากตั้ง `human_review_required=true`, worker report จะพักที่ `review`; ผู้ส่งต้องสร้าง approval ที่ระบุ `office_task_id` ของ task เดียวกัน และ task จะเป็น `completed`/ปลด dependency หลัง independent reviewer ตัดสิน `accepted` เท่านั้น. `changes_requested` ไม่ปลดคิวและเจ้าของยกเลิก task ได้; รอบแก้ไขใช้ task/approval ใหม่. Review ตรวจ metadata และ digest แต่ไม่ได้ตรวจเนื้อหา artifact โดยอัตโนมัติหรือยืนยันว่าโค้ดทำงาน. Migration `20261129_16` เพิ่มสถานะนี้. `scripts/office_task_expirer.py` เรียกได้หนึ่ง batch ต่อ invocation แต่ยังไม่มี cadence/service ที่ติดตั้ง. lifecycle audit event ใหม่ระบุ `details.event_version=1`; แถว audit เก่าไม่มี field นี้และต้องตีความเป็น legacy v0 โดยไม่ backfill. ตัว validator ปฏิเสธ path traversal และชื่อไฟล์/โฟลเดอร์ secret ที่รู้จักบางแบบ; นี่ยังไม่แทน canonical-path enforcement และ OS sandbox ที่ worker ต้องทำซ้ำก่อนอ่าน/เขียนจริง.

เพิ่ม identity credential สำหรับ worker แยกจาก human login: เฉพาะ project owner ออก token อายุ 60–86400 วินาทีได้, API แสดง token ครั้งเดียวพร้อม `Cache-Control: no-store`, DB เก็บเฉพาะ SHA256 hash, token ใช้ได้เฉพาะ project ใน path และ owner เพิกถอนได้. Worker ขอ lease ได้ครั้งละหนึ่ง task; heartbeat/release/complete ต้องมี fencing generation ปัจจุบัน; lease หมดอายุแล้ว reclaim ได้ด้วย generation ใหม่และมีเพดาน attempt; task completion เป็นรายงานจาก worker ไม่ใช่ QA approval หรือหลักฐานว่า execute สำเร็จ. Endpoint expire กวาดงานเกิน TTL เป็น batch และ fence lease เก่า. มี expirer CLI และ systemd service/timer templates สำหรับ proposed cadence หนึ่งนาที แต่ยังไม่ติดตั้ง/ตั้ง secret บน VM100. Approval มี independent reviewer outcome ใน migration `20261129_15`; optional task-to-approval review gate อยู่ใน migration `20261129_16`, แต่ยังไม่มี task executor, scheduler runtime acceptance, fairness ข้าม project, sandbox, mTLS, secret manager หรือ VM100 provisioning.

## ขอบเขตที่มีอยู่และที่ยังไม่มี

ปัจจุบัน AI Development Office มี tenant/project registry, OIDC/RBAC/audit foundations และ Office task backlog API สำหรับ submit/list/cancel/claim/lease/completion report/expiry sweep. Approval queue, bounded metadata review, immutable artifact store, task artifact API, artifact preview และ independent reviewer outcome อยู่ใน PR #156; PR #156 ยัง Draft และไม่ถือว่า merge หรือ production-ready.

ยังไม่มีหลักฐานว่า VM100 รัน Office stack, public domain/Cloudflare ใช้งานได้, service identity/mTLS ถูก provision, expiry endpoint ถูกเรียกด้วย scheduler, worker อ่าน/แก้ repository หรือรัน tests จริง, coding task ถูกมอบหมายข้ามเครื่อง, Windows Office worker ถูกติดตั้ง หรือมีการเชื่อม Office กับ Trading Pro. Approval queue เป็นคนละส่วนกับ task backlog นี้.

**Workstation connectivity observation — 2026-11-29:** `agent.youridea168.com` resolves to Cloudflare A records from this workstation. A direct SSH attempt to `danai@192.168.1.10:22` timed out; the SSH agent is not available in this process. No health request was sent to the public hostname and no VM100 configuration was changed. Use `scripts/vm100_connectivity_check.py` after the approved API origin is reachable; public DNS alone does not prove the Cloudflare tunnel or API is ready.

**Workstation connectivity recheck — 2026-11-30:** the DNS name still resolves to Cloudflare A/AAAA records, but direct SSH to `danai@192.168.1.10:22` timed out. The credential-free GET-only preflight returned `origin_unreachable` for both `http://192.168.1.10:8000` and the expected loopback forward `http://127.0.0.1:18181`. No request was sent to the public hostname and no VM100 configuration was changed. Connectivity from this execution environment remains NOT TESTED; the reported LAN and SSH tunnel are not reachable from this process.

**Operator-side SSH result — 2026-11-30:** the user reported `Test-NetConnection 192.168.1.10 -Port 22` succeeded from Windows, while `ssh -o BatchMode=yes danai@192.168.1.10` returned `Permission denied (publickey,password)`. This confirms TCP reachability from the operator's PowerShell, not an authenticated session. In the execution environment, the Windows `ssh-agent` service is stopped and no agent identity is available; BatchMode cannot unlock a key interactively. No VM commands were run from this environment.

The new `scripts/vm100_connectivity_check.py` is a credential-free GET-only preflight: it verifies `/health/live` and `/health/ready`, rejects redirects, ignores system proxies, verifies TLS and bounds response bodies to 8 KiB. Its ten contract tests pass. TCP handshakes from this workstation to VM100 ports 22, 8000 and 18181 all failed; VM100 internal API/SSH acceptance remains NOT TESTED.

## แผนเริ่มงานเป็นเฟส

| เฟส | งาน | ผลส่งมอบ / เกณฑ์จบ |
| --- | --- | --- |
| 0 — ขอบเขตและ audit | ยืนยัน responsibility matrix, threat boundary, inventory API/worker/VM docs ที่มี | เอกสารนี้และ gap/status ที่อ้างหลักฐาน; ไม่มี runtime เปลี่ยน |
| 1 — Task contract + bounded queue API | ตรวจ schema ใน API, ผูก project scope/RBAC, บันทึกคำขอ, รองรับ idempotent submit/list/cancel/claim/heartbeat/release/completion-report/expiry และ optional approval gate | Contract validation และ persistent project-scoped backlog พร้อม fencing, retry cap, audited dead-letter, bounded expiry และ review-gated dependency release; ยังไม่มี task executor หรือ event stream |
| 2 — Identity/connectivity | worker identity แยก human identity, provisioning/revocation/rotation, outbound HTTPS/mTLS และ auth tests | mock/integration acceptance; ยังไม่เปิด VM/public ingress ก่อน security review |
| 3 — Worker sandbox | read-only inspect ก่อน; จากนั้น patch proposal ใน per-run worktree, fixed test profiles, tool/path allowlist, budget, cancellation, audit, artifact verification | Contract/acceptance design อยู่ใน `docs/ISOLATED_LINUX_WORKER_P3.md`; ยังไม่มี executor. ต้องผ่าน Linux isolation tests และ VM100 target acceptance ก่อน source task ใดทำงานได้; ไม่มี arbitrary host shell หรือ access secret |
| 4 — Human review/QA | แสดง patch/evidence/rollback, require complete artifacts, independent reviewer, CI evidence และ PR draft | reviewer outcome และ optional task-to-approval gate อยู่ใน PR #156; Python/PostgreSQL และ Dashboard CI ผ่านบน head `8b0bb08`; target PostgreSQL acceptance ยังต้องยืนยัน; ห้าม auto-merge/deploy |
| 5 — Creative Office | job profiles สำหรับเอกสาร/ภาพ/วิดีโอ, media storage/retention, license/provenance และ resource budget | pipeline แยก permission/type/data retention จาก coding worker |
| 6 — Dashboard/parallel operations | task board และ office view ใช้สถานะเดียว; concurrency/resource locks, cross-project scheduler fairness, expiry runner และ stop | systemd templates มี static contract tests; ต้องทดสอบ/ติดตั้ง staging, secret injection, timer behavior และ parallel/reconnect/replay บน VM100 ก่อนรับรอง; งานชนกันไม่เขียน worktree เดียวกัน |
| 7 — VM100 staging | backup/restore, OIDC, secrets, observability, Cloudflare Access/TLS, smoke/security/load/rollback | operator evidence ระบุ commit/config/commands; owner review ก่อน deploy |
| 8 — Windows boundary validation | พิสูจน์ Office worker (ถ้าต้องการ) แยก OS identity/path/process จาก MT5; contract ปฏิเสธ broker/order capability | negative tests ยืนยันไม่มี read/write ไปยัง trading state; MT5 Demo acceptance แยกต่างหาก |

ทำตาม dependency และ acceptance ทีละเฟส. งาน CI/security, PostgreSQL concurrency, backup/restore และ target VM ที่ยังไม่มีหลักฐานต้องคงเป็น `NOT TESTED` หรือ `BLOCKED`; ห้ามนับผ่านจาก SQLite/mock อย่างเดียว

## Rollback และข้อห้าม

- งานนี้เป็นเอกสารออกแบบบน branch แยก; ไม่แก้ Trading Pro source, VM100 service, DNS, Cloudflare, database หรือ MT5.
- หาก worker prototype ทำให้เกิด task ที่คลุมเครือ ให้หยุด worker, รักษา audit/artifacts, ตรวจ lease และอย่า retry side effect ที่ไม่ทราบผล.
- ไม่ merge/deploy/เปิด Live Auto จากเอกสารนี้. การอนุมัติแก้ source/deploy/บัญชีเป็นคนละ gate.

