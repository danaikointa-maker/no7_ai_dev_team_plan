# แผนอัปเกรด No7 AI Officer Studio จากวิดีโอแนบ

วันที่ 27 ธันวาคม 2026 — สถานะ PROPOSED / ยังไม่ติดตั้งหรือทดสอบบน VM100

> หมายเหตุสำหรับฉบับ GitHub: อ่าน AGENTS.md ปัจจุบันแล้ว เจ้าของยืนยัน resource/07-kanbo และ resource/134-lamplark เป็น canonical และอนุญาต inspection/modification/build/deployment สำหรับโปรเจค แต่ไม่อนุญาต redistribution และยังต้องผ่าน target-specific deployment gates ข้อค้างเรื่องสิทธิ์ใน audit เก่าเป็นประวัติ ไม่ใช้ถามอนุญาตซ้ำสำหรับ scope ที่อนุญาตแล้ว แผนนี้ไม่อนุญาตเผยแพร่ template source/assets และไม่ใช่ผลทดสอบ runtime

เอกสารหลัก: [canonical master plan](01-MASTER-PLAN.md) · คำสั่งเริ่มงาน: [VS Code upgrade prompt](No7-AI-VSCode-Upgrade-Prompt-TH.md)

## 1. ขอบเขตหลักฐานและคำตัดสิน

ได้รับวิดีโอ 6 ไฟล์ ไม่ใช่ 5 ไฟล์ รวมประมาณ 7 นาที 27 วินาที ตรวจภาพตัวอย่างกระจายตลอดทุกไฟล์และเจาะช่วงข้อความสำคัญ เครื่องมือรายงานว่ามีเสียง แต่โมเดลในรอบนี้ฟังเสียงที่ส่งกลับมาไม่ได้ จึงวิเคราะห์จากภาพและข้อความบนจอ ไม่อ้างว่าถอดเสียงครบทุกคำหรือเห็นทุกเฟรม

อ่านเอกสารปัจจุบันจาก GitHub: README.md, docs/unified/01-MASTER-PLAN.md, 00-SYSTEM-AUDIT.md และบางส่วนต้นของ 14-PROGRESS-TRACKER.md รวมทั้งเอกสารเดิมที่บันทึกไว้ 01_MASTER_BLUEPRINT.md และ operations(1).md ไม่ได้ตรวจ source ทั้ง repository หรือเข้า VM100 ในรอบนี้

ข้อเสนอหลัก: ต่อยอด No7 เป็นแกนกลางเดิม เพิ่ม memory gateway, provider adapters และ worker runtime ทีละส่วน ห้ามสร้าง orchestrator หรือฐานงานอีกชุดเพื่อเลียนแบบคลิป เป้าหมายแรกคือวงจรงานจริงขนาดเล็กที่ทดสอบได้ ก่อนเพิ่มจำนวน agent

เอกสารนี้เป็นข้อเสนอประกอบ canonical master plan เดิม ไม่ประกาศแทนที่แผนหลัก ไม่ทำให้ backlog เดิมกลายเป็นงานยกเลิก และไม่ถือว่างานในคลิปติดตั้งอยู่แล้ว

## 2. วิเคราะห์แต่ละคลิปและการประยุกต์

