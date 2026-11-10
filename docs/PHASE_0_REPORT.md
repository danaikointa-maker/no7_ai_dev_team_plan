# Phase 0 — Discovery Report

**วันที่ตรวจ:** 2026-11-10 (UTC)
**สถานะ:** ตรวจสภาพแวดล้อมและจัดทำเอกสารแล้ว; เจ้าของยืนยัน target เป็น hybrid/Proxmox แล้ว; ข้อกำหนดด้าน identity/provider และ model/connector ยังรอยืนยัน
**ขอบเขต:** read-only ต่อ source และระบบอื่น; ไม่มีการติดตั้งแพ็กเกจ, เปิดบริการ, หรือเรียกใช้ credentials

## 1. สรุปผู้บริหาร

- ZIP จาก Google Drive เปิดอ่านได้และมีแผน No7 AI Dev Team V2 จำนวน 12 ไฟล์ รวม blueprint, phase plan, acceptance/security, config/schema, prompts และตัวอย่าง
- Repository เดิมมีเพียง `README.md` กับ `LICENSE`; ไม่มี application source, test suite, migrations, infrastructure หรือระบบที่รันอยู่ใน repo
- สภาพแวดล้อมที่ตรวจได้คือ Debian 12 x86_64, 2 vCPU, RAM ประมาณ 4 GiB; มี Node.js 22.22.3, npm 10.9.8, Python 3.11.2 และ Git 2.39.5
- ไม่พบ Docker/Compose, PostgreSQL client/server, Redis server หรือ `uv`; จึงยังรัน stack ตามแผนหรือยืนยันความพร้อม Windows/Proxmox ของเครื่องผู้ใช้ไม่ได้
- เจ้าของยืนยัน deployment mode เป็น **hybrid/Proxmox**: ใช้ Proxmox เป็นเป้าหมายฝั่ง server และ Windows/VS Code เป็นฝั่ง workspace/worker bridge ตามแผน; รายละเอียด routing, tunnel, TLS, identity และ model provider ยังไม่ได้กำหนด
- ข้อเสนอ stack คงตาม blueprint: FastAPI, PostgreSQL เป็น durable source of truth, Redis Streams สำหรับ queue/event transport, React/TypeScript + Phaser สำหรับ UI/office และ OIDC/session พร้อม RBAC; จะเริ่มทำเฉพาะ scaffold/runtime ที่ปลอดภัย ไม่เปิด worker shell หรือ production integration
- ไม่พบข้อมูลโครงการอื่น, MCP/model backend ที่ตรวจยืนยันได้จาก repository นี้; ไม่ได้ค้นหา/อ่านไฟล์ส่วนตัวหรือค่า secret ใน environment

## 2. Repo และ baseline

| รายการ | ผลที่ตรวจได้ |
|---|---|
| Branch | `arena/7a7f9062-no7-ai-dev-team-plan` (active) |
| Git baseline | `07aed29dd4d484e05b241c57a37d34cf979935ab` |
| สถานะก่อนนำเข้าแผน | tracked files สะอาด; มี README และ LICENSE |
| Runtime code / package manifests | ไม่พบ |
| Tests / CI / migrations / Compose | ไม่พบ |
| แผนจาก ZIP | คัดลอกเข้า repo ตามโครงสร้างต้นฉบับ; ไม่มีการแตกไฟล์ที่ไม่เกี่ยวข้อง |
| Existing apps/projects | ตรวจพบเฉพาะ repository นี้ใน workspace ที่กำหนด; ไม่สามารถอนุมานโฟลเดอร์โปรเจกต์ในเครื่องผู้ใช้ได้ |

ไฟล์ที่เพิ่มจากแผน: `.agents/skills/project-bootstrap/SKILL.md`, `.github/agents/no7-planner.agent.md`, `config/*`, `docs/01_MASTER_BLUEPRINT.md`, `docs/02_PHASE_PLAN.md`, `docs/03_ACCEPTANCE_AND_SECURITY.md`, `examples/worker-event.json`, `prompts/*`.

## 3. Environment inventory

