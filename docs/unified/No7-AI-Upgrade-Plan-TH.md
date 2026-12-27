# No7 AI Officer Studio — แผนอัปเกรดฉบับทบทวน v2

วันที่ทบทวน 27 ธันวาคม 2026 · สถานะ PROPOSED · ขอบเขตรอบนี้: เอกสาร ไม่ใช่ runtime acceptance

ใช้ประกอบ [แผนหลัก](01-MASTER-PLAN.md) และ [คำสั่ง VS Code](No7-AI-VSCode-Upgrade-Prompt-TH.md) ไม่สร้างแผนหลัก task engine หรือ registry คู่ขนาน เอกสาร v2 แทนเนื้อหาข้อเสนอ v1 ในสองไฟล์นี้เท่านั้น ประวัติอยู่ใน Git ไม่เปลี่ยนผลตรวจและสถานะของ backlog เดิมโดยปริยาย

## 1. ขอบเขตและหลักฐานที่ใช้

อ่านข้อเสนอ v1 ทั้งสองไฟล์จาก PR #158 ที่ head `fd084664e07e7532bd7ad4c64d5e1dd1827f4d86` เทียบ main ที่ PR อ้าง `d2dd490dbf0137b5fea1ad3eb63549a02b5dd857` พร้อม AGENTS, README, canonical plan, audit, architecture, authority decision, worker proposal, integration seams, acceptance matrix, tracker/resume, backlog, roadmap 29 งาน และ source/manifests/CI ที่ระบุท้ายเอกสาร เป็น scoped read ไม่ใช่ source audit ทั้ง repository หรือการเข้า VM100

วิดีโอแนบเดิมมี 6 ไฟล์ รวมประมาณ 7 นาที 27 วินาที การวิเคราะห์รอบก่อนใช้ภาพตัวอย่างกระจายตลอดคลิปและข้อความบนจอ ไม่ได้ฟังเสียงหรือถอดทุกคำ รอบ v2 ใช้ข้อค้นพบนั้นประกอบ ไม่อ้างว่าดูหรือฟังคลิปใหม่ทั้งชุด

| ไฟล์ | ช่วงภาพอ้างอิงโดยประมาณ | แนวคิดที่คงไว้ | การปรับใช้ |
| --- | --- | --- | --- |
| 1000035622.mp4 | 10–25, 33–50, 66–75 วินาที | สั่งงาน→ค้นความจำ→วางแผน→ลงมือ→ตรวจ→อนุมัติ | controller บังคับ policy และ tests; agent เห็นพ้องไม่ใช่ผลทดสอบ |
| 1000035623.mp4 | 16–25, 33–58, 64–91 วินาที | hook/MCP, queue, ย่อ, PostgreSQL/vector, ข้ามเครื่อง | memory API ที่มี scope/provenance; reuse queue เดิม; client ต้องมี adapter ที่ทดสอบ |
| 1000035625.mp4 | 25–42, 48–61 วินาที | SSH key และทดสอบ session ใหม่ | ใช้ Remote SSH ที่มีอยู่ ตรวจ effective config/recovery ก่อนเปลี่ยน ไม่ทับ key |
| 1000035626.mp4 | 8–33, 41–50 วินาที | แยกบริการ packaging และตรวจ published port | เป้าหมายยัง native Ubuntu; Docker ไม่ใช่ requirement และ UFW deny อย่างเดียวไม่พิสูจน์ว่า port ปิด |
| 1000035627.mp4 | 16–33, 41–50 วินาที | restic/backup และลอง restore | consistency ของ DB/artifacts, restore ปลายทางใหม่ และทดสอบแอปที่กู้ |
| 1000035628.mp4 | 8–25, 33–50 วินาที | private connection ผ่าน Tailscale | จัดสิทธิ์รายเครื่อง/บริการ, HTTPS และ revoke; ไม่ปิด key expiry ทุกเครื่องอัตโนมัติ |

ตัวเลขข้อความ/บันทึก ความเร็วและผลสาธิตในคลิปไม่ใช่ benchmark ของ No7 และไม่รับรองความสามารถของ Claude-mem, client หรือ provider รุ่นที่ติดตั้งจริง

## 2. ผลทบทวน: คงไว้ ปรับ ตัด และเพิ่ม

| ประเด็น v1/คำตอบก่อนหน้า | การแก้ใน v2 | เหตุผล |
| --- | --- | --- |
| No7 core + Kanbo + Lamplark, native VM100, ไม่มี fake live | คงไว้ | ตรงเป้าหมายเดิม |
| ใช้ U01–U30 ใกล้กับ U1–U17 เดิม | เปลี่ยนเป็น UPG-01 ถึง UPG-30; เก็บเลข alias เดิม | ป้องกันนับงาน metadata เดิมเป็น runtime ใหม่ |
| 30 งานถูกตีความเป็นงานเพิ่มทั้งหมด | เปลี่ยนเป็น 30 work packages ที่ต้อง map/deduplicate | ไม่บวกกับ 24 งานค้างของ roadmap เดิม |
| “อีก 15 งาน/3 รอบถึงทดสอบได้” | ตัดการรับประกัน ใช้ milestones และ acceptance gates | task ใหญ่เล็กไม่เท่ากัน หลายรายการมีของเดิมและยังไม่ผ่าน target |
| รอบ 1→6 และ router อยู่หลัง pilot | ใช้ dependency ราย task; basic provider/data policy มาก่อน pilot | ไม่ให้เริ่มส่ง cloud ก่อนมี policy หรือรอ 3D ก่อนทดสอบ |
| tool retry 2 ครั้ง | ตัด default นี้; pilot execution retry = 0 จนมี policy อนุมัติ | ไม่ขยายเพดาน U5/U8 เดิมหรือรัน side effects ซ้ำ |
| ปฏิเสธเพียงผลจาก worker ที่ lease หมด | เพิ่ม fencing ทุก protected side effect หรือ isolated attempt ที่ promote ไม่ได้ | lease หมดไม่พิสูจน์ว่า process หยุด |
| audit เก่าระบุสิทธิ์ templates ค้าง | อ้างสิทธิ์ที่ AGENTS/tracker ยืนยันล่าสุด พร้อมข้อจำกัด redistribution | ไม่ถามอนุญาตเดิมซ้ำ ไม่เผยแพร่ source/assets |
| PostgreSQL/Redis/Valkey/vector เป็นชุดติดตั้งใหม่ | reuse ก่อน; pgvector และ queue ใหม่ต้องมีหลักฐานจำเป็น | ลด RAM ความซับซ้อน และ dependency เพิ่ม |
| shared session และ auth client ไม่ชัด | เพิ่ม identity mapping, role, CSRF/origin, token expiry/revocation | VPN/Tunnel และ gateway ไม่ใช่ login ของแอป |
| ข้ามเครื่องแต่ offline side effects ไม่ชัด | เพิ่ม claim/fence, bounded spool, conflict policy และ verified stop | ป้องกัน retry หลัง network split และงานทับกัน |
| เอกสารระบุว่ายังไม่ push ทั้งที่มี PR แล้ว | แยกประวัติ v1, การส่งเอกสาร GitHub และ runtime tests | ไม่ใช้สถานะเอกสารแทน deployment |
| instruction ให้เพิ่ม contracts ต่อเนื่องขณะ blocked | ให้ทำเฉพาะ gap ที่มีผลต่อ milestone และไม่ซ้ำ | ไม่สร้าง blocked-only validators เพิ่มเพื่อแทนงานที่ใช้จริง |
| URL/browser/Windows ไม่ระบุขอบเขต | เพิ่ม private forwarding, loopback และตรวจจากเครื่องผู้ใช้ | localhost ของ VM ไม่ใช่ localhost ของ Windows |
| monitoring/installer/skills ยังไม่เป็นงานชัด | รวมใน UPG-21/27/29/30 พร้อมเกณฑ์ก่อน release | ครบเป้าหมายการใช้งานและนำไปติดตั้งเครื่องอื่น |

