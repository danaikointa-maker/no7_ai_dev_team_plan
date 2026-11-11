# No7 AI Dev Team V2 — Implementation Package

ชุดโครงสร้างและโค้ดตั้งต้น (ไม่ใช่ระบบที่ติดตั้งเสร็จแล้ว) สำหรับ VS Code + AI Coding Agents

> สถานะ ณ 2026-11-10: Phase 1 foundation และส่วนหนึ่งของ Phase 2 ถูกสร้างและทดสอบในเครื่องแล้ว
> แต่ยังไม่มี task orchestration/worker, ยังไม่มีหน้า login และยังไม่ได้ยืนยัน Compose บนเครื่องเป้าหมาย
> ทุกอย่างที่อ้างว่าทำแล้วในไฟล์นี้ตรวจสอบได้ด้วยคำสั่งในหัวข้อ “การตรวจสอบ”

## สถานะปัจจุบัน (สิ่งที่ใช้งานได้จริงวันนี้)

**API (`apps/api`, FastAPI)**
- `GET /health/live`, `GET /health/ready`, `GET /api/v1/status` — readiness ตรวจ database/redis และรายงานว่าตั้ง OIDC ไว้หรือไม่
- `GET /api/v1/me` — ตัวตนของผู้เรียก (ต้องมี bearer token ที่ผ่านการตรวจ)
- tenant/workspace registry + membership ใต้ `/api/v1/tenants` (สร้าง/อ่าน/แก้ชื่อ/เปลี่ยนสถานะ, members, transfer owner, audit)
- project registry + project roles ใต้ `/api/v1/projects` (รวม `?tenant_id=`, members, audit)
- `GET /api/v1/platform/tenants` และ `/api/v1/platform/audit` — สำหรับ super admin เท่านั้น (คนอื่นได้ 403 `super_admin_required`)
- OIDC RS256 verification แบบ fail-closed: ถ้ายังไม่ตั้ง `NO7_OIDC_ISSUER`/`NO7_OIDC_AUDIENCE`/`NO7_OIDC_JWKS_URL` เส้นทางที่ต้องยืนยันตัวตนจะตอบ 503 `identity_provider_not_configured` และตอบ 401 `invalid_identity_token` เมื่อ token ไม่ผ่าน — ไม่มีการลดระดับสิทธิ์ให้ผ่านได้
- audit log ทุกครั้งที่เปลี่ยนสถานะสำคัญ, Alembic migrations (head: `20261110_06_optional_audit_actor`)

**แดชบอร์ด (`apps/dashboard`, React + Vite)**
- Readiness panel: เรียก `/health/live`, `/health/ready`, `/api/v1/status` ทุก 30 วินาที
- **Operator registry panel**: วาง bearer token ของ super admin แล้วอ่าน `GET /api/v1/platform/tenants`
  - token อยู่ในหน่วยความจำของ component เท่านั้น — ไม่มี `localStorage`/`sessionStorage`/cookie, ไม่ขึ้นใน URL, ไม่แสดงบนจอ, ไม่ถูก log, หายเมื่อรีเฟรชหรือกด “ล้าง token”
  - ส่ง token เฉพาะตอนกดปุ่ม (การ poll readiness ไม่ส่ง) และไม่ดึงข้อมูลอัตโนมัติ
  - ถูกปฏิเสธ → แสดงรหัสที่ API ตอบกลับมาตรง ๆ (`super_admin_required`, `user_not_provisioned`, `invalid_identity_token`, `identity_provider_not_configured`, `database_not_configured`) ไม่ใช่ตารางว่างที่ดูเหมือน “ไม่มีข้อมูล”
- **Projects panel**: ใช้ token ตัวเดียวกันเรียก `GET /api/v1/projects?limit=50` ซึ่งจำกัดตาม membership ของผู้เรียก จึงแยกได้ว่า “token นี้ยังไม่เห็นโปรเจกต์” ≠ “ถูกปฏิเสธ” ≠ “ยังไม่ได้ใส่ token”

**เครื่องมือ operator (`scripts/`)**
- `dev.sh` — ยก stack development ด้วย Compose
- `smoke_check.py` — ตรวจ health/status หลัง bring-up และ `--check-fail-closed` ยืนยันว่าเส้นทางที่ต้องยืนยันตัวตนปฏิเสธจริง (ไม่มี write probe)
- `provision_user.py` — provision/แก้ไข/ปิดบัญชีผู้ใช้ และ `--list` ดูรายการที่ provision ไว้ (ใช้ DB อย่างเดียว จึงใช้ได้แม้ IdP ยังตั้งไม่เสร็จ)
- `onboard_project.py` — ตรวจ manifest ของโปรเจกต์ก่อน onboard (ยังไม่ clone/แก้ไฟล์โปรเจกต์)
- `db_maintenance.py` — dump/verify/restore ฐานข้อมูล development เท่านั้น