- OS/kernel: Debian GNU/Linux 12 (bookworm), Linux 6.1.158+ x86_64.
- CPU/memory/storage ที่ container เปิดเผย: 2 vCPU, RAM 4,034,452 kB, filesystem `/dev/root` 21 GiB (ว่างประมาณ 20 GiB ณ เวลาตรวจ).
- พร้อมใช้งาน: Node.js `v22.22.3`, npm `10.9.8`, Python `3.11.2`, Git `2.39.5`.
- ไม่พบ executable: `docker`, `docker-compose`, `psql`, `redis-server`, `uv`, `pytest`, `ruff`.
- TCP listeners ที่มองเห็นขณะตรวจ: `111`, `49983`, `22`; ไม่พบพอร์ต PostgreSQL (`5432`), Redis (`6379`) หรือเว็บแอปในรายการนั้น ณ เวลาตรวจ
- Target ที่เจ้าของยืนยัน: hybrid/Proxmox; แต่ Windows host, Proxmox node จริง, GPU/CPU, model runtimes, VS Code extension/MCP registry และ network policy: **ยังตรวจยืนยันไม่ได้จาก sandbox นี้**.
- ไม่มีการอ่านค่าของ environment variables/credentials; ตัวอย่าง config อ้างถึง `NO7_LOCAL_MODEL_ENDPOINT` และ `NO7_CLOUD_API_KEY` เท่านั้น โดยไม่มีค่า secret ใน repo

## 4. Architecture proposals (ต้อง sign-off)

รายละเอียดและ trade-offs อยู่ใน [`ARCHITECTURE_DECISIONS.md`](ARCHITECTURE_DECISIONS.md). ข้อเสนอหลัก:

1. API/Gateway และ orchestration ใช้ FastAPI/Python ตาม phase plan; บังคับ authentication, RBAC และ project scope ที่ server ทุก endpoint
2. PostgreSQL เก็บ authoritative task/run/event/audit state; Redis Streams ใช้ queue/fan-out ไม่ใช่แหล่งข้อมูลเดียว
3. React/TypeScript เป็น dashboard และ Phaser แสดงภาพสถานะที่มาจาก backend เท่านั้น; demo data ต้องติดป้ายชัดเจน
4. OIDC หรือ secure server-side session + RBAC; แยก short-lived service identity ออกจาก human roles; ไม่เลือก identity provider จนทราบ deployment target
5. Worker เริ่ม read-only ใน isolated worktree/sandbox; shell, secrets, external egress, delete, migration ที่ทำลายข้อมูล และ deployment ต้อง policy/approval ห้าม production deploy โดยค่าเริ่มต้น

## 5. Threat model และ controls ที่ต้องเป็น acceptance gates

| ความเสี่ยง | มาตรการก่อนเปิดใช้จริง |
|---|---|
| Prompt injection จาก repo/issue | ถือ input เป็นข้อมูลไม่เชื่อถือ; authorization อยู่ใน policy engine ไม่ให้ LLM เป็นผู้ตัดสินสิทธิ์ |
| Shell/worker ทำลายไฟล์หรือรั่วข้อมูล | sandbox, allowlist, read-only default, จำกัด path/worktree, ปิด egress โดยปริยาย, approval สำหรับคำสั่งเสี่ยง |
| Secret รั่วผ่าน prompt/log/event/browser | secret vault แยก, redact ก่อน persist/fan-out, automated secret scanning; ห้ามส่ง credential ไป client |
| ข้าม project/tenant | ตรวจ project membership ที่ service layer และ DB policy; ทดสอบ cross-project denial ทุก endpoint |
| Event ซ้ำ/สลับลำดับ/ขาดช่วง | unique `event_id`, ลำดับต่อ run, durable history, snapshot + cursor, deduplication และ reconciliation |
| Agent loop / ค่าใช้จ่ายบานปลาย | timeout, delegation depth, retry cap, token/cost budget, rate limit และ kill/cancel path |
| Parallel write conflict | isolated worktree ต่อ run, merge queue, protected branch และ review evidence |
| สถานะจำลองถูกเข้าใจเป็น live | แยก demo/live, source timestamp/stale marker, backend unreachable ห้ามแสดง worker active ปลอม |
| Dependency/supply-chain | lockfile/pinned deps, SCA/secret scan, SBOM และ signed release เมื่อพร้อม |
| Backup ใช้กู้ไม่ได้ | ทดสอบ restore drill ก่อน pilot/production-like deployment |

## 6. Baseline checks ที่รันจริง

| คำสั่ง/การตรวจ | ผล |
|---|---|
| `git status --short --branch`, `git log -1 --oneline` | branch ตรงกับ session; baseline commit เป็น `07aed29` |
| ตรวจ tool versions และ executable | ได้ผลตาม environment inventory ข้างต้น |
| ตรวจ listening TCP ports | เห็น 111, 49983, 22; ไม่มี service ports ของ DB/Redis ใน snapshot นี้ |
| ตรวจรายการไฟล์ใน repo ก่อนเริ่ม | ไม่มี source/test/config runtime; พบ README อ้างถึงไฟล์ plan ที่ยังไม่อยู่ใน repo |
| `python3 -m json.tool config/event-schema.json` | ผ่าน: JSON parse ได้ |
| `python3 -m json.tool examples/worker-event.json` | ผ่าน: JSON parse ได้ |
| ตรวจ JSON Schema กับ payload ด้วย schema-aware validator | ยังไม่รัน: ไม่มี test harness/dependency; จะเพิ่มและรันใน Phase 1 |
| ตรวจ YAML syntax ของ `config/team.example.yaml` | ยังไม่รัน: ไม่มี YAML validator ที่ยืนยันได้; ไม่ติดตั้ง dependency ใน discovery |
| unit/integration/E2E/CI | ไม่มี suite/config ให้รัน |