## 3. สิ่งที่มีจริง สิ่งที่ยังขาด และลำดับอำนาจเอกสาร

ลำดับใช้งาน: คำสั่งผู้ใช้ที่เกี่ยวข้องและ authorization ที่บันทึก → AGENTS ที่ครอบคลุมไฟล์ → canonical plan/accepted decisions → task registry/evidence → ข้อเสนอ v2 นี้ → historical notes หากขัดกันให้บันทึกข้อขัดแย้งและแก้เฉพาะจุด ไม่แปลงข้อเสนอเป็น accepted decision เอง

| พื้นที่ | หลักฐานที่อ่าน | สถานะที่อนุมานได้ในรอบนี้ |
| --- | --- | --- |
| Core | main.py มี project/control/advisory routes และรายงาน agent_execution disabled | foundation มี source; ยังไม่ใช่ worker runtime |
| Local AI | local_advisory.py ตรวจ scope/opt-in/audit, local_ollama_adapter.py ปัก qwen3.5:4b และ loopback | advice เท่านั้น; ไม่เปลี่ยนเป็น 9B หรือ execution อัตโนมัติ; lock ยังระดับ process |
| UI | React/Vite dashboard; manifest ใช้ dev/preview bind 0.0.0.0 | ต้อง override bind เป็น loopback ก่อน staging/forward ไม่แก้ไฟล์สคริปต์เงียบ ๆ |
| Toolchain | pyproject ต้องการ Python >=3.11; CI ใช้ Python 3.11 และ Node 22 | revalidate target; ไม่บังคับ Python 3.13 จาก Windows ส่วนตัว |
| CI | workflow กำหนด Postgres 16/Redis, backend suite, smoke, dashboard tests/build | มี workflow source ไม่ได้แปลว่ารอบนี้รันผ่าน |
| Kanbo | seam inventory พบ own session, projects/tasks writes | ต้อง map identity และ single writer; ห้าม redirect/delete storage ก่อนตัดสินใจ |
| Lamplark | world/runtime เป็น scripted simulation, browser storage, autoplay; basePath ยังไม่พิสูจน์ | คง demo label; ไม่ใช้เป็น worker telemetry |
| Host | audit 24 ธ.ค. พบ ai-server, Ollama/Redis/cloudflared และ listener 6380 ไม่รู้ owner | ไม่พิสูจน์ VM100/ingress ปัจจุบัน; 6380 อาจชน staging scaffold ต้องตรวจใหม่ |
| Target gates | integration matrix/worker proposal | browser/IdP/DB concurrency/worker/restore target ยังไม่มีผลยืนยันจากรอบนี้ |

สิทธิ์ templates: เจ้าของยืนยัน resource/07-kanbo และ resource/134-lamplark เป็น canonical อนุญาต inspect/modify/build/project deployment แล้ว; ไม่อนุญาต redistribution ต้องรักษา license obligations และ actual target deployment gates ห้ามรัน worker scripts ตาม AGENTS ปัจจุบันจนมีคำสั่งที่ครอบคลุมแก้ข้อจำกัดนั้น การปรับเอกสารนี้ไม่อนุญาตเริ่มบริการ ติดตั้ง privileged dependencies หรือ migrate ฐานจริง

Task authority: เป้าหมายยัง No7 core ตาม canonical plan แต่ gateway contract เดิมให้ Kanbo own command/project/approval และแยก /api ของ Kanbo จาก /api/v1 ของ No7 ต้องใช้ authority decision เดิมเพื่อเลือก field ownership, ID mapping, compatibility และ cutover ก่อนเขียนร่วม ไม่ใช้ PR นี้เปลี่ยนเส้นทางหรืออ้างว่า conflict ถูกปิดแล้ว

## 4. ข้อกำหนดจากผู้ใช้และเกณฑ์ตรวจรับ

| Requirement | สิ่งที่ต้องเกิดจริง | Work packages / milestone |
| --- | --- | --- |
| REQ-01 คุยต่อเนื่องข้ามแชท/เครื่อง | handoff มี revision, blocker, next action; resume ไม่ทำซ้ำหรือผิด project | UPG-16 ถึง UPG-20 / M2 |
| REQ-02 หลาย agent หลายค่าย | implementer/reviewer ส่งงานตาม thread เดียวผ่าน controller ด้วยสิทธิ์ต่างกัน | UPG-13/14/21/23 / M1→M2 |
| REQ-03 เร็วและประหยัด | เทียบ quality/latency/cost บน workload เดียวกัน จำกัด concurrency/context | UPG-05/21/27 |
| REQ-04 แม่นและตรวจได้ | actual tests/review ผูก exact revision; ขัดแย้งแล้วหยุดเป็นประเด็น | UPG-12/14/15/28 |
| REQ-05 ไม่ทำงานเดิมพัง | baseline, single writer, feature flags, isolated staging, tested recovery | UPG-01 ถึง UPG-12 และ UPG-29 |
| REQ-06 รื้อเฉพาะจำเป็น | impact/alternatives/compatibility/data mapping ก่อนเปลี่ยน component | UPG-02/05/08/24/25 |
| REQ-07 browser จริงและ URL | action/assertion จาก VS Code หรือ Windows พร้อม URL ที่เข้าถึงได้จริง | UPG-04/10/15/24/25/26 |
| REQ-08 รายงานทุกงานและทำต่อ | task/goal/result/tests/blocker/remaining/next; สูงสุด 5 งานต่อรอบตามสิทธิ์เดิม | companion prompt และข้อ 12 |
| REQ-09 ไม่บอกเสร็จหากไม่ทดสอบ | required NOT_RUN/BLOCKED ปิด gate ไม่ได้ | evidence rules ทุก milestone |
| REQ-10 อัปเดต GitHub และแผนเดียว | แก้สองไฟล์นี้พร้อมลิงก์ในแผนหลัก ใช้ PR เดิมเมื่อยังเปิด | UPG-02/30; ไม่ merge/deploy โดยปริยาย |
| REQ-11 ติดตั้งนำไปใช้เครื่องอื่น | versioned package/preflight/upgrade/rollback และ clean-machine test | UPG-29/30 หลัง runtime ผ่าน |