| ไฟล์ | ช่วงอ้างอิงโดยประมาณ | สิ่งที่เห็น | นำมาใช้กับ No7 | สิ่งที่ต้องเสริม |
| --- | --- | --- | --- | --- |
| 1000035622.mp4 — 84.10 วินาที | 10–25, 33–50, 66–75 วินาที | สั่งงาน ค้นความจำ วางแผน Claude/Codex ลงมือ ตรวจ ขออนุมัติ | workflow ที่จำบริบทเดิมและ reviewer ต่างผู้ให้บริการ | การเห็นพ้องไม่ใช่หลักฐานผ่าน ต้องมี tests, revision และขอบเขตสิทธิ์ |
| 1000035623.mp4 — 96.92 วินาที | 16–25, 33–58, 64–91 วินาที | hook/MCP ส่งบันทึกผ่าน Tunnel, Valkey queue, AI ย่อ, PostgreSQL/pgvector, ค้นข้ามภาษาและข้ามเครื่อง | memory service กลางบนเครื่องที่ยืนยันว่าเป็น VM100 และ adapter ต่อ client | ตัด secret ก่อนส่ง เก็บต้นฉบับที่อนุญาตพร้อมที่มา แยกโครงการ บันทึกเวอร์ชัน embeddings |
| 1000035625.mp4 — 73.00 วินาที | 25–42, 48–61 วินาที | SSH key, public/private key, ปิด password หลังทดสอบ | ช่องทาง Remote SSH ของ VS Code ผ่านเครือข่ายที่จำกัดสิทธิ์ | ตรวจ effective config, ทดสอบ session ใหม่, มี console recovery และไม่ทับ key เก่า |
| 1000035626.mp4 — 67.80 วินาที | 8–33, 41–50 วินาที | Compose, PDF app, port publishing และ UFW | การแยกบริการและ packaging ที่ทำซ้ำได้ | No7 เลือก native อยู่แล้ว จึงไม่ย้ายทั้งระบบเข้า Docker; แยก test sandbox ตามความจำเป็น |
| 1000035627.mp4 — 62.02 วินาที | 16–33, 41–50 วินาที | restic, incremental backup, restore ทดลอง และ 3-2-1 | backup พร้อม restore drill ก่อนเปลี่ยน DB/บริการ | สำรอง DB ให้สอดคล้องกัน ตรวจ checksum และเปิดระบบที่กู้ได้จริง จำนวนไฟล์เท่ากันอย่างเดียวไม่พอ |
| 1000035628.mp4 — 63.21 วินาที | 8–25, 33–50 วินาที | Tailscale เชื่อมเครื่อง/มือถือ และ Serve | เส้นทาง private สำหรับ SSH, agent และผู้ดูแล | ACL/grants แยกเครื่อง HTTPS และสิทธิ์ No7 อีกชั้น ทดสอบ revoke; ไม่ปิด expiry ทุกเครื่องอัตโนมัติ |

จำนวนข้อความ จำนวนบันทึก ระยะเวลาติดตั้ง และความสำเร็จที่ผู้ทำคลิปแสดงเป็นข้อมูลสาธิตของผู้ทำ ไม่ใช่ benchmark ของ No7 และไม่ได้พิสูจน์ว่า Claude-mem หรือเครื่องมืออื่นรองรับ client ทุกตัวโดยไม่ต้องเขียน adapter

## 3. สิ่งที่พบในแผนและสถานะโครงการ

README ปัจจุบันระบุว่ามี registry, RBAC/OIDC แบบ fail-closed, audit, metadata/control contracts และ local advisory แต่ยังไม่มี worker/orchestration runtime และยังไม่ยืนยัน browser login, native Windows gateway, Cloudflare Access หรือ deployment จริง ข้อความนี้เป็นคำประกาศใน repository ไม่ใช่ผลทดสอบใหม่ของรอบนี้

Audit วันที่ 24 ธันวาคม 2026 พบ host ชื่อ ai-server มี Ollama, Redis, cloudflared และโมเดล 4B/9B ในขอบเขตที่ตรวจ แต่ยังไม่ยืนยันว่า host นั้นคือ VM100 รวมถึงไม่ทราบเจ้าของ listener 6380 และปลายทาง Tunnel จึงต้องตรวจใหม่ก่อนแตะบริการ

Canonical plan เลือก native Ubuntu, No7 เป็น authoritative core, Kanbo เป็น management view และ Lamplark เป็น 3D view เก็บแนวทางนี้ไว้ เอกสารเก่าเสนอ PostgreSQL, Redis Streams, memory provenance, bounded routing และ isolated worktrees อยู่แล้ว จึงต้องใช้รายการเดิมและทำ gap mapping แทนเปิดงานซ้ำ

ประวัติ test ที่บันทึกไว้ไม่ถือเป็น PASS ของ revision ปัจจุบันหรือ VM100 ต้องรันใหม่ใน target ที่เกี่ยวข้อง แผน Phase 0 ยังมีข้อค้างตามเอกสาร ไม่ควรบังคับปิดด้วยเปอร์เซ็นต์ประมาณ

## 4. สถาปัตยกรรมเป้าหมาย

```mermaid
flowchart TD
    U["VS Code / Web / Mobile"] --> G["No7 API: identity and project policy"]
    G --> O["Existing No7 coordinator"]
    O --> M["Memory gateway"]
    O --> R["Provider and tool adapters"]
    O --> Q["Durable task dispatch"]
    M --> D["PostgreSQL and approved artifacts"]
    R --> L["Local and permitted cloud models"]
    Q --> W["Isolated Windows / Ubuntu workers"]
    W --> E["Test and browser evidence"]
    E --> O
    O --> V["Kanbo / Lamplark projections"]
```

ชื่อกล่องเป็นหน้าที่เป้าหมาย ไม่จำเป็นต้องแยก microservice ทุกกล่อง เริ่ม modular services ใน runtime เดิมเท่าที่รองรับ เพื่อลด RAM และภาระดูแล

