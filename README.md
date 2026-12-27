# No7 AI Officer Team — Implementation Package

ชื่อผลิตภัณฑ์ที่ใช้สื่อสารคือ **No7 AI Officer Team**; ชื่อ package/repository `no7-ai-dev-team` และเอกสารประวัติศาสตร์ที่ใช้คำว่า “No7 AI Dev Team V2” ยังเป็น legacy technical identifiers จนกว่าจะมีแผนย้ายชื่อแยกต่างหาก.

แผนรวม **No7 AI Officer Studio** และผลตรวจ VM100 รอบล่าสุดอยู่ที่
[`docs/unified/01-MASTER-PLAN.md`](docs/unified/01-MASTER-PLAN.md) และ
[`docs/unified/00-SYSTEM-AUDIT.md`](docs/unified/00-SYSTEM-AUDIT.md); แผนเป้าหมายไม่ใช่สถานะที่ติดตั้งใช้งานจริง.

การทำงานหลายเครื่อง: ใช้ `main` เป็นฐานรวม และอ่าน
[`docs/unified/20-CROSS-MACHINE-SYNC.md`](docs/unified/20-CROSS-MACHINE-SYNC.md)
ก่อนเริ่มงาน; Git push ไม่ได้อัปเดต working tree ของเครื่องอื่นโดยอัตโนมัติ.
แผน V2 และตารางเทียบงานเดิมอยู่ใน
[`docs/unified/21-V2-RECONCILIATION.md`](docs/unified/21-V2-RECONCILIATION.md);
การเทียบระดับ task และงานค้างจากเครื่องอื่นยังต้องยืนยันก่อนนับหรือเริ่มงานซ้ำ.

ชุดโครงสร้างและโค้ดตั้งต้นสำหรับ **VS Code + AI Coding Agents** เพื่อสร้าง "ทีมพัฒนาซอฟต์แวร์ AI" แบบหลายโปรเจกต์
วันนี้โปรเจกต์นี้มี **registry ของ tenant/project, RBAC/OIDC แบบ fail-closed, audit log, แดชบอร์ดผู้ดูแล, failure limiter ที่ใช้ Redis ได้, `/metrics`, Unified Work planning/reconciliation/Kanbo command-proposal/QA-QC/execution-delivery-readiness/host-acceptance-preparation/gateway-acceptance-preparation contracts แบบ read-only/proposal-only/blocked-only, ตัวตรวจ static runtime/route binding แบบ read-only, projection dependency topology แบบ proposal-only, declared agent capability registry แบบ deny-by-default, static schedule/capacity/budget preview แบบไม่ enqueue, immutable runtime-task control registry แบบไม่ enqueue, review-only task-control transition model, RBAC-scoped deterministic planner/reviewer metadata adapter ที่ไม่ invoke model หรือ authorize runtime, time-bounded human risky-action approval registry ที่ไม่ authorize runtime และ local metadata registry สำหรับ intake/plan/approval/evidence/QC** ที่รันและทดสอบได้จริงในเครื่อง
แต่ยัง **ไม่ใช่** ระบบที่ติดตั้งเสร็จแล้ว: ยังไม่มี worker/orchestration runtime, ยังไม่มีหน้า login และยังไม่ได้ยืนยัน native Windows gateway, Cloudflare Access หรือ VM100 deployment จริง