## 5. Milestones: เริ่มทดสอบเมื่อพร้อม ไม่รอทั้งระบบ

| Milestone | ขอบเขตทดสอบ | Gates ที่ต้องผ่าน | ยังไม่อ้างว่าได้ |
| --- | --- | --- | --- |
| M0 — smoke/หน้าเว็บพื้นฐาน | API health, existing dashboard แบบ read-only, fail-closed, private URL | UPG-01/03/04/10 เฉพาะ scope ที่อนุญาต และ dependencies ที่เกี่ยวข้อง | ไม่ใช่ agent หรือ shared login ทั้งสาม view |
| M1 — pilot agent วงจรแรก | login→create task→implement→review→test→refresh; cancel/failure paths ใน repo สังเคราะห์ | acceptance ที่เกี่ยวข้องของ UPG-01 ถึง UPG-15 | ไม่ใช่หลายค่ายครบ ความจำกลางครบ หรือ Kanbo/Lamplark รวมพร้อมใช้ |
| M2 — หลายค่ายและข้ามเครื่อง | สอง provider ที่ policy อนุญาต, memory/provenance, Windows↔Ubuntu handoff, bounded conversation | M1 + UPG-16 ถึง UPG-23 และ negative cases ของ UPG-28 ที่เกี่ยวข้อง | ไม่ใช่ public/production หรือการรับรอง security สมบูรณ์ |
| M3 — integrated/private canary | Kanbo + Lamplark ใช้ authority จริง, replay/reconnect, rollback | M2 + UPG-24/25/27/28/29 ที่เกี่ยวข้อง | ไม่เปิด public เพียงเพราะ LAN ผ่าน |
| M4 — release readiness | ingress ที่อนุมัติ, restore/rollback, performance, operator/installer acceptance | gates ทั้งหมดที่ใช้กับ release รวม UPG-26/30 และ owner decision | ไม่ deploy production จากคำอนุมัติเอกสาร |

M1 ใช้ operator dashboard เดิมแบบ private/loopback ชั่วคราวได้ ถ้า task panel ที่เพิ่มใช้ No7 authority เดียวและผ่าน auth/persistence ห้ามสร้าง task engine/UI framework ใหม่หรือเพิ่ม public route ที่สี่ ส่วน product shell Kanbo และ office อยู่ M3 ตามความพร้อม integration จริง

ความจำขั้นต่ำก่อน M2 ใช้ approved requirements + bounded handoff/checkpoint ที่ตรวจที่มาได้ ไม่ต้องรอ vector search ก่อน pilot เกณฑ์ M1 ต้องมี review จริง หากเป็น human review ให้ระบุ human review; หากเป็น session เดียวให้ระบุ self-review และห้ามอ้าง independent-agent/multi-provider acceptance ผู้ให้บริการต่างค่ายทดสอบที่ M2 เท่านั้นเมื่อ policy/credentials/งบพร้อม

จำนวน 15 รายการเป็นขอบเขต packages สำหรับ M1 ไม่ใช่ 15 งานใหม่ที่ต้องเขียน ไม่รับประกัน 3 sessions/วัน/เวลา เมื่อแยก implementation tasks และเทียบของเดิมแล้วจึงรายงานจำนวนคงเหลือที่ deduplicate จริง

## 6. สถาปัตยกรรมและ compatibility

```mermaid
flowchart TD
    C["VS Code / Windows / Web"] --> A["No7 identity and policy"]
    A --> O["Existing coordinator boundary"]
    O --> M["Scoped memory gateway"]
    O --> P["Permitted provider adapters"]
    O --> Q["Durable admission and dispatch"]
    M --> D["Existing approved data store"]
    Q --> W["Isolated worker attempts"]
    W --> E["Evidence and review gate"]
    E --> O
    O --> V["Authorized UI projections"]
```

กล่องเป็นหน้าที่เป้าหมาย ไม่ใช่การอ้างว่ามี coordinator ที่รันแล้วหรือคำสั่งเพิ่ม microservices ทุกกล่อง Reuse project registry/RBAC/audit/metadata และกำหนด translation/version boundary ก่อนใช้ U14/control events เป็น input ของ runtime ห้ามเปลี่ยน record blocked-only หรือ schema เดิมให้อนุญาต execution เงียบ ๆ

Native Ubuntu VM100 เป็น target; Windows เป็น VS Code/client/worker ที่จำเป็นตาม scope ไม่เป็น dependency ของ production UI ใช้ PostgreSQL runtime ตาม manifest ไม่ใช้ SQLite tests รับรอง concurrency ของ production ตรวจ Redis เดิมก่อนเลือก queue ไม่เพิ่ม Valkey ทั้งชุดเพราะคลิป และ pgvector เป็น optional experiment หลัง benchmark

คง namespace contract เดิมจนมี accepted change: /api/v1 เป็น No7, /api อื่นเป็น Kanbo, /office สำหรับ Lamplark, /ws ปฏิเสธจน implementation/auth/origin/evidence พร้อม การใช้ HTTP snapshot/replay หรือ bounded polling ที่อนุมัติช่วย pilot ได้ ไม่ต้องเปิด WebSocket ก่อนจำเป็น ต้องแสดง freshness และ label จริง

พิจารณารื้อเฉพาะขอบเขตที่มี failing acceptance/authority conflict: Kanbo writers, Lamplark simulation→real projection, process-local limiter→distributed control หรือ memory ที่ไม่มี provenance จัด impact, alternatives, files/data affected, compatibility, tests และ rollback ก่อนลงมือ ไม่เปลี่ยนชื่อทั้ง repo/toolchain/stack โดยไม่มีเหตุผลจากงาน