| ส่วน | แนวทาง |
| --- | --- |
| Core/task authority | ใช้ No7 เดิมเพียงชุดเดียว แผนนี้ไม่เพิ่ม task engine |
| Kanbo | อ่าน/แก้งานผ่าน No7 API ตามสิทธิ์ หากยังมีฐานงานเดิมต้อง map ID และกำหนด cutover ก่อน ห้ามให้ทั้งสองเป็นเจ้าของข้อมูลเดียวกัน |
| Lamplark | แสดงสถานะจาก events จริง; ใช้ป้าย stale/offline/demo และไม่ถือ animation เป็นการทำงาน |
| PostgreSQL | ใช้ฐานหรือ schema ใหม่ที่แยกและทดสอบก่อน reuse ของจริง; เป็นแหล่งความจริงของงานและ memory ที่รับรองแล้ว |
| Queue | ตรวจ Redis เดิมก่อน ไม่เพิ่ม Valkey เพียงเพราะในคลิปมี ใช้ transactional outbox ส่ง dispatch อย่างทนต่อ restart |
| Search | ค้นชื่อไฟล์/error/ID แบบคำตรงก่อน แล้ววัดประโยชน์ของ multilingual embeddings/pgvector |
| Native deployment | systemd และบัญชีบริการที่จำกัดสิทธิ์ตาม stack ปัจจุบัน; worker sandbox แยกต่างหาก |
| ข้ามเครื่อง | Windows/โน้ตบุ๊กเป็น client/worker ที่ลงทะเบียน; VM100 เป็นศูนย์กลางหลังยืนยันตัวตนเครื่อง |

## 5. ความจำกลางที่เชื่อถือได้

แยก 4 ประเภท: ข้อกำหนดที่ผู้ใช้ยืนยัน, ข้อเท็จจริงจาก repo/เครื่อง, บันทึกการตัดสินใจ และ observation/summary จาก agent ห้ามเลื่อน summary ของ AI เป็นคำสั่งผู้ใช้โดยอัตโนมัติ

ขั้นตอน: รับ event ที่อนุญาต → ตรวจขนาด/สิทธิ์/secret → append event + outbox → ย่อแบบ asynchronous → เก็บที่มาและเวอร์ชัน → index → ค้นโดย scope → คืนข้อความพร้อม source/revision/status

ข้อมูลขั้นต่ำ: tenant_id, project_id, repository, task_id, run_id, session_id, device_id, agent_id, provider, source_ref, source_revision, observed_at, sensitivity, trust_level, supersedes, expiry, content_hash และ embedding_model/version/dimension เมื่อมี vector ข้อกำหนดเหล่านี้ต้อง map กับ schema เดิมก่อนเพิ่ม column

- ไม่ส่ง raw terminal, .env, SSH keys, tokens, ข้อมูลผู้ใช้ หรือ source ทั้ง repo เข้า cloud โดยปริยาย บันทึกเฉพาะ event/เนื้อหาที่ policy อนุญาตและตัด secret แล้ว; detector ไม่รับประกันจับได้ทั้งหมด
- ดึงเฉพาะ project ที่มีสิทธิ์พร้อม branch/revision ล่าสุด Cache key ต้องรวม tenant, project, permission version, model และ revision
- ค้นด้วยคำตรงและ semantic แล้วรวมอันดับและคัด context ตาม budget; ภาษาไทยต้องมีชุดทดสอบจริง ไม่ถือว่า PostgreSQL full-text รองรับการตัดคำไทยดีพอโดยไม่วัด
- ผลจาก memory เป็นข้อมูลอ้างอิงที่ไม่เชื่อถือสำหรับคำสั่งเครื่องมือ ปฏิเสธข้อความชักจูงให้เปิด secret/เปลี่ยนสิทธิ์
- สรุปเริ่มที่ token budget ที่วัดได้ เช่น 500–1,000 tokens ปรับตามประเภทงาน ไม่ยึด 1,500 ตัวอักษรเป็นสูตรตายตัว; คงข้อจำกัด error และ next action
- หาก server ขาดการเชื่อมต่อ: อ่าน cache ที่มี scope และบอกอายุ, เก็บ event ใน local spool ที่มีขนาดจำกัดและปกป้องข้อมูล, หยุดการเปลี่ยนแปลงที่ต้องขอ lease/approval ใหม่
- เปลี่ยนเครื่อง/แชทด้วย handoff package: task, exact revision, worktree owner, changes, tests, blockers, next step; ตรวจสถานะจริงก่อน resume
- ลบ/หมดอายุต้องครอบคลุม summaries, vectors, cache และนโยบาย backup retention ด้วย ห้ามลบหลักฐานที่มีข้อกำหนดเก็บไว้โดยไม่ผ่าน policy

