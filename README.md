# No7 AI Dev Team V2 — Implementation Package

ชุดโครงสร้างและโค้ดตั้งต้นสำหรับ **VS Code + AI Coding Agents** เพื่อสร้าง "ทีมพัฒนาซอฟต์แวร์ AI" แบบหลายโปรเจกต์
วันนี้โปรเจกต์นี้มี **registry ของ tenant/project, RBAC/OIDC แบบ fail-closed, audit log และแดชบอร์ดผู้ดูแล** ที่รันและทดสอบได้จริงในเครื่อง
แต่ยัง **ไม่ใช่** ระบบที่ติดตั้งเสร็จแล้ว: ยังไม่มี worker/orchestration, ยังไม่มีหน้า login และยังไม่ได้ยืนยัน Compose บนเครื่องเป้าหมาย

> ทุกอย่างที่ไฟล์นี้อ้างว่าทำแล้ว ตรวจสอบได้ด้วยคำสั่งในหัวข้อ [การทดสอบและ CI](#10-การทดสอบและ-ci)
> ข้อความภาษาไทยในหัวข้อ [ข้อจำกัดที่ยังไม่ปิด](#12-ข้อจำกัดที่ยังไม่ปิด-do-not-claim) คือรายการที่ **ยังไม่ได้ทำ** — กรุณาอย่าถือว่ามี

## สารบัญ
1. [ภาพรวม](#1-ภาพรวม)
2. [สถาปัตยกรรม](#2-สถาปัตยกรรม)
3. [โครงสร้างไดเรกทอรี](#3-โครงสร้างไดเรกทอรี)
4. [โมเดลข้อมูลและสิทธิ์](#4-โมเดลข้อมูลและสิทธิ์)
5. [API ที่มีจริง](#5-api-ที่มีจริง)
6. [แดชบอร์ด](#6-แดชบอร์ด)
7. [สคริปต์สำหรับ operator](#7-สคริปต์สำหรับ-operator)
8. [การติดตั้ง](#8-การติดตั้ง)
9. [วิธีใช้งาน (walkthrough)](#9-วิธีใช้งาน-walkthrough)
10. [การทดสอบและ CI](#10-การทดสอบและ-ci)
11. [ความปลอดภัย](#11-ความปลอดภัย)
12. [ข้อจำกัดที่ยังไม่ปิด (do not claim)](#12-ข้อจำกัดที่ยังไม่ปิด-do-not-claim)
13. [เอกสารในโปรเจกต์](#13-เอกสารในโปรเจกต์)
14. [แผนงานต่อไป](#14-แผนงานต่อไป)
15. [การร่วมพัฒนาและสัญญาอนุญาต](#15-การร่วมพัฒนาและสัญญาอนุญาต)

---

## 1. ภาพรวม

| คำถาม | คำตอบสั้น ๆ |
| --- | --- |
| นี่คืออะไร | ฐานราก (foundation) ของแพลตฟอร์มจัดการหลายโปรเจกต์ + ทีม AI: identity, tenant/workspace, project registry, สิทธิ์, audit, dashboard และเครื่องมือ operator |
| สถานะ | Phase 1 foundation เสร็จ + Phase 2 ส่วน registry/RBAC/OIDC/audit เสร็จและทดสอบในเครื่อง (196 tests) |
| ยังไม่มีอะไร | worker/orchestration, หน้า login/session, Compose ที่ยืนยันแล้วบน Proxmox, TLS/reverse proxy, metrics, RLS, retention |
| รันที่ไหนได้ | Linux VM (แนะนำ); ทุกพอร์ตผูกกับ loopback เท่านั้น — **ห้ามเปิดสู่อินเทอร์เน็ต** |
| ภาษา | เอกสาร/คอมมิต/PR เป็นภาษาไทย; โค้ด ตัวแปร และชื่อฟังก์ชันเป็นภาษาอังกฤษ |

## 2. สถาปัตยกรรม

```
                        ┌──────────────────────────────────────────┐
   ผู้ใช้/operator ────► │  apps/dashboard (React 19 + Vite 6)      │
   (เบราว์เซอร์)        │  • Readiness panel  (poll 30s)           │
                        │  • Operator registry panel (token ใน RAM)│
                        │  • Projects panel                        │
                        └───────────────┬──────────────────────────┘
                                        │ fetch relative /api/v1/...
                                        │ (dev: Vite proxy → API)
                        ┌───────────────▼──────────────────────────┐
   OIDC IdP ─── JWKS ──►│  apps/api (FastAPI, Python 3.11)         │
   (ยังไม่ตั้งค่า)      │  main.py → middleware → routers          │
                        │  ├─ request_context  (X-Request-ID, log) │
                        │  ├─ auth            (RS256, fail-closed) │
                        │  ├─ policy          (tenant/project RBAC)│
                        │  ├─ tenants / projects / platform routers│
                        │  ├─ audit           (ทุก mutation)       │
                        │  └─ rate_limit      (single-process)     │
                        └───────┬───────────────────────┬──────────┘
                                │ SQLAlchemy async      │ (เตรียมไว้)
                        ┌───────▼────────┐     ┌────────▼─────────┐
                        │ PostgreSQL 16  │     │ Redis 7          │
                        │ 6 ตาราง        │     │ readiness + อนาคต │
                        │ Alembic migrate│     └──────────────────┘
                        └────────────────┘
```

**ชั้นการทำงาน (จากคำขอหนึ่งครั้ง ไปจนถึงข้อมูล)**

1. **Dashboard** — เรียบง่ายโดยตั้งใจ: ไม่มี state store, ไม่มี router, ไม่มี session เก็บ token ไม่ได้ เรียก API ด้วย relative path เท่านั้น (`/api/v1/...`) เบราว์เซอร์จึงไม่เคยต้องรู้ที่อยู่ backend
2. **Middleware** — `RequestContextMiddleware` ให้ `X-Request-ID` ทุก response (รับค่าจาก client เฉพาะเมื่อตรง pattern `[A-Za-z0-9._-]{8,64}`), log แบบไม่เกินข้อมูลที่ปลอดภัย, และติด security headers (`no-store`, `nosniff`, `DENY`, `no-referrer`)
3. **Auth dependency** — `get_current_user` เป็นจุดเดียวที่ตรวจ token: ตรวจว่า OIDC ถูกตั้งค่าหรือยัง → ต้องมี bearer → เช็ค failure limiter (Redis ถ้าตั้ง `NO7_REDIS_URL`, ไม่งั้น in-process) → ตรวจ RS256 กับ JWKS → ตรวจ `sub`/`email_verified` → หา user ที่ provision แล้ว ข้อผิดพลาดทุกแบบตอบด้วย **รหัสคงที่** ที่ไม่รั่วข้อมูล
4. **Policy** — สิทธิ์ถูกตรวจในระดับ tenant และ project โดยอ่านจาก membership ที่ยัง active; super admin ข้ามการตรวจ membership แต่ไม่ข้ามการยืนยันตัวตน
5. **Audit** — ทุกการเปลี่ยนสถานะเขียนแถว audit ที่ผูก `tenant_id`/`project_id`/`actor_user_id` และ `details.request_id`
6. **Storage** — PostgreSQL เป็นแหล่งข้อมูลจริง ผ่าน SQLAlchemy async; Redis ใช้ใน readiness และเป็นที่สำหรับงานถัดไป

**ตัวอย่างเส้นทางของคำขอ** (`GET /api/v1/platform/tenants?status=suspended`)

```
เบราว์เซอร์ ── Authorization: Bearer <token> ──► get_current_user
                                                 ├─ OIDC ยังไม่ตั้ง? → 503 identity_provider_not_configured
                                                 ├─ ไม่มี token?     → 401 bearer_token_required
                                                 └─ token ผิด?       → 401 invalid_identity_token
                                                       │ ผ่าน
                                                       ▼
                                        global_role != super_admin → 403 super_admin_required
                                                       │ ผ่าน
                                                       ▼
                                        SELECT tenants + นับ members/projects → 200 JSON
```

## 3. โครงสร้างไดเรกทอรี

```
apps/api/                 FastAPI service
  no7_api/main.py           app factory, lifespan (log readiness, validate config, warn OIDC), routers, headers
  no7_api/settings.py       pydantic-settings, ทุกตัวแปรขึ้นต้นด้วย NO7_
  no7_api/auth.py           OIDC RS256 verification, current user, refusal codes, failure log + request id
  no7_api/policy.py         tenant_role / project_role / require_*
  no7_api/tenants.py        /api/v1/tenants (tenant, members, transfer-owner, audit)
  no7_api/projects.py       /api/v1/projects (project, members, status, audit)
  no7_api/platform.py       /api/v1/platform/tenants + /api/v1/platform/audit (super admin)
  no7_api/audit.py          เขียน/อ่าน audit rows, ตัวกรองแบบ bounded
  no7_api/provisioning.py   provision/แก้ role/ปิดบัญชี (ใช้โดย CLI เท่านั้น)
  no7_api/onboarding.py     ตรวจ .no7/project.yaml แบบ read-only
  no7_api/db_maintenance.py backup/verify/restore (dev-only)
  no7_api/rate_limit.py     failure limiter: in-process (มีขอบเขต) หรือ Redis เมื่อตั้ง NO7_REDIS_URL
  no7_api/metrics.py        counter ขนาดเล็กสำหรับ /metrics (label จากชุดค่าคงที่เท่านั้น)
  no7_api/request_limits.py เพดานขนาด body/header
  no7_api/redaction.py      ล้างข้อมูลอ่อนไหว + attach_request_id
  tests/                    pytest (SQLite async + PostgreSQL migration test)
apps/dashboard/           React + Vite
  src/App.tsx               สามแผง: readiness, operator registry, projects
  src/operator.ts           helper บริสุทธิ์ที่ทดสอบได้ (header, error code, query, request id)
  src/operator.test.ts      node --test (7 tests)
infra/compose.yaml        dev topology: postgres, redis, migrate, api, dashboard (loopback เท่านั้น)
infra/migrations/         Alembic (head 20261110_06_optional_audit_actor)
config/team.example.yaml  ตัวอย่าง team config (validator ทดสอบได้, ยังไม่ใช่ runtime config จริง)
scripts/                  dev.sh, smoke_check.py, provision_user.py, onboard_project.py, db_maintenance.py
docs/                     รายงาน Phase, ADR, runbook, security notes, backlog, คู่มือ bring-up
prompts/                  prompt ชุด orchestrator/phase สำหรับ AI agent
examples/                 ตัวอย่าง event/team config
```

## 4. โมเดลข้อมูลและสิทธิ์

**ตาราง (6)**

| ตาราง | เก็บอะไร | กติกาสำคัญ |
| --- | --- | --- |
| `users` | บัญชีที่ provision จาก OIDC subject | `oidc_subject` และ `email` ไม่ซ้ำ, `global_role ∈ {user, super_admin}` |
| `tenants` | workspace/องค์กร | `status ∈ {active, suspended}` |
| `tenant_memberships` | user ↔ tenant | `role ∈ {owner, admin, member}`, ไม่ซ้ำต่อคู่, มี `is_active` |
| `projects` | โปรเจกต์ใน tenant | `status ∈ {registered, active, archived}`, `(tenant_id, id)` ไม่ซ้ำ |
| `project_memberships` | user ↔ project | `role ∈ {owner, developer, reviewer, viewer}`, FK ประกอบบังคับให้ user ต้องเป็นสมาชิก tenant เดียวกัน |
| `audit_logs` | ประวัติการเปลี่ยนแปลง | index ตาม tenant/project + เวลา + id, `details` ผ่าน `sanitize_audit_details` |

**กติกาเชิงพฤติกรรมที่บังคับใช้แล้ว**
- tenant ที่ `suspended` จะมองไม่เห็นสำหรับทุกคนยกเว้น super admin (เหมือนไม่มีอยู่) — แต่ super admin ยังเห็นจำนวน members/projects เพื่อตัดสินใจก่อน restore
- ต้องมี owner ที่ active อย่างน้อยหนึ่งคนเสมอ: ถอด/ปิด owner คนสุดท้ายไม่ได้
- project membership ต้องอ้างถึง tenant membership ที่ active (FK ประกอบ) จึงแตกกลุ่มข้าม tenant ไม่ได้
- super admin เห็นทุกอย่างแต่ไม่ใช่สมาชิก — `role` ของโปรเจกต์จึงเป็น `null` ในกรณีนั้น (แดชบอร์ดแสดงว่า "tenant admin")
- การอ่านรายการทั้งหมดมีขอบเขต: `limit` 1–200 (default 100) และ `offset` เสมอ

## 5. API ที่มีจริง

| กลุ่ม | เส้นทาง | หมายเหตุ |
| --- | --- | --- |
| Health/identity | `GET /health/live`, `GET /health/ready`, `GET /api/v1/status`, `GET /api/v1/me` | `/health/ready` ต้องได้ `available` ทุก dependency |
| Metrics | `GET /metrics` | Prometheus text; label มีแค่ status class / refusal code / limiter backend — ปิดใน production เว้นแต่ตั้ง `NO7_METRICS_ENABLED=true` |
| Tenants | `GET/POST /api/v1/tenants`, `GET/PATCH /api/v1/tenants/{id}`, `PATCH .../{id}/status` | ต้องเป็นสมาชิก/owner ตามกรณี |
| Tenant members | `GET/POST /api/v1/tenants/{id}/members`, `PATCH/DELETE .../members/{member_id}`, `POST .../transfer-owner` | ป้องกันการทิ้ง tenant ให้ไร้ owner |
| Tenant audit | `GET /api/v1/tenants/{id}/audit` | กรอง `action`, `actor_user_id`, `since`/`until` (รวมขอบทั้งสองด้าน), `request_id` |
| Projects | `GET/POST /api/v1/projects`, `GET/PATCH /api/v1/projects/{id}`, `PATCH .../{id}/status` | `?tenant_id=` สำหรับกรองในขอบเขตที่มองเห็น |
| Project members | `GET/POST /api/v1/projects/{id}/members`, `PATCH/DELETE .../members/{member_id}` | role 4 ระดับ |
| Project audit | `GET /api/v1/projects/{id}/audit` | เหมือน tenant audit |
| Platform (super admin) | `GET /api/v1/platform/tenants` (`?status=`), `GET /api/v1/platform/audit` | `403 super_admin_required` สำหรับคนอื่น |

รหัสข้อผิดพลาดที่ API ใช้ (คงที่ ใช้ในแดชบอร์ดและเอกสารได้)

| หมวด | รหัส |
| --- | --- |
| identity | `bearer_token_required`, `invalid_identity_token`, `identity_provider_not_configured`, `identity_provider_unavailable`, `user_not_provisioned`, `verified_email_required`, `too_many_authentication_failures`, `super_admin_required`, `database_not_configured` |
| tenant | `tenant_not_found`, `tenant_role_insufficient`, `tenant_suspended`, `tenant_membership_exists`, `tenant_member_not_found`, `active_tenant_member_not_found`, `transfer_tenant_owner_before_removal`, `transfer_tenant_owner_before_role_change`, `user_not_found`, `user_not_active` |
| project | `project_not_found`, `project_role_insufficient`, `project_archived`, `project_membership_exists`, `project_member_not_found`, `project_requires_an_active_owner`, `project_status_transition_not_allowed` |
| audit | `invalid_audit_window` (เช่น `since` อยู่หลัง `until`) |

## 6. แดชบอร์ด

| แผง | เรียกอะไร | พฤติกรรม |
| --- | --- | --- |
| Readiness | `/health/live`, `/health/ready`, `/api/v1/status` ทุก 30 วินาที | แสดง dependency ตามที่ API บอก; ค่าที่ไม่รู้จักเป็น `UNKNOWN` ไม่ใช่ `OK` |
| Operator registry | `GET /api/v1/platform/tenants?limit=…&status=…` | ต้องวาง bearer token; เลือกสถานะ `active`/`suspended` ได้ |
| Projects | `GET /api/v1/projects?limit=50` | ใช้ token ตัวเดียวกัน แสดงเฉพาะที่ token นั้นมองเห็น |

**กติกาของ token ในแดชบอร์ด (สำคัญ)**
- อยู่ในหน่วยความจำของ component เท่านั้น: ไม่เขียน `localStorage`/`sessionStorage`/cookie, ไม่ขึ้นใน URL, ไม่แสดงบนจอ, ไม่ถูก log
- ส่งเฉพาะเมื่อผู้ใช้สั่ง (กด "ใช้ token นี้" / "โหลดใหม่") — การ poll readiness ไม่ส่ง token และการเปลี่ยนตัวกรองก็ไม่ยิง request เอง
- รีเฟรชหน้าหรือกด "ล้าง token" = ล้างทิ้ง
- เมื่อโหลดสำเร็จ จะแสดงว่า token นี้เป็นของใคร (`GET /api/v1/me`: email, global role, สถานะบัญชี) — ถาม API ไม่ได้ถอด token ในเบราว์เซอร์
- เมื่อถูกปฏิเสธ: แสดงรหัสจาก API ตรง ๆ + `request id` ของ response นั้นเพื่อ grep ใน log ได้ — ไม่มีกรณีใดที่ตารางว่างถูกใช้แทนความผิดพลาด
- **นี่ไม่ใช่ระบบ login**: ผู้ใช้จริงยัง sign in เองไม่ได้ (ยังไม่มี IdP/หน้า login/session)

## 7. สคริปต์สำหรับ operator

```bash
# 1) ตรวจสุขภาพ API (อ่านอย่างเดียว ไม่เขียนอะไร)
PYTHONPATH=apps/api .venv/bin/python scripts/smoke_check.py --base-url http://127.0.0.1:8000 \
  --check-migrations --check-fail-closed --check-dashboard --dashboard-url http://127.0.0.1:5173

# 2) provision บัญชีจาก OIDC subject (ไม่ต้องใช้ token/รหัสผ่านใน command)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<OIDC_SUB>' --email '<VERIFIED_EMAIL>' --display-name '<NAME>'

# 3) ดูรายการบัญชีที่ provision ไว้ (ใช้ DB อย่างเดียว ใช้ได้แม้ IdP ยังไม่พร้อม)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py --list --limit 50

# 4) ตรวจ manifest โปรเจกต์ก่อน onboard (read-only: ไม่ clone ไม่เขียน ไม่รันคำสั่ง)
PYTHONPATH=apps/api .venv/bin/python scripts/onboard_project.py --repository /path/to/approved-repo

# 5) backup/verify/restore ฐานข้อมูล development เท่านั้น
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py backup

# 6) audit มีอยู่มากแค่ไหน (อ่านอย่างเดียว ไม่ลบ) — ใช้ประกอบการตัดสินใจ ADR-006
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py audit-age --older-than-days 365
```

`smoke_check.py` พิมพ์ JSON หนึ่งก้อนและ exit `1` เมื่อมีข้อใดผิด:
- `--check-migrations` ต้องมี database (เทียบ `alembic current` กับ head ของสคริปต์)
- `--check-fail-closed` ยิง protected `GET` 4 เส้นทางด้วย token ปลอมค่าคงที่ และผ่านเฉพาะเมื่อได้รหัสที่รู้จักบน `401/403/429/503` (ไม่ยิง write route เลย จึงสร้างข้อมูลไม่ได้แม้ auth จะพัง) — ถ้าเจอ `503 database_not_configured` จะรายงานเป็น `skipped` ไม่ใช่ `ok`
- `--check-dashboard` ตรวจคอนเทนเนอร์แดชบอร์ด: หน้าเว็บต้องมี mount point + module script และ `/health/live` ต้องตอบผ่าน proxy ของแดชบอร์ด (จับ `VITE_API_PROXY_TARGET` ที่ตั้งผิด)

## 8. การติดตั้ง

### 8.1 สิ่งที่ต้องมี
- Linux (แนะนำ Ubuntu) หรือ macOS; Python **3.11+**, Node **22**, npm
- ทางเลือกสำหรับ stack เต็ม: Docker Engine + Docker Compose plugin
- (อนาคต) OIDC provider ที่มี JWKS แบบ HTTPS — ถ้ายังไม่มี ระบบจะปฏิเสธทุกเส้นทางที่ต้องยืนยันตัวตน (ไม่ใช่ปล่อยผ่าน)

### 8.2 ทางที่ 1 — รันเฉพาะ API ในเครื่อง (เร็วที่สุด ไม่ต้องมี DB)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.lock
PYTHONPATH=apps/api .venv/bin/python -m uvicorn no7_api.main:app --port 8000 --reload
curl -s http://127.0.0.1:8000/health/live
```

โหมดนี้ `/health/ready` จะรายงาน dependency ไม่พร้อม และเส้นทางที่ต้องยืนยันตัวตนจะตอบ `503 database_not_configured` — เป็นพฤติกรรมที่ถูกต้อง (fail-closed) ไม่ใช่บั๊ก

### 8.3 ทางที่ 2 — Compose (development stack เต็ม)

```bash
cp .env.example .env       # ตั้ง NO7_POSTGRES_PASSWORD เป็นค่าที่แข็งแรง (local-only)
./scripts/dev.sh
# API:        http://127.0.0.1:8000/health/live
# Dashboard:  http://127.0.0.1:5173
```

`compose` ประกอบด้วย `postgres:16-alpine`, `redis:7-alpine`, `migrate` (รัน `alembic upgrade head` ก่อน API เริ่ม), `api`, `dashboard` — **ทุกพอร์ตผูกกับ 127.0.0.1 เท่านั้น**

### 8.4 ทางที่ 3 — เครื่องเป้าหมาย (Proxmox VM)

ทำตาม `docs/COMPOSE_BRINGUP.md` ทีละขั้น: เตรียม `.env` → `docker compose up` → `alembic upgrade head` → `scripts/smoke_check.py --check-migrations --check-fail-closed` แล้ว **เก็บหลักฐาน** (JSON ของ smoke check + `alembic current`) ไว้ในรายงาน
เอกสารนี้เขียนไว้ครบแต่ **ยังไม่ได้รันจริง** เพราะ sandbox ไม่มี Docker/PostgreSQL

### 8.5 ตัวแปรสภาพแวดล้อม (ทุกตัวขึ้นต้นด้วย `NO7_`)

| ตัวแปร | ใช้ทำอะไร | ค่าเริ่มต้น |
| --- | --- | --- |
| `NO7_ENVIRONMENT` | `development`/`production` (มีผลกับ `/docs`) | `development` |
| `NO7_EXPOSE_DOCS` | เปิด/ปิด `/docs`, `/openapi.json` | ปิดเองเมื่อ production |
| `NO7_DATABASE_HOST` / `_PORT` / `_USER` / `_PASSWORD` / `_NAME` | เชื่อม PostgreSQL (ต้องครบทั้ง 4 ตัวแรก + name) | ว่าง = ยังไม่ตั้งค่า |
| `NO7_REDIS_URL` | Redis (`redis://…`) — ใช้ทั้ง readiness และ **failure limiter แบบใช้ร่วมกันทุก process** | ว่าง = limiter เป็นแบบ in-process |
| `NO7_OIDC_ISSUER` / `NO7_OIDC_AUDIENCE` / `NO7_OIDC_JWKS_URL` | ตรวจ bearer token; ต้องครบทั้งสาม | ว่าง = ปฏิเสธทุกคำขอที่ต้องยืนยันตัวตน |
| `NO7_METRICS_ENABLED` | เปิด `/metrics` ใน production (ค่านี้ชนะค่าเริ่มต้น) | ปิดเองเมื่อ production |
| `NO7_CONFIG_PATH` | team config ที่ตรวจตอน startup | `config/team.example.yaml` |
| `NO7_POSTGRES_PASSWORD` | ใช้โดย Compose เท่านั้น | — (ต้องตั้งเอง) |

### 8.6 Migration

```bash
# ใน container
docker compose -f infra/compose.yaml --env-file .env exec -T api alembic upgrade head
# หรือในเครื่อง (ต้องมี NO7_DATABASE_* ครบ)
.venv/bin/python -m alembic upgrade head
```

head ปัจจุบัน: `20261110_06_optional_audit_actor` — ถ้า `alembic heads` ให้มากกว่าหนึ่ง head ให้หยุดและแก้ก่อน อย่ารัน `upgrade` มั่ว

## 9. วิธีใช้งาน (walkthrough)

1. **ตั้ง OIDC** (เมื่อมี IdP แล้ว) — ใส่ `NO7_OIDC_ISSUER`, `NO7_OIDC_AUDIENCE`, `NO7_OIDC_JWKS_URL` แล้วรีสตาร์ท API; startup log จะบอกว่าตั้งครบหรือไม่ (ไม่พิมพ์ค่าจริง)
2. **Provision บัญชี** — `scripts/provision_user.py --subject … --email … --display-name …`; ให้สิทธิ์แพลตฟอร์มด้วย `--promote` เฉพาะคนที่ควรเป็น `super_admin`
3. **สร้าง tenant** — `POST /api/v1/tenants` ด้วย token ของผู้ใช้; ผู้สร้างกลายเป็น `owner`
4. **เพิ่มสมาชิก** — `POST /api/v1/tenants/{id}/members` ด้วย role `owner`/`admin`/`member`
5. **สร้างโปรเจกต์** — `POST /api/v1/projects` (ต้องเป็นสมาชิก tenant) แล้วเพิ่ม project members ตาม role
6. **ตรวจย้อนหลัง** — `GET /api/v1/tenants/{id}/audit?since=…&until=…` หรือเปิดแผง registry ในแดชบอร์ด
7. **ตรวจสุขภาพระบบสม่ำเสมอ** — `scripts/smoke_check.py --check-fail-closed` ใน cron/หลัง deploy

ตัวอย่างด้วย curl (ต้องมี token จาก IdP จริง):

```bash
TOKEN='<bearer token>'
curl -fsS -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/api/v1/me
curl -fsS -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:8000/api/v1/platform/tenants?status=suspended"
```

## 10. การทดสอบและ CI

```bash
# backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.lock
.venv/bin/python -m ruff check apps/api scripts
.venv/bin/python -m ruff format --check apps/api scripts
.venv/bin/python -m pytest -q          # 196 passed, 1 skipped
.venv/bin/python -m pip check

# dashboard (dependency อยู่ที่ root เพราะเป็น npm workspace)
npm ci
npm run dashboard:test                 # 7 tests (node --test)
npm run dashboard:build                # tsc -b && vite build
npm audit --audit-level=moderate
```

CI (`.github/workflows/ci.yml`) มี 2 job: `python` (PostgreSQL 16 service + lint + pytest) และ `dashboard` (`npm ci` → `npm audit` → `dashboard:test` → build)
ชุดทดสอบครอบ: OIDC verification และรหัสปฏิเสธ, tenant/project isolation, RBAC, last-owner guard, audit windows (รวมขอบ), pagination bounds, provisioning rules, redaction, request context, migrations บน PostgreSQL จริง, smoke check และตัวช่วยของแดชบอร์ด

## 11. ความปลอดภัย

บังคับใช้จริงใน build นี้:
- **Fail-closed identity** — ไม่ตั้ง OIDC = ปฏิเสธ (503) ไม่ใช่ปล่อยผ่าน; token ผิด = 401; ไม่ provision = 403
- **Refusal logging** — ทุกการปฏิเสธ log รหัส + status + `request_id` เท่านั้น (ไม่ log token/subject/claims)
- **Correlation** — `X-Request-ID` ทุก response, รับจาก client เฉพาะที่ตรง pattern, ปรากฏใน audit row และใน log
- **Security headers** — `no-store`, `nosniff`, `X-Frame-Options: DENY`, `no-referrer`
- **Bounded everything** — `limit`/`offset` (1–200), body ไม่เกิน 64 KiB (เกิน = `413`), ความยาว token
  ไม่เกิน 8 KiB, failure limiter ที่มีขอบเขตจำนวน key และตัดรายการที่หมดอายุ
- **Failure limit ใช้ร่วมกันได้** — เมื่อตั้ง `NO7_REDIS_URL` ตัวนับความล้มเหลวอยู่ที่ Redis (แชร์ทุก process,
  key ถูก hash); ถ้า Redis ล่ม บังคับใช้ด้วยตัวนับใน process ต่อและ log เตือนนาทีละครั้ง — ไม่ปล่อยผ่าน
- **Log ที่อ่านได้จริง** — `no7_api.*` ทำงานที่ระดับ INFO และมี handler ของตัวเอง เพราะ uvicorn ปล่อย root
  logger ไว้ไม่มี handler (ก่อนหน้านี้บรรทัด startup/OIDC จึงถูกทิ้งในคอนเทนเนอร์)
- **Observability ขั้นแรก** — `/metrics` มี counter 3 ตัว (status class, refusal code, limiter backend) โดยไม่มี
  path/address/request id/token อยู่ในผลลัพธ์เลย และปิดใน production ตามค่าเริ่มต้น
- **Secrets** — `.env` ไม่ถูกคอมมิต, CLI ไม่รับ/ไม่พิมพ์ token, dump อยู่ใน `/backups/` ที่ถูก ignore
- **Dashboard token** — memory-only ตามหัวข้อ [แดชบอร์ด](#6-แดชบอร์ด)

## 12. ข้อจำกัดที่ยังไม่ปิด (do not claim)

- **OIDC จริง + หน้า login/session** — ไม่มี IdP ที่ตั้งค่าแล้ว ไม่มีหน้า login; การวาง token เองเป็นขั้นตอน manual
- **Worker/orchestration** — ยังไม่มี task queue, model routing, skills, memory, approvals, event ingestion
- **Compose/PostgreSQL 16 บน Proxmox** — ยังไม่ได้รัน end-to-end; backup→restore drill ก็ยังไม่ได้ทำ
- **Pilot repository (D-05)** — ยังไม่มี repo จริงที่ onboard; `onboard_project.py` เป็น read-only inspection เท่านั้น
- **Distributed rate limiter ที่พิสูจน์กับ Redis จริง** — โค้ด Redis มีแล้วและถูกเลือกอัตโนมัติเมื่อตั้ง
  `NO7_REDIS_URL` แต่ทดสอบด้วย fake client เท่านั้น (sandbox ไม่มี Redis) — บนเครื่องเป้าหมายต้องดูบรรทัด
  `auth_failure_limiter backend=redis` ก่อนเชื่อว่าขีดจำกัดใช้ร่วมกันจริง
- **TLS/reverse proxy, metrics backend/log shipping, DB RLS** — ยังไม่มี (`/metrics` มี endpoint แล้ว แต่ยังไม่มี
  ตัวเก็บ/scrape จริง และไม่มี log shipping)
- **Audit retention (ADR-006)** — ยังเป็น *Proposed*: ระบบยังไม่มีโค้ดลบ/prune เลย มีเพียงรายงาน `audit-age`
  แบบอ่านอย่างเดียวเพื่อให้เจ้าของระบบใช้ตัดสินใจ (ต้องมีคำอนุมัติก่อนจึงจะเขียนโค้ดลบ)
- **Postgres-only** — แอปรันกับ SQLite ไม่ได้ (tests ใช้ SQLite แต่ runtime ต้อง PostgreSQL)

## 13. เอกสารในโปรเจกต์

| ไฟล์ | เนื้อหา |
| --- | --- |
| `docs/01_MASTER_BLUEPRINT.md`, `docs/02_PHASE_PLAN.md`, `docs/03_ACCEPTANCE_AND_SECURITY.md` | แผนแม่บท, แผนเฟส, เกณฑ์ยอมรับและความปลอดภัย |
| `docs/PHASE_0_REPORT.md` | ผลสำรวจเครื่อง/repository และข้อจำกัด |
| `docs/PHASE_1_REPORT.md` | ผล scaffold Phase 1 |
| `docs/PHASE_2_REPORT.md` | registry/RBAC/OIDC/migrations/audit, ผลทดสอบ, blockers และแถว checklist ที่ยัง Not done |
| `docs/IMPLEMENTATION_BACKLOG.md` | งานตามลำดับ dependency + สถานะ + สิ่งที่บล็อก (ต้องมี owner input หรือเครื่องเป้าหมาย) |
| `docs/OPERATOR_RUNBOOK.md` | งาน operator: บัญชี, audit, backup, แผง registry, เหตุใดคำขอถูกปฏิเสธ, ช่องว่างที่ยังเปิด |
| `docs/SECURITY_NOTES.md` | มาตรการที่บังคับใช้จริง + ที่อยู่ของโค้ด + ช่องว่าง |
| `docs/COMPOSE_BRINGUP.md` | ลำดับ bring-up บนเครื่องเป้าหมาย + หลักฐานที่ต้องเก็บ (เขียนไว้ ยังไม่รัน) |
| `docs/DEV_DATABASE_BACKUP.md` | backup/verify/restore สำหรับ development เท่านั้น พร้อม safety gate |
| `docs/PROJECT_ONBOARDING.md` | ขอบเขตของ onboarding ที่มีอยู่ (read-only) |
| `docs/ARCHITECTURE_DECISIONS.md` | ADR ที่เสนอไว้ (บางฉบับยังรออนุมัติ) |

## 14. แผนงานต่อไป

ลำดับถัดไปต้องรอ **owner input หรือเครื่องเป้าหมาย** (รายละเอียดใน `docs/IMPLEMENTATION_BACKLOG.md`):

1. OIDC provider + audience/credentials จริง แล้วต่อด้วยหน้า login/session
2. Pilot repository ตาม D-05 เพื่อ onboard ของจริง
3. Proxmox staging VM: รัน `docs/COMPOSE_BRINGUP.md` end-to-end + backup→restore drill แล้วเก็บหลักฐาน
4. พิสูจน์ Redis limiter บนเครื่องจริง (ดู `backend=redis` + ยิง 429 ข้าม process) + ADR-006 (audit retention)

## 15. การร่วมพัฒนาและสัญญาอนุญาต

- ทำงานบน branch แยกต่อหนึ่งงาน → เปิด PR → CI ต้องเขียวก่อน merge; PR/คอมมิต/เอกสารเป็นภาษาไทย
- ทุกครั้งที่ปิดงานหนึ่ง ให้ระบุด้วยว่า **ยังไม่ปิดแถวใด** ของ checklist (เช่น `Real OIDC issuer and browser sign-in — Not done`)
- ห้ามอ้างว่าอะไร "เสร็จ" โดยไม่มีคำสั่งหรือหลักฐานที่รันได้ในหัวข้อ [การทดสอบและ CI](#10-การทดสอบและ-ci)
- สัญญาอนุญาต: **GNU GPL v3** (ดู `LICENSE`)