## 7. Phase 1 implementation plan (เสนอ)

1. **ยืนยัน ADR และ target deployment** — เจ้าของเลือก hybrid/Proxmox แล้ว; ยืนยัน Linux VM guest boundary, auth provider, secret store, DB/Redis hosting, repository path model และ model providers ที่อนุญาตก่อน production integration.
2. **กำหนด monorepo/toolchain** — Python API/orchestrator + TypeScript dashboard; เลือก lockfile/package manager, format/lint/typecheck/test; pin versions และสร้าง `.env.example` ที่ไม่มี secret.
3. **สร้าง vertical slice ที่ไม่ใช้ agent execution** — health/readiness endpoints, config validation, project/task read-only model, OpenAPI/contracts, migration baseline.
4. **Compose dev services (เฉพาะเมื่อ Docker target พร้อม)** — Postgres/Redis/API/dashboard, health checks, volume และ network แบบ least privilege; ห้าม mount host drive ทั้งหมด.
5. **CI & baseline evidence** — JSON Schema validation, Python/TS checks, unit tests, dependency/secret scan; CI ห้าม deploy.
6. **ตรวจ security/reproducibility** — fresh setup, test isolated config, ensure logs redact, document rollback และ known gaps.

### Acceptance tests สำหรับ Phase 1

- setup จาก clean checkout ทำซ้ำได้และ versions ตรง lockfiles.
- API health/readiness แยกสถานะ DB/Redis ได้; ไม่มี secret ใน response/log.
- event schema ปฏิเสธ envelope ที่ผิดและยอมรับ `examples/worker-event.json`.
- CI รัน lint/typecheck/unit/smoke ได้โดยไม่ต้องมี credentials จริง.
- Compose (เมื่อ target รองรับ) health-check service ได้ และไม่มีการ expose DB/Redis สู่ public interface โดยไม่จำเป็น.
- production deploy ยังคงปิดใช้งาน.

## 8. Blockers / สิ่งที่ต้องได้จากเจ้าของก่อน production integration

- **ยืนยันแล้ว:** target run mode เป็น hybrid/Proxmox.
- **ข้อเสนอ:** รัน Compose ใน Linux VM แยกบน Proxmox ไม่ใช่บน hypervisor host; ใช้ private network และให้ API/dashboard bind loopback; Windows/VS Code เชื่อมผ่าน secure project-scoped tunnel/bridge หลังมี identity/TLS.
- ต้องระบุ network topology, tunnel/TLS termination, DNS/hostname, patching/backup owner และข้อจำกัด CPU/RAM ของ Linux VM.
- อนุมัติ ADR-001 ถึง ADR-005 หรือระบุ stack ที่ต้องการเปลี่ยน.
- กำหนด identity provider และนโยบาย login/ผู้ใช้/สมาชิกโครงการ.
- ระบุ model/local endpoint และ connector ที่อนุญาตโดยไม่ส่ง API key เข้ามาใน chat/repo.
- ระบุ repositories สำหรับ pilot และ path ที่อนุญาต; ณ ตอนนี้มีเฉพาะ plan repo ใน sandbox.
- ยืนยัน budget/cost limits และ retention ของ logs/events/audit.

## 9. สถานะและ next step

**งาน Phase 0 ที่ทำเสร็จ:** ตรวจ repository/runtime ที่เข้าถึงได้, บันทึกข้อจำกัด, คัดลอกชุดแผนต้นฉบับ, จัดทำ threat inventory และข้อเสนอ ADR/backlog; ต่อมาได้เลือก target hybrid/Proxmox และ scaffold Phase 1 บางส่วน.
**Phase 0 target sign-off:** เลือก hybrid/Proxmox แล้ว; รายละเอียด ADR, network, identity และ model integration ยังเป็นข้อเสนอ/ต้องยืนยันก่อน production integration.
**คำสั่งขั้นถัดไป:** ตรวจ `docs/PHASE_1_REPORT.md`; รัน dev stack ใน Linux VM บน Proxmox ที่มี Docker แล้วเก็บหลักฐาน `compose config/build/up/health`. คง worker shell และ production deployment เป็น disabled; ต้องออกแบบ network/identity/model provider ก่อนเชื่อมระบบจริง.