## 6. หลาย agent หลายผู้ให้บริการ

แยกบทบาทออกจากยี่ห้อโมเดล: Planner, Implementer, Reviewer, QA/browser และ Integrator ไม่จำเป็นต้องเปิดห้าโมเดลพร้อมกัน เริ่ม implementer หนึ่งตัวและ reviewer หนึ่งตัวแบบสลับทำงาน

| ประเภท | หน้าที่เริ่มต้น | เงื่อนไข |
| --- | --- | --- |
| Ollama บนเครื่อง | classify, retrieve, ย่องานและงานที่ benchmark ผ่าน | local-first; วัดความเร็ว/ความแม่นยำจริงก่อนเลือก 4B หรือ 9B |
| OpenAI/Codex | candidate สำหรับ implementation/review | ใช้ API หรือ CLI ที่มีสิทธิ์อยู่จริง ต้องทดสอบ adapter/auth/capabilities |
| Anthropic/Claude | candidate สำหรับ plan/implementation/review | ไม่สมมติว่า hook และ CLI เหมือน Codex |
| Google/Gemini หรือรายอื่น | เพิ่มหลังวงจรแรกผ่าน | opt-in ราย project, ทดสอบ adapter เดียวกันก่อน |

Cline, Cursor, Codex CLI และ Claude Code เป็น client/runtime ที่มีเครื่องมือและ session ต่างกัน การใช้ provider API ไม่เท่ากับใช้สิทธิ์ subscription ของแอป ต้องตรวจวิธี auth, ค่าใช้จ่ายและข้อกำหนดจริงก่อนตั้งค่า ไม่คัดลอก session token ระหว่างผลิตภัณฑ์

Adapter contract: capabilities, invoke, cancellation, timeout, usage accounting, streamed events และ normalized result รองรับ plan/review/memory/tools ตามที่ client นั้นมีจริง ถ้าไม่มี hook ให้ใช้ explicit bridge/MCP ที่ทดสอบแล้ว ไม่ปลอมสถานะว่ารองรับ

ข้อความระหว่าง agent ใช้ task_id, run_id, parent_message_id, sender/recipient, goal, evidence_refs, budget และ reply_limit ผ่าน controller มี conversation thread เดียวให้ผู้ใช้ตามได้ การคุยกันต้องเปลี่ยนเป็น decision/patch/test อย่างมีจุดจบ

ค่าเริ่มต้นทดลอง: reviewer feedback ไม่เกิน 2 รอบ, tool retries ไม่เกิน 2 ครั้งเฉพาะข้อผิดพลาดชั่วคราว, จำกัดเวลาและค่าใช้จ่ายรวมจากผู้ปกครองทุกงานย่อย ถ้าไม่ตกลงหรือเกิน budget ให้ BLOCKED พร้อมประเด็นชัดเจน ห้าม agent เรียกอีกตัววนไม่จำกัด

Cloud fallback ไม่เปิดอัตโนมัติสำหรับข้อมูล local-only การเปลี่ยน provider ต้องตรวจ data policy ใหม่เสมอ ไม่เปลี่ยนเพียงเพราะ provider เดิมล่ม Reviewer ได้สิทธิ์อ่าน; Integrator ตรวจ patch และ tests ก่อนรับเข้า branch

## 7. งานคู่ขนานที่ไม่ชนกัน

ใช้ task DAG, allowed_paths, exclusive_resources, base_sha, isolated worktrees และ merge queue ตาม operations เดิม ฝั่ง server ใช้ atomic claim + lease + fencing token Worker เก่าที่ lease หมดต้องเขียนผลสำเร็จหรือ merge ไม่ได้

แยก DB/schema, ports, credentials, temp directories และ browser profile ต่อ run เพราะ worktree ไม่แยกสิ่งเหล่านี้ Queue อาจส่งซ้ำได้ จึงต้องมี idempotency key, event deduplication, outbox และ reconciliation หลัง crash ไม่อ้าง exactly-once execution

ที่อุปกรณ์อ้างอิง 4 logical CPU / RAM 23 GiB จาก audit เก่า เริ่ม local inference พร้อมกัน 1 งาน, active implementation 1 งาน และเพิ่ม concurrency เมื่อวัดแล้วเท่านั้น จัด quota CPU/RAM/process/disk/time และกันทรัพยากรให้บริการเดิม ไม่โหลดโมเดลใหญ่หลายตัวพร้อมกันเพียงเพื่อโชว์ทีม

## 8. ความปลอดภัยและเครือข่าย