## 7. Memory และการสนทนาข้ามเครื่อง

แยก approved requirement, observed fact, accepted decision และ untrusted agent observation/summary; สรุป AI ไม่กลายเป็นคำสั่งผู้ใช้ เก็บ provenance กลับไปยัง source/revision ได้ และจัดการ superseded/conflicting facts โดยไม่เขียนทับประวัติที่ต้องเก็บ

Pipeline เป้าหมาย: permitted event→scope/size/sensitivity validation→durable event/outbox→async summary/index→scoped retrieval→bounded context พร้อม source/freshness ทุกขั้น fail ตาม policy; ห้ามให้ logging/summary failure ทำ event หาย การ queue retry ของ summary ไม่เท่ากับ worker execution retry

Metadata ที่ต้อง map กับ schema เดิม: tenant/project/task/run/session/device/agent/provider, source_ref/revision, observed/recorded time, trust/sensitivity, supersedes/expiry, content hash และ embedding model/version/dimension ไม่มีการเพิ่มทุก column อัตโนมัติ

- ค้นชื่อไฟล์/error/ID ด้วย exact/keyword และวัดไทย/อังกฤษก่อน semantic; ห้าม hardcode 1,024 dimensions จากคลิป Embeddings เปลี่ยนรุ่นต้อง reindex แยกและสลับกลับได้ ไม่เปรียบเทียบต่าง model spaces
- Cache ต้องรวม scope/permission version/revision/model และ invalidate เมื่อ revoke/ลบ/เปลี่ยน policy; authorization ต้องกรองใน query ไม่ดึงข้าม tenant มาให้ model กรองเอง
- เก็บเฉพาะเนื้อหาที่ policy อนุญาต ไม่ mirror .env, keys, terminal ทั้งหมด, customer data หรือ template source; redaction heuristic ไม่รับรองจับได้หมด Context budget รวม summary, source excerpts และ tool output
- Promotion จาก project ไป global ต้อง review และตัดข้อมูลเฉพาะโครงการ ก่อนส่ง cloud ตรวจ destination/data policy ใหม่ทุกครั้ง รวม embedding/reranking/summary calls ด้วย
- เริ่ม summary จาก budget ที่วัดได้ ไม่ตัดให้เท่ากันทุกประเภท; คงข้อจำกัด ค่าที่จำเป็น error และ next action ถ้าสรุปไม่แน่ใจคง source และ flag review
- Offline: ใช้ read-only cache เฉพาะ cached authorization ที่ยังไม่หมดอายุและ policy อนุญาต พร้อมแสดง age; ข้อมูลอ่อนไหวต้อง online revalidation การ revoke ขณะ offline บังคับทันทีบน cache ที่ปลายทางไม่ได้ จึงต้องจำกัดอายุ/ข้อมูลและทดสอบ residual risk; bounded protected spool; ไม่มอบ claim ใหม่หรือส่ง side effects ที่ต้องใช้ coordinator ห้าม sync คำสั่งเก่าหลัง expiry/revoke
- Handoff มี repository/base/output revision, task/attempt/fence, owner/worktree, allowed scope, changes/tests/evidence, blocker, next step; ฝั่งรับ revalidate ก่อน resume ไม่โอน secret หรือ browser session
- Deletion/retention ครอบคลุม summary/vector/cache/spool/artifacts ตาม class และ backup expiry; restore ต้อง replay tombstone/revocation ก่อนเปิดใช้งาน ไม่คืนความจำที่ถูกลบให้ค้นได้เงียบ ๆ Legal/operational retention ที่ยังไม่ตัดสินใจไม่อ้างว่าปิดแล้ว

## 8. Providers, agent collaboration และ skills

บทบาท Planner/Implementer/Reviewer/QA/Integrator แยกจากยี่ห้อและ principal ให้ reviewer read-only, worker ใช้ short-lived scoped credentials ไม่สืบ human admin เริ่ม local-first เลือก 4B/9B จาก benchmark โดยไม่แก้ adapter รุ่นเดิมเงียบ ๆ เริ่ม local inference 1 งานและ active implementation 1 งานเป็นเพดานทดลองที่ต้องตรวจ RAM/CPU จริง ไม่อ้าง audit เก่าว่าเครื่องรับโหลดปัจจุบันได้

Basic provider/data/tool policy ต้องพร้อมใน UPG-05/10 ก่อน UPG-13; UPG-21 ขยาย router ไม่ใช่ prerequisite ที่ไปอยู่หลัง pilot ตรวจ auth/capabilities/version/cancellation/usage ของแต่ละ adapter จริง Cline/Cursor/Codex CLI/Claude Code ไม่ใช่ API เดียวกัน และ subscription ไม่ใช่ API credit ห้ามย้าย session tokens ข้ามผลิตภัณฑ์

Cloud provider/embedding/fallback = ปิดจน policy ของ project ระบุข้อมูล/endpoint/งบที่อนุญาต; ปิด provider แล้วต้องไม่ถอยไปค่ายอื่นอัตโนมัติ Model output/repository/hook/MCP result เป็น untrusted data ไม่ยกระดับเป็นคำสั่งหรือ approval

Message envelope เพิ่ม message_id/task/run/attempt/parent/correlation, sender/recipient, goal, evidence_refs, policy_version, remaining budget, expiry, reply_limit และ idempotency ให้ controller route ทุกข้อความ ไม่ broadcast secrets หรือให้ agent สร้างสิทธิ์เอง ผลสรุปเป็น decision/finding/patch ไม่เก็บ private model reasoning

Pilot execution retry = 0 ตามข้อจำกัดเดิมจนมี accepted policy การทดสอบ transport read-only retry ต้องมี bounded timeout/backoff/jitter และไม่ซ่อน unknown outcomes คำสั่งเขียน/รัน tool ไม่ retry อัตโนมัติเพียงเพราะ timeout หัก cost/time/token รวมทุก child call ก่อน dispatch เมื่อ usage ไม่รายงานให้แสดง unknown/estimate ไม่ปลอม actual cost ปิด budget reservation อย่าง durable เพื่อไม่ให้สอง agent ใช้งบเกินร่วมกัน

Conversation มีเพดานรวมต่อ task ตาม policy และหยุดเมื่อไม่มีความคืบหน้า/ข้อขัดแย้ง/หมดงบ; role sessions ที่แยกกันไม่เท่ากับ independent security review Skills/MCP/tools ต้องมี version, capability allowlist, source review, compatibility, signed/verified origin ตามระบบที่เลือก และ disable/rollback หลังอัปเดต; ห้ามติดตั้ง hook หรือ execute package scripts จาก repo ที่ไม่น่าเชื่อถืออัตโนมัติ