**การทดสอบและ CI**
- `pytest -q` → 178 passed, 1 skipped
- แดชบอร์ดมี test ชุดแรกด้วย `node --test` (5 tests) ครอบ helper ที่แตะ token/การแปลง error code
- `ruff check` / `ruff format --check` / `pip check` / `npm audit --audit-level=moderate` สะอาด
- CI 2 job: `python` (lint + pytest) และ `dashboard` (`npm ci` → `npm audit` → `npm run dashboard:test` → build)

**ยังไม่มี (อย่าถือว่ามี)**
- OIDC issuer จริง + หน้า login/session ฝั่งเบราว์เซอร์ → ผู้ใช้จริงยัง sign in เองไม่ได้ (การวาง token ในแดชบอร์ดเป็นขั้นตอน manual)
- Task orchestration, worker execution, model routing, skills/memory/approvals, event ingestion
- การยืนยัน Compose/PostgreSQL 16, backup→restore drill และ TLS/reverse proxy บน Proxmox
- การ onboard โปรเจกต์จริง (D-05), distributed rate limiter, metrics/log shipping, DB RLS, audit retention (ADR-006)

## โครงสร้างโปรเจกต์

```
apps/api/            FastAPI app (no7_api/) + tests/ (pytest)
apps/dashboard/      React + Vite dashboard (src/App.tsx, src/operator.ts + operator.test.ts)
infra/compose.yaml   dev-only Compose topology (API, PostgreSQL, Redis, dashboard)
infra/migrations/    Alembic migrations
config/              team.example.yaml (validator ทดสอบได้ แต่ยังไม่ใช่ runtime config จริง)
scripts/             dev.sh, smoke_check.py, provision_user.py, onboard_project.py, db_maintenance.py
docs/                รายงาน Phase, ADR, runbook, security notes, backlog
prompts/             prompt ชุด orchestrator/phase สำหรับ AI agent
examples/            ตัวอย่าง event/team config
```

## เริ่มต้นใช้งาน (สำหรับคนที่ทำแผนนี้ต่อ)
1. สำรองข้อมูล และเปิดโฟลเดอร์ `no7_ai_dev_team_plan` ใน VS Code
2. อ่าน `docs/01_MASTER_BLUEPRINT.md`, `docs/02_PHASE_PLAN.md`, `docs/03_ACCEPTANCE_AND_SECURITY.md`
3. เปิด AI Chat แล้วส่งเนื้อหา `prompts/00_MASTER_ORCHESTRATOR_PROMPT.md`
4. ส่งคำสั่ง `prompts/01_PHASE_0_DISCOVERY.md` เพื่อทำ Phase 0 ตรวจเครื่องและไฟล์ก่อน
5. ให้ AI ทำตาม Phase 1 เป็นต้นไป โดยเปลี่ยนแปลงครั้งละส่วนและทดสอบทุกครั้ง
6. ไฟล์ `.github/agents/no7-planner.agent.md` ใช้เป็น Custom Agent ตัวอย่าง ใน VS Code ที่รองรับรูปแบบนี้
7. `config/team.example.yaml` มี validator เบื้องต้นและ event schema มี JSON Schema validator; ยังเป็นตัวอย่างต้นแบบ ไม่ใช่ runtime configuration ที่พร้อมใช้จริง

## ทดลองรันในเครื่อง (development only)
1. ติดตั้ง Docker Engine + Docker Compose plugin ใน Linux VM แยกบน Proxmox (ไม่ลง workload บน hypervisor host โดยตรง)
2. คัดลอก `.env.example` เป็น `.env` แล้วตั้งรหัสผ่าน local-only ที่แข็งแรง ห้ามใช้ค่านี้ใน production
3. รัน `./scripts/dev.sh`
4. เปิด `http://127.0.0.1:5173`; API ใช้ `http://127.0.0.1:8000/health/live`

Compose จะรัน migration ก่อน API และเปิดพอร์ตบน loopback เท่านั้น; **อย่าเปิดตรงสู่ Internet**. `NO7_OIDC_ISSUER`, `NO7_OIDC_AUDIENCE`, `NO7_OIDC_JWKS_URL` ต้องชี้ไปยัง IdP HTTPS ที่องค์กรเลือก และผู้ใช้ต้องถูก provision ใน DB ก่อนใช้ `/api/v1/projects`; หากยังไม่ตั้งค่า API จะปฏิเสธเส้นทางที่ป้องกันไว้. หลังตั้งค่า OIDC แล้ว operator สามารถ provision ผู้ใช้ผ่าน `docker compose --env-file .env -f infra/compose.yaml exec api python /app/scripts/provision_user.py --subject '<OIDC_SUB>' --email '<VERIFIED_EMAIL>' --display-name '<NAME>'` โดยไม่ต้องใส่ bearer token หรือรหัสผ่านใน command. สำหรับ hybrid/Proxmox ต้องออกแบบ TLS, authentication, secure tunnel, firewall, backup/restore และการติดตั้ง bridge ฝั่ง Windows ก่อนเชื่อมเครื่องจริง. ตอนนี้ Docker ไม่มีใน sandbox จึงยังยืนยันการรัน Compose end-to-end ไม่ได้.