- ทุก endpoint รวม memory search, replay และ artifact download ต้องตรวจ identity และ project scope ฝั่ง server; เครื่องมือไม่มีสิทธิ์ตาม human admin โดยอัตโนมัติ
- Tailscale ใช้สำหรับ private management/worker traffic พร้อม ACL/grants เฉพาะเครื่องและบริการ; ทดสอบ HTTPS, revoke device และ membership จริง
- Cloudflare Tunnel ใช้เว็บภายนอกเมื่อจำเป็น โดยมี Access และสิทธิ์ใน No7 อีกชั้น Tunnel เพียงอย่างเดียวไม่ใช่ login
- คง officer-dev.youridea168.com และ officer.youridea168.com เป็นชื่อเป้าหมายที่เคยเลือก ตรวจ ownership/routing จริงก่อนเปลี่ยน DNS; dev/prod ใช้ DB, keys, worker identities และ data แยกกัน
- DB/queue/Ollama ไม่เปิดเป็น public API ตรง ๆ ไม่มี root shell, host Docker socket หรือ unrestricted SSH ใน agent
- Hook ถูกเรียกด้วยสิทธิ์ process ของ client จึงต้องใช้ implementation ที่ตรวจสอบแล้ว ตรวจ input และ timeout; repository ที่ไม่น่าเชื่อถือต้องไม่ติดตั้ง hook อัตโนมัติ
- SSH: ไม่ทับ private key เดิม, ตรวจ effective sshd configuration และ syntax, เก็บ session เดิม, ทดสอบ session ใหม่และ console recovery ก่อนเปลี่ยน authentication ห้ามคัดลอกคำสั่งปิด password แล้วถือว่าปลอดภัยทันที
- หากมี Docker อยู่แล้ว ต้องตรวจ published ports จริง ทั้ง IPv4/IPv6 และจากอีกเครื่อง UFW deny เพียงอย่างเดียวอาจไม่ปิด published port; ห้ามแก้ firewall เดาสุ่มหรือปิดกลไก Docker ทั้งชุด
- Audit เก็บคำสั่ง/ผลที่ redact แล้วและอ้าง revision; ห้ามเก็บ private model reasoning เป็น requirement ของระบบ

## 9. วิธีรักษางานเดิมและส่วนที่อาจต้องปรับโครงสร้าง

| ส่วน | ค่าเริ่มต้น | รื้อเฉพาะเมื่อพบหลักฐาน |
| --- | --- | --- |
| No7 API/RBAC/audit | reuse และ regression | interface ไม่มี scope หรือบังคับ policy ไม่ได้ |
| Kanbo storage/worker | audit และ adapter | เป็น task authority ซ้ำ ต้องวาง ownership และย้ายข้อมูลแบบตรวจเทียบ |
| Lamplark engine | คง UI และแยก demo | เอา simulation มาเขียนสถานะ live ต้องเปลี่ยนเส้นทางข้อมูล |
| local advisory | reuse แบบ opt-in | lock อยู่แค่ process แต่จะใช้หลาย process ต้องเพิ่ม coordination แบบ durable |
| memory เดิม | inventory และ reuse | ไม่มี provenance/scope หรือ conflicting records จึงเพิ่ม wrapper/migration |
| template/code assets | ใช้ตามสิทธิ์ที่ยืนยันได้ | เปลี่ยนเฉพาะส่วนที่จำเป็นต่อ integration; ไม่เผยแพร่ source ที่สิทธิ์จำกัด |
| deployment | native ตามแผนหลัก | sandbox isolation ที่จำเป็นต้องใช้ VM/container ให้เป็นการตัดสินใจแยก |

ลำดับ rollout: inventory → preserve dirty work → baseline tests → backup + restore drill → additive schema/feature flags ปิดอยู่ → disposable staging → shadow แบบอ่านเท่านั้น → canary project → regression/rollback drill → ขยายทีละส่วน

Shadow mode ต้องไม่รัน shell, เขียนงานจริง หรือส่ง cloud data ที่ policy ไม่อนุญาต การย้ายข้อมูลใช้ export/import, ID mapping, counts/hash และ business invariants; ห้ามให้ application ทั้งเก่าและใหม่เขียนแหล่งข้อมูลเดียวกันโดยไม่มีเจ้าของชัดเจน

Migration ใช้ expand/contract: เพิ่มก่อน, reader เก่ายังอ่านได้, backfill เป็นรอบ, reconcile, สลับ feature flag แล้วค่อยเลิกของเก่าภายหลัง ถ้า old writer ใช้ schema ใหม่ไม่ได้ ต้องแก้แผนหรือกำหนด maintenance window ก่อน ไม่รับประกัน zero downtime

