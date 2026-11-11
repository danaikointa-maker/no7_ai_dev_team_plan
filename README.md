# No7 AI Dev Team V2 — Implementation Package

โครงแผนพัฒนา (ไม่ใช่ระบบที่ติดตั้งสำเร็จ) สำหรับ VS Code + AI Coding Agents

## เริ่มต้นใช้งาน
1. สำรองข้อมูล และเปิดโฟลเดอร์ `no7_ai_dev_team_plan` ใน VS Code
2. อ่าน `docs/01_MASTER_BLUEPRINT.md`, `docs/02_PHASE_PLAN.md`, `docs/03_ACCEPTANCE_AND_SECURITY.md`
3. เปิด AI Chat แล้วส่งเนื้อหา `prompts/00_MASTER_ORCHESTRATOR_PROMPT.md`
4. ส่งคำสั่ง `prompts/01_PHASE_0_DISCOVERY.md` เพื่อทำ Phase 0 ตรวจเครื่องและไฟล์ก่อน
5. ให้ AI ทำตาม Phase 1 เป็นต้นไป โดยเปลี่ยนแปลงครั้งละส่วนและทดสอบทุกครั้ง
6. ไฟล์ `.github/agents/no7-planner.agent.md` ใช้เป็น Custom Agent ตัวอย่าง ใน VS Code ที่รองรับรูปแบบนี้
7. `config/team.example.yaml` มี validator เบื้องต้นและ event schema มี JSON Schema validator; ยังเป็นตัวอย่างต้นแบบ ไม่ใช่ runtime configuration ที่พร้อมใช้จริง

## เอกสาร Phase 0
- `docs/PHASE_0_REPORT.md` — ผลสำรวจ repository และ runtime ที่เข้าถึงได้ พร้อมข้อจำกัดและรายการที่รอเจ้าของยืนยัน
- `docs/ARCHITECTURE_DECISIONS.md` — ADR ที่เสนอไว้ (ยังไม่อนุมัติ)
- `docs/IMPLEMENTATION_BACKLOG.md` — งานเรียงตาม dependency ตั้งแต่ Phase 1–10
- `docs/PHASE_1_REPORT.md` — ผล scaffold Phase 1 และข้อจำกัด Compose/Proxmox
- `docs/PHASE_2_REPORT.md` — project registry, RBAC/OIDC, migrations, tests และ blockers
- `docs/DEV_DATABASE_BACKUP.md` — development-only PostgreSQL dump/restore helper, safety gates and validation boundaries
- `docs/SECURITY_NOTES.md` — which security controls are enforced in this build, where they live, and which gaps are still open
- `docs/OPERATOR_RUNBOOK.md` — operator tasks that exist today: accounts, audit queries, backup create/verify/restore, and the gaps that are still open
- `docs/COMPOSE_BRINGUP.md` — the exact bring-up order for the target VM (`docker compose up` → `alembic upgrade head` → `scripts/smoke_check.py`), with the evidence to record; documented, not run

> ระบบยังอยู่ระหว่างพัฒนา: Phase 1 foundation และส่วนหนึ่งของ Phase 2 ถูก scaffold แล้ว แต่ Compose ยังไม่ได้ทดสอบ end-to-end และยังไม่มี task orchestration/worker ที่พร้อมใช้งาน

## สถานะการพัฒนา
- Phase 0 discovery เสร็จใน sandbox; deployment target ที่เจ้าของเลือกคือ hybrid/Proxmox
- Phase 1 foundation: FastAPI health/status API, event/team config validation, React dashboard และ dev-only Compose topology
- Phase 2 foundation: tenant/workspace registry and memberships, tenant-scoped projects and project roles, audit records, Alembic backfill migration, and fail-closed OIDC RS256 bearer-token verification; locally tested, but PostgreSQL/Compose target validation remains outstanding
- ยังไม่มีหน้า login/OIDC callback, user provisioning UI, task orchestration, worker execution, event ingestion หรือ production-ready deployment

## ทดลองรันในเครื่อง (development only)
1. ติดตั้ง Docker Engine + Docker Compose plugin ใน Linux VM แยกบน Proxmox (ไม่ลง workload บน hypervisor host โดยตรง)
2. คัดลอก `.env.example` เป็น `.env` แล้วตั้งรหัสผ่าน local-only ที่แข็งแรง ห้ามใช้ค่านี้ใน production
3. รัน `./scripts/dev.sh`
4. เปิด `http://127.0.0.1:5173`; API ใช้ `http://127.0.0.1:8000/health/live`

Compose จะรัน migration ก่อน API และเปิดพอร์ตบน loopback เท่านั้น; **อย่าเปิดตรงสู่ Internet**. `NO7_OIDC_ISSUER`, `NO7_OIDC_AUDIENCE`, `NO7_OIDC_JWKS_URL` ต้องชี้ไปยัง IdP HTTPS ที่องค์กรเลือก และผู้ใช้ต้องถูก provision ใน DB ก่อนใช้ `/api/v1/projects`; หากยังไม่ตั้งค่า API จะปฏิเสธเส้นทางที่ป้องกันไว้. หลังตั้งค่า OIDC แล้ว operator สามารถ provision ผู้ใช้ผ่าน `docker compose --env-file .env -f infra/compose.yaml exec api python /app/scripts/provision_user.py --subject '<OIDC_SUB>' --email '<VERIFIED_EMAIL>' --display-name '<NAME>'` โดยไม่ต้องใส่ bearer token หรือรหัสผ่านใน command. สำหรับ hybrid/Proxmox ต้องออกแบบ TLS, authentication, secure tunnel, firewall, backup/restore และการติดตั้ง bridge ฝั่ง Windows ก่อนเชื่อมเครื่องจริง. ตอนนี้ Docker ไม่มีใน sandbox จึงยังยืนยันการรัน Compose end-to-end ไม่ได้.

## ขอบเขต
- Multi-project AI Software Development Team
- Worker orchestration, model routing, skills, memory, approvals
- Animated Virtual Office 2.5D ที่สะท้อนสถานะจริง
- Dashboard, Task Board, QA, Logs, History, Cost, Replay

## หลักความปลอดภัย
- ไม่เปิดทางให้โมเดลรัน Shell/Deploy/ลบข้อมูลโดยไม่มีนโยบายสิทธิ์
- ห้ามแสดงสถานะจำลองเป็นสถานะจริง
- ใช้ worktree แยกงาน ไม่ให้ AI แก้ไฟล์ร่วมกันโดยตรง
- ปิดใช้งาน production deployment โดยค่าเริ่มต้น

## แนะนำติดตั้งในเครื่อง
โฟลเดอร์ส่วนกลาง เช่น `C:\\app\\no7-ai-team` และเชื่อมโปรเจกต์ด้วย `NO7_TEAM_HOME` + project registry โดยไม่ hardcode path.