## 9. Worker และขอบเขตความปลอดภัย

ใช้ worker proposal เดิมเป็นฐาน ไม่ขยาย U5/U8 Windows/Docker preparation เป็น Linux sandbox acceptance ตั้งแต่เอกสาร ต้องมี accepted host-specific sandbox และ explicit execution scope ก่อน invoke worker scripts; process separation/systemd user/worktree อย่างเดียวไม่พิสูจน์ isolation ของโค้ดไม่เชื่อถือ

Admission+audit+budget reservation ต้อง commit แบบ atomic หรือผ่าน outbox ที่ตรวจได้ Claim/lease/fencing ใช้ transaction engine และ server clock จริง Validate identity/project/current generation ทุก renewal/action และตรวจ approval expiry/revoke กับ scope/digest ปัจจุบันที่ admission และ protected action; ทุก protected file write/dispatch/result promotion ต้อง enforce fence หรืออยู่ใน isolated attempt ที่ promote หลังหมดสิทธิ์ไม่ได้ Tool ที่กั้น side effect ไม่ได้ให้ prohibit ใน pilot ไม่อ้าง exactly-once

Cancel intent ไม่ใช่ process stopped: กัน claim/renew ใหม่, terminate process tree ผ่าน sandbox, ตรวจว่า child/browser subprocess หยุด, quarantine หากยืนยันไม่ได้ Lease expiry ไม่ให้ retry ต่อได้ทันที Crash/restart ต้อง reconcile orphan/lease/outbox โดยไม่ promote ผลเก่า ใช้ resource locks และ merge queue สำหรับ schema/lockfile/shared files; worktrees ไม่แยก DB/ports/credentials/browser profiles

Tool broker ใช้ argument validation + allowed commands/paths/cwd, bounded output และ time/process/memory/disk quotas ปฏิเสธ path traversal/symlink escape, command injection, SSRF/redirect เข้าภายในที่ไม่อนุญาตและ unrestricted egress ห้าม root shell/host Docker socket/blanket host mount/agent self-approval ตรวจ API/search/events/artifacts/downloads ทั้ง membership และ revocation รวม long-lived subscriptions Credential rotation/disable ต้องตรวจต่อเนื่องไม่เก็บ secret ใน client bundle/log; audit access แยกสิทธิ์จาก worker พร้อม integrity/retention checks และ incident path สำหรับ revoke/quarantine/preserve evidence

SSH คง key เดิมและ recovery session; ตรวจ syntax/effective configuration และ test login ใหม่ก่อนเปลี่ยน auth Tailscale ใช้ private management/worker ACL และ device revoke; Cloudflare Tunnel สำหรับเว็บภายนอกตาม policy พร้อม Access และ No7 auth DB/queue/Ollama ไม่เปิด public ตรง ๆ

ชื่อ officer-dev.youridea168.com และ officer.youridea168.com คงเป็นเป้าหมายเดิม ไม่ใช่ URL ที่รับรองว่าออนไลน์ ตรวจ ownership/tunnel destination ก่อนเปลี่ยน Separate dev/stage/prod data, secrets, identities และ service ownership ตรวจ IPv4/IPv6, listeners และ published ports จากเครื่องอื่นที่อนุญาต; ไม่อ้าง UFW/Tunnel ว่าป้องกัน origin bypass โดยไม่ทดสอบ

## 10. ปกป้องงานเดิม การอัปเกรด และ rollback

Inventory→preserve dirty/ignored work→baseline→consistent backup/restore rehearsal→additive flags/schema→isolated staging→read-only shadow→private canary→regression/recovery→ขยาย ห้าม git reset/clean/force-push หรือ stash งานคนอื่นอัตโนมัติ แยกสิทธิ์ commit/push จาก merge/deploy/real-data migration

ก่อนติดตั้งตรวจ existing package manager/versions/lockfiles, lifecycle scripts, free disk และ ports; ใช้ pinned dependencies และ security scan ตาม CI ใน sandbox ที่อนุญาต ไม่เปิด listener ก่อนเก็บ binding/identity/resource scope ไม่รัน npm script ที่ bind 0.0.0.0 แล้วถือว่า local-only

Source/assets ที่ไม่ให้ redistribute ต้องไม่เข้า Git/artifact/public logs; ตรวจ staged allowlist และ diff ก่อน push ใช้ Git/provider APIs หรือ clone ที่ได้รับอนุญาต ไม่พิมพ์ token/config หรือ credentials; local .git/info/exclude ไม่ใช่การป้องกัน portable

Migration ใช้ expand/contract และ explicit version compatibility; backfill เป็นรอบพร้อม ID/relationships/hash/business-invariant reconciliation ไม่ dual-write คนละ authority Rollback หลังรับ writes ใหม่ต้อง freeze/preserve/reconcile หรือ forward-recover ไม่สลับ route/restore snapshot เก่าแล้วอ้างไม่สูญหาย

Backup ตรวจ mount/device identity ก่อน ใช้ consistent DB backup พร้อม artifacts/manifests/source และ authorized config/keys ที่ปกป้องข้อมูลตาม policy แยก recovery credentials, 3-2-1 ตามทรัพยากรจริง Restore ปลายทางใหม่ด้วย network/workers disabled และ credentials ที่ไม่เรียกงานจริง ทดสอบแอป/roles/invariants ไม่เพียงจำนวนไฟล์

Emergency stop ต้อง auth/audit และมี operator path เมื่อ control plane ล่ม: stop new admission→revoke/fence→verify termination/quarantine→reconcile→switch compatible code/flags/routes→verify old workflow ไม่ลบ schema/artifacts เพื่อซ่อนข้อผิดพลาด กำหนด RPO/RTO/retention, canary stop thresholds และ decision owner ก่อนทดสอบ

## 11. แผนงาน 30 packages และ mapping เดิม

รหัส UPG-01 ถึง UPG-30 ใช้เฉพาะข้อเสนออัปเกรดนี้ Alias U01–U30 ของ v1 เปลี่ยนเป็น UPG เลขเดียวกัน ไม่เกี่ยวกับ Unified Work U1–U17 เดิม ตารางเป็น candidate mapping ไม่ใช่หลักฐาน completion ไม่สร้าง task registry ใหม่; บันทึก execution task IDs/owner/estimate/status/evidence ใน registry เดิมหลัง map แล้ว