Rollback: หยุด dispatch ใหม่ → revoke/fence leases → ยกเลิกหรือรอ side effects ที่กำลังทำ → reconcile → ปิด flags/คืน route และ code ที่เข้ากันได้ → ตรวจงานเดิม การลด schema แบบ destructive ไม่ใช่ rollback อัตโนมัติ ต้องใช้แผน restore ที่ทดสอบและระบุงานใหม่ที่อาจสูญหาย

Backup: ตรวจ mount/disk identity ก่อนเขียน, สำรอง source รวม uncommitted work, manifests, DB dump/backup ที่สอดคล้องกัน, artifact และ config ที่ปกป้อง secret; แยกกุญแจสำรองจาก repo ใช้หลัก 3-2-1 ตามข้อจำกัดจริง Restore ลงปลายทางใหม่เสมอ ทดสอบเปิดแอปและ auth/records หลัง restore ไม่เพียงเช็กจำนวนไฟล์

## 10. Backlog อัปเกรด 30 งาน แบ่ง 6 รอบ รอบละ 5 งาน

ทั้งหมดเป็น PROPOSED/NOT_RUN ในรอบนี้ ต้อง map กับ backlog เดิม: ใช้ ID เดิมเมื่อซ้ำ, เชื่อม dependency และเก็บงานค้างเดิมไว้ จำนวน 30 เป็นขอบเขตข้อเสนอ ไม่ใช่จำนวนงานทั้งโครงการหรือจำนวนที่รันพร้อมกัน

| รอบ | ID | งาน | เกณฑ์ออก |
| --- | --- | --- | --- |
| 1 สำรวจ | U01 | ยืนยัน repository, branch, AGENTS, dirty/ignored work และ target VM100 | inventory แบบ redact และ baseline SHA |
| 1 | U02 | เทียบ canonical plan/backlog/โค้ดและสิทธิ์ templates | reuse/gap/dependency map ไม่มีงานซ้ำ |
| 1 | U03 | ตรวจ service/port/DB/IdP/tunnel ownership และ capacity แบบ read-only | แยก observed/unknown ชัดเจน |
| 1 | U04 | รัน baseline backend/frontend/build ตามคู่มือในพื้นที่แยก | log + exit + revision; failure เดิมแยกจากใหม่ |
| 1 | U05 | ออก delta plan รวม task ownership, rollout และ rollback | master plan เดิมมีลิงก์ข้อเสนอและ gate ที่ตรวจได้ |
| 2 ป้องกัน | U06 | ทำ consistent backup และ restore staging | เปิดข้อมูลที่กู้และตรวจ invariants ผ่าน |
| 2 | U07 | ต่อ login/RBAC/project isolation กับ IdP ทดสอบ | login, deny, revoke, session expiry ผ่าน |
| 2 | U08 | ออกแบบ schema/API และ flags ที่เข้ากับของเก่า | old reader/writer compatibility ที่เกี่ยวข้องผ่าน |
| 2 | U09 | สร้าง resource registry และ isolated workspace/DB/ports | ทดสอบสอง run ไม่เขียนทับกัน |
| 2 | U10 | ตั้งขอบเขต network/tool/secret และ private entry | unauthorized client ถูกปฏิเสธและการเข้าถึงเดิมยังใช้ได้ |
| 3 วงจรจริง | U11 | ทำ authoritative task CRUD/transition เฉพาะวงจรแรก | persist/restart และ API auth ผ่าน |
| 3 | U12 | ทำ dispatch/outbox/claim/lease/fencing/cancel | duplicate/crash/stale worker tests บน DB จริงผ่าน |
| 3 | U13 | ต่อ implementer adapter หนึ่งตัวกับ disposable repo | ได้ patch จากการรันจริงใน allowed_paths |
| 3 | U14 | ต่อ reviewer adapter ต่างค่ายแบบ read-only | อ่าน patch เดียวกันและส่ง findings ที่ตรวจย้อนกลับได้ |
| 3 | U15 | ทำ test/browser/evidence และ integration gate | browser ใช้งานจริง; missing/old evidence ปิดงานไม่ได้ |
| 4 ความจำ | U16 | ทำ scoped ingestion และ provenance/redaction | project isolation และ secret fixtures ผ่าน |
| 4 | U17 | ทำ async summary พร้อม outbox/retry/dead letter | restart/summary failure ไม่ทำงานหาย |
| 4 | U18 | ทำ keyword search และ benchmark ไทย/อังกฤษ | ชุดคำถามมี expected sources และคะแนน baseline |
| 4 | U19 | ทดลอง vector hybrid หลัง baseline พร้อม index version | เพิ่มคุณภาพตามเกณฑ์และไม่รั่ว scope; ถ้าไม่ดีให้คง keyword |
| 4 | U20 | ต่อ MCP/hook/bridge และ handoff ข้ามเครื่อง | Windows→Ubuntu→แชทใหม่ resume revision ถูกต้อง |
| 5 หลาย agent | U21 | เพิ่ม provider registry และ policy-aware router | budget/timeout/fallback และ local-only deny ผ่าน |
| 5 | U22 | เพิ่ม DAG/resource locks/merge queue | งานอิสระทำคู่ขนานและงานชนถูก serialize |
| 5 | U23 | ทำ bounded agent conversation และ escalation | หยุดเมื่อเกินรอบ/เวลา/งบและไม่ขยายสิทธิ์ |
| 5 | U24 | ทำ Kanbo real-data adapter และ ID mapping | create/edit/reload/reconcile ตรงกับ No7 |
| 5 | U25 | ทำ Lamplark/realtime projection และ reconnect | snapshot/replay/stale state ไม่มี fake live |
| 6 รับรอง | U26 | ต่อ public web ingress ตาม target policy | ทดสอบจากภายนอกทั้ง allow/deny/revoke |
| 6 | U27 | รัน performance และ resource benchmark เทียบ baseline | รายงาน quality/latency/cost/RAM/error พร้อม workload |
| 6 | U28 | ทดสอบ crash/provider outage/network split/injection | recovery/replay และขอบเขตสิทธิ์ผ่าน |
| 6 | U29 | ทำ canary + rollback/restore drill บน target ที่อนุญาต | งานเดิมผ่านและย้อนกลับได้ตามเวลาที่วัดจริง |
| 6 | U30 | สรุปหลักฐาน เอกสาร operator และ release decision | ผ่าน required target gates; สิ่งไม่ผ่านยัง BLOCKED |