> ทุกอย่างที่ไฟล์นี้อ้างว่าทำแล้ว ตรวจสอบได้ด้วยคำสั่งในหัวข้อ [การทดสอบและ CI](#12-การทดสอบและ-ci)
> รายการในหัวข้อ [ข้อจำกัดที่ยังไม่ปิด](#16-ข้อจำกัดที่ยังไม่ปิด-do-not-claim) คือสิ่งที่ **ยังไม่ได้ทำ** — กรุณาอย่าถือว่ามี

## สารบัญ
1. [เริ่มเร็ว (5 นาที)](#1-เริ่มเร็ว-5-นาที)
2. [ภาพรวม](#2-ภาพรวม)
3. [สถาปัตยกรรม](#3-สถาปัตยกรรม)
4. [โครงสร้างไดเรกทอรี](#4-โครงสร้างไดเรกทอรี)
5. [โมเดลข้อมูลและสิทธิ์](#5-โมเดลข้อมูลและสิทธิ์)
6. [API ที่มีจริง](#6-api-ที่มีจริง)
7. [แดชบอร์ด](#7-แดชบอร์ด)
8. [สคริปต์สำหรับ operator](#8-สคริปต์สำหรับ-operator)
9. [การติดตั้ง](#9-การติดตั้ง)
10. [โทโพโลยีของ Compose](#10-โทโพโลยีของ-compose)
11. [วิธีใช้งาน (walkthrough)](#11-วิธีใช้งาน-walkthrough)
12. [การทดสอบและ CI](#12-การทดสอบและ-ci)
13. [ด่านคุณภาพที่บังคับใน CI](#13-ด่านคุณภาพที่บังคับใน-ci)
14. [ความปลอดภัย](#14-ความปลอดภัย)
15. [แก้ปัญหาที่พบบ่อย](#15-แก้ปัญหาที่พบบ่อย)
16. [ข้อจำกัดที่ยังไม่ปิด (do not claim)](#16-ข้อจำกัดที่ยังไม่ปิด-do-not-claim)
17. [เอกสารในโปรเจกต์](#17-เอกสารในโปรเจกต์)
18. [สถานะ ADR](#18-สถานะ-adr)
19. [แผนงานต่อไป](#19-แผนงานต่อไป)
20. [การร่วมพัฒนาและสัญญาอนุญาต](#20-การร่วมพัฒนาและสัญญาอนุญาต)

---

## 1. เริ่มเร็ว (5 นาที)

```bash
# 1) API อย่างเดียว (ไม่ต้องมี DB) — ใช้ดูว่าโค้ดรันและ fail-closed ทำงาน
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.lock
PYTHONPATH=apps/api .venv/bin/python -m uvicorn no7_api.main:app --port 8000
curl -s http://127.0.0.1:8000/health/live        # {"status":"alive",...}

# 2) แดชบอร์ด (อีก terminal)
npm ci && npm run dashboard:dev                  # http://127.0.0.1:5173

# 3) ตรวจทั้งระบบแบบอ่านอย่างเดียว
PYTHONPATH=apps/api .venv/bin/python scripts/smoke_check.py \
  --base-url http://127.0.0.1:8000 --check-fail-closed --check-metrics \
  --check-dashboard --dashboard-url http://127.0.0.1:5173

# 4) ทดสอบ
.venv/bin/python -m pytest -q                    # 622 tests; native lifecycle check requires PowerShell 7
npm run dashboard:test                           # 60 tests
```

ยังไม่มีฐานข้อมูลในโหมดนี้: `/health/ready` จะ `503` และเส้นทางที่ต้องยืนยันตัวตนจะตอบ `503 database_not_configured`
ซึ่งเป็นพฤติกรรมที่ถูกต้อง (ไม่ใช่บั๊ก) — ไปที่ [การติดตั้ง](#9-การติดตั้ง) สำหรับ stack เต็มด้วย Compose

## 2. ภาพรวม

| คำถาม | คำตอบสั้น ๆ |
| --- | --- |
| นี่คืออะไร | ฐานราก (foundation) ของแพลตฟอร์มจัดการหลายโปรเจกต์ + ทีม AI: identity, tenant/workspace, project registry, สิทธิ์, audit, dashboard, limiter, metrics และเครื่องมือ operator |
| สถานะ | Phase 1 foundation + Phase 2 registry/RBAC/OIDC/audit และ Batch U1–U17 Unified Work planning/reconciliation/command-proposal/QA-QC/execution-delivery-readiness/host-acceptance-preparation/gateway-acceptance-preparation contracts กับ static runtime/route binding verifier, proposal-only dependency topology projection, deny-by-default agent capability registry, static schedule/capacity/budget preview, immutable non-enqueued runtime-task controls, review-only task-control transition model, RBAC-scoped deterministic planner/reviewer metadata adapter ที่ไม่ invoke model/ไม่สร้าง plan หรือ decision, time-bounded human risky-action approval metadata/audit registry ที่ยังไม่ authorize runtime และ local metadata registry เสร็จและทดสอบในเครื่อง; Phase A signed Kanbo work-state projection boundary ถูกเพิ่มแบบปิดโดยค่าเริ่มต้น |
| ยังไม่มีอะไร | worker/orchestration runtime, หน้า login/session, canonical Kanbo/Lamplark UI integration, native Caddy/Cloudflare ที่ติดตั้งและยืนยันจริง, VM100 deployment, metrics backend, log shipping, RLS, retention |
| รันที่ไหนได้ | Native Windows local-only หรือ Linux/VM100; ทุกพอร์ตผูกกับ loopback และ public ingress อนุญาตเฉพาะ Cloudflare Tunnel หลัง acceptance — **ห้ามเปิด port ตรงสู่อินเทอร์เน็ต** |
| ใครใช้ไฟล์นี้ | operator ที่ต้องดูแล stack, developer ที่จะทำ Phase ถัดไป, และเจ้าของระบบที่ต้องอนุมัติ ADR |
| ภาษา | เอกสาร/คอมมิต/PR เป็นภาษาไทย; โค้ด ตัวแปร และชื่อฟังก์ชันเป็นภาษาอังกฤษ |

## 3. สถาปัตยกรรม

ไดอะแกรมในหัวข้อนี้เป็น **Mermaid** — GitHub เรนเดอร์ให้เอง, VS Code ต้องเปิด Markdown preview ที่รองรับ
Mermaid (หรือติดตั้งส่วนขยาย) ถ้าเครื่องมือใดไม่รองเรนเดอร์ จะเห็นเป็นบล็อกโค้ด ซึ่งยังอ่านโครงสร้างได้
ทุกภาพมีคำอธิบายเป็นข้อความกำกับไว้ด้วย เพื่อไม่ให้สาระขึ้นกับตัวเรนเดอร์

**ภาพที่ 1 — ภาพรวมระบบ (ใครคุยกับใคร ผ่านอะไร)**

```mermaid
flowchart TB
    subgraph browser["เบราว์เซอร์ของผู้ใช้ / operator"]
        dash["apps/dashboard<br/>React 19 + Vite 6<br/>readiness · registry · projects"]
    end

    subgraph edge["ขอบเขตเครือข่าย — loopback เท่านั้น"]
        proxy["Vite dev proxy<br/>/api และ /health ไปที่ api:8000"]
    end

    subgraph api["apps/api — FastAPI (Python 3.11)"]
        mw["middleware<br/>request_context · request_limits"]
        authn["auth<br/>RS256 + JWKS แบบ fail-closed"]
        policy["policy<br/>tenant / project RBAC"]
        routers["routers<br/>tenants · projects · platform · unified-work registry · runtime-task controls"]
        audit["audit<br/>ทุก mutation + request_id"]
        limiter["rate_limit<br/>Redis หรือ in-process"]
        metrics["metrics<br/>bounded labels"]
        mw --> authn
        authn --> policy
        policy --> routers
        authn --> limiter
    end

    subgraph data["ข้อมูล"]
        pg[("PostgreSQL 16<br/>13 ตาราง · Alembic")]
        redis[("Redis 7<br/>readiness · auth-failure window")]
    end

    idp["OIDC IdP<br/>JWKS ผ่าน HTTPS<br/>(ยังไม่ตั้งค่า)"]
    ops["operator CLI<br/>provision · onboard · db_maintenance"]
    prom["metrics scraper<br/>(ยังไม่มีในระบบนี้)"]

    dash -->|"fetch relative"| proxy
    proxy --> mw
    idp -.->|"ดึง public keys"| authn
    routers --> audit
    routers --> pg
    audit --> pg
    ops --> pg
    limiter -.->|"เมื่อตั้ง NO7_REDIS_URL"| redis
    routers --> metrics
    prom -.->|"GET /metrics"| metrics
```

อ่านภาพที่ 1: เบราว์เซอร์เรียกด้วย **relative path** เท่านั้น (`/api/v1/...`) แล้ว Vite proxy ส่งต่อไป
`api:8000` — เบราว์เซอร์จึงไม่ต้องรู้ที่อยู่ backend และไม่ต้องมี CORS; API คุยกับ PostgreSQL (แหล่งข้อมูลจริง)
และ Redis (readiness + ตัวนับความล้มเหลวของการยืนยันตัวตน); IdP ถูกเรียกเฉพาะเพื่อดึง JWKS และยังไม่ตั้งค่าใน build นี้

**ภาพที่ 2 — ลำดับเหตุการณ์ของคำขอหนึ่งครั้ง (operator registry)**

```mermaid
sequenceDiagram
    autonumber
    participant U as ผู้ใช้ (เบราว์เซอร์)
    participant D as แดชบอร์ด (Vite)
    participant A as API (FastAPI)
    participant I as OIDC IdP (JWKS)
    participant P as PostgreSQL

    U->>D: กดปุ่มใช้ token นี้
    D->>D: bearerHeaders ตรวจและตัด Bearer ซ้ำ, ว่าง = ไม่ยิง request
    D->>A: GET /api/v1/platform/tenants?limit=100
    Note over D,A: proxy ของ Vite ส่งต่อไป api:8000 — ไม่มี CORS
    A->>A: RequestContextMiddleware (X-Request-ID และ access log)
    A->>I: ดึง JWKS (แคชไว้)
    I-->>A: public keys
    A->>A: ตรวจ RS256, sub และ email_verified
    A->>A: failure limiter (Redis หรือ in-process)
    A->>P: SELECT tenants และนับ members/projects
    P-->>A: rows
    A-->>D: 200 JSON พร้อม X-Request-ID
    D-->>U: ตาราง registry (ไม่มีตารางว่างแทนความผิดพลาด)
```

**ภาพที่ 3 — แผนผังการตัดสินใจแบบ fail-closed (ทุกทางออกคือรหัสคงที่)**

```mermaid
flowchart TD
    start(["คำขอที่ต้องยืนยันตัวตน"]) --> q1{"ตั้ง NO7_OIDC_ISSUER / NO7_OIDC_AUDIENCE / NO7_OIDC_JWKS_URL ครบหรือยัง"}
    q1 -->|"ยังไม่ครบ"| e503a["503 identity_provider_not_configured"]
    q1 -->|"ครบ"| q2{"มี Authorization: Bearer หรือไม่"}
    q2 -->|"ไม่มี"| e401a["401 bearer_token_required"]
    q2 -->|"มี"| q3{"failure limiter ถึงขีดจำกัดหรือยัง"}
    q3 -->|"ถึง"| e429["429 too_many_authentication_failures"]
    q3 -->|"ยัง"| q4{"ตรวจ RS256 กับ JWKS ผ่านหรือไม่"}
    q4 -->|"ไม่ผ่าน"| e401b["401 invalid_identity_token และนับ failure"]
    q4 -->|"ผ่าน"| q5{"มี sub และ email_verified หรือไม่"}
    q5 -->|"ไม่ครบ"| e403a["403 verified_email_required"]
    q5 -->|"ครบ"| q6{"provision บัญชีใน DB แล้วหรือยัง"}
    q6 -->|"ยัง"| e403b["403 user_not_provisioned"]
    q6 -->|"แล้ว"| q7{"tenant หรือ project role พอหรือไม่"}
    q7 -->|"ไม่พอ"| e403c["403 tenant_role_insufficient / project_role_insufficient / super_admin_required"]
    q7 -->|"พอ"| ok(["200 พร้อม audit row และ metrics counter"])
```

จุดสำคัญของภาพที่ 3: **ไม่มีเส้นทางใดที่ปล่อยผ่านเมื่อตั้งค่าไม่ครบ** — ถ้า OIDC ว่าง ระบบตอบ `503`
ไม่ใช่ปล่อยให้เข้า; ทุกทางออกที่ไม่ใช่ 200 เป็นรหัสคงที่ซึ่งแดชบอร์ดและเอกสารอ้างอิงได้ (รายการรหัสทั้งหมดอยู่ที่
[API ที่มีจริง](#6-api-ที่มีจริง))

**ชั้นการทำงาน (จากคำขอหนึ่งครั้ง ไปจนถึงข้อมูล)**

1. **Dashboard** — เรียบง่ายโดยตั้งใจ: ไม่มี state store, ไม่มี router, ไม่มี session, เก็บ token ไม่ได้ เรียก API ด้วย relative path เท่านั้น (`/api/v1/...`) เบราว์เซอร์จึงไม่เคยต้องรู้ที่อยู่ backend
2. **Middleware** — `RequestContextMiddleware` ให้ `X-Request-ID` ทุก response (รับค่าจาก client เฉพาะเมื่อตรง pattern `[A-Za-z0-9._-]{8,64}`), เขียน access log แบบไม่เกินข้อมูลที่ปลอดภัย, นับ counter ตามชั้นสถานะ และใส่ security headers (`no-store`, `nosniff`, `DENY`, `no-referrer`); `RequestBodyLimitMiddleware` ตัด body ที่เกิน 64 KiB ก่อน FastAPI parse
3. **Auth dependency** — `get_current_user` เป็นจุดเดียวที่ตรวจ token: ตรวจว่า OIDC ถูกตั้งค่าหรือยัง → ต้องมี bearer → เช็ค failure limiter (Redis ถ้าตั้ง `NO7_REDIS_URL`, ไม่งั้น in-process) → ตรวจ RS256 กับ JWKS → ตรวจ `sub`/`email_verified` → หา user ที่ provision แล้ว ข้อผิดพลาดทุกแบบตอบด้วย **รหัสคงที่** ที่ไม่รั่วข้อมูล และถูกนับใน `no7_auth_failures_total`
4. **Policy** — สิทธิ์ถูกตรวจในระดับ tenant และ project โดยอ่านจาก membership ที่ยัง active; super admin ข้ามการตรวจ membership แต่ไม่ข้ามการยืนยันตัวตน
5. **Audit** — ทุกการเปลี่ยนสถานะเขียนแถว audit ที่ผูก `tenant_id`/`project_id`/`actor_user_id` และ `details.request_id`
6. **Storage** — PostgreSQL เป็นแหล่งข้อมูลจริง ผ่าน SQLAlchemy async; Redis ใช้ใน readiness และเป็นที่เก็บตัวนับความล้มเหลวของการยืนยันตัวตน

**ตัวอย่างเส้นทางของคำขอ** (`GET /api/v1/platform/tenants?status=suspended`)

1. เบราว์เซอร์ส่ง `Authorization: Bearer <token>` ผ่าน proxy → `get_current_user`
2. OIDC ยังไม่ตั้ง → `503 identity_provider_not_configured`; ไม่มี token → `401 bearer_token_required`; token ผิด → `401 invalid_identity_token`
3. ผ่านการยืนยันตัวตนแล้วแต่ `global_role` ไม่ใช่ `super_admin` → `403 super_admin_required`
4. ผ่านทั้งหมด → `SELECT tenants` พร้อมนับ members/projects → `200` JSON (มี `?status=` กรองได้)

## 4. โครงสร้างไดเรกทอรี

```
apps/api/                 FastAPI service
  no7_api/main.py           app factory, lifespan (log readiness, validate config, warn OIDC, เลือก limiter), routes, headers
  no7_api/settings.py       pydantic-settings, ทุกตัวแปรขึ้นต้นด้วย NO7_
  no7_api/auth.py           OIDC RS256 verification, current user, refusal codes, failure log + request id
  no7_api/policy.py         tenant_role / project_role / require_*
  no7_api/tenants.py        /api/v1/tenants (tenant, members, transfer-owner, audit)
  no7_api/projects.py       /api/v1/projects (project, members, status, audit)
  no7_api/platform.py       /api/v1/platform/tenants + /api/v1/platform/audit (super admin)
  no7_api/audit.py          เขียน/อ่าน audit rows, ตัวกรองแบบ bounded
  no7_api/provisioning.py   provision/แก้ role/ปิดบัญชี (ใช้โดย CLI เท่านั้น)
  no7_api/onboarding.py     ตรวจ .no7/project.yaml แบบ read-only
  no7_api/db_maintenance.py backup/verify/restore + audit-age (dev-only, อ่านอย่างเดียว)
  no7_api/rate_limit.py     failure limiter: in-process (มีขอบเขต) หรือ Redis เมื่อตั้ง NO7_REDIS_URL
  no7_api/metrics.py        counter ขนาดเล็กสำหรับ /metrics (label จากชุดค่าคงที่เท่านั้น)
  no7_api/request_limits.py เพดานขนาด body/header
  no7_api/redaction.py      ล้างข้อมูลอ่อนไหว + attach_request_id
  no7_api/cross_project.py  signed Kanbo projection-only receiver + link/RBAC/read model
  no7_api/local_control_events.py  P4.1 local-only durable control-event ledger, cursor/snapshot/replay (no WebSocket or runtime)
  no7_api/local_control_stream_transport_design.py  P4.2 blocked-only stream transport contract validator (no route, connection, credential/session, or runtime)
  no7_api/local_control_stream_verification_design.py  P4.3 blocked-only replay/reconnect/privacy/load verification-design validator (no fixture runner, socket, load, or runtime)
  no7_api/dashboard_read_model_admission.py  P5 blocked-only read-model extension admission validator (no source selection, route, materialization, live state, or runtime)
  no7_api/dashboard_demo_e2e_admission.py  P5.3 blocked-only demo/E2E pilot admission validator (no model/pilot/demo/UI/runner/browser or live state)
  no7_api/virtual_office_scene_architecture_admission.py  P6.1 blocked-only scene/source/asset admission validator (no source import, dependency, scene/asset/UI/build/browser)
  no7_api/virtual_office_projection_admission.py  P6.2 blocked-only office-projection admission validator (no state/mapping/scene/asset/UI/browser or live state)
  no7_api/unified_work_registry.py  local immutable registry for validated intake/plan/evidence/QC metadata
  no7_api/unified_work_runtime_tasks.py  immutable non-enqueued control records bound to approved plan packages
  no7_api/unified_work_task_control.py  pure review-only transition model for future task controls
  no7_api/unified_work_planner_reviewer.py  deterministic metadata projection; no model invocation or decision
  no7_api/unified_work_planner_reviews.py  RBAC-scoped GET adapter over one immutable stored plan
  no7_api/unified_work_risky_action_approvals.py  time-bounded human decision metadata; never runtime authorization
  tests/                    pytest (SQLite async + PostgreSQL migration test)
apps/dashboard/           React + Vite
  src/App.tsx               แผง readiness, operator registry, projects และ P5.1/P5.2 persisted checkpoints (ไม่ใช่ live task board)
  src/operator.ts           helper บริสุทธิ์ที่ทดสอบได้ (header, error code, query, request id, identity)
  src/localControlBoard.ts  P5.1 strict parser/path + P5.2 local page/filter/language helpers สำหรับ P4.1 checkpoint page (no worker/live state)
  src/*.test.ts             node --test (operator, metrics, audit, paging, persisted-board helpers)
infra/compose.yaml        dev topology: postgres, redis, migrate, api, dashboard (loopback เท่านั้น)
infra/migrations/         Alembic (head 20261224_12)
config/team.example.yaml  ตัวอย่าง team config (validator ทดสอบได้, ยังไม่ใช่ runtime config จริง)
config/cross-project-event-envelope.schema.json  signed Phase A cross-project event contract (แยกจาก worker-event-v1)
config/local-control-event-envelope.schema.json  P4.1 human-authenticated local control-event contract (ไม่ใช่ worker หรือ Kanbo transport)
config/local-control-stream-transport-design.schema.json  P4.2 blocked-only future `/ws` design contract; ไม่มี route/connection/credential/session/origin configuration
config/local-control-stream-verification-design.schema.json  P4.3 blocked-only replay/reconnect/order/privacy/load verification design; ไม่มี fixture runner/socket/load/host measurement
config/dashboard-read-model-admission.schema.json  P5 blocked-only read-model extension admission; ไม่มี selected source/RBAC/privacy policy, route, materialization, or live state
config/dashboard-demo-e2e-admission.schema.json  P5.3 blocked-only demo/E2E pilot admission; ไม่มี selected model/pilot, demo/UI/fixture, browser runner, or live state
config/virtual-office-scene-architecture-admission.schema.json  P6.1 blocked-only scene/source/asset admission; ไม่มี selected source/license/asset, dependency, scene/layout/UI/build/browser
config/virtual-office-projection-admission.schema.json  P6.2 blocked-only office-projection admission; ไม่มี selected worker/task state, mapping, scene/asset/UI, browser, or live state
config/unified-work-runtime-task.schema.json  exact U14 non-enqueued task-control contract for an approved plan package
config/runtime.example.json + runtime.schema.json  central native Windows/VM100 gateway contract (default local-only, no secrets)
config/network-status.schema.json  measured-status contract for the future authorized Kanbo Network/Cloudflare UI
config/release-manifest.schema.json  non-secret reviewed-release evidence required before VM100 deploy/rollback
scripts/                  Python operator tools + fail-closed Windows lifecycle and VM100 deployment scaffolding (not executed on target hosts)
docs/                     รายงาน Phase, ADR, runbook, security notes, backlog, คู่มือ bring-up
prompts/                  prompt ชุด orchestrator/phase สำหรับ AI agent
examples/                 ตัวอย่าง event/team config
```

## 5. โมเดลข้อมูลและสิทธิ์

**ภาพที่ 4 — ความสัมพันธ์ของตาราง (tenant เป็นขอบเขตของทุกอย่าง)**

```mermaid
erDiagram
    users ||--o{ tenant_memberships : "เป็นสมาชิกโดยมี role"
    users ||--o{ project_memberships : "ได้สิทธิ์ระดับโปรเจกต์"
    users ||--o{ audit_logs : "เป็นผู้กระทำ"
    users ||--o{ unified_work_records : "ผู้บันทึก metadata"
    users ||--o{ unified_work_runtime_tasks : "ผู้ลงทะเบียน task control"
    users ||--o{ unified_work_risky_action_approvals : "ผู้ขอ/ผู้ตัดสินใจ"
    users ||--o{ local_control_events : "ผู้บันทึก control event"
    tenants ||--o{ tenant_memberships : "มีสมาชิก"
    tenants ||--o{ projects : "มีโปรเจกต์"
    tenant_memberships ||--o{ project_memberships : "เป็นเงื่อนไขบังคับ"
    projects ||--o{ project_memberships : "มีสมาชิก"
    tenants ||--o{ audit_logs : "ขอบเขตของ audit"
    tenants ||--o{ unified_work_records : "ขอบเขต metadata"
    tenants ||--o{ unified_work_runtime_tasks : "ขอบเขต task control"
    tenants ||--o{ unified_work_risky_action_approvals : "ขอบเขต approval"
    tenants ||--o{ local_control_events : "ขอบเขต control event"
    tenants ||--o{ local_control_run_cursors : "ขอบเขต cursor"
    tenants ||--o{ local_control_run_snapshots : "ขอบเขต checkpoint"
    projects ||--o{ audit_logs : "ขอบเขตของ audit"
    projects ||--o{ unified_work_records : "immutable unified work metadata"
    projects ||--o{ unified_work_runtime_tasks : "non-enqueued task controls"
    projects ||--o{ unified_work_risky_action_approvals : "metadata-only approvals"
    projects ||--o{ local_control_events : "durable local control history"
    projects ||--o{ local_control_run_cursors : "per-run sequence guards"
    projects ||--o{ local_control_run_snapshots : "bounded latest checkpoints"
    unified_work_runtime_tasks ||--o{ unified_work_risky_action_approvals : "bound future action scope"
    unified_work_runtime_tasks ||--o{ local_control_events : "bound local control stream"
    local_control_events ||--o{ local_control_run_cursors : "anchors accepted sequence"
    local_control_events ||--o{ local_control_run_snapshots : "anchors latest checkpoint"
    projects ||--o{ kanbo_project_links : "allow-list work-state projection"
    kanbo_project_links ||--o{ cross_project_events : "รับ event แบบ idempotent"
    kanbo_project_links ||--o{ cross_project_run_cursors : "guard sequence"
    kanbo_project_links ||--o{ kanbo_project_projections : "latest metadata"
    kanbo_project_links ||--o{ kanbo_task_projections : "safe task state"
```

อ่านภาพที่ 4: `project_memberships` อ้างถึง `tenant_memberships` ที่ active ผ่าน FK ประกอบ —
จึงเพิ่มคนเข้าโปรเจกต์ข้าม tenant ไม่ได้ และการถอดสมาชิก tenant จะถอดสิทธิ์โปรเจกต์ตามไปด้วย

**ตาราง (17 หลัง migration head)**

| ตาราง | เก็บอะไร | กติกาสำคัญ |
| --- | --- | --- |
| `users` | บัญชีที่ provision จาก OIDC subject | `oidc_subject` และ `email` ไม่ซ้ำ, `global_role ∈ {user, super_admin}` |
| `tenants` | workspace/องค์กร | `status ∈ {active, suspended}` |
| `tenant_memberships` | user ↔ tenant | `role ∈ {owner, admin, member}`, ไม่ซ้ำต่อคู่, มี `is_active` |
| `projects` | โปรเจกต์ใน tenant | `status ∈ {registered, active, archived}`, `(tenant_id, id)` ไม่ซ้ำ |
| `project_memberships` | user ↔ project | `role ∈ {owner, developer, reviewer, viewer}`, FK ประกอบบังคับให้ user ต้องเป็นสมาชิก tenant เดียวกัน |
| `audit_logs` | ประวัติการเปลี่ยนแปลง | index ตาม tenant/project + เวลา + id, `details` ผ่าน `sanitize_audit_details` |
| `unified_work_records` | intake/plan/evidence/QC metadata ที่ผ่าน contract validator | immutable ต่อ `(tenant, project, contract_type, record_key)`, เก็บ document digest/actor/time และไม่ใช่ job, source หรือ artifact store |
| `unified_work_runtime_tasks` | control record คงที่ของ package ใน approved plan | unique ต่อ `(tenant, project, plan, package)`, ทุก state เป็น `registered_not_enqueued`/`not_admitted`/disabled; ไม่ใช่ queue, assignment หรือ worker job |
| `unified_work_risky_action_approvals` | request/decision metadata ที่มีอายุจำกัดของ future risky action | ผูกกับ U14 runtime task, request key ไม่ซ้ำใน project, decision ต้องเป็น human คนละคนกับ requester และ expiry เป็น derived state; แม้ `approved` ก็ยังไม่ authorize queue/worker/source/shell/dispatch |
| `local_control_events` | immutable P4.1 human-authenticated `control.*` metadata history | `event_id` เป็น global idempotency key, canonical digest แยก retry จาก conflict, payload finite ไม่มี free text/source/command/agent/worker/test/dispatch data, และ `(tenant, project, run, sequence)` ไม่ซ้ำ |
| `local_control_run_cursors` | contiguous sequence guard ต่อ local logical control run | หนึ่งแถวต่อ project/run, event แรกต้อง sequence 0/open และทุกแถวถัดไปต้อง `last + 1`; stream ปิดแล้วรับ event ใหม่ไม่ได้ |
| `local_control_run_snapshots` | latest checkpoint metadata ต่อ local logical control run | หนึ่งแถวต่อ project/run, update พร้อม event/cursor/audit, hash projection fixed deny-by-default และไม่มี event body/executable state |
| `kanbo_project_links` | allow-list ของ Kanbo workspace/project ต่อ No7 project | Owner/Super Admin เป็นผู้สร้าง; signed producer สร้าง mapping เองไม่ได้ |
| `cross_project_events` | event ปลอดภัยที่รับจาก Kanbo | `event_id` เป็น idempotency key; เก็บเฉพาะ work-state ที่ allow-list |
| `cross_project_run_cursors` | ลำดับ event ต่อ link/run | ปฏิเสธ sequence ที่เท่าหรือน้อยกว่า cursor |
| `kanbo_project_projections` | metadata ล่าสุดของ projection | event เก่ากว่าไม่ทำให้ current state ย้อนกลับ |
| `kanbo_task_projections` | task work-state สำหรับการแสดงผล | ไม่มี title/description/source/command/credential และ unique ต่อ link/task |

**กติกาเชิงพฤติกรรมที่บังคับใช้แล้ว**
- tenant ที่ `suspended` จะมองไม่เห็นสำหรับทุกคนยกเว้น super admin (เหมือนไม่มีอยู่) — แต่ super admin ยังเห็นจำนวน members/projects เพื่อตัดสินใจก่อน restore
- ต้องมี owner ที่ active อย่างน้อยหนึ่งคนเสมอ: ถอด/ปิด owner คนสุดท้ายไม่ได้ (`transfer_tenant_owner_before_removal`)
- project membership ต้องอ้างถึง tenant membership ที่ active (FK ประกอบ) จึงแตกกลุ่มข้าม tenant ไม่ได้
- super admin เห็นทุกอย่างแต่ไม่ใช่สมาชิก — `role` ของโปรเจกต์จึงเป็น `null` ในกรณีนั้น (แดชบอร์ดแสดงว่า "tenant admin")
- การอ่านรายการทั้งหมดมีขอบเขต: `limit` 1–200 (default 100) และ `offset` เสมอ
- Unified Work registry เก็บเฉพาะ document metadata ที่ผ่าน validator; record เดิมแก้/ลบไม่ได้, retry
  digest เดิมเป็น duplicate, และการเปลี่ยน proposal ต้องใช้ plan ID/version ใหม่พร้อม approval ใหม่
- Runtime-task control เก็บได้เฉพาะ package ของ plan ที่บันทึกและ approved แล้ว โดย Owner/Admin/Super
  Admin; record เป็น immutable/idempotent, ไม่มี PATCH/DELETE/enqueue/assign/execute route และทุก state
  ยังไม่รับเข้าคิวหรือ worker
- Planner/reviewer adapter รับได้เพียง `GET` ของ plan metadata ที่ immutable และอยู่ใน project scope ผ่าน
  RBAC; ตรวจ digest อีกครั้งแล้วคืน dependency/gate/package projection ที่ไม่ echo opaque refs หรือ approval
  data. ไม่ generate plan/review decision, ไม่ invoke model และไม่เปลี่ยน lifecycle/runtime/audit
- Risky-action approval request ผูกกับ U14 task เดียวและมีอายุ 5–60 นาที; Owner/Admin/Super Admin ที่เป็น
  คนละคนกับ requester เท่านั้นจึงบันทึก decision ได้. `approved` เป็นเพียง audited metadata: task persistence
  ยัง `unchanged` และ queue/worker/source/shell/external dispatch ยัง not-created/disabled/not-granted
- P4.1 local control-event ledger รับได้เฉพาะ manager ที่ยืนยันตัวตนแล้วและ bind กับ U14 task เดิม; `event_id`
  เดิมพร้อม canonical digest เดิมเป็น duplicate แต่ ID ที่ใช้ต่าง envelope เป็น conflict. stream ต่อ `ucr_…`
  เริ่ม `control.run.opened` ที่ sequence 0 และต้องเรียงติดกัน; event/cursor/latest checkpoint/audit commit
  พร้อมกัน. reader เห็นเฉพาะ safe metadata/replay ที่ bounded, ไม่มี actor/source/command/agent/worker data และ
  checkpoint ยังคง `not_authorized`/not-enqueued/disabled เสมอ. ไม่มี WebSocket, queue หรือ worker path
- P4.2 เพิ่มเพียง contract validator ของ future local-control stream ที่ return ได้แค่
  `blocked_pending_owner_and_transport_evidence`: credential/session และ exact-origin source ยัง
  `not_selected`, evidence/Owner approval ยัง `not_collected`/`not_recorded`, revalidate project/run RBAC ทุก
  connect/subscribe/reconnect เป็น requirement เท่านั้น, และ `/ws` ยังไม่ registered/รับ connection ไม่ได้;
  ดู [`P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md`](docs/P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md)
- P4.3 เพิ่มเพียง blocked verification-design matrix ที่ bind P4.1/P4.2 cursor/order/privacy boundary และ
  return ได้แค่ `blocked_pending_service_authorization_and_acceptance_evidence`: scenario/evidence/measurement
  ยัง `not_run`/`not_collected`, ไม่มี raw event/credential/origin/host/load profile, fixture runner/socket/load
  generator ยังไม่ถูกสร้าง และ `/ws` ยังไม่มี route; ดู
  [`P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md`](docs/P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md)
- P5.1 เพิ่มเพียง `GET .../control-events/board` ที่ index `local_control_run_snapshots` ของ project เดียวแบบ
  bounded/RBAC-scoped: response ยืนยันว่าเป็น persisted metadata และ `live_progress_state: not_available`.
  P5.2 เพิ่มเฉพาะปุ่มหน้า 25 รายการด้วย `offset`, ตัวกรองใน browser ของ **หน้าที่ดาวน์โหลดแล้ว** และ fixture
  ไทย/English + responsive/accessibility ของแผงนั้น; ไม่มี filter parameter ใหม่, polling หรือ request จากการกรอง.
  ไม่มี worker/task execution, activity feed/log, approval decision, WebSocket หรือการอนุมานจาก P4.2/P4.3.
  `dashboard-read-model-admission` เพิ่มเพียง blocked D contract ที่ตรึง campus/tenant aggregate, task/worker
  inspector, activity/log timeline, remote search/alerts, roles/assignment และ approval console ไว้ที่
  `not_selected`/`not_implemented` จนกว่าจะมี separate persisted authority/RBAC/privacy/refusal/query/evidence/
  Owner/Admin contract; มันไม่เลือก source, ไม่เพิ่ม route/materialization/UI/poller/WebSocket/live state/runtime.
  P5.3 `dashboard-demo-e2e-admission` เพิ่มเพียง blocked preparation: event/approval model, pilot,
  demo label/copy และ workflow ยังไม่ selected; demo/UI/synthetic fixture/test data ยังไม่ถูกสร้าง, browser E2E
  ยังไม่ run, live state ไม่ available และ demo-to-live substitution ถูกห้าม. ไม่มี runner/browser automation,
  route หรือ external action. ดู [`P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md`](docs/P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md),
  [`P5_DASHBOARD_READ_MODEL_ADMISSION.md`](docs/P5_DASHBOARD_READ_MODEL_ADMISSION.md) และ
  [`P5_DASHBOARD_DEMO_E2E_ADMISSION.md`](docs/P5_DASHBOARD_DEMO_E2E_ADMISSION.md)
- P6.1 `virtual-office-scene-architecture-admission` เพิ่มเพียง blocked preparation: `/office` ยังเป็น
  contract-only/not accepted และ P6.2 ยัง blocked; canonical frontend source/provenance/revision/license,
  asset/derivative permission, build/base-path/network policy, Phaser/scene/isometric/input architecture และ
  Owner/Admin evidence ยังไม่ selected. ไม่มี source import/copy/patch, dependency/package change, frontend
  build, scene/layout/asset/UI/route หรือ browser runtime. ดู
  [`P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md`](docs/P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md)
- P6.2 `virtual-office-projection-admission` เพิ่มเพียง blocked preparation: P4.1 local control data และ
  P4.2/P4.3 designs ไม่ใช่ authoritative office state; persisted worker/task authority, ordered input/linkage,
  safe visual projection, mapping, stale/unavailable/reduced-motion behavior, source/assets และ Owner/Admin
  evidence ยังไม่ selected. ไม่มี reducer, Phaser scene, isometric layout, sprite/asset, UI, route, browser,
  poller/subscription, WebSocket/live progress หรือ worker runtime; activity inference และ demo-to-live
  substitution ถูกห้าม. ดู [`P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md`](docs/P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md)

## 6. API ที่มีจริง

| กลุ่ม | เส้นทาง | หมายเหตุ |
| --- | --- | --- |
| Health/identity | `GET /health/live`, `GET /health/ready`, `GET /api/v1/status`, `GET /api/v1/me` | `/health/ready` ต้องได้ `available` ทุก dependency |
| Metrics | `GET /metrics` | Prometheus text; label มีแค่ status class / refusal code / limiter backend — counter 2 ตัว + histogram เวลาตอบสนอง (bucket คงที่) — ปิดใน production เว้นแต่ตั้ง `NO7_METRICS_ENABLED=true` |
| Tenants | `GET/POST /api/v1/tenants`, `GET/PATCH /api/v1/tenants/{id}`, `PATCH /api/v1/tenants/{id}/status`, `GET /api/v1/tenants/{id}/projects` | ต้องเป็นสมาชิก/owner ตามกรณี; `/projects` คือรายการโปรเจกต์ใน tenant นั้น |
| Tenant members | `GET/POST /api/v1/tenants/{id}/members`, `PATCH/DELETE /api/v1/tenants/{id}/members/{member_id}`, `POST /api/v1/tenants/{id}/transfer-owner` | ป้องกันการทิ้ง tenant ให้ไร้ owner |
| Tenant audit | `GET /api/v1/tenants/{id}/audit` | กรอง `action`, `actor_user_id`, `since`/`until` (รวมขอบทั้งสองด้าน), `request_id` |
| Projects | `GET/POST /api/v1/projects`, `GET/PATCH /api/v1/projects/{id}`, `PATCH /api/v1/projects/{id}/status` | `?tenant_id=` สำหรับกรองในขอบเขตที่มองเห็น |
| Project members | `GET/POST /api/v1/projects/{id}/members`, `PATCH/DELETE /api/v1/projects/{id}/members/{member_id}` | role 4 ระดับ |
| Project audit | `GET /api/v1/projects/{id}/audit` | เหมือน tenant audit |
| No7 task metadata | `GET/POST /api/v1/projects/{id}/tasks`, `GET/PATCH /api/v1/projects/{id}/tasks/{task_id}` | Project RBAC; create/list/detail และแก้ title ด้วย version; status ยังเป็น backlog ไม่ใช่ queue หรือ worker; `task_not_found` และ `task_version_conflict` เป็น refusal codes |
| P4.1 local control events / P5.1 persisted board | `POST /api/v1/projects/{id}/control-events`, `GET /api/v1/projects/{id}/control-events/board`, `GET /api/v1/projects/{id}/control-events/runs/{run_id}/snapshot`, `GET /api/v1/projects/{id}/control-events/runs/{run_id}/replay` | Owner/Admin/Super Admin append bounded `control.*` metadata เท่านั้นโดย bind U14 task; event ID dedup + contiguous per-run sequence + one latest checkpoint/audit ใน transaction เดียว. reader ผ่าน project RBAC อ่าน snapshot/replay และ P5.1 `board` checkpoint page ผ่าน HTTP ที่ bounded ได้; board ใช้เฉพาะ persisted snapshot, บอก `live_progress_state: not_available`, ไม่มี WebSocket, queue, worker, source/model/shell/test access หรือ external dispatch |
| Unified Work local registry | `GET/POST /api/v1/projects/{id}/unified-work/records`, `GET /api/v1/projects/{id}/unified-work/records/{record_id}` | รับเฉพาะ intake/plan/evidence/QC metadata ที่ validator เดิมผ่าน; scope tenant/project, immutable/idempotent, paginated read + audit; ไม่มี worker, source/artifact read, Kanbo mutation, GitHub, release หรือ delivery |
| Unified Work planner/reviewer metadata | `GET /api/v1/projects/{id}/unified-work/planner-reviews/{plan_id}` | อ่านได้เฉพาะ plan U7 ที่อยู่ใน project scope ผ่าน RBAC, revalidate digest แล้วฉาย dependency/gate/package metadata ที่ bounded; ไม่มี body/write/audit write, plan generation, review decision, model/source/shell/test invocation หรือ lifecycle/runtime/external action |
| Local advisory | `POST /api/v1/projects/{id}/unified-work/local-advice` | ปิดโดยปริยาย; project RBAC และยืนยันข้อมูล; แนบได้เฉพาะ structural plan metadata; audit คำขอก่อนเรียกโดยไม่เก็บข้อความ; ผลเป็น advisory ไม่ใช่คำสั่งหรือ approval ดูข้อจำกัด Compose, privacy และ single-process ใน `apps/api/no7_api/LOCAL_OLLAMA_ADAPTER.md` |
| Unified Work runtime-task controls | `GET/POST /api/v1/projects/{id}/unified-work/runtime-tasks`, `GET /api/v1/projects/{id}/unified-work/runtime-tasks/{runtime_task_record_id}` | Owner/Admin/Super Admin ลงทะเบียนได้เฉพาะ package ของ recorded approved plan ที่ digest ตรงกัน; state ถูกตรึงเป็น non-enqueued/not-admitted/disabled, reader อ่านได้, ไม่มี PATCH/DELETE/enqueue/assign/execute, worker หรือ source/model/shell/external action |
| Unified Work risky-action approvals | `GET/POST /api/v1/projects/{id}/unified-work/risky-action-approvals`, `GET /api/v1/projects/{id}/unified-work/risky-action-approvals/{approval_id}`, `POST /api/v1/projects/{id}/unified-work/risky-action-approvals/{approval_id}/decision` | bounded request ผูก U14 task และหมดอายุใน 5–60 นาที; Owner/Admin/Super Admin ที่ไม่ใช่ requester ตัดสินได้. ผล `approved` ยัง `not_authorized` และไม่ create/queue/assign/start/dispatch งาน |
| Platform (super admin) | `GET /api/v1/platform/tenants` (`?status=`), `GET /api/v1/platform/audit` | `403 super_admin_required` สำหรับคนอื่น |
| Kanbo projection link | `POST /api/v1/integrations/kanbo/links` | No7 Project Owner/Super Admin allow-list Kanbo workspace/project หนึ่งคู่; ไม่เปิด transport หรือสร้างงาน |
| Kanbo signed ingest | `POST /api/v1/integrations/events` | machine-to-machine HMAC raw-body endpoint; ต้องมี key id, timestamp, signature และเปิด config ครบ; รับเฉพาะ projection work-state ที่ allow-list |
| Kanbo projection read | `GET /api/v1/integrations/kanbo/projects/{project_id}/projection`, `GET /api/v1/integrations/kanbo/projects/{project_id}/events` | RBAC ของ No7 project; read-only, bounded, ไม่ใช่ช่องทาง authorize/dispatch/execute work |

> ตารางนี้เขียน path เต็มและถูกตรวจสองทางโดย `test_readme_api_contract.py`: route ที่มีจริงต้องอยู่ในตาราง
> และ route ในตารางต้องมีจริง (ยกเว้น `/metrics` ที่จงใจไม่อยู่ใน OpenAPI) — เช่นเดียวกับรหัสข้อผิดพลาด
> ด้านล่าง: รหัสที่โค้ดเปล่งได้ต้องถูกประกาศครบ และรหัสที่ประกาศต้องมีโค้ดเปล่งจริง

รหัสข้อผิดพลาดที่ API ใช้ (คงที่ ใช้ในแดชบอร์ดและเอกสารได้)

| หมวด | รหัส |
| --- | --- |
| identity | `bearer_token_required`, `invalid_identity_token`, `invalid_identity_subject`, `identity_provider_not_configured`, `identity_provider_unavailable`, `user_not_provisioned`, `verified_email_required`, `too_many_authentication_failures`, `super_admin_required`, `database_not_configured` |
| tenant | `tenant_not_found`, `tenant_role_insufficient`, `tenant_suspended`, `tenant_membership_exists`, `tenant_member_not_found`, `active_tenant_member_not_found`, `transfer_tenant_owner_before_removal`, `transfer_tenant_owner_before_role_change`, `user_not_found`, `user_not_active` |
| project | `project_not_found`, `project_role_insufficient`, `project_archived`, `project_membership_exists`, `project_member_not_found`, `project_requires_an_active_owner`, `project_status_transition_not_allowed` |
| audit | `invalid_audit_window` (เช่น `since` อยู่หลัง `until`) |
| task metadata | `task_not_found`, `task_version_conflict` |
| unified work registry | `invalid_unified_work_contract`, `unified_work_scope_mismatch`, `unified_work_record_not_found`, `unified_work_record_conflict`, `unified_work_intake_not_recorded`, `unified_work_contract_link_mismatch`, `unified_work_plan_not_recorded`, `unified_work_plan_not_approved`, `unified_work_package_not_in_plan`, `unified_work_identity_mismatch`, `unified_work_role_mismatch`, `unified_work_evidence_not_recorded`, `unified_work_qc_gate_failed` |
| unified work planner/reviewer | `unified_work_planner_review_plan_not_found`, `unified_work_planner_review_invalid_persisted_plan`, `unified_work_planner_review_document_digest_mismatch` |
| local advisory | `local_advice_disabled`, `local_advice_invalid_request`, `local_advice_unavailable` |
| unified work runtime-task control | `invalid_unified_work_runtime_task_contract`, `unified_work_runtime_task_scope_mismatch`, `unified_work_runtime_task_role_insufficient`, `unified_work_runtime_task_conflict`, `unified_work_runtime_task_not_found`, `unified_work_runtime_task_plan_not_recorded`, `unified_work_runtime_task_plan_not_approved`, `unified_work_runtime_task_plan_link_mismatch`, `unified_work_runtime_task_plan_digest_mismatch`, `unified_work_runtime_task_package_not_in_plan` |
| unified work risky-action approval | `unified_work_risky_action_approval_role_insufficient`, `unified_work_risky_action_runtime_task_not_found`, `unified_work_risky_action_approval_conflict`, `unified_work_risky_action_approval_not_found`, `unified_work_risky_action_self_decision_forbidden`, `unified_work_risky_action_approval_already_decided`, `unified_work_risky_action_approval_expired` |
| local control events | `invalid_local_control_event_contract`, `local_control_event_role_insufficient`, `local_control_event_runtime_task_not_found`, `local_control_event_conflict`, `local_control_event_snapshot_not_found`, `local_control_event_sequence_gap`, `local_control_event_first_event_must_open_run`, `local_control_event_run_binding_conflict`, `local_control_event_sequence_stale`, `local_control_event_run_already_open`, `local_control_event_run_closed`, `local_control_run_not_found`, `local_control_replay_cursor_out_of_range`, `local_control_replay_cursor_not_found` |
| cross-project integration | `cross_project_events_disabled`, `cross_project_events_not_configured`, `unknown_integration_key`, `integration_signature_required`, `invalid_integration_timestamp`, `integration_timestamp_out_of_range`, `cross_project_event_too_large`, `invalid_integration_signature`, `invalid_cross_project_event`, `invalid_cross_project_payload`, `unsupported_cross_project_event`, `kanbo_project_not_linked`, `kanbo_mapping_mismatch`, `cross_project_event_conflict`, `stale_cross_project_sequence`, `kanbo_link_already_exists`, `kanbo_link_not_found` |

## 7. แดชบอร์ด

| แผง | เรียกอะไร | พฤติกรรม |
| --- | --- | --- |
| Readiness | `/health/live`, `/health/ready`, `/api/v1/status` ทุก 30 วินาที | แสดง dependency ตามที่ API บอก; ค่าที่ไม่รู้จักเป็น `UNKNOWN` ไม่ใช่ `OK` |
| Operator registry | `GET /api/v1/platform/tenants?limit=…&status=…&offset=…` | ต้องวาง bearer token; เลือกสถานะ `active`/`suspended` ได้ (มีผลเมื่อกดปุ่มเท่านั้น); เดินหน้า/ถอยหลังทีละ 100 ด้วย `offset` โดยปุ่มจะปิดเองเมื่อไม่เต็มหน้าหรืออยู่หน้าแรก; เปลี่ยน token/ตัวกรองเริ่มที่หน้าแรกเสมอ; คอลัมน์ Created แสดง `—` เมื่อ API ส่งเวลาที่อ่านไม่ได้ (ไม่ทำให้แผงล้ม) |
| Projects | `GET /api/v1/projects?limit=50&offset=…&status=…` | ใช้ token ตัวเดียวกัน แสดงเฉพาะที่ token นั้นมองเห็น · กรองสถานะ `registered`/`active`/`archived` ได้ (ค่าอื่นถูกทิ้ง ไม่ส่งไปให้ได้ 422; เปลี่ยน ตัวกรองแล้วเริ่มที่หน้าแรก) · เดินหน้า/ถอยหลังทีละ 50 · Created แสดง `—` เมื่ออ่านเวลาไม่ได้ |
| P5.1/P5.2 persisted control board | `GET /api/v1/projects/{id}/control-events/board?limit=25&offset=…` | operator กด Checkpoints บน project ที่ API list ให้เห็น; ปุ่มก่อนหน้า/ถัดไปทีละ 25 ใช้ `offset` ที่ browser สร้างเองและ `total_persisted_snapshots` ของ response ปัจจุบัน—แต่ละคลิกเป็น bounded HTTP read ใหม่ ไม่ poll/ไม่ cursor/live-consistency promise. ค้นหาและเลือก `open`/`closed` ได้เฉพาะ safe checkpoint ที่ดาวน์โหลดมาในหน้านั้น ไม่ส่ง filter ไป API; marker ไม่ใช่ worker. แผงมี fixture ไทย/English, focus/keyboard label และ mobile table viewport เท่านั้น ไม่ใช่ full dashboard localization หรือ browser-acceptance evidence |
| Metrics | `GET /metrics` (Prometheus text) ทุกรอบเดียวกับ readiness | ไม่ต้องใช้ token; อ่านเฉพาะ 4 ซีรีส์ที่ API เปล่งจริง — 404 ใน production แสดงว่า "ปิด scrape" ไม่ใช่เลขศูนย์, ค่าเฉลี่ยคือ `_sum / _count`, "ขอบบนที่วัดได้" คือ bucket แรกที่ใส่ sample ครบทุกตัว (`+Inf` แปลว่ามีคำขอหลุดบันได) และไม่มี p95/p99 ที่ไม่ได้คำนวณ |
| Audit (ต่อ tenant) | `GET /api/v1/tenants/{id}/audit?limit=20` + ตัวกรอง `action`, `action_prefix`, `request_id`, `resource_type`, `resource_id`, `actor_user_id`, `since`, `until`, `offset` | กดปุ่ม "กิจกรรม" ที่แถวของ tenant; ใช้ token ตัวเดียวกัน, id ต้องเป็น UUID (ตรวจก่อนสร้าง path), อ่านอย่างเดียว — ค่าที่ API จะ ปฏิเสธถูกกันในเบราว์เซอร์พร้อมบอกชื่อตัวกรอง ไม่ยิง request ไปให้ได้ 422 · เดินหน้าถอยหลังทีละ 20 ด้วย `offset` · ปุ่ม "ดาวน์โหลดหน้านี้ (CSV)" บันทึกเฉพาะแถวที่เห็นอยู่ (ไม่ยิง request ใหม่, ชื่อไฟล์ระบุ tenant/offset/เวลา, เซลล์ที่ขึ้นต้นด้วย `= + @` ถูกทำให้เป็นข้อความกัน spreadsheet รันสูตร) · บอกจำนวนแถวที่อ่านไม่ได้ถ้ามี |

**ภาพที่ 5 — แผงทั้งหมดบนหน้าเดียว: แผงไหนเรียก endpoint ไหน และอะไรที่ยังไม่มี**

```mermaid
flowchart LR
    browser["เบราว์เซอร์ operator"] -->|"relative path เท่านั้น"| vite["Vite: proxy /api /health /metrics"]
    vite --> panels["แผงใน App.tsx"]
    panels --> ready["Readiness: /health/live + /health/ready<br/>UNKNOWN ไม่ใช่ OK"]
    panels --> runtime["Runtime cards: /api/v1/status<br/>agent_execution ยัง disabled"]
    panels --> metrics["Metrics: /metrics<br/>404 = ปิด scrape ใน production"]
    panels --> token["แผงที่ต้องใช้ token (เก็บใน memory เท่านั้น)"]
    token --> registry["GET /api/v1/platform/tenants<br/>super admin เท่านั้น · status + offset ทีละ 100"]
    token --> projects["GET /api/v1/projects<br/>เฉพาะที่ token นี้มองเห็น · offset ทีละ 50"]
    token --> board["P5.1/P5.2: GET /api/v1/projects/{project_id}/control-events/board?limit=25&offset=…<br/>เลือก project ก่อน · manual bounded pages / local page-only filter<br/>no live progress / no WebSocket"]
    token --> me["GET /api/v1/me<br/>บอกว่า token นี้เป็นใคร"]
    token --> audit["GET /api/v1/tenants/{id}/audit?limit=20<br/>ตัวกรอง: action/prefix · request id · resource · actor · เวลา<br/>ทีละ 20 + offset · อ่านอย่างเดียว: action · actor · request id"]
    ready --> api["FastAPI :8000"]
    runtime --> api
    metrics --> api
    registry --> api
    projects --> api
    board --> api
    me --> api
    audit --> api
```

อ่านภาพที่ 5: แผง readiness, runtime และ metrics ไม่ต้องใช้ token จึงทำงานได้แม้ยังไม่มี IdP — และเป็นส่วนที่
บอกได้ว่า stack ยังดีอยู่ไหม ส่วนแผง registry/projects/`/api/v1/me` ต้องมี token ที่ถูกต้อง และเมื่อถูกปฏิเสธ
จะแสดงรหัสของ API ตรง ๆ ไม่ใช่ตารางว่าง แผง audit อ่านเพิ่มได้ทีละ tenant (20 รายการล่าสุด) เพื่อดูว่าเกิดอะไรขึ้น โดยไม่ต้อง grep log เอง ส่วน P5.1/P5.2 control board ต้องเลือก project ที่ token มองเห็นก่อน แล้วจึงเปลี่ยนหน้า checkpoint ที่ persist แล้วด้วยปุ่มทีละ 25; ตัวกรองทำได้เฉพาะข้อมูลในหน้าที่อยู่บนจอ
ไม่ใช่ event activity timeline, worker progress หรือ live stream

**กติกาของ token ในแดชบอร์ด (สำคัญ)**
- อยู่ในหน่วยความจำของ component เท่านั้น: ไม่เขียน `localStorage`/`sessionStorage`/cookie, ไม่ขึ้นใน URL, ไม่แสดงบนจอ, ไม่ถูก log
- ส่งเฉพาะเมื่อผู้ใช้สั่ง (กด "ใช้ token นี้" / "โหลดใหม่") — การ poll readiness ไม่ส่ง token และการเปลี่ยนตัวกรองก็ไม่ยิง request เอง
- รีเฟรชหน้าหรือกด "ล้าง token" = ล้างทิ้ง
- เมื่อโหลดสำเร็จ จะแสดงว่า token นี้เป็นของใคร (`GET /api/v1/me`: email, global role, สถานะบัญชี) — ถาม API ไม่ได้ถอด token ในเบราว์เซอร์
- เมื่อถูกปฏิเสธ: แสดงรหัสจาก API ตรง ๆ + `request id` ของ response นั้นเพื่อ grep ใน log ได้ — ไม่มีกรณีใดที่ตารางว่างถูกใช้แทนความผิดพลาด
- **นี่ไม่ใช่ระบบ login**: ผู้ใช้จริงยัง sign in เองไม่ได้ (ยังไม่มี IdP/หน้า login/session)

## 8. สคริปต์สำหรับ operator

**ภาพที่ 6 — เลือกสคริปต์ให้ตรงกับงาน (อ่านอย่างเดียว: smoke check, `--list`, onboard, audit-age; ที่เหลือเขียนข้อมูลหรือไฟล์)**

```mermaid
flowchart TD
    job{"งานที่ต้องทำ"} -->|"stack ยังดีอยู่ไหม"| smoke["scripts/smoke_check.py<br/>--check-migrations --check-fail-closed --check-metrics --check-dashboard"]
    job -->|"รับคนใหม่หรือให้สิทธิ์"| prov["scripts/provision_user.py<br/>--subject --email --display-name (+ --promote)<br/>เขียน DB"]
    job -->|"ดูว่าใครมีสิทธิ์อะไร"| inv["scripts/provision_user.py --list<br/>อ่าน DB อย่างเดียว ใช้ได้แม้ IdP ยังไม่พร้อม"]
    job -->|"จะ onboard โปรเจกต์"| onb["scripts/onboard_project.py --repository PATH<br/>read-only: ไม่ clone ไม่เขียน ไม่รันคำสั่ง"]
    job -->|"สำรองหรือกู้ development DB"| backup["scripts/db_maintenance.py backup / verify / restore / restore-drill<br/>drill กู้ลงฐานชั่วคราว ไม่แตะฐานจริง"]
    job -->|"เตรียมตัดสินใจ ADR-006"| age["scripts/db_maintenance.py audit-age · audit-retention-plan --older-than-days N<br/>อ่านอย่างเดียว ไม่ลบ"]
    smoke --> ev["ทุกคำสั่งพิมพ์ผลที่ตรวจได้ (JSON หรือบรรทัดสรุป) — เก็บไว้เป็นหลักฐาน"]
    prov --> ev
    inv --> ev
    onb --> ev
    backup --> ev
    age --> ev
```

```bash
# 1) ตรวจสุขภาพ API + แดชบอร์ด (อ่านอย่างเดียว ไม่เขียนอะไร)
PYTHONPATH=apps/api .venv/bin/python scripts/smoke_check.py --base-url http://127.0.0.1:8000 \
  --check-migrations --check-fail-closed --check-metrics \
  --check-dashboard --dashboard-url http://127.0.0.1:5173

# 2) provision บัญชีจาก OIDC subject (ไม่ต้องใช้ token/รหัสผ่านใน command)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<OIDC_SUB>' --email '<VERIFIED_EMAIL>' --display-name '<NAME>'

# 3) ดูรายการบัญชีที่ provision ไว้ (ใช้ DB อย่างเดียว ใช้ได้แม้ IdP ยังไม่พร้อม)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py --list --limit 50 --offset 0

# 4) ตรวจ manifest โปรเจกต์ก่อน onboard (read-only: ไม่ clone ไม่เขียน ไม่รันคำสั่ง)
PYTHONPATH=apps/api .venv/bin/python scripts/onboard_project.py --repository /path/to/approved-repo \
  --manifest /path/to/approved-repo/.no7/project.yaml --compact

# 5) backup/verify/restore ฐานข้อมูล development เท่านั้น
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py backup --output /backups/no7-manual.dump

# 6) audit มีอยู่มากแค่ไหน (อ่านอย่างเดียว ไม่ลบ) — ใช้ประกอบการตัดสินใจ ADR-006
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py audit-age --older-than-days 365

# 6.1) แบบ machine-readable สำหรับแนบ ticket/ADR: JSON ก้อนเดียว (report_version, tool, read_only, ตัวเลข)
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py audit-age --older-than-days 365 --json

# 7) ถ้าจะตัดสินใจเก็บนานเท่าใด: ดูรายเดือน/ราย resource_type/แถวที่มี request_id (ยังไม่ลบอะไร)
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py audit-retention-plan --older-than-days 365 --json

# 8) drill การกู้คืน: restore ลงฐานข้อมูลชั่วคราวแล้วเทียบจำนวนแถว + alembic_version (ฐานจริงถูกอ่านเท่านั้น)
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore-drill --backup /backups/no7-manual.dump \
  --report /backups/drill-2026-11-10.json

# 9) ก่อนเชื่อ dump ทั้งโฟลเดอร์: ตรวจว่าไฟล์ไหนอ่านได้โดยคนอื่น / ไม่ใช่ archive / เก่าเกินกำหนด
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py list-backups --directory /backups \
  --older-than-days 30

# 9.1) รูป machine-readable สำหรับ nightly check: JSON ก้อนเดียว ไม่มีข้อความอื่นบน stdout
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py list-backups --directory /backups --json

# 10) ก่อนยก stack ขึ้นเครื่องเป้าหมาย: ตรวจว่าไฟล์ครบ, .env เป็นส่วนตัวและมีครบ, Docker + Compose v2 พร้อม,
#     โฟลเดอร์ dump ไม่มีไฟล์ที่ไม่ควรเชื่อ (อ่านอย่างเดียว ไม่เริ่ม container ไม่พิมพ์ค่า secret)
PYTHONPATH=apps/api .venv/bin/python scripts/preflight.py --env-file .env --compose-file infra/compose.yaml \
  --backup-directory /backups

# 10.1) รูป machine-readable ของ preflight (exit 1 เมื่อมีแถว failed)
PYTHONPATH=apps/api .venv/bin/python scripts/preflight.py --json
```

ธงที่ใช้บ่อย: `--offset` ข้ามแถวเมื่อไล่รายการบัญชี · `--manifest` ชี้ manifest เองแทนค่าเริ่มต้น
`<repo>/.no7/project.yaml` · `--compact` ให้ JSON บรรทัดเดียวสำหรับต่อ pipe · `--output` กำหนดที่เก็บ dump
(ค่าเริ่มต้น `backups/no7-<UTC timestamp>.dump`) — `test_operator_surface.py` ตรวจว่าทุกธงที่เอกสาร
บอกให้ใช้มีอยู่จริงในสคริปต์ และทุกธงในสคริปต์มีที่ไหนสักแห่งในเอกสารที่บอกวิธีใช้

### Native Windows gateway (Batch G1 — ยังไม่ start service)

สำหรับ Notebook Windows ที่ไม่ใช้ Docker/WSL2 ให้คัดลอก config local, ตรวจ contract และ generate
Caddy config แบบ local-only ก่อนเสมอ:

```powershell
Set-Location D:\project_backup\no7_ai_dev_team_plan
.\scripts\setup.ps1 -Environment development
.\scripts\check-environment.ps1 -Environment development -AsJson
.\scripts\setup-gateway.ps1 -Environment development
.\scripts\status.ps1 -Environment development -AsJson
```

สี่คำสั่งนี้ไม่ start/stop service, ไม่เปิด tunnel, ไม่สร้าง firewall rule และไม่ติดตั้ง dependency. ขั้น
`-TrustLocalCA` ต้อง run แบบ Administrator หลัง review Caddy configuration; `setup-tunnel.ps1` จะปฏิเสธ
จนกว่า local config เปิด external access หลังผ่าน security acceptance, Cloudflare Access ถูกตั้งค่า และ
operator ยืนยัน hostname ที่ถูกต้อง. `start.ps1`, `stop.ps1`, `restart.ps1`, `test.ps1` และ `doctor.ps1`
มีแล้วและใช้ PID record + process start time เพื่อไม่แตะ service/tunnel อื่น แต่ยังไม่ได้ execute บน Windows;
`start.ps1` จะหยุดเองเมื่อ source-license/basePath/production-build/Caddy audit ไม่ผ่าน. `deploy-staging.ps1`
และ `deploy-production.ps1` มี strict host-key SSH wrapper ไป VM100 แล้ว แต่ต้องมี remote approval file,
release ID ที่ review แล้ว, `-Apply` และ production hostname confirmation; ยังไม่เคยเชื่อม/execute กับ VM100.
จึงห้ามอ้างว่าระบบ native runtime เปิดใช้งานแล้ว. ดู
`docs/NATIVE_RUNTIME_GATEWAY.md` สำหรับ Windows/Ubuntu, TLS, Cloudflare และ source-license gate.

Python helpers ที่ PowerShell เรียกใช้และใช้ใน CI/local audit มี interface ดังนี้ (render tunnel จะ fail
ตามเจตนาถ้า profile ยังปิด external access):

```bash
python scripts/runtime_config.py --config '<local-runtime-config>' --environment development check
# Read-only: compare a valid, still-blocked U9 record with the selected local runtime/route contract.
# A matching result remains blocked and is not host acceptance or a start authorization.
PYTHONPATH=apps/api python scripts/verify_gateway_acceptance_preparation.py \
  --config '<local-runtime-config>' --environment development \
  --preparation '<blocked-u9-preparation-record.json>'
python scripts/runtime_config.py --config '<local-runtime-config>' --environment development render-caddy \
  --output .runtime/gateway/Caddyfile
python scripts/verify_frontend_gateway.py --kanbo-dir resource/07-kanbo \
  --lamplark-dir resource/134-lamplark --strict
# read-only validation used by VM100 deploy/rollback; it never deploys by itself
python scripts/deployment_gate.py --approval-file /etc/no7-officer/staging/approvals/reviewed.json \
  --releases-root /opt/no7-officer-stage/releases --release-id 20261202.1 --environment staging
# creates a non-secret, first-use VM100 config and refuses to overwrite one
python scripts/runtime_config.py init-vm100-config --project-root /opt/no7-officer \
  --output '<absolute VM100 runtime-config path from docs/NATIVE_RUNTIME_GATEWAY.md>'
```

`preflight.py` เป็น go/no-go **ก่อน** ยก stack บนเครื่องเป้าหมาย ไม่ใช่หลัง: ตรวจ `infra/compose.yaml` +
`apps/api/Dockerfile` + `infra/migrations` + `alembic.ini` ว่าอยู่ครบ, `yaml.safe_load` compose ได้,
`.env` มีอยู่และ mode `600`, `.env` นิยามตัวแปรทุกตัวที่ compose บังคับไว้ด้วย `${NAME:?...}` (อ่านรายชื่อจาก
ไฟล์ compose เอง ไม่มี list ที่สองให้เพี้ยน), `docker --version` และ `docker compose version` ตอบ, และ
inventory ของโฟลเดอร์ dump ไม่มีปัญหา — แถว `migrations` ถูก **skip อย่างตั้งใจ** เพราะต้องมีฐานข้อมูลจริง
(`smoke_check.py --check-migrations` คือคำตอบหลัง bring-up) ค่า secret ไม่ถูกพิมพ์ออกมาเลย มีแต่ชื่อตัวแปร
และมันไม่พิสูจน์อะไรเกี่ยวกับเครื่องเป้าหมาย — พิสูจน์แค่ว่า "ของพร้อม" หรือ "ยังไม่พร้อม เพราะอะไร"

`restore-drill` เริ่มด้วยการตรวจราคาถูกแบบเดียวกับ `verify` (ไม่เริ่ม container): ต้องเป็น regular file ไม่ใช่
symlink, mode `600` (ไม่ให้ group/others อ่าน), ไม่ว่าง และขึ้นต้นด้วย `PGDMP` — dump ที่ไม่ผ่านข้อใดข้อหนึ่งจะถูก
ปฏิเสธ **ก่อน** มีการ DROP/CREATE ฐานชั่วคราวใด ๆ เพราะ dump ที่แชร์เกินคือ dump ที่มีข้อมูลส่วนบุคคล

`restore-drill` ไม่ได้เทียบแค่จำนวนแถว: มันอ่าน `alembic_version` ของฐานจริงและของฐานชั่วคราวด้วย แล้วรายงาน
`live_revision` / `restored_revision` / `schema_matched` — เพราะ dump ที่ถ่ายก่อน migration อาจมีจำนวนแถวตรงเป๊ะ
แต่ schema ที่กู้กลับมาใช้กับโค้ดปัจจุบันไม่ได้ และถ้าอ่าน revision ไม่ได้ (ไม่มีตาราง `alembic_version`)
ผลคือ `schema_matched: false` ไม่ใช่ "ผ่าน" — คำสั่งจะ exit 1 พร้อมข้อความ "Schema revisions differ"

`--report PATH` ของ `restore-drill` เขียนผล drill เป็นไฟล์ JSON หลักฐาน (mode 0600) ที่เก็บไว้นอก Git
ข้าง ๆ dump: มี `report_version`, `tool`, `recorded_at`, path ของ dump, ตัวเลข `live`/`restored` ทั้งสามตาราง,
`live_revision`/`restored_revision`/`schema_matched` และ `matched` — ไฟล์นี้ **ไม่ถูกเขียนทับ** ถ้า path มีอยู่แล้ว คำสั่งจะจบด้วย exit 2 และบอกว่าไม่ยอมทับ
หลักฐานเดิม และกรณีจำนวนแถวไม่ตรงก็ยังเขียนไฟล์ไว้ (พร้อม exit 1) เพราะหลักฐานว่า backup ไม่ reproduce
ฐานจริงคือสิ่งที่ต้องเก็บไว้ ไม่ใช่สิ่งที่ต้องกลบ

`list-backups --json` ให้ JSON ก้อนเดียว (`report_version`, `tool`, `read_only`, ตัวเลขทั้งหมด + `problems`)
และ exit code ยังเป็นตัวบอกผล (1 เมื่อมีปัญหาจริง) — ในโหมดนี้ไม่มีข้อความ human หรือ stderr ให้ต้องแกะ
(ทุกอย่างอยู่ใน JSON) เหมาะกับการต่อ CI/สคริปต์ ต่างจากโหมดปกติที่พิมพ์ตารางสรุปและอธิบายปัญหาเป็นภาษา operator

`list-backups` เป็นการตรวจทั้งโฟลเดอร์แบบอ่านอย่างเดียว (ไม่เริ่ม container ไม่เปิดไฟล์เกิน 5 ไบต์แรก
ไม่แตะ dump เลย): นับจำนวน/ขนาด dump, บอก `oldest`/`newest`, รายงาน dump ที่เก่ากว่ากำหนด, dump ที่ group หรือ
others อ่านได้ (ต้องเป็น `600`), ไฟล์ที่ไม่ขึ้นต้นด้วย `PGDMP`, ไฟล์ที่อ่านไม่ได้ และ symlink — exit 1 เมื่อมี
ปัญหาเหล่านี้จริง เพื่อให้ "โฟลเดอร์ full of dumps ที่ไม่มีใครดู" กลายเป็นสิ่งที่ CI หรือ operator เห็น

**ภาพที่ 7 — สำรอง → ตรวจ → กู้: จุดที่หยุดได้ และจุดที่ไม่มีการย้อนกลับ**

```mermaid
flowchart TD
    start(["ต้องสำรอง development DB"]) --> bak["db_maintenance.py backup<br/>pg_dump ลงไฟล์ temp ก่อน"]
    bak --> ok1{"pg_restore --list ผ่าน"}
    ok1 -->|"ไม่ผ่าน"| discard["ทิ้ง temp dump และ exit ไม่เป็นศูนย์<br/>ไม่มีไฟล์เสียถูกเผยแพร่"]
    ok1 -->|"ผ่าน"| publish["publish แบบ atomic ด้วย hard link แล้วลบ temp<br/>mode 0600 · dir 0700 · ไม่ทับไฟล์เดิม"]
    publish --> verify["db_maintenance.py verify PATH<br/>regular file · mode 0600 · PGDMP · pg_restore --list"]
    verify --> gate{"จะกู้จริงหรือไม่"}
    gate -->|"แค่ตรวจ"| dry["restore PATH โดยไม่ใส่ --apply<br/>pg_restore --list เท่านั้น ไม่แตะฐานข้อมูล"]
    gate -->|"กู้จริง"| apply["restore PATH --apply --confirm-database no7"]
    apply --> tx["pg_restore --clean --if-exists --exit-on-error --single-transaction<br/>ล้มกลางทาง = rollback ทั้งก้อน"]
    tx --> health["ตรวจ /health/ready และรัน smoke check อีกครั้ง"]
    health --> record["เก็บหลักฐานนอก Git<br/>dump มีข้อมูลส่วนบุคคล"]
    discard --> stop1(["หยุด: แก้สาเหตุแล้วทำใหม่"])
    dry --> stop2(["หยุดตรงนี้ได้ ไม่มีอะไรเปลี่ยน"])
    record --> done2(["ปิดงานได้"])
```

อ่านภาพที่ 7: มีสองจุดที่ **หยุดได้ฟรี** (ตรวจ dump, และ `restore` แบบไม่ใส่ `--apply`) และมีจุดเดียวที่
เปลี่ยนฐานข้อมูลจริง (`--apply --confirm-database no7`) ซึ่งอยู่ใน transaction เดียวจึงย้อนกลับได้ทั้งก้อน —
และตั้งแต่ไอเท็ม 79 มีคำสั่ง `restore-drill` ที่ทำ drill ให้อัตโนมัติ (restore ลงฐานชั่วคราว + เทียบจำนวนแถว
+ เทียบ `alembic_version` สองฝั่ง) แต่ยังไม่มีใครเคยรันบนเครื่องเป้าหมาย (`docs/DEV_DATABASE_BACKUP.md` บอกไว้ตรง ๆ)

**ภาพที่ 8 — ตรวจ dump อย่างเดียวไม่พอ: drill ที่พิสูจน์ว่าข้อมูลกลับมา**

```mermaid
flowchart TD
    start["scripts/db_maintenance.py restore-drill --backup PATH"] --> dump["มี dump อยู่แล้วหรือยัง"]
    dump -->|"ไม่มี"| take["create_backup() ใหม่<br/>mode 0600 · ตรวจ PGDMP + pg_restore --list"]
    dump -->|"มี"| guard{"ฐานจริงมีข้อมูลไหม"}
    take --> guard
    guard -->|"ว่าง"| refuse(["หยุด: drill กับฐานว่างไม่พิสูจน์อะไร"])
    guard -->|"มี"| counts["นับ tenants · projects · audit_logs<br/>และอ่าน alembic_version จากฐานจริง (อ่านเท่านั้น)"]
    counts --> drop["DROP DATABASE IF EXISTS no7_restore_drill"]
    drop --> create["CREATE DATABASE no7_restore_drill"]
    create --> restore["pg_restore --exit-on-error --single-transaction<br/>--dbname=no7_restore_drill"]
    restore --> recount["นับสามตารางเดิม + อ่าน alembic_version<br/>ในฐานชั่วคราว"]
    recount --> cleanup["finally: DROP ฐานชั่วคราวอีกครั้ง<br/>(ล้มกลางทางก็ยังล้าง)"]
    cleanup --> compare{"แถวและ schema ตรงกันไหม"}
    compare -->|"ตรง"| evidence{"ระบุ --report PATH ไหม"}
    compare -->|"ไม่ตรง"| evidence
    evidence -->|"ระบุ"| save["เขียน JSON หลักฐาน mode 0600<br/>ไฟล์มีอยู่แล้ว = exit 2 ไม่ยอมทับ"]
    evidence -->|"ไม่ระบุ"| verdict{"ผล drill"}
    save --> verdict
    verdict -->|"ตรง"| ok(["exit 0 — เก็บตัวเลขหรือไฟล์ JSON คู่กับ path ของ dump"])
    verdict -->|"ไม่ตรง"| fail(["exit 1 — แถวหรือ revision ไม่ตรง (ยังเขียนหลักฐานไว้)"])
```

อ่านภาพที่ 8: ฐานจริงถูก **อ่านเท่านั้น** (dump + นับแถว) การเขียนทั้งหมดเกิดในฐานชั่วคราวที่ถูกล้างทิ้ง
ใน `finally` — และถ้าฐานจริงว่าง คำสั่งจะปฏิเสธก่อนเขียนอะไรเลย เพราะ "ค่าว่างตรงกับค่าว่าง" ไม่ใช่หลักฐาน
ส่วน `--report PATH` ทำให้ได้หลักฐานที่ยกไปตรวจต่อได้: JSON mode 0600 ที่ไม่ถูกเขียนทับ และถูกเขียนทั้งตอน
ผ่านและตอนไม่ผ่าน (เฉพาะตอนผ่านเท่านั้นที่ exit code เป็น 0)

**ภาพที่ 9 — ขอบเขตของ onboarding: อ่านเท่านั้น และอะไรที่ยังไม่ต่อ**

```mermaid
flowchart LR
    repo["repository ที่อนุมัติ (D-05)<br/>ผู้ดูแลวางไฟล์เอง"] --> manifest[".no7/project.yaml<br/>ไม่เกิน 32 KiB และไม่เป็น symlink"]
    manifest --> validate["validator ตาม schema: strict fields · version 1<br/>HTTPS url ไม่มี credential · path ต้องอยู่ใน repo"]
    validate -->|"ไม่ผ่าน"| refuse["ปฏิเสธพร้อมเหตุผล<br/>ไม่เขียน ไม่ clone ไม่รันอะไรเลย"]
    validate -->|"ผ่าน"| inspect["inspect_repository: ดู marker ของ ecosystem<br/>อ่านชื่อไฟล์เท่านั้น ไม่วิเคราะห์ dependency"]
    inspect --> report["report: report_version · read_only=true<br/>repository{ecosystems, has_git_metadata, has_project_manifest} · manifest"]
    report -->|"--compact"| line["JSON บรรทัดเดียวสำหรับต่อ pipe"]
    report --> operator["operator อ่านผลแล้วตัดสินใจเอง"]
    model["model หรือ worker"] -.->|"ยังไม่ต่อ"| report
    report -.->|"execution.test_commands เป็นข้อมูลเท่านั้น"| never["ไม่มีโค้ด runtime อ่าน field นี้<br/>มี test สแกนทั้ง no7_api และ scripts กันไว้"]
```

อ่านภาพที่ 9: onboarding ตอนนี้จบที่ "อ่านแล้วรายงาน" — ไม่มี clone, checkout, เขียนไฟล์ หรือรันคำสั่ง
(`read_only: true` ในผลลัพธ์) และ `execution.test_commands` เป็นข้อมูลที่ owner ประกาศไว้สำหรับเฟสถัดไป
เท่านั้น ถ้ามีโค้ดส่วนไหนเริ่มอ่านหรือรัน field นี้ test จะ fail ก่อน — ตัวเลขในภาพ (32 KiB, ขอบของ schema)
ถูกตรวจกับโค้ดและ schema โดย `test_onboarding_docs_claims.py`

`smoke_check.py` พิมพ์ JSON หนึ่งก้อนและ exit `1` เมื่อมีข้อใดผิด:
- `--check-migrations` ต้องมี database (เทียบ `alembic current` กับ head ของสคริปต์)
- `--check-fail-closed` ยิง protected `GET` 5 เส้นทางด้วย token ปลอมค่าคงที่ — รวม `/api/v1/tenants/{id}/audit?limit=20` ที่มี path parameter และ query (เส้นทางที่แผง audit เรียกจริง) — และผ่านเฉพาะเมื่อได้รหัสที่รู้จักบน `401/403/429/503` (ไม่ยิง write route เลย จึงสร้างข้อมูลไม่ได้แม้ auth จะพัง) · ถ้าเจอ `503 database_not_configured` จะรายงานเป็น `skipped` ไม่ใช่ `ok`
- `--check-metrics` ตรวจว่า `/metrics` ตอบครบทั้ง 2 counter, limiter gauge และ histogram `no7_http_request_duration_seconds` **ที่มี sample จริง** (ยิง `/health/live` หนึ่งครั้งก่อน scrape เพราะ scrape ถูก render ก่อนคำขอของตัวเองจะถูกนับ) ถ้าได้ `404` จะบอกว่า “metrics disabled (production default)” และถ้า histogram มีแต่ `_count 0` จะรายงานว่า middleware ไม่ได้วัดเวลา — ไม่ปล่อยให้ชื่อที่มีอยู่แต่ไม่มีข้อมูลผ่าน
- `--check-dashboard` ตรวจคอนเทนเนอร์แดชบอร์ดสามชั้น: หน้าเว็บต้องมี mount point + module script · `/health/live` ต้องตอบผ่าน proxy (จับ `VITE_API_PROXY_TARGET` ที่ตั้งผิด) · และ **path ของ API จริง** ต้องผ่าน proxy ด้วย — probe ยิง `GET /api/v1/tenants/0000…/audit?limit=20&offset=0` โดยไม่ใช้ token แล้วต้องได้คำปฏิเสธที่รู้จัก (401/403/429/503) พร้อม `detail` ของ API **และ** `x-request-id` ที่ถูกรูปแบบ; ถ้าได้ `404`/`405` แปลว่า dev server ไม่ได้ forward path ซ้อนหรือตัด query ทิ้ง — ซึ่งเป็นจุดที่ `/health/live` ตรวจไม่ถึง

## 9. การติดตั้ง

**ภาพที่ 10 — เลือกทางติดตั้งให้ตรงกับสิ่งที่ต้องการตรวจ**

```mermaid
flowchart TD
    need{"ต้องการอะไร"} -->|"ดูว่าโค้ดรันและ fail-closed จริง"| p1["ทางที่ 1 — API เดี่ยว<br/>venv + uvicorn + curl /health/live"]
    need -->|"stack เต็มบนเครื่องนี้"| p2["ทางที่ 2 — scripts/dev.sh<br/>postgres + redis + migrate + api + dashboard"]
    need -->|"เครื่องเป้าหมาย Proxmox"| p3["ทางที่ 3 — docs/COMPOSE_BRINGUP.md<br/>ทำตามลำดับแล้วเก็บหลักฐาน"]
    p1 --> r1["/health/ready = 503 และเส้นทางที่ต้องยืนยันตัวตน = 503 database_not_configured<br/>เป็นพฤติกรรมที่ถูกต้อง ไม่ใช่บั๊ก"]
    p2 --> r2["alembic upgrade head แล้ว /health/ready = ok<br/>และ log มี auth_failure_limiter backend=redis"]
    p3 --> r3["หลักฐานที่ต้องเก็บ: JSON ของ smoke check, alembic current, /metrics หนึ่งครั้ง"]
    r2 --> idp{"มี IdP จริงพร้อม JWKS หรือยัง"}
    idp -->|"ยัง"| stop9["หยุดก่อนใช้งานจริง<br/>ตั้ง NO7_OIDC_ISSUER และ AUDIENCE และ JWKS_URL ให้ครบก่อน"]
    idp -->|"มีแล้ว"| use9["ไปที่วิธีใช้งาน หัวข้อ 11"]
```

### 9.1 สิ่งที่ต้องมี
- Linux (แนะนำ Ubuntu) หรือ macOS; Python **3.11+**, Node **22**, npm
- ทางเลือกสำหรับ stack เต็ม: Docker Engine + Docker Compose plugin
- (อนาคต) OIDC provider ที่มี JWKS แบบ HTTPS — ถ้ายังไม่มี ระบบจะปฏิเสธทุกเส้นทางที่ต้องยืนยันตัวตน (ไม่ใช่ปล่อยผ่าน)

### 9.2 ทางที่ 1 — รันเฉพาะ API ในเครื่อง (เร็วที่สุด ไม่ต้องมี DB)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.lock
PYTHONPATH=apps/api .venv/bin/python -m uvicorn no7_api.main:app --port 8000 --reload
curl -s http://127.0.0.1:8000/health/live
```

โหมดนี้ `/health/ready` จะรายงาน dependency ไม่พร้อม และเส้นทางที่ต้องยืนยันตัวตนจะตอบ `503 database_not_configured` — เป็นพฤติกรรมที่ถูกต้อง (fail-closed) ไม่ใช่บั๊ก

### 9.3 ทางที่ 2 — Compose (development stack เต็ม)

```bash
cp .env.example .env       # ตั้ง NO7_POSTGRES_PASSWORD เป็นค่าที่แข็งแรง (local-only)
./scripts/dev.sh
# API:        http://127.0.0.1:8000/health/live
# Dashboard:  http://127.0.0.1:5173
# Metrics:    http://127.0.0.1:8000/metrics
```

`compose` ประกอบด้วย `postgres:16-alpine`, `redis:7-alpine`, `migrate` (รัน `alembic upgrade head` ก่อน API เริ่ม), `api`, `dashboard` — **ทุกพอร์ตผูกกับ 127.0.0.1 เท่านั้น** และ `api` ได้ `NO7_REDIS_URL` มาด้วย ทำให้ limiter ใช้ Redis

`scripts/dev.sh` **ตรวจก่อนหนึ่งครั้ง** แล้วจึงเรียก Docker — ทุกข้อตกเร็วกว่าที่ Docker จะแตะเครื่อง:
- ต้องรันจาก root ของ repo (`infra/compose.yaml` ต้องมี) และต้องมี `.env` (ถ้าไม่มี จะบอกให้ copy จาก `.env.example`)
- ต้องมี `docker` และ **Compose v2 plugin** (`docker compose version` ต้องออก v2.x — `docker-compose` แบบเดิมไม่รองรับ)
- ถ้า `.env` ไม่ได้เป็น mode 600 จะ **เตือน** แต่ยังรันต่อ (ไม่ใช่ข้อผิดพลาด)
- คำสั่งจริงคือ `docker compose --env-file .env -f infra/compose.yaml up --build` — ส่ง `--detach` (หรือ `-d`) เพื่อรันเบื้องหลังได้, ไม่ใส่ = foreground พร้อม Ctrl-C ปิดทั้ง stack

พฤติกรรมทั้งหมดนี้ถูกตรวจด้วย `apps/api/tests/test_dev_script.py` โดยใช้ `docker` ปลอมบน `PATH` (ไม่ต้องมี daemon): ข้อความปฏิเสธแต่ละแบบ, คำสั่งที่ถูกเรียกจริง และการไม่ส่ง `--detach` ซ้ำ

**ภาพที่ 11 — `scripts/dev.sh` ตรวจอะไรก่อนถึงมือ Docker (ทุกทางออกคือข้อความที่บอกทางแก้)**

```mermaid
flowchart TD
    start["/scripts/dev.sh (อาจใส่ --detach หรือ -d)"] --> root{"อยู่ที่ root ของ repo?<br/>infra/compose.yaml มีไหม"}
    root -->|"ไม่"| e1["exit 1 — Run this from the repository root"]
    root -->|"ใช่"| env{".env มีไหม"}
    env -->|"ไม่"| e2["exit 1 — Missing .env<br/>copy .env.example แล้วแก้รหัส"]
    env -->|"ใช่"| mode{".env เป็น mode 600?"}
    mode -->|"ไม่"| warn["เตือน chmod 600 .env แล้วไปต่อ"]
    mode -->|"ใช่"| hasdocker{"มี docker ไหม"}
    warn --> hasdocker
    hasdocker -->|"ไม่"| e3["exit 1 — docker is not installed"]
    hasdocker -->|"ใช่"| plugin{"docker compose version<br/>ออก v2.x ไหม"}
    plugin -->|"ไม่"| e4["exit 1 — ต้องมี Compose v2 plugin"]
    plugin -->|"ใช่"| up["exec docker compose --env-file .env<br/>-f infra/compose.yaml up --build<br/>เติม --detach เมื่อสั่ง"]
    up --> after["postgres/redis healthy → migrate exit 0<br/>→ api healthy → dashboard"]
```

อ่านภาพที่ 11: สี่ข้อแรกตกเร็วกว่าที่ Docker จะแตะเครื่อง และแต่ละข้อพิมพ์ทางแก้ไว้ในข้อความเอง —
ถ้าไฟล์นี้เปลี่ยนคำสั่งหรือลำดับการตรวจ เทสต์ `test_dev_script.py` จะ fail ก่อนที่ใครจะเจอตอนใช้งานจริง

### 9.4 ทางที่ 3 — เครื่องเป้าหมาย (Proxmox VM)

ทำตาม `docs/COMPOSE_BRINGUP.md` ทีละขั้น: เตรียม `.env` → `docker compose up` → `alembic upgrade head` → `scripts/smoke_check.py --check-migrations --check-fail-closed --check-dashboard` แล้ว **เก็บหลักฐาน** (JSON ของ smoke check, `alembic current`, บรรทัด `auth_failure_limiter backend=redis`, และ `/metrics` หนึ่งครั้ง)
เอกสารนี้เขียนไว้ครบแต่ **ยังไม่ได้รันจริง** เพราะ sandbox ไม่มี Docker/PostgreSQL/Redis

### 9.5 ตัวแปรสภาพแวดล้อม (ทุกตัวขึ้นต้นด้วย `NO7_`)

**ภาพที่ 12 — ตัวแปร `NO7_*` ตัวไหนคุมส่วนไหนของระบบ**

```mermaid
flowchart LR
    compose["Compose เท่านั้น<br/>NO7_POSTGRES_PASSWORD"] -.-> env
    env["ตั้งค่าใน .env หรือ environment<br/>ทุกตัวขึ้นต้นด้วย NO7_"] --> settings["Settings (pydantic-settings)<br/>ตรวจค่าตอน startup"]
    settings --> dbcfg["NO7_DATABASE_HOST และ _PORT และ _USER และ _PASSWORD และ _NAME<br/>engine · readiness · Alembic"]
    settings --> rediscfg["NO7_REDIS_URL<br/>readiness + failure limiter ที่ใช้ร่วมกัน"]
    settings --> oidccfg["NO7_OIDC_ISSUER และ _AUDIENCE และ _JWKS_URL<br/>ต้องครบทั้งสาม"]
    settings --> exposure["NO7_ENVIRONMENT · NO7_EXPOSE_DOCS · NO7_METRICS_ENABLED<br/>การเปิดเผย docs และ metrics"]
    settings --> teamcfg["NO7_CONFIG_PATH<br/>team config ที่ตรวจตอน startup"]
    settings --> crosscfg["NO7_CROSS_PROJECT_EVENTS_ENABLED · _KANBO_KEY_ID · _KANBO_HMAC_SECRET · _MAX_CLOCK_SKEW_SECONDS<br/>signed Kanbo projection receiver เท่านั้น"]
    dbcfg --> missing["ขาดตัวใดตัวหนึ่ง = readiness 503<br/>ไม่เดาค่าแทน"]
    oidccfg --> missing
    rediscfg --> noredis["ไม่ตั้ง = limiter อยู่ใน process เดียว<br/>ยังไม่ปล่อยผ่าน แต่ไม่แชร์ข้าม process"]
    exposure --> prod["production: docs และ metrics ปิดเอง<br/>เว้นแต่สั่งเปิด"]
```

อ่านภาพที่ 12: ตัวแปรทุกตัวอ่านที่ `Settings` ที่เดียวจึงตรวจได้ตอน startup (เช่น scheme ของ `NO7_REDIS_URL`
ผิดจะไม่ยอมเริ่ม ดีกว่าไปพังที่ readiness ทีหลัง) — และตารางข้างล่างถูกตรวจสองทางโดย
`test_operator_surface.py`: ตัวแปรในโค้ดต้องอยู่ในตาราง และตัวแปรในตารางต้องมีจริงในโค้ด

| ตัวแปร | ใช้ทำอะไร | ค่าเริ่มต้น |
| --- | --- | --- |
| `NO7_ENVIRONMENT` | `development`/`production` (มีผลกับ `/docs` และ `/metrics`) | `development` |
| `NO7_EXPOSE_DOCS` | เปิด/ปิด `/docs`, `/openapi.json` | ปิดเองเมื่อ production |
| `NO7_METRICS_ENABLED` | เปิด `/metrics` ใน production (ค่านี้ชนะค่าเริ่มต้น) | ปิดเองเมื่อ production |
| `NO7_DATABASE_HOST` / `_PORT` / `_USER` / `_PASSWORD` / `_NAME` | เชื่อม PostgreSQL (ต้องครบทั้ง 4 ตัวแรก + name) | ว่าง = ยังไม่ตั้งค่า |
| `NO7_REDIS_URL` | Redis (`redis://…`) — ใช้ทั้ง readiness และ **failure limiter แบบใช้ร่วมกันทุก process** | ว่าง = limiter เป็นแบบ in-process |
| `NO7_OIDC_ISSUER` / `NO7_OIDC_AUDIENCE` / `NO7_OIDC_JWKS_URL` | ตรวจ bearer token; ต้องครบทั้งสาม | ว่าง = ปฏิเสธทุกคำขอที่ต้องยืนยันตัวตน |
| `NO7_CONFIG_PATH` | team config ที่ตรวจตอน startup | `config/team.example.yaml` |
| `NO7_LOCAL_OLLAMA_ENABLED` | เปิด project-scoped local advisory โดย operator; ต้องเชื่อถือ Ollama loopback และตรวจ privacy ก่อนเปิด | `false` |
| `NO7_CROSS_PROJECT_EVENTS_ENABLED` | เปิดการรับ signed Kanbo work-state projection แบบ opt-in เท่านั้น | `false` |
| `NO7_CROSS_PROJECT_KANBO_KEY_ID` | key identifier ที่ receiver ยอมรับ | `kanbo-v1` |
| `NO7_CROSS_PROJECT_KANBO_HMAC_SECRET` | shared HMAC secret ฝั่ง server; ห้ามใส่ใน browser/เอกสาร/source | ว่าง = receiver fail-closed |
| `NO7_CROSS_PROJECT_MAX_CLOCK_SKEW_SECONDS` | ช่วงเวลา clock skew ของ signed envelope | `300` (30–900) |
| `NO7_POSTGRES_PASSWORD` | ใช้โดย Compose เท่านั้น | — (ต้องตั้งเอง) |

### 9.6 Migration

```bash
# ใน container
docker compose -f infra/compose.yaml --env-file .env exec -T api alembic upgrade head
# หรือในเครื่อง (ต้องมี NO7_DATABASE_* ครบ)
.venv/bin/python -m alembic upgrade head
```

head ปัจจุบัน: `20261202_11_local_control_events` — ถ้า `alembic heads` ให้มากกว่าหนึ่ง head ให้หยุดและแก้ก่อน อย่ารัน `upgrade` มั่ว

### 9.7 Native Windows + Caddy + Cloudflare (ยังเป็น local-only scaffold)

`config/runtime.example.json` เป็นศูนย์กลางของ development/staging/production profile: ค่า default
bind web service ทุกตัวที่ loopback, กำหนด Kanbo `3000`, Lamplark `3001`, FastAPI `8000`, legacy dashboard
`5173`, PostgreSQL `5432`, Redis `6379` และ gateway `8080` (`8081` สำหรับ staging). Validator จะปฏิเสธ
public listener, executable ที่ไม่อยู่ใน allow-list, origin/redirect URI ที่ไม่ตรง และ tunnel ที่พยายาม
render ก่อน external acceptance. Caddyfile ที่ generate route `/` → Kanbo, `/office` → Lamplark, `/api` →
FastAPI โดยไม่ strip path และปิด `/ws` จนกว่า authenticated WebSocket จะมีจริง.

นี่ไม่ใช่หลักฐานว่า local HTTPS, certificate trust, Cloudflare Tunnel, Cloudflare Access หรือ public domain
ใช้งานแล้ว: sandbox ไม่มี Caddy/cloudflared/Windows และไม่มี credential/VM100 access. ห้ามเปลี่ยน
`external_access_enabled` หรือ run tunnel จนผ่าน source-license, Lamplark basePath, OIDC/CORS/CSRF และ
acceptance gate. วิธีติดตั้ง Windows/Ubuntu และ troubleshooting อยู่ใน `docs/NATIVE_RUNTIME_GATEWAY.md`.

## 10. โทโพโลยีของ Compose

**ภาพที่ 13 — ลำดับ bring-up ที่ compose บังคับไว้ (ไม่ใช่คำแนะนำ)**

```mermaid
flowchart LR
    pg[("postgres:16-alpine<br/>healthcheck pg_isready")] --> migrate["migrate<br/>alembic upgrade head"]
    redis[("redis:7-alpine<br/>healthcheck redis-cli")] --> api["api :8000<br/>healthcheck /health/ready"]
    migrate -->|"service_completed_successfully"| api
    api --> dashc["dashboard :5173<br/>VITE_API_PROXY_TARGET = http://api:8000"]
    dashc --> out["เปิดออก host เฉพาะ<br/>127.0.0.1:8000 และ 127.0.0.1:5173"]
```

- network: `no7-private` (bridge) + named volumes; **ไม่มีพอร์ตของ postgres/redis ออกมาที่ host**
- `postgres` และ `redis` ขึ้นก่อนเพราะมี healthcheck ทั้งคู่
- `migrate` รัน `alembic upgrade head` แล้วจบ — `api` เริ่มเมื่อ `service_completed_successfully`
- `api` ต้องผ่าน healthcheck `/health/ready` ก่อน `dashboard` จึงเริ่ม
- `dashboard` proxy `/api` และ `/health` ไปที่ `api:8000` (เบราว์เซอร์เห็น origin เดียว)
- ตัวเลขทุกตัวในหัวข้อนี้ (service, `condition`, พอร์ต, volume, probe, ตัวแปรที่บังคับ) ถูกอ่านจาก
  `infra/compose.yaml` ตรง ๆ โดย `test_compose_docs_claims.py` — หน้า `docs/COMPOSE_BRINGUP.md`
  จึงไม่มีทางอ้างค่าที่ไฟล์ไม่ได้ประกาศ และยังคงบอกว่า**ลำดับนี้ยังไม่เคยรันจริง**

**สิ่งที่ compose ไม่ได้ให้**: TLS, reverse proxy, metrics backend, log shipping, backup อัตโนมัติ — ทั้งหมดยังเป็นงานที่ต้องทำบนเครื่องเป้าหมาย (ดู [ข้อจำกัด](#16-ข้อจำกัดที่ยังไม่ปิด-do-not-claim))

**ภาพที่ 14 — ชีวิตของคำขอหนึ่งครั้งบนแดชบอร์ด (operator registry)**

```mermaid
flowchart TD
    t["ผู้ใช้วาง token ในแผง registry"] --> apply["applyToken เก็บไว้ในหน่วยความจำของ component"]
    apply --> hdr["bearerHeaders ตรวจและตัด Bearer ซ้ำ<br/>token ว่าง = ไม่ยิง request"]
    hdr --> req["GET /api/v1/platform/tenants?limit=100&status=..."]
    req --> ok2["2xx: registryRows แสดงตาราง<br/>แล้วขอ GET /api/v1/me และ GET /api/v1/projects ด้วย token เดียวกัน"]
    req --> err["4xx/5xx: detailFrom แสดงรหัสจาก API<br/>และ requestIdFrom แสดง request id เพื่อ grep ใน log"]
    req --> net["network หรือ JSON พัง: network_error<br/>ไม่มีการใช้ตารางว่างแทนความผิดพลาด"]
```

## 11. วิธีใช้งาน (walkthrough)

**ภาพที่ 15 — เส้นทางใช้งานตั้งแต่ยังไม่มีอะไร จนถึงเฝ้าระวัง**

```mermaid
flowchart TD
    s1["1. ตั้ง NO7_OIDC_ISSUER และ NO7_OIDC_AUDIENCE และ NO7_OIDC_JWKS_URL แล้วรีสตาร์ท API"] --> s2["2. provision_user.py --subject --email --display-name"]
    s2 --> s3["3. POST /api/v1/tenants (ผู้สร้างกลายเป็น owner)"]
    s3 --> s4["4. POST /api/v1/tenants/{tenant_id}/members (role owner / admin / member)"]
    s4 --> s5["5. POST /api/v1/projects แล้วเพิ่ม project members (owner / developer / reviewer / viewer)"]
    s5 --> s6["6. GET /api/v1/tenants/{tenant_id}/audit?since=...&until=..."]
    s6 --> s7["7. scrape /metrics และรัน smoke_check.py --check-fail-closed หลัง deploy ทุกครั้ง"]
    s2 -.->|"เฉพาะคนที่ควรเป็น super admin"| s2b["provision_user.py --promote"]
```

1. **ตั้ง OIDC** (เมื่อมี IdP แล้ว) — ใส่ `NO7_OIDC_ISSUER`, `NO7_OIDC_AUDIENCE`, `NO7_OIDC_JWKS_URL` แล้วรีสตาร์ท API; startup log จะบอกว่าตั้งครบหรือไม่ (ไม่พิมพ์ค่าจริง)
2. **Provision บัญชี** — `scripts/provision_user.py --subject … --email … --display-name …`; ให้สิทธิ์แพลตฟอร์มด้วย `--promote` เฉพาะคนที่ควรเป็น `super_admin`
3. **สร้าง tenant** — `POST /api/v1/tenants` ด้วย token ของผู้ใช้; ผู้สร้างกลายเป็น `owner`
4. **เพิ่มสมาชิก** — `POST /api/v1/tenants/{id}/members` ด้วย role `owner`/`admin`/`member`
5. **สร้างโปรเจกต์** — `POST /api/v1/projects` (ต้องเป็นสมาชิก tenant) แล้วเพิ่ม project members ตาม role
6. **ตรวจย้อนหลัง** — `GET /api/v1/tenants/{id}/audit?since=…&until=…` หรือเปิดแผง registry ในแดชบอร์ด
7. **เฝ้าระวัง** — scrape `/metrics` (หรือดูด้วยตา) และรัน `scripts/smoke_check.py --check-fail-closed` หลัง deploy ทุกครั้ง

ตัวอย่างด้วย curl (ต้องมี token จาก IdP จริง):

```bash
TOKEN='<bearer token>'
curl -fsS -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8000/api/v1/me
curl -fsS -H "Authorization: Bearer $TOKEN" "http://127.0.0.1:8000/api/v1/platform/tenants?status=suspended"
```

## 12. การทดสอบและ CI

```bash
# backend
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.lock
.venv/bin/python -m ruff check apps/api scripts
.venv/bin/python -m ruff format --check apps/api scripts
.venv/bin/python -m pytest -q          # 622 tests; native lifecycle check requires PowerShell 7
.venv/bin/python -m pip check

# dashboard (dependency อยู่ที่ root เพราะเป็น npm workspace)
npm ci
npm run dashboard:test                 # 60 tests (node --test)
npm run dashboard:build                # tsc -b && vite build
npm audit --audit-level=moderate
```

> ตัวเลข `622 tests` ในหัวข้อ 2/12/13 ไม่ได้พิมพ์ค้างไว้เฉย ๆ — `test_readme_diagrams.py` เทียบกับจำนวนที่ pytest
> เก็บได้จริงในรอบนั้น (นับครั้งเดียวใน `conftest.py`) ดังนั้นคนที่เพิ่มหรือลบ test ต้องอัปเดตตัวเลขให้ตรง
> ไม่งั้น CI จะ fail พร้อมบอกทั้งสองค่า; ถ้ารันแบบบางส่วน (`pytest -k`, ไฟล์เดียว) การเทียบนี้จะถูก skip

CI (`.github/workflows/ci.yml`) มี 2 job: `python` (PostgreSQL 16 service + lint + pytest) และ `dashboard` (`npm ci` → `npm audit` → `dashboard:test` → build)
ชุดทดสอบครอบ: OIDC verification และรหัสปฏิเสธ, tenant/project isolation, RBAC, last-owner guard, audit windows (รวมขอบ), pagination bounds, provisioning rules, redaction, request context, migrations บน PostgreSQL จริง, smoke check (fail-closed + metrics + dashboard), Redis limiter (fake client + Redis จริงใน CI), `/metrics`, audit-age, audit-retention-plan, restore-drill, list-backups, **พื้นผิว API ที่ถูก pin ไว้** (47 route + เฉพาะ 3 เส้นทางที่ตอบได้โดยไม่ต้องมี credential), **คำอ้างในหน้า Compose bring-up กับ compose file และ image** (`test_compose_docs_claims.py`: service, condition, พอร์ต loopback, volume, ตัวแปรที่บังคับ, probe และ head revision ต้องตรงกับ `infra/compose.yaml`, `apps/api/Dockerfile` และ `smoke_check.py`), **คำอ้างในหน้า onboarding กับ validator + schema** (`test_onboarding_docs_claims.py`: ขนาด manifest, path `.no7/project.yaml`, ไฟล์ schema, รูปร่างของ report, ขอบของ schema และ `deny` ของ execution), **คำอ้างในหน้า backup กับค่าคงที่ของโค้ด** (`test_backup_docs_claims.py`: timeout, magic `PGDMP`, mode 0600/0700, restore flags, `--confirm-database`, path เริ่มต้น, `.gitignore` และการไม่รับรหัสผ่าน บน command line), **คำอ้างใน runbook กับค่าคงที่ของโค้ด** (`test_runbook_claims.py`: รายการ probe ของ `--check-fail-closed`, รหัสปฏิเสธที่ยอมรับ, 20 failures / 60 s, เพดาน 64 KiB และ 8 KiB, security headers ครบทั้งสี่ และชื่อ metric ที่ scrape, บันได bucket ของ histogram (5 ms–10 s) และสมการจำนวนบรรทัดต่อ class — ต้องตรงกับค่าคงที่จริง และ README ต้องเอ่ยชื่อ metric ทุกตัวที่ runbook อ้าง), **สัญญาระหว่างเอกสารกับ operator surface** (`test_operator_surface.py`: ตัวแปร `NO7_*` ในตาราง §9.5 ต้องตรงกับ `Settings` สองทาง, เอกสารต้องไม่เอ่ยตัวแปรที่ไม่มีจริง, และทุกธงของ `scripts/*.py` ที่เอกสารบอกให้ใช้ต้องมีอยู่จริง — รวมทั้งธงที่ไม่มีใครเขียนถึง), **สัญญาระหว่าง README กับ API** (`test_readme_api_contract.py`: route ที่มีจริงต้องอยู่ในตาราง §6 และ route ในตารางต้องมีจริง; รหัสข้อผิดพลาดที่โค้ดเปล่งได้ต้องถูกประกาศครบ และรหัสที่ประกาศต้องมีโค้ดเปล่งจริง — ตรวจจาก AST ของ `no7_api`), **ไดอะแกรมและลิงก์ของเอกสารทั้ง repo** (`test_docs_markdown.py` ตรวจ `README.md` + `docs/*.md`: โครงสร้างไดอะแกรม, endpoint/`NO7_*` ที่อ้างถึงในภาพต้องมีจริง, ทุกลิงก์ต้องชี้ไฟล์และหัวข้อที่มีอยู่, ทุกหน้าต้องถูก index ใน README) และตัวช่วยของแดชบอร์ด

## 13. ด่านคุณภาพที่บังคับใน CI

**ภาพที่ 16 — ลำดับด่านใน CI (ตกที่ด่านใด ด่านถัดไปไม่รัน)**

```mermaid
flowchart LR
    push["push หรือ pull request"] --> lint["ruff check apps/api scripts"]
    lint --> fmt["ruff format --check"]
    fmt --> pipc["pip check"]
    pipc --> al["alembic upgrade head --sql"]
    al --> pytestc["pytest -q + PostgreSQL 16 service"]
    pytestc --> migrate["alembic upgrade head (ฐานข้อมูลจริง)"]
    migrate --> smoke["สตาร์ท uvicorn + smoke_check.py ยิง HTTP จริง"]
    smoke --> npmc["npm ci และ npm audit --audit-level=moderate"]
    npmc --> dtest["dashboard:test (node --test)"]
    dtest --> dbuild["dashboard:build (tsc -b + vite build)"]
    dbuild --> green["สอง job เขียวครบ = merge ได้"]
```

ด่านในภาพที่ 13 ไม่ใช่คำโฆษณา: `test_ci_workflow_claims.py` อ่าน `.github/workflows/ci.yml` แล้วเทียบสองทาง — ด่านที่ตารางอ้างแต่ CI ไม่รันจะ fail และคำสั่งที่ CI รันแต่ไม่มีใครเขียนถึงก็ fail เช่นกัน

**ภาพที่ 17 — หน้าเอกสารไหนถูกเทสต์จับคู่กับโค้ดอะไร (และหน้าประวัติศาสตร์ที่ไม่ถูกจับ)**

```mermaid
flowchart LR
    subgraph pages["เอกสารที่ operator ใช้ตัดสินใจ"]
        runbook["OPERATOR_RUNBOOK.md"]
        backup["DEV_DATABASE_BACKUP.md"]
        onboard["PROJECT_ONBOARDING.md"]
        compose["COMPOSE_BRINGUP.md"]
        notes["SECURITY_NOTES.md"]
    end
    subgraph code["ต้นทางความจริงในโค้ด"]
        smk["scripts/smoke_check.py<br/>FAIL_CLOSED_PROBES · REFUSAL_CODES"]
        dbm["no7_api/db_maintenance.py<br/>BACKUP_FILE_MODE · RESTORE_FLAGS"]
        onb["no7_api/onboarding.py<br/>MAX_MANIFEST_BYTES · REPORT_KEYS"]
        sch["config/project-manifest.schema.json<br/>ขอบของทุก field"]
        cmp["infra/compose.yaml + apps/api/Dockerfile<br/>service · condition · port · probe"]
        sec["SECURITY_HEADERS · auth · rate_limit<br/>request_limits"]
        hist["PHASE_0/1/2_REPORT · BLUEPRINT<br/>PHASE_PLAN · BACKLOG · ADR"]
        plan["เอกสารประวัติศาสตร์: ไม่มีอะไรในโค้ดให้ตรึง<br/>ตัวเลขถูก freeze ตอนเขียน และบอกวันที่"]
    end
    runbook --> smk
    backup --> dbm
    onboard --> onb
    onboard --> sch
    compose --> cmp
    notes --> sec
    hist --> plan
    smk --> t1["test_runbook_claims.py"]
    dbm --> t2["test_backup_docs_claims.py"]
    onb --> t3["test_onboarding_docs_claims.py"]
    sch --> t3
    cmp --> t4["test_compose_docs_claims.py"]
    sec --> t5["test_security_notes.py"]
```

อ่านภาพที่ 17: ทุกหน้าเอกสารที่ operator ใช้ตัดสินใจ ("ทำอะไรได้/ขนาดเท่าไร/ลำดับไหน") มีเทสต์ที่อ้างค่าจาก
โค้ดจริง ไม่ใช่สำเนาที่ค้างไว้ — แก้ค่าคงที่ในโค้ดโดยไม่แก้เอกสาร CI จะฟ้องพร้อมบอกทั้งสองค่า ส่วนเอกสารประเภท
บันทึก (Phase report, blueprint, backlog, ADR) ตั้งใจไม่ถูกตรึง เพราะเป็นภาพ ณ วันที่เขียน

| ด่าน | คำสั่ง | จับอะไร |
| --- | --- | --- |
| lint | `ruff check apps/api scripts` | import/รูปแบบ/ชื่อที่ผิด (รวม E501 100 คอลัมน์ ซึ่งเข้มกับข้อความไทยผสมอังกฤษ) |
| format | `ruff format --check apps/api scripts` | ไฟล์ที่ไม่ได้ format (บังคับให้ diff ไม่ปนเรื่องจัดหน้า) |
| unit + integration | `pytest -q` | 622 tests (Redis/PostgreSQL opt-in tests skip เมื่อไม่มี service; native lifecycle test ต้องมี PowerShell 7 หรือ skip เพิ่มอีกหนึ่งรายการ; CI มี database services และเปิด `NO7_TEST_REDIS=1`) — ตัวเลขในเอกสารถูกตรวจโดย `test_readme_diagrams.py` |
| surface | `test_route_surface.py` | route ใหม่/หาย หรือ route ที่เผื่อเปิดโดยไม่ต้องยืนยันตัวตน |
| dependency hygiene | `pip check`, `npm audit --audit-level=moderate` | dependency ขัดกัน/CVE ระดับ moderate ขึ้นไป |
| dashboard | `npm ci` → `npm run dashboard:test` → `npm run dashboard:build` | ตรรกะที่แตะ token/error code (`node --test`) + type check + bundle |
| config | `python -m json.tool config/*.json`, `yaml.safe_load(infra/compose.yaml)`, `alembic upgrade head --sql` | ไฟล์ config/compose/migration ที่ parse ไม่ได้หรือ SQL ที่สร้างไม่ได้ |
| ไม่มีเทสต์ที่ skip เงียบ ๆ | `--junitxml` → อ่าน `/tmp/no7-pytest.xml` แล้ว fail เมื่อ skip เกิน 1 รายการ | ชุดเทสต์แบบ opt-in (Redis จริง, PostgreSQL จริง) ที่ "ผ่าน" เพราะถูก skip คือด่านที่ไม่ได้พิสูจน์อะไร — CI จึงนับจำนวน skip และพิมพ์ชื่อที่ถูก skip ผ่าน annotation |
| smoke check กับ API จริง | `alembic upgrade head` → `scripts/smoke_check.py --base-url … --check-fail-closed --check-metrics --check-migrations` | สตาร์ท `uvicorn` บนพอร์ต 8000, รอ `/health/live`, ยิง HTTP จริงแล้วตัดสินจาก `ok` ใน JSON (ไม่ใช่แค่ process exit) — พิสูจน์ว่าเครื่องมือ operator ใช้ได้กับเซิร์ฟเวอร์จริง ไม่ใช่แค่ฟังก์ชันที่มีเทสต์; job มี service `postgres` และ `redis` (`redis:7-alpine` ตัวเดียวกับ Compose, probe `redis-cli ping`) เพื่อให้ `/health/ready` เขียวจริง — `tee` เก็บ JSON ไว้ใน log และ `trap` ปิดเซิร์ฟเวอร์เสมอ; เมื่อไม่ผ่านจะพิมพ์ `::error` ต่อ check พร้อมท้าย log ของ uvicorn เพื่อให้รู้เหตุผลจากหน้า PR โดยไม่ต้องไล่ log ทั้งก้อน |
| ไดอะแกรม/โครงสร้างเอกสาร | `test_docs_markdown.py` | ไดอะแกรม Mermaid ที่พังทุกไฟล์ใน `README.md` + `docs/*.md` (ชนิดที่รองรับ, `subgraph`/`end`, node ที่ไม่ถูกเชื่อม, participant), ลิงก์ที่ชี้ไฟล์/หัวข้อที่ไม่มี, ลิงก์ที่หลุดออกนอก repo, code fence ที่ไม่ปิด, หัวข้อซ้ำที่ทำให้ anchor กำกวม และหน้าใน `docs/` ที่ไม่มีใครลิงก์ถึง |
| สคริปต์ `dev.sh` | `test_dev_script.py` | สคริปต์ shell ตัวเดียวที่ไม่มีเทสต์: ตรวจว่า parse ได้, ปฏิเสธเมื่อไม่ได้รันจาก root/ไม่มี `.env`/ไม่มี `docker`/ไม่มี Compose v2 (พร้อมข้อความที่บอกทางแก้), เตือนเมื่อ `.env` ไม่ใช่ mode 600, เรียกคำสั่ง `docker compose --env-file .env -f infra/compose.yaml up --build` ตรงตามเอกสาร, ส่ง `--detach`/`-d` ต่อโดยไม่ซ้ำ และ README อธิบายพฤติกรรมนั้นครบ |
| สัญญาแดชบอร์ด ↔ API | `test_dashboard_endpoints.py` | ทุก path ที่แดชบอร์ดเรียก (`/api/v1/*`, `/health/*`, `/metrics`) ต้องมีจริงใน OpenAPI หรือเป็น endpoint ที่ตั้งใจให้เบราว์เซอร์เรียก, ทุก route ที่ตาราง §7 อ้างต้องถูกเรียกจริง (สองทาง), ทุก path ต้องถูก proxy ใน `vite.config.ts`, ไม่มี request ที่เขียนข้อมูล (`method`/POST/PATCH/DELETE) และ `VITE_API_PROXY_TARGET` ต้องตรงกับค่าใน compose |
| สัญญา CI ↔ เอกสาร | `test_ci_workflow_claims.py` | ทุกด่านที่ตารางนี้อ้างต้องมีใน `.github/workflows/ci.yml` จริง และทุกคำสั่งที่ CI รันต้องถูกเขียนไว้ (อ่าน workflow ด้วย `yaml.safe_load`), job ต้องมีสองตัวตามที่บอก, ลำดับคำสั่งของ job `dashboard`, python 3.11 / node 22 ตรงกับข้อกำหนดใน §9, `postgres:16-alpine` และ probe `pg_isready -U no7 -d no7` ตัวเดียวกับ stack ของ Compose, ตัวแปร `NO7_*` ใน CI ต้องเป็น setting ที่มีจริง, `permissions: contents: read` และ timeout 20 นาที |
| คำอ้างในหน้า Compose bring-up | `test_compose_docs_claims.py` | ทุก service/condition ที่ `infra/compose.yaml` บังคับ (migrate→postgres healthy, api→migrate completed, dashboard→api healthy), พอร์ตที่ผูก `127.0.0.1` เท่านั้นและ postgres/redis ไม่เปิดพอร์ต, named volumes และ network, `${NO7_POSTGRES_PASSWORD:?...}` ที่ไม่มีค่าเริ่มต้น, image tag + คำสั่ง probe + ช่วงเวลา healthcheck, `NO7_REDIS_URL`/`VITE_API_PROXY_TARGET`/`NO7_CONFIG_PATH`, ไฟล์ที่ `apps/api/Dockerfile` คัดลอกเข้า image, ชื่อ check ทั้งหกที่สคริปต์คืนจริง, head revision และจำนวน probe ของ fail-closed |
| คำอ้างในหน้า onboarding | `test_onboarding_docs_claims.py` | ตัวเลข/รูปร่างที่ `docs/PROJECT_ONBOARDING.md` อ้าง (32 KiB, `.no7/project.yaml`, report keys, ขอบของ schema, `deny`) ที่ไม่ตรงกับ `onboarding.py` + `config/project-manifest.schema.json` |
| คำอ้างในหน้า backup | `test_backup_docs_claims.py` | timeout/magic/mode/flags/ยืนยันฐานข้อมูล/path เริ่มต้นใน `docs/DEV_DATABASE_BACKUP.md` ที่ไม่ตรงกับ `db_maintenance.py` และ `/backups/` ที่หลุด `.gitignore` |
| คำอ้างใน runbook | `test_runbook_claims.py` | ตัวเลข/รายการใน runbook ที่ไม่ตรงกับค่าคงที่ของโค้ด: probe ของ fail-closed, รหัสปฏิเสธ, ขีดจำกัด limiter, เพดานขนาด body/token, security headers, ชื่อ metric |
| operator surface | `test_operator_surface.py` | ตัวแปรในตาราง §9.5 ที่ไม่มีใน `Settings` (และกลับกัน), การเอ่ย `NO7_*` ที่ไม่มีจริงในเอกสารปฏิบัติการ, ธง `scripts/*.py` ที่เอกสารใช้แต่สคริปต์ไม่รับ, ธงที่ไม่มีเอกสารบอกไว้ และ subcommand ของ `db_maintenance.py` ที่ไม่มีใครเขียนถึง |
| สัญญา README ↔ API | `test_readme_api_contract.py` | route ที่หายจากตาราง §6 หรือ route ที่ตารางอ้างแต่ไม่มีจริง, ตารางที่ใช้ `...` จนอ่านไม่ได้ชัด, รหัสข้อผิดพลาดที่โค้ดเปล่งแต่ไม่ถูกประกาศ (และกลับกัน) |
| README โดยเฉพาะ | `test_readme_diagrams.py`, `test_security_notes.py` | สารบัญที่ไม่ตรงหัวข้อ, ภาพที่ไม่มีคำบรรยายเรียงเลข, ภาพที่ถูกอ้างถึงในเนื้อหา ("อ่านภาพที่ N") แต่บทนั้นไม่ใช่ภาพ N, path ที่ระบุใน README แต่ไม่มีอยู่, ตัวเลข test ที่ไม่ตรงกับที่ pytest เก็บได้ และตัวเลขในเอกสารความปลอดภัยที่ไม่ตรงกับโค้ด |

## 14. ความปลอดภัย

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
- **Observability ขั้นแรก** — `/metrics` เปิดใน production เฉพาะเมื่อตั้ง `NO7_METRICS_ENABLED=true` และมี
  ตัวเลข 4 ชุด โดย label มาจากค่าคงที่เท่านั้น — ไม่มี path/address/request id/token ในผลลัพธ์เลย:
  - `no7_http_requests_total{class="2xx"|"4xx"|…}` — จำนวนคำขอตาม status class
  - `no7_auth_failures_total{code="…"}` — การปฏิเสธตามรหัส
  - `no7_auth_failure_limiter{backend="in_process"|"redis"}` — limiter ที่ process นี้ใช้อยู่
  - `no7_http_request_duration_seconds` (histogram) — เวลาตอบสนองใน bucket คงที่ 5 ms–10 s พร้อม `_sum`/`_count`
    จึงอ่านได้ทั้ง “อะไรพัง” (counter) และ “อะไรช้าลง” (histogram) โดยไม่ต้องเปิด log
- **พื้นผิว API ถูก pin** — ชุด route และรายการที่ตอบได้โดยไม่ต้องมี credential ถูกตรึงด้วย test: เพิ่ม/ลบ route หรือเผลอเปิด route โดยไม่ยืนยันตัวตน จะ fail ใน CI ก่อนถึง production
- **Secrets** — `.env` ไม่ถูกคอมมิต, CLI ไม่รับ/ไม่พิมพ์ token, dump อยู่ใน `/backups/` ที่ถูก ignore
- **Dashboard token** — memory-only ตามหัวข้อ [แดชบอร์ด](#7-แดชบอร์ด)

**ภาพที่ 18 — ขอบเขตความเชื่อถือ: อะไรถูกบังคับแล้ว และอะไรยังเป็นช่องว่าง**

```mermaid
flowchart TB
    subgraph untrusted["ยังไม่มีการพิสูจน์ / ยังไม่มีในระบบ"]
        browser["เบราว์เซอร์ + token ที่ operator วางเอง<br/>ไม่มีการ login หรือ session"]
        internet["อินเทอร์เน็ตไปยัง OIDC IdP<br/>ยังไม่ตั้งค่า"]
    end

    subgraph enforced["บังคับใช้จริงใน build นี้"]
        loop["พอร์ตผูก 127.0.0.1 เท่านั้น<br/>ยังไม่มี TLS หรือ reverse proxy"]
        bounds["เพดานทุกทาง: body 64 KiB · token 8 KiB<br/>limit 1–200 · label ชุดปิด"]
        ident["ยืนยันตัวตน RS256 + JWKS<br/>fail-closed ทุกกรณี"]
        throttle["failure limiter 20 ครั้ง / 60 วินาที<br/>ใช้ Redis เมื่อตั้ง NO7_REDIS_URL"]
        rbac["tenant / project RBAC<br/>อ่านเฉพาะ membership ที่ active"]
        auditlog["audit + request_id<br/>redact และจำกัดขนาด/ความลึก"]
        headers["security headers<br/>no-store · nosniff · DENY · no-referrer"]
    end

    subgraph store["ข้อมูล"]
        database[("PostgreSQL 16<br/>ยังไม่มี RLS")]
        redis[("Redis 7<br/>ยังไม่มี TLS ภายใน")]
    end

    browser --> loop
    loop --> bounds
    bounds --> ident
    internet -.->|"ดึง JWKS"| ident
    ident --> throttle
    ident --> rbac
    rbac --> auditlog
    rbac -.->|"อ่าน/เขียน"| database
    auditlog --> database
    throttle -.->|"ตัวนับความล้มเหลว"| redis
    headers -.->|"ทุก response"| browser
```

อ่านภาพที่ 18: ของที่อยู่ในกรอบ "ยังไม่มีการพิสูจน์" ไม่ใช่คำมั่น — TLS, reverse proxy, RLS, login/session
และ IdP จริงยังไม่มี (ดู[ข้อจำกัด](#16-ข้อจำกัดที่ยังไม่ปิด-do-not-claim)); ส่วนกรอบกลางคือสิ่งที่ CI ตรวจได้ทุก push
ถ้าคุณกำลังจะเปิดระบบให้คนอื่นเข้าถึง ให้ปิดช่องว่างในกรอบบนก่อน แล้วค่อยขยับกรอบล่าง

## 15. แก้ปัญหาที่พบบ่อย

| อาการ | สาเหตุ | ทางแก้ |
| --- | --- | --- |
| `/health/ready` = 503, `database`/`redis` = `unavailable` | ยังไม่ตั้งค่า หรือ service ยังไม่ขึ้น | ดู `.env`/`compose ps`; คำสั่งแบบไม่มี DB จะได้ค่านี้เสมอ |
| ทุกเส้นทางที่ต้องยืนยันตัวตน = 503 `database_not_configured` | ยังไม่ได้ตั้ง `NO7_DATABASE_*` | ตั้งให้ครบแล้วรีสตาร์ท; เป็น fail-closed ที่ถูกต้อง |
| 503 `identity_provider_not_configured` | OIDC ยังตั้งไม่ครบสามตัว | ตั้ง `NO7_OIDC_ISSUER`/`AUDIENCE`/`JWKS_URL` แล้วรีสตาร์ท; startup log บอกว่าตั้งอะไรไปแล้ว |
| 403 `super_admin_required` | token ไม่ใช่บัญชี super admin | ใช้ token ของ super admin หรือ `provision_user.py --promote` ให้ถูกคน |
| 403 `user_not_provisioned` | บัญชีใน IdP ยังไม่มีใน DB | `scripts/provision_user.py --subject <sub> --email … --display-name …` |
| 429 `too_many_authentication_failures` | ยิง token ผิดซ้ำ ๆ เกินขีดจำกัด | รอตาม `Retry-After`; ดู `no7_auth_failures_total` ว่ากระจุกที่รหัสใด |
| แดชบอร์ดเปิดได้แต่ไม่มีข้อมูล | `VITE_API_PROXY_TARGET` ชี้ผิด หรือยังไม่ได้ใส่ token | `smoke_check.py --check-dashboard` จะบอกว่าแถวไหนพัง |
| `/metrics` = 404 | `NO7_ENVIRONMENT=production` และยังไม่ตั้ง `NO7_METRICS_ENABLED` | ตั้ง `NO7_METRICS_ENABLED=true` เมื่อตัดสินใจแล้วว่าใคร scrape ได้ |
| `npm run build` ฟ้อง `tsc: not found` | ยังไม่ได้ติดตั้ง dependency (npm workspace) | `npm ci` ที่ root ก่อน |
| `pytest` เห็น `ModuleNotFoundError: no7_api` | ไม่ได้ใส่ `PYTHONPATH` | `PYTHONPATH=apps/api .venv/bin/python -m pytest -q` |

**ภาพที่ 19 — เมื่อคำขอถูกปฏิเสธ: อะไรถูกบันทึกที่ไหน และ join กลับได้อย่างไร**

```mermaid
sequenceDiagram
    autonumber
    participant C as client (ไม่มี token หรือ token ผิด)
    participant A as API (auth dependency)
    participant L as log ของ no7_api.auth
    participant M as /metrics
    participant D as audit_logs

    C->>A: GET /api/v1/me พร้อม Bearer ที่ผิด
    A->>A: failure limiter (Redis เมื่อตั้ง NO7_REDIS_URL, ไม่งั้น in-process)
    A->>L: authentication_failed code=invalid_identity_token status=401 request_id=...
    A->>M: no7_auth_failures_total, label code=invalid_identity_token +1
    A-->>C: 401 พร้อม X-Request-ID
    Note over C,A: token, subject และ claims ไม่ถูกบันทึกที่ใดเลย
    A-->>D: เฉพาะ mutation ที่ผ่านการยืนยันตัวตนแล้ว: audit row + details.request_id
    Note over L,D: operator ใช้ request_id เดียวกัน grep ได้ทั้ง log และ audit row
```

อ่านภาพที่ 19: การปฏิเสธถูกบันทึกสามที่ที่ตอบคำถามต่างกัน — log บอก *ทำไม* (รหัส + request id),
`/metrics` บอก *มากแค่ไหน* (นับตามรหัส ไม่มี path/token) และ audit บอก *ใครทำอะไรสำเร็จ* (เฉพาะ mutation
ที่ผ่าน auth แล้ว) ถ้าต้องสอบสวนเหตุการณ์ ให้เริ่มจาก request id ในหัวข้อ response แล้ว grep ใน log ของ API
ตามลำดับใน `docs/OPERATOR_RUNBOOK.md` (§1)

**ภาพที่ 20 — มีปัญหาแล้วดูตัวเลขชุดไหนก่อน (และอะไรที่ยังไม่มีให้ดู)**

```mermaid
flowchart TD
    alert["อาการ: ผู้ใช้บอกว่าช้า หรือบางคำขอพัง"] --> q1{"2xx ลดลง หรือ 4xx/5xx เพิ่มขึ้น?"}
    q1 -->|"ใช่"| code["no7_auth_failures_total{code}<br/>รหัสไหนเพิ่ม = ปัญหาอยู่ที่ไหน"]
    q1 -->|"ไม่"| slow{"bucket ของ no7_http_request_duration_seconds<br/>เลื่อนไปทางขวาหรือไม่"}
    slow -->|"ใช่"| dep["ดู /health/ready และ duration_ms ใน log<br/>ช้ากว่าปกติที่ dependency หรือที่ query"]
    slow -->|"ไม่"| none["ตัวเลขยังไม่ชี้: อ่าน log ด้วย request_id<br/>แล้วยืนยันด้วย smoke_check.py"]
    code --> lim["ถ้าเป็น too_many_authentication_failures<br/>ดู no7_auth_failure_limiter{backend}"]
    lim --> be{"backend = redis?"}
    be -->|"ใช่"| shared["ตัวนับแชร์ทุก process: ดูที่ Redis"]
    be -->|"ไม่"| local["ตัวนับอยู่ใน process เดียว<br/>ตั้ง NO7_REDIS_URL เมื่อมีหลาย process"]
    dep --> hist2["_sum / _count = ค่าเฉลี่ยของ class นั้น<br/>บิลด์นี้ยังไม่มี p95/p99"]
    hist2 --> gap["ยังไม่มี metrics backend, retention<br/>และ alerting: ต้อง scrape และเก็บหลักฐานเอง"]
    gap --> dash["แดชบอร์ดแสดง readiness<br/>ไม่มีการ์ดกราฟ"]
```

อ่านภาพที่ 20: สองคำถามแรกแยกได้ว่าปัญหาเป็น *การปฏิเสธ* (counter ตามรหัส) หรือ *ความช้า* (histogram)
ส่วนคำถามถัดไปบอกว่าตัวนับ limiter อยู่ที่ไหน — และกล่องสุดท้ายคือสิ่งที่ยังไม่มีในบิลด์นี้ การไม่มี
p95/p99, metrics backend หรือ alerting ไม่ใช่ช่องโหว่ที่ซ่อนไว้ แต่เป็นการบอกตรง ๆ ว่าต้อง scrape เอง


## 16. ข้อจำกัดที่ยังไม่ปิด (do not claim)

- **OIDC จริง + หน้า login/session** — ไม่มี IdP ที่ตั้งค่าแล้ว ไม่มีหน้า login; การวาง token เองเป็นขั้นตอน manual
- **Worker/orchestration** — ยังไม่มี task queue, model routing, skills, memory, approvals, event ingestion
- **Compose/PostgreSQL 16 บน Proxmox** — ยังไม่ได้รัน end-to-end; backup→restore drill ก็ยังไม่ได้ทำ
- **Pilot repository (D-05)** — ยังไม่มี repo จริงที่ onboard; `onboard_project.py` เป็น read-only inspection เท่านั้น
- **Distributed rate limiter บนเครื่องเป้าหมาย** — โค้ด Redis ถูกเลือกอัตโนมัติเมื่อตั้ง `NO7_REDIS_URL` และ
  ตอนนี้มีเทสต์ที่รันกับ Redis จริงใน CI (`redis:7-alpine`, `NO7_TEST_REDIS=1`) ครอบคลุม hashed key + TTL,
  การใช้ขีดจำกัดร่วมกันระหว่างสอง client และการถอยไป in-process เมื่อ Redis ต่อไม่ได้ — แต่ยังไม่มีใครเห็นบรรทัด
  `auth_failure_limiter backend=redis` บน VM เป้าหมาย จึงยังไม่ปิดแถว exit checklist
- **Native TLS/reverse proxy และ Cloudflare Access ที่รันจริง** — มี config validator/Caddy/cloudflared template
  แบบ fail-closed แล้ว แต่ยังไม่มี Caddy/cloudflared บน Windows/VM100, trusted local certificate, Access policy,
  DNS route หรือ public acceptance; backend ports ยังต้องเป็น loopback เท่านั้น
- **Metrics backend/log shipping, DB RLS** — ยังไม่มี (`/metrics` มี endpoint แล้ว แต่ยังไม่มีตัวเก็บ/scrape จริง
  และไม่มี log shipping)
- **Licensed Kanbo/Lamplark source integration และ Settings UI** — source reference ที่กำหนดยังไม่อยู่ใน checkout,
  license provenance ยังไม่ยืนยัน และ Lamplark ยังต้องตั้ง `basePath=/office`; จึงยังไม่มี Kanbo Network/Cloudflare
  Settings UI หรือ lifecycle scripts ที่ start/stop/restart service ได้
- **Audit retention (ADR-006)** — ยังเป็น *Proposed*: ระบบยังไม่มีโค้ดลบ/prune เลย มีเพียงรายงาน `audit-age`
  แบบอ่านอย่างเดียวเพื่อให้เจ้าของระบบใช้ตัดสินใจ (ต้องมีคำอนุมัติก่อนจึงจะเขียนโค้ดลบ)
- **Postgres-only** — แอปรันกับ SQLite ไม่ได้ (tests ใช้ SQLite แต่ runtime ต้อง PostgreSQL)

## 17. เอกสารในโปรเจกต์

| ไฟล์ | เนื้อหา |
| --- | --- |
| `docs/01_MASTER_BLUEPRINT.md`, `docs/02_PHASE_PLAN.md`, `docs/03_ACCEPTANCE_AND_SECURITY.md` | แผนแม่บท, แผนเฟส, เกณฑ์ยอมรับและความปลอดภัย |
| `docs/PHASE_0_REPORT.md` | ผลสำรวจเครื่อง/repository และข้อจำกัด |
| `docs/PHASE_1_REPORT.md` | ผล scaffold Phase 1 |
| `docs/PHASE_2_REPORT.md` | registry/RBAC/OIDC/migrations/audit/metrics, ผลทดสอบ, blockers และแถว checklist ที่ยัง Not done |
| `docs/IMPLEMENTATION_BACKLOG.md` | งานตามลำดับ dependency + สถานะ + สิ่งที่บล็อก (ต้องมี owner input หรือเครื่องเป้าหมาย) |
| `docs/OPERATOR_RUNBOOK.md` | งาน operator: บัญชี, audit, backup, แผง registry, metrics, limiter backend, เหตุใดคำขอถูกปฏิเสธ + **ไดอะแกรม triage** (อาการ → คำสั่ง/รหัส → สิ่งที่ต้องอ่านต่อ) |
| `docs/SECURITY_NOTES.md` | มาตรการที่บังคับใช้จริง + ที่อยู่ของโค้ด + ช่องว่าง |
| `docs/ARCHITECTURE_DECISIONS.md` | ADR-001…006; ADR-006 (audit retention) ยัง **Proposed** และรอคำตอบ 5 ข้อจากเจ้าของระบบ |
| `docs/COMPOSE_BRINGUP.md` | ลำดับ bring-up บนเครื่องเป้าหมาย + **ไดอะแกรมที่ทุกทาง "ไม่ผ่าน" ต้องย้อนกลับไปด่านนั้น** + หลักฐานที่ต้องเก็บ (เขียนไว้ ยังไม่รัน) |
| `docs/DEV_DATABASE_BACKUP.md` | backup/verify/restore สำหรับ development เท่านั้น พร้อม safety gate |
| `docs/PROJECT_ONBOARDING.md` | ขอบเขตของ onboarding ที่มีอยู่ (read-only) |
| `docs/PHASE_A_CROSS_PROJECT_INTEGRATION.md` | Phase A signed, projection-only Kanbo boundary; สถานะ config, HMAC/RBAC/replay และสิ่งที่ยังไม่เปิด |
| `docs/P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md` | P4.1 local-only durable control-event identity/order/cursor/snapshot/replay/RBAC/privacy contract; ไม่มี worker หรือ WebSocket |
| `docs/P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md` | P4.2 blocked-only future `/ws` design: P4.1 cursor/RBAC/privacy binding, unresolved credential/session/origin, reconnect evidence และ Owner/host gates; ไม่มี WebSocket service |
| `docs/P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md` | P4.3 blocked-only replay/reconnect/order/privacy/isolation/backpressure/load verification matrix with unexecuted evidence/Owner/host gates; ไม่มี fixture runner หรือ WebSocket test |
| `docs/P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md` | P5.1 project-scoped bounded HTTP index plus P5.2 manual-page/local-filter/language/responsive/accessibility fixture: RBAC/privacy/refusal/empty-page meaning and explicit no-live-state boundary |
| `docs/P5_DASHBOARD_READ_MODEL_ADMISSION.md` | P5 blocked-only admission gate for post-P5.2 dashboard surfaces: no selected source/RBAC/privacy/query/evidence/Owner approval, route, materialization, live state, or runtime |
| `docs/P5_DASHBOARD_DEMO_E2E_ADMISSION.md` | P5.3 blocked-only demo/E2E pilot preparation: no selected event/approval model or pilot, demo/UI/fixture/runner/browser, live-state claim, evidence, or Owner approval |
| `docs/P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md` | P6.1 blocked-only scene/source/asset preparation: no selected source/license/asset, dependency/build/scene/layout/UI/browser, evidence, or Owner approval |
| `docs/P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md` | P6.2 blocked-only office-projection preparation: no selected worker/task state, mapping, scene/asset/UI/browser, live-state claim, evidence, or Owner approval |
| `docs/UNIFIED_OPERATING_MODEL.md` | แผนรวม Kanbo + Lamplark + No7 เป็น work lifecycle เดียว, department/gate matrix, autonomy boundary และ Batch U1–U15/U17 |
| `docs/CONTINUOUS_ROADMAP_29.md` | แผนเดินงานต่อเนื่องของ 29 workstreams ที่ยังเหลือ พร้อม dependency, code-only lane และ external authorization gates |
| `docs/ISOLATED_EXECUTION_HOST_ACCEPTANCE.md` | U8 Owner/Admin, Windows Docker Desktop/WSL2/virtualization, canonical-source/license/worktree และ deny-by-default acceptance-preparation checklist (ไม่ใช่ pilot) |
| `docs/UNIFIED_GATEWAY_CONTRACT.md` | Contract หนึ่ง browser entry/gateway ต่อ environment: Kanbo `/`, Lamplark `/office`, No7 `/api`; service ภายในยัง loopback-separated และยังไม่ถือว่ารันจริง |
| `docs/UNIFIED_GATEWAY_ACCEPTANCE.md` | U9 Owner/Admin, Kanbo/Lamplark source-license-build, Windows/Caddy/local-CA และ three-route acceptance-preparation checklist พร้อม U10 static runtime/route binding verifier (ไม่ใช่ host acceptance หรือ start authorization) |
| `docs/NATIVE_RUNTIME_GATEWAY.md` | Native Windows/Ubuntu runtime, Caddy, Cloudflare Tunnel/Access gate, VM100 topology, source/license audit และ acceptance evidence |
| `docs/CLINE_AI_DEV_TEAM.md` | คู่มือบทบาททีม Cline, ขอบเขตสิทธิ์ และการส่งต่องานพร้อมหลักฐาน |

## 18. สถานะ ADR

ทุกฉบับใน `docs/ARCHITECTURE_DECISIONS.md` ยังเป็น **Proposed** — ข้อเสนอ ADR จะเปลี่ยนเป็น Accepted เมื่อเจ้าของระบบยืนยัน target/security/operation requirements

| ADR | หัวข้อ | สถานะ | สิ่งที่ต้องตัดสิน |
| --- | --- | --- | --- |
| ADR-001 | Backend API และ orchestration | Proposed | รูปแบบ orchestration และขอบเขตของ worker |
| ADR-002 | Durable data กับ queue/event transport | Proposed | PostgreSQL + Redis พอหรือต้องมี event bus |
| ADR-003 | Dashboard และ Virtual Office | Proposed | ขอบเขต visualization เทียบกับข้อมูลจริง |
| ADR-004 | Authentication, RBAC และ tenant/project boundary | Proposed | IdP จริง, ใครเป็น super admin, นิยามขอบเขต tenant |
| ADR-005 | Worker runtime และ execution safety | Proposed | sandbox/คำสั่งที่อนุญาต, นโยบาย shell/deploy |
| ADR-006 | Audit retention และการลบประวัติ | Proposed | ระยะเก็บ, ผู้อนุมัติ, export/checksum, การรายงานผล, ข้อผูกพันทางกฎหมาย |

## 19. แผนงานต่อไป

สถานะ native gateway update: Batch G1 เพิ่ม central runtime config, Caddy/cloudflared rendering, source audit,
Windows setup/status scaffold และ regression tests แล้ว แต่ยังไม่มี Caddy/cloudflared/Windows execution,
source license/basePath, Cloudflare Access, VM100 SSH/resource evidence หรือ public deployment. Batch G2–G4
อยู่ใน `docs/02_PHASE_PLAN.md` และ `docs/IMPLEMENTATION_BACKLOG.md`; ทุกแถวที่เหลือ **ต้องการของจริงจากภายนอก**
หรือ integration ที่ได้รับอนุญาต ไม่ใช่การเดาสถานะจาก sandbox:

**ภาพที่ 21 — แถวที่ยังเปิด: ติดที่อะไร ใครปลด และต้องเก็บหลักฐานอะไร**

```mermaid
flowchart TD
    left["แถวที่ยังเปิดใน exit checklist"] --> oidc["OIDC จริง + หน้า login/session"]
    left --> pilot["Pilot repository (D-05)"]
    left --> vm["Proxmox staging VM: Compose + PostgreSQL 16"]
    left --> drill["Backup → restore drill"]
    left --> redis["Redis limiter บน Redis จริง"]
    left --> adr["ADR-006: audit retention (ยัง Proposed)"]
    left --> obs["Metrics backend + retention + alerting + p95/p99"]

    oidc --> oidc_need["ต้องได้ issuer, audience, JWKS URL<br/>และบัญชีทดสอบ"]
    pilot --> pilot_need["ต้องได้ repo ปลายทาง + เจ้าของยอมรับ D-05"]
    vm --> vm_need["ต้องเข้าถึงเครื่องเป้าหมายได้"]
    drill --> drill_need["ต้องมีฐานข้อมูลที่มีข้อมูลจริงให้กู้"]
    redis --> redis_need["ต้องมี Redis ที่รันค้างได้"]
    adr --> adr_need["ต้องได้คำตอบ 5 ข้อจากเจ้าของระบบ<br/>(เก็บนานเท่าใด · ใครอนุมัติ · checksum · รายงาน · กฎหมาย)"]
    obs --> obs_need["ต้องเลือก backend (Prometheus/OTel)<br/>ก่อนจึงกำหนด retention ได้"]

    oidc_need --> evidence["หลักฐานที่ต้องเก็บต่อแถว<br/>ผล smoke_check JSON · alembic current · /metrics 1 ครั้ง"]
    pilot_need --> evidence
    vm_need --> evidence
    drill_need --> evidence
    redis_need --> evidence
    adr_need --> evidence
    obs_need --> evidence
```

อ่านภาพที่ 21: ทุกแถวทางซ้ายคือสิ่งที่ **ห้ามอ้างว่าปิดแล้ว** จนกว่าจะมีหลักฐานตามช่องขวา — README
และ `docs/PHASE_2_REPORT.md` จึงแยก "ทำแล้วและมีเทสต์" ออกจาก "ยังไม่ได้รันจริง" ไว้ตลอด

รายละเอียดและลำดับของแต่ละแถวอยู่ใน `docs/IMPLEMENTATION_BACKLOG.md` หมวดท้าย (exit checklist)

**คำถามที่รอเจ้าของระบบ (ADR-006):** เก็บ audit นานเท่าใดนับจากอะไร · ใครอนุมัติการลบ · เก็บสำเนา/checksum ก่อนลบหรือไม่ และเก็บที่ใด · จะรายงานผลการลบอย่างไรให้ตรวจย้อนกลับได้ · มีข้อผูกพันทางกฎหมาย/สัญญาเรื่องระยะเก็บหรือไม่

## 20. การร่วมพัฒนาและสัญญาอนุญาต

- ทำงานบน branch แยกต่อหนึ่งงาน → เปิด PR → CI ต้องเขียวก่อน merge; PR/คอมมิต/เอกสารเป็นภาษาไทย
- ทุกครั้งที่ปิดงานหนึ่ง ให้ระบุด้วยว่า **ยังไม่ปิดแถวใด** ของ checklist (เช่น `Real OIDC issuer and browser sign-in — Not done`)
- ห้ามอ้างว่าอะไร "เสร็จ" โดยไม่มีคำสั่งหรือหลักฐานที่รันได้ในหัวข้อ [การทดสอบและ CI](#12-การทดสอบและ-ci)
- สัญญาอนุญาต: **GNU GPL v3** (ดู `LICENSE`)