ทุก package ในรอบนี้เป็น PROPOSED; required target checks เป็น NOT_RUN เลือกงาน READY ได้สูงสุด 5 งานต่อ batch ตาม DAG ไม่ใช่รันทั้งแถวพร้อมกัน Subtasks อาจมากกว่า 30 และไม่คำนวณ deadline จากจำนวน packages

| ID | งาน/เกณฑ์ออก | Depends on | Reuse/ตรวจของเดิม |
| --- | --- | --- | --- |
| UPG-01 | ยืนยัน repo/HEAD/branch/dirty work และ target identity; preserve inventory | — | P0-1, resume |
| UPG-02 | requirements→existing IDs→gap map, deduplicate, เลือก milestone และนับงาน | 01 | backlog, roadmap 29, tracker |
| UPG-03 | read-only services/ports/DB/IdP/tunnel ownership/capacity ที่อนุญาต; unknown ชัดเจน | 01 | P0-2/3, G3.1 |
| UPG-04 | baseline backend/frontend/build และ M0 smoke เมื่อ scope พร้อม; logs+revision; แก้ baseline defects ที่เกี่ยวข้องก่อนปิด gate | 01,03 | CI, manifests, P0-4 |
| UPG-05 | accepted authority/identity/sandbox/data/provider policy และ pilot scope/resource/stop decisions | 02,03 | authority/worker proposals, G2.1/5 |
| UPG-06 | consistent backup และ isolated restore drill; old app/data invariants ผ่าน | 03,05 | G3.2/5, backup tools |
| UPG-07 | selected login/session/RBAC + expiry/revoke/deny; mapping ข้าม view ที่ใช้ใน milestone | 05 | auth/project registry, ID-01/02 |
| UPG-08 | task/run schema/API/version/flag design + implementation migrations ใน disposable DB; compatibility ผ่าน | 05,06 | U7/U14 metadata, TASK-01/03 |
| UPG-09 | accepted host sandbox/workspaces/DB/ports/browser/cleanup; isolation tests | 03,05 | U5/U8 เป็น preparation เท่านั้น |
| UPG-10 | tool/network/secret/private entry enforcement; operator URL และ allow/deny ผ่าน | 03,05 | G2.5, gateway/security; M0 ใช้เฉพาะ scope ที่ผ่าน |
| UPG-11 | authoritative mutable task flow + minimum operator task UI; persistence/version/audit ผ่าน | 07,08 | project routes, P5 board ไม่ใช่ task runtime |
| UPG-12 | admission/outbox/budget/claim/fence/cancel/recovery runtime + W-01 ถึง W-08 ที่เกี่ยวข้อง | 09,10,11 | worker proposal, control ledger ไม่ใช่ producer จริง |
| UPG-13 | permitted implementer adapter และหนึ่ง real run ใน synthetic repo; patch+usage+cancel | 05,12 | local advice ไม่ใช่ coding adapter |
| UPG-14 | read-only reviewer session/role กับ patch เดียวกัน; findings และ review provenance | 07,13 | U16 เดิมตรวจโครงสร้างแผนเท่านั้น |
| UPG-15 | actual test runner/browser/evidence gate; M1 happy+negative flow, stale evidence ปิดไม่ได้ | 04,06,10,11,12,13,14 | QA-01, P5.3 preparation ไม่ใช่ E2E |
| UPG-16 | scoped memory ingestion/provenance/redaction/cache policy; deny/leak fixtures ผ่าน | 02,05,07,08 | P7, memories ถ้ามีจริง |
| UPG-17 | async summaries/outbox/dead-letter + retention/delete; restart ไม่ทำข้อมูลหาย | 16 | queue เดิม; retry แยกจาก execution |
| UPG-18 | exact/keyword Thai/English retrieval benchmark + source correctness | 16 | P7; ไม่บังคับ vector |
| UPG-19 | optional multilingual vector/hybrid/index-version experiment; keep/skip ตาม measured benefit | 17,18 | pgvector optional; skip ไม่ใช่ failed M2 ถ้าไม่จำเป็น |
| UPG-20 | tested MCP/hook/bridge + cross-device/session handoff/offline/revoke | 15,16,17,18 | existing VS Code/CLI clients |
| UPG-21 | capability/provider registry, 2nd permitted provider และ durable budget/router/skill policy | 05,10,13 | P7; ไม่ใช้ client subscription เป็น API key |
| UPG-22 | DAG/resource locks/merge queue + two-run isolation/overlap tests | 12,15 | operations/worktree design เดิม |
| UPG-23 | bounded cross-provider conversation + M2 acceptance รวม handoff/usage/escalation | 14,20,21,22 | departments/roles เดิม |
| UPG-24 | Kanbo single-writer adapter/full shell/identity/ID mapping; create/edit/reload และ deep links | 05,07,11,15 | G2.2, seams, TASK-01/02 |
| UPG-25 | Lamplark real projection/basePath/assets + permitted transport/replay/stale; M3 integration | 12,15,24 | G2.3, P4.2/3, P6; ห้าม simulation→live |
| UPG-26 | approved public ingress HTTPS/Access/origin boundary และ external allow/deny/revoke | 10,24,25 | G3.4/G4.3; ไม่จำเป็นต่อ M0/M1 private |
| UPG-27 | performance/quality/cost/metrics/alerts benchmark, audit/retention/replay ตาม scope | 15 | P9; งาน M2/M3 วัดซ้ำเมื่อ scope เปลี่ยน |
| UPG-28 | resilience/security tests: provider/DB/network failure, injection/revoke/orphan recovery | 12,15 | W scenarios; ส่วน M2 ต้องรอ 20–23, M3 รอ 24–25 |
| UPG-29 | authorized canary/rollback/restore + versioned packaging/preflight/upgrade/uninstall design/test | 06,24,25,27,28 | G3.5/G4.4, P10; public canary เพิ่ม 26 |
| UPG-30 | requirements/evidence reconciliation, clean-machine installer/UAT/operator docs และ release decision | 23,26,29 | P10/G4; รอ target-specific release approval |

เลขใน Depends on เป็นเลข UPG ในตารางเดียวกัน; optional 19 ไม่ block 20 เมื่อ keyword เพียงพอ UPG-04/M0 เริ่มส่วนตรวจ source/isolated tests ได้ก่อน 05 แต่ actual target startup ต้องมี existing authorization และ resource/binding/safety scope ที่เกี่ยวข้อง หากยังไม่มีให้ NOT_RUN ไม่ข้าม policy UPG-27/28 ออกแบบได้ก่อน แต่ acceptance ของ feature ใดยังไม่ implement ต้องรอ feature นั้น UPG-09 ไม่อนุญาตรัน scripts ที่ AGENTS ห้ามไว้ด้วยตัวมันเอง