Dependency ระดับรอบ: 1 → 2 → 3 → 4 → 5 → 6 โดย U26 เริ่มเตรียมได้หลัง U10 และ U20 ต้องมี worker/evidence จากรอบ 3; งานภายในรอบไม่ได้อิสระทั้งหมด U13→U14→U15 และ U16→U17/U18→U19→U20 ทำตาม dependency จริง หาก prerequisites blocked ให้ทำเฉพาะงานอิสระที่ได้รับอนุญาตและรายงาน blocker ไม่สร้าง placeholder runtime เพื่อปิดรอบ

## 11. แผนทดสอบและตัวชี้วัด

| หมวด | สถานการณ์จริงที่ต้องทดสอบ | สิ่งที่ต้องบันทึก |
| --- | --- | --- |
| Regression | workflows เดิม, API contracts, dashboard, advisory, migrations | before/after ที่ revision เดียวกันและ environment ชัดเจน |
| Auth | สอง tenant, สอง project, role ต่างกัน, revoke, expired token | deny ฝั่ง API/search/cache/events/artifacts |
| Memory | ไทย→อังกฤษ, ID/error exact match, obsolete facts, conflicting summaries, deletion | source correctness, Recall@5, context size, stale answers |
| Worker | duplicate delivery, lease expiry, worker crash, cancel, process restart | side effects, fence rejection, recovered task status |
| Multi-provider | timeout, 429, unavailable tool, unsupported capability, cloud disallowed | bounded retry, cost ledger, no unauthorized fallback |
| Browser | login→สร้างงาน→run→review→test→ผล→reload→logout | real actions/assertions, screenshot/video ที่ redact, tested SHA |
| Cross-device | โน้ตบุ๊กส่งงาน Windows/Ubuntu resume, offline/reconnect | ไม่มี duplicate writes หรือจำงานผิด project |
| Network | LAN/private/public, no credentials, revoked device, origin bypass | ผู้มีสิทธิ์เข้าได้และผู้อื่นถูกปฏิเสธจริง |
| Backup | DB+artifacts restore ไป directory/database ใหม่ | application checks, consistency, measured RPO/RTO |
| Rollback | ขณะ queued/running และมี schema เพิ่ม | stop/fence/reconcile และระบบเดิมกลับมาใช้งาน |

ตั้งเป้าหมายเบื้องต้นสำหรับ staging เท่านั้น: memory search p95 ≤1 วินาทีที่ 10,000 บันทึก/2 clients, event-to-UI p95 ≤2 วินาที, credential leaks=0 ในชุดทดสอบ, required authorization scenarios ผ่านทั้งหมด และไม่มี regression ใหม่ที่ยังไม่แก้ เป้าหมายต้องปรับจาก baseline บนเครื่องจริง ไม่ใช่คำรับประกัน