## การตรวจสอบ (รันเองได้ทั้งหมด)

```bash
# backend
python3 -m venv .venv && .venv/bin/pip install -q -r requirements-dev.lock
.venv/bin/python -m ruff check apps/api scripts
.venv/bin/python -m ruff format --check apps/api scripts
.venv/bin/python -m pytest -q          # 178 passed, 1 skipped
.venv/bin/python -m pip check

# dashboard (ติดตั้ง dependency ที่ root เพราะเป็น npm workspace)
npm ci && npm run dashboard:test       # 5 tests (node --test)
npm run dashboard:build                # tsc -b && vite build
npm audit --audit-level=moderate
```

รันเฉพาะ API ในเครื่องโดยไม่ใช้ Compose (เหมาะกับ debug):

```bash
PYTHONPATH=apps/api .venv/bin/python -m uvicorn no7_api.main:app --port 8000
```

## เอกสาร
- `docs/PHASE_0_REPORT.md` — ผลสำรวจ repository และ runtime ที่เข้าถึงได้ พร้อมข้อจำกัดและรายการที่รอเจ้าของยืนยัน
- `docs/ARCHITECTURE_DECISIONS.md` — ADR ที่เสนอไว้ (ยังไม่อนุมัติครบทุกฉบับ)
- `docs/IMPLEMENTATION_BACKLOG.md` — งานเรียงตาม dependency ตั้งแต่ Phase 1–10 พร้อมสถานะและสิ่งที่ยังบล็อก
- `docs/PHASE_1_REPORT.md` — ผล scaffold Phase 1 และข้อจำกัด Compose/Proxmox
- `docs/PHASE_2_REPORT.md` — tenant/project registry, RBAC/OIDC, migrations, ผลทดสอบ และ blockers
- `docs/DEV_DATABASE_BACKUP.md` — helper dump/verify/restore สำหรับฐานข้อมูล development เท่านั้น พร้อม safety gate
- `docs/SECURITY_NOTES.md` — มาตรการความปลอดภัยที่บังคับใช้จริงใน build นี้ อยู่ที่ไฟล์ไหน และช่องว่างที่ยังเปิด
- `docs/OPERATOR_RUNBOOK.md` — งานของ operator ที่มีอยู่จริง: บัญชีผู้ใช้, คำสั่ง audit, backup/restore, แผง registry ในแดชบอร์ด และช่องว่างที่ยังเปิด
- `docs/PROJECT_ONBOARDING.md` — ขั้นตอนและขอบเขตของ `scripts/onboard_project.py` ก่อน onboard โปรเจกต์จริง
- `docs/COMPOSE_BRINGUP.md` — ลำดับ bring-up บนเครื่องเป้าหมาย (`docker compose up` → `alembic upgrade head` → `scripts/smoke_check.py`) พร้อมหลักฐานที่ต้องเก็บ (เขียนไว้ ยังไม่ได้รัน)

## ขอบเขต
- Multi-project AI Software Development Team
- Worker orchestration, model routing, skills, memory, approvals
- Animated Virtual Office 2.5D ที่สะท้อนสถานะจริง
- Dashboard, Task Board, QA, Logs, History, Cost, Replay

## หลักความปลอดภัย
- ไม่เปิดทางให้โมเดลรัน Shell/Deploy/ลบข้อมูลโดยไม่มีนโยบายสิทธิ์
- ห้ามแสดงสถานะจำลองเป็นสถานะจริง — แดชบอร์ดแสดงเฉพาะข้อมูลที่ API ส่งกลับมา ไม่มีตัวเลขหรือแถวที่สร้างขึ้นเอง
- token ของ operator อยู่ในหน่วยความจำของแท็บเท่านั้น ไม่ถูกเก็บถาวรและไม่ถูกส่งโดยอัตโนมัติ
- ใช้ worktree แยกงาน ไม่ให้ AI แก้ไฟล์ร่วมกันโดยตรง
- ปิดใช้งาน production deployment โดยค่าเริ่มต้น

## แนะนำติดตั้งในเครื่อง
โฟลเดอร์ส่วนกลาง เช่น `C:\\app\\no7-ai-team` และเชื่อมโปรเจกต์ด้วย `NO7_TEAM_HOME` + project registry โดยไม่ hardcode path.