## 12. Evidence, การนับความคืบหน้า และการรายงาน

Task status ใช้ state machine เดิมของ registry หลัง mapping; ไม่เพิ่ม lifecycle แข่งขัน Test results แยก PASS/FAIL/NOT_RUN/BLOCKED ส่วน HISTORICAL หมายถึงอายุหลักฐาน ไม่ใช่ PASS ล่าสุด OPTIONAL_NOT_SELECTED ใช้เฉพาะ feature ที่เลือกไม่ทำพร้อมเหตุผลและไม่ใช่การยกเว้น required gates

Evidence ต้องมี requirement/task/run/attempt, base/output/tested revision หรือ patch/tree digest, environment/device, tool/model versions, selected policy/approval scope, command, expected/actual, start/end time, exit status, redacted logs/artifact digest, reviewer type และ unresolved risks Provider success, green screenshot, schema validation และ GitHub review ไม่ใช่ผล worker/IdP/DB/browser acceptance

ก่อนอ้าง DONE ต้อง acceptance+required tests+current evidence+review+integration ผ่านตาม scope หากไม่ผ่านให้ CODE_COMPLETE/IN_REVIEW/BLOCKED ตาม registry Self-review ระบุตรง ๆ ต่าง session หรือค่ายไม่พิสูจน์ independent security review ถ้าเปลี่ยน code หลัง tests ให้ทดสอบส่วนกระทบใหม่ก่อนปิด ไม่รันซ้ำไร้เหตุผลแต่รักษา required repository/CI checks

ความคืบหน้าสามแบบต้องแยก: (1) tasks deduplicated ของ milestone ที่เลือก (2) workstreams เดิม (3) target acceptance ห้ามบวก 24 remaining ของ roadmap กับ 30 packages ถ้ายังไม่ map และห้ามใช้ 5/29 ของ roadmap บางส่วนเป็น overall readiness ถ้า denominator/weight/evidence ไม่ครบให้ N/A

Remaining ของ milestone = required execution task IDs ที่ deduplicate แล้วและยังไม่มี VERIFIED/DONE ตาม evidence ปัจจุบัน แสดง BLOCKED และ UNKNOWN แยก หากใช้ weights ต้องประกาศ/ตรึงก่อนนับ เวลาประมาณใช้ measured cycle time/dependency/resource ไม่ใช่จำนวน batches รวมไม่เปลี่ยน blocker เป็น approval ด้วยเวลาที่ผ่านไป

รายงานทุกงาน: ID/ชื่อ/ทำเพื่ออะไร→พบอะไร→เปลี่ยนไฟล์/revision→ผลจริง/command/exit/evidence→ผลต่อของเดิม→ข้อค้าง→งานต่อไป จบรอบรายงาน x/y ที่เลือก (สูงสุด 5), milestone gates ผ่าน/ค้าง, งาน READY/BLOCKED ที่เหลือจริง และ next action ถ้ามี decision จำเป็นจริงให้แสดงทางเลือก+ผลกระทบ+คำแนะนำหนึ่งครั้ง ทำงานอิสระอื่นต่อ ไม่ถามอนุญาตเดิมซ้ำหรืออ้างทำงานเบื้องหลังหลังจบ session

## 13. แผนทดสอบและเกณฑ์คุณภาพ

| Gate | สถานการณ์ที่ต้องรันจริง | ใช้กับ |
| --- | --- | --- |
| BASE | existing API/UI/advisory/build/migrations regression บน environment ที่พิสูจน์ได้ | M0 เป็นต้นไป |
| AUTH | สอง tenant/project, role/session expiry/revoke, CSRF/origin, private/public boundary | M1; ขยายทุก surface |
| TASK | CRUD/reload/version conflict/idempotency/audit failure และ restart บน PostgreSQL จริง | M1 |
| WORK | concurrent claim, stale side effect/promotion, cancel races/process tree/orphan/timeout/quota | M1 ก่อน real pilot |
| UI | login→task→run→review→test→result→reload→logout + denied/cancel/error | M1; M3 ข้ามสาม view |
| MEMORY | Thai/English exact+semantic, wrong/stale facts, scope/cache revoke, poisoning/deletion/restore | M2 |
| PROVIDER | real adapters, timeout/429/unsupported tool, exhausted budget, no unauthorized fallback | M2 |
| DEVICE | Windows↔Ubuntu↔new session, disconnect/duplicate spool, ownership/fence | M2 |
| LIVE | snapshot/stream/reconnect/gap/duplicate/backpressure and stale/unknown labels | M3 ตาม transport ที่เลือก |
| OPS | restore/app invariants, post-write recovery, emergency stop, observed RPO/RTO | ก่อน target change และ M3/M4 |
| PERF | fixed workloads, cold/warm, model settings, p50/p95, RSS/CPU/tokens/cost/quality/error | UPG-27 |
| INSTALL | clean authorized machine, version/lockfiles/secrets separation, upgrade/rollback/uninstall preserves user data | M4 |

Pilot benchmark แบบ bounded บนเครื่องจริงก่อน load: inference พร้อมกัน 1 งาน, เพิ่มทีละขั้นพร้อม CPU/RAM/disk/latency ceiling และ stop criteria เป้าทดลองหลัง baseline: search p95 ≤1 วินาทีที่ 10,000 synthetic records/2 clients, event-to-UI p95 ≤2 วินาที, retrieval 50 Thai/English queries พร้อม expected sources และ Recall@5 เป้าทดลอง ≥90%; ไม่รับประกันทุก workload ไม่มีข้อมูลรั่วใน fixtures และ required authorization cases ต้องผ่านทั้งหมด

ตัวอย่าง 30 repeated runs เป็นขั้นต่ำเพื่อดูแนวโน้มใน benchmark ไม่ใช่ความเชื่อมั่นทางสถิติที่รับรองทุกงาน แยก actual/estimated/unknown usage ชัดเจน ไม่ลดคุณภาพหรือข้าม tests เพื่อให้เร็วกว่ารุ่นเดิม

Browser ใช้ VS Code browser หรือ Windows browser ที่เปิดได้จริง เลือกตามความสามารถ เก็บ action/assertion รวม console/network errors ที่ redact ไม่บันทึก credentials หาก Remote SSH ให้ bind loopback และ forward เฉพาะ port ที่ตรวจแล้ว ทดสอบจาก client จริง URL ของ VM ที่เข้าถึงจาก Windows ไม่ได้ต้องไม่ส่งเป็นลิงก์พร้อมใช้ Production/domain ยังอยู่ gate แยก

## 14. สถานะรอบทบทวนและงานถัดไป