Retrieval benchmark ใช้คำถามไทย/อังกฤษอย่างน้อย 50 ข้อพร้อม expected source; เป้าทดลอง Recall@5 ≥90% และคำถาม boundary tests ต้องไม่เห็นข้อมูลข้าม scope เวลาวัดความเร็วใช้ workload/revision/context/model settings เดียวกัน แยก cold/warm และอย่างน้อย 30 runs ต่อชุดบันทึก p50/p95, timeout, RSS/CPU, tokens, actual cost และ acceptance pass rate ไม่เลือกรุ่นเพียงเพราะตอบเร็ว

Evidence manifest: task/run, source/base/output/tested SHA, environment/device, command, start/end time, exit code, expected/actual, PASS/FAIL/NOT_RUN/BLOCKED, log/artifact hashes และ reviewer ผลทดสอบต้องผูกกับ patch ปัจจุบัน แก้โค้ดหลังทดสอบต้องประเมินและรันทดสอบที่ได้รับผลกระทบใหม่

DONE = acceptance ผ่าน + required tests ผ่าน + current evidence + review ผ่าน + integration ผ่านตามขอบเขตงาน; deployment-ready ต้องมี target tests เพิ่ม Mock/SQLite/simulation ไม่แทน PostgreSQL/IdP/browser/VM100 จริง Self-review ต้องระบุว่า self-review ห้ามตั้งชื่อเป็น independent review

## 12. สถานะของงานรอบนี้และงานถัดไป

- ตรวจภาพ/ข้อความจากคลิปทั้ง 6 และอ่านเอกสารที่ระบุ: ทำแล้วตามขอบเขต ไม่ใช่การฟังเสียงหรือ code audit เต็มระบบ
- วิเคราะห์ gap และจัดทำแผนอัปเกรด: จัดทำแล้ว เป็นเอกสารข้อเสนอ
- แก้ repository, push GitHub, ติดตั้ง dependencies, เปลี่ยน SSH/DNS/DB/service: ไม่ได้ทำในรอบนี้
- ทดสอบ backend/frontend/model adapters/browser/VM100/restore/rollback: NOT_RUN ในรอบนี้
- ระบบหลาย agent ใช้งานจริงหรือ production ready: ยังไม่ยืนยัน

งานถัดไป: U01–U05 ผ่าน VS Code Remote SSH บน repository จริง ใช้คำสั่งในไฟล์ companion ตรวจ repo instructions และแผนล่าสุดก่อน ไม่ส่งคำสั่ง deploy หรือ migrate จากข้อมูลเก่า งาน 30 รายการยังไม่เริ่มดำเนินการใน target

## 13. แหล่งอ้างอิง

ข้อมูลคลิป: ไฟล์แนบทั้ง 6 ตามตาราง ช่วงเวลาเป็น frame timestamps โดยประมาณ

เอกสารโครงการที่อ่านในรอบนี้:
- https://github.com/danaikointa-maker/no7_ai_dev_team_plan/blob/main/README.md
- https://github.com/danaikointa-maker/no7_ai_dev_team_plan/blob/main/docs/unified/01-MASTER-PLAN.md
- https://github.com/danaikointa-maker/no7_ai_dev_team_plan/blob/main/docs/unified/00-SYSTEM-AUDIT.md
- https://github.com/danaikointa-maker/no7_ai_dev_team_plan/blob/main/docs/unified/14-PROGRESS-TRACKER.md (อ่านบรรทัด 1–100)
- 01_MASTER_BLUEPRINT.md และ operations(1).md ใน saved files (อ่านฉบับที่ค้นพบในรอบนี้)

เอกสารทางการที่ตรวจประกอบ:
- https://docs.docker.com/engine/network/packet-filtering-firewalls/ — Docker/UFW interaction
- https://docs.docker.com/engine/network/port-publishing/ — bind address และ published ports
- https://tailscale.com/docs/features/tailscale-serve — Serve และ access rules
- https://developers.cloudflare.com/tunnel/integrations/ — Tunnel ร่วมกับ Access
- https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/ — machine authentication
- https://github.com/pgvector/pgvector — vector/hybrid search
- https://restic.readthedocs.io/en/stable/050_restore.html — restore ไปปลายทางแยก
- https://restic.readthedocs.io/en/stable/045_working_with_repos.html — snapshots และ repository operations
- https://code.claude.com/docs/en/hooks — hook lifecycle/configuration; ต้องตรวจเวอร์ชันที่ติดตั้งจริงอีกครั้ง