รอบนี้อ่านเอกสารเก่า+ใหม่และ scoped source ที่ระบุ ปรับข้อเสนอและ companion prompt พร้อมการเชื่อมแผนหลัก ตรวจความสอดคล้องเอกสารก่อนส่ง GitHub การอ่าน source ไม่ใช่ผลทดสอบ runtime ไม่อ้างว่าปิด UPG ใดด้วยการเขียนแผน

### ผล CI ที่พบจริงและ baseline defects

ตรวจ GitHub Actions ของ commit ก่อนทบทวน `fd084664e07e7532bd7ad4c64d5e1dd1827f4d86` เทียบกับ v2 commit `2983e9d1475bd2863dde0d6ea093e18d04c8648c` ทั้งสองชุดให้ผล backend 587 passed / 2 failed; dashboard job ผ่าน tests/build/audit เป็นผล CI ของ commits ที่ระบุ ไม่ใช่ผล VM100/browser และไม่ส่งต่อเป็น PASS อัตโนมัติของ commit ภายหลัง

| ข้อค้นพบ | หลักฐาน/ผล | การจัดงานต่อ |
| --- | --- | --- |
| BASE-DB — PostgreSQL migration | test_postgres_migration_backfills_tenant_scope fail ทั้งก่อน/หลัง; migration 20261202_07 ใช้ column ไม่ quote ใน CHECK ขณะที่ SQL สร้างชื่อคอลัมน์แบบ quote และ PostgreSQL error ใกล้ column | UPG-04/08: ทำ scoped fix พร้อม failing regression, fresh upgrade และ applicable upgrade-path checks ใน disposable PostgreSQL; ห้าม migrate ของจริงหรือแก้ migration ที่ deploy แล้วโดยไม่ประเมินสถานะ |
| BASE-DOC — README test count | test_the_readme_publishes_the_collected_test_count fail ทั้งก่อน/หลัง; README 549 แต่ collect 589 | UPG-04: ยืนยัน full collection และแก้คำอ้างที่เกี่ยวข้องทั้งหมด ห้ามลด tests/assertion หรือปิด count gate |
| Dashboard CI | job dashboard ผ่านใน v2 commit ข้างต้น | ใช้เฉพาะ test/build ใน CI; real browser/login/target ยัง NOT_RUN |
| Overall CI | ไม่ผ่านเพราะ 2 baseline failures ที่ยืนยันจาก logs เดิมและใหม่ | ไม่ merge/deploy/ปิด readiness จนแก้ defects และ required suite ผ่านบน revision ล่าสุด |

ดู [baseline CI](https://github.com/danaikointa-maker/no7_ai_dev_team_plan/actions/runs/52054067213) และ [v2 CI ที่ตรวจ](https://github.com/danaikointa-maker/no7_ai_dev_team_plan/actions/runs/52057575795) พร้อม source [migration](../../infra/migrations/versions/20261202_07_cross_project_projection.py) และ [README count test](../../apps/api/tests/test_readme_diagrams.py) ข้อมูลนี้บันทึก bug ที่มีอยู่แล้ว ไม่ใช่การแก้ runtime ใน PR เอกสารนี้ และไม่อ้างว่า v2 ทำให้ tests ทั้งสองล้ม

Local backend/frontend full suite, live models/agent collaboration, browser, real DB/IdP บน target, VM100, restore/rollback และ clean-machine installer: NOT_RUN ในรอบทบทวนนี้ ส่วน suite ที่รันใน CI แสดงตามตารางข้างต้น CI/GitHub review ให้รายงานเฉพาะผลที่เห็นจริงของ commit ที่ส่ง ไม่ยืมผลเก่าเป็นผลใหม่ การแก้เอกสารไม่เปลี่ยนสถานะ phase เดิมหรือเผยแพร่ template source/assets

Next: revalidate workspace จริงแล้ว UPG-01/02/03 และ UPG-04 โดยนำ BASE-DB/BASE-DOC ไปผูก existing defect tasks หรือสร้าง subtasks ภายใน registry เดิม ไม่เพิ่ม packages ซ้ำ ถ้า source fix อยู่ใน scope ที่อนุญาตจึงทำและ rerun ไม่ถือว่าบันทึก bug เท่ากับแก้แล้ว ไม่ restart audit ทุกอย่างที่มี current evidence ถ้า gate ต้องตัดสินใจใช้ UPG-05 ระบุ decision เดิมที่มีแล้วก่อนถามใหม่ จากนั้นเลือก M0/M1 ที่ dependency พร้อมและลงมือทำ slice ที่เกิดพฤติกรรมจริง ไม่เพิ่ม preparation contracts ซ้ำ

## 15. เอกสารและ source ที่ใช้ตรวจ

- [AGENTS](../../AGENTS.md), [README](../../README.md), [canonical plan](01-MASTER-PLAN.md), [audit](00-SYSTEM-AUDIT.md), [architecture](02-ARCHITECTURE.md)
- [authority decision](04-AUTHORITY-DECISION.md), [worker proposal](05-WORKER-CONTRACT-PROPOSAL.md), [integration seams](06-INTEGRATION-SEAM-INVENTORY.md), [acceptance matrix](03-INTEGRATION-MATRIX.md)
- [tracker](14-PROGRESS-TRACKER.md), [resume](17-RESUME-STATE.md), [backlog](../IMPLEMENTATION_BACKLOG.md), [roadmap 29](../CONTINUOUS_ROADMAP_29.md), [gateway contract](../UNIFIED_GATEWAY_CONTRACT.md)
- [API main](../../apps/api/no7_api/main.py), [local advisory](../../apps/api/no7_api/local_advisory.py), [Ollama adapter](../../apps/api/no7_api/local_ollama_adapter.py)
- [Python manifest](../../pyproject.toml), [root Node manifest](../../package.json), [dashboard manifest](../../apps/dashboard/package.json), [CI workflow](../../.github/workflows/ci.yml)
- เอกสารเก่า 01_MASTER_BLUEPRINT.md และ operations(1).md อ่านในรอบ v1 ตามประวัติ ไม่ถือเป็น snapshot runtime ใหม่

เอกสารทางการตรวจประกอบ: [Docker firewall](https://docs.docker.com/engine/network/packet-filtering-firewalls/), [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve), [pgvector](https://github.com/pgvector/pgvector), [restic restore](https://restic.readthedocs.io/en/stable/050_restore.html) ใช้ประกอบการออกแบบ ไม่ใช่ authorization หรือผลทดสอบ No7 เวอร์ชันติดตั้งต้องตรวจอีกครั้ง
