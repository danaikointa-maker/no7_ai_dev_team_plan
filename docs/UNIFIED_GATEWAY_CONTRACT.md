# Unified Browser Gateway Contract

## Decision

Kanbo, Lamplark และ No7 AI Officer Team จะถูกนำเสนอแก่ผู้ใช้เป็น **ระบบเดียวผ่าน browser
entry point เดียวและ gateway port เดียวต่อ environment** แต่ยังคงแยกเป็น service ภายใน:

```text
Browser
  │
  ▼
Caddy gateway (loopback HTTPS, one port per environment)
  ├── /          → Kanbo — Main Command Center
  ├── /office    → Lamplark — AI Virtual Office
   ├── /api/v1    → No7 AI Officer Team — Core Engine API
   └── /api อื่น   → Kanbo server APIs (auth/tasks/AI)
```

นี่เป็น contract ของ browser ingress ไม่ใช่การรวม source code, process, identity boundary หรือ database
ของทั้งสามส่วนเข้าด้วยกัน. Kanbo ยังคงเป็น owner ของ command/project/approval state, Lamplark เป็น
AI Virtual Office derived state และ No7 เป็น policy/RBAC/audit/core-engine boundary

## Fixed public route map

| Public path | Component | Internal role | Route rule |
| --- | --- | --- | --- |
| `/` | Kanbo | Main Command Center และ primary navigation shell | catch-all ที่ต้องอยู่ลำดับสุดท้าย |
| `/office` และ `/office/*` | Lamplark | AI Virtual Office | ต้องใช้ Next.js `basePath=/office` |
| `/api/v1` และ `/api/v1/*` | No7 API | Core Engine API | จับก่อน Kanbo API; preserve prefix และ `no-store` |
| `/api` และ `/api/*` นอก namespace ข้างต้น | Kanbo | Existing server APIs | auth/tasks/AI ของ Kanbo; preserve prefix และ `no-store` |

manifest ระดับ service ยังคงสามรายการ (`/`, `/office`, `/api`); `/api` เป็น API family
ไม่ใช่คำสั่งส่งทุก API ไป No7. `/api/v1` ถูกสงวนให้ No7 แบบ exact-or-descendant;
`/api/v10` และ `/api/v1other` ไม่ใช่ namespace ของ No7. unknown Kanbo API ให้ Kanbo ตอบเอง
โดย gateway ไม่เพิ่มสิทธิ์หรือ bypass authentication. นี่ยังไม่ใช่ shared login/session หรือ execution authorization.

`/ws` และ `/ws/*` ยังตอบ 404 โดยเจตนา จนกว่าจะมี authenticated WebSocket implementation ที่ผ่าน
acceptance. `legacy_dashboard` เป็น operator tool แบบ loopback-only และ **ไม่ใช่ route ที่สี่** ของ
unified browser ingress

## Internal process boundary

แต่ละ service bind เฉพาะ `127.0.0.1`; browser ต้องคุยกับ No7 ผ่าน relative `/api/v1` ไม่ใช่
`localhost:8000` หรือ IP ภายใน

| Environment | Gateway port | Kanbo | Lamplark | No7 API |
| --- | ---: | ---: | ---: | ---: |
| development | 8080 | 3000 | 3001 | 8000 |
| staging | 8081 | 3100 | 3101 | 8100 |
| production | 8080 | 3000 | 3001 | 8000 |

Staging ใช้ gateway port แยกเพียงเพื่ออยู่ร่วมกับ production โดยไม่ชนกัน; แต่ละ environment ยังคงมี
**gateway เดียว** สำหรับผู้ใช้ใน environment นั้น. PostgreSQL, Redis, AI/model endpoint และ legacy dashboard
ไม่ใช่ public ingress และต้องคง loopback/private ตาม runtime policy

## สิ่งที่บังคับใช้ใน repository

- `scripts/runtime_config.py` มี fixed three-route manifest (`kanbo`, `lamplark`, `api`) ที่ไม่รับ route
  เพิ่มจาก `runtime.local.json`
- Caddy rendering ใช้ upstream จาก manifest และ route
  `No7 /api/v1 → Kanbo /api → websocket-deny → office → root` เพื่อป้องกัน API ชนกัน
- acceptance route digest รวม `api_namespace_policy`; internal binding version เป็น 2.
  binding เก่าจะไม่ตรงและต้อง regenerate/review ใหม่; U9 schema และ three-service contract v1 ยังคงเดิม.
  Caddyfile ที่สร้างไว้ก่อนแก้ต้อง render และ validate ใหม่ก่อน operator เริ่มระบบตาม approval เดิม
- runtime config ปฏิเสธ public listener, port/working-directory/command/environment ที่อยู่นอก approved
  contract และไม่รับ tunnel credential ใน repository
- regression test ยืนยันว่า public description/process plan มีสาม route เท่านั้น, ทุก upstream เป็น
  loopback และไม่มี `legacy_dashboard` ถูก render ผ่าน gateway
- `scripts/verify_frontend_gateway.py` เป็น read-only gate สำหรับ source license/provenance, Lamplark
  base path และ browser URL/asset safety ก่อน lifecycle script จะ start process

## การตรวจ namespace แบบ offline

```powershell
python -B -m unittest discover -s apps/api/tests -p test_gateway_api_routing.py -v
```

test นี้อ่าน generated matcher/handle ของสาม environment ตรวจ upstream, near-prefix,
no-cache, prefix preservation, WebSocket denial และ legacy binding refusal โดยไม่เปิด listener.
ไม่ใช่ Caddy parser, HTTP integration, browser E2E หรือ source/license acceptance;
ยังต้องตรวจด้วย Caddy และบริการจริงในขอบเขตที่ operator อนุมัติ

## สถานะปัจจุบัน: contract ready, runtime not accepted

การมี route manifest หรือ generated Caddyfile **ไม่** แปลว่า 3 service รันรวมกันแล้ว. ณ ตอนนี้ยังไม่มี
canonical Kanbo/Lamplark source ที่ผ่าน provenance/license audit ใน checkout นี้, ไม่มี Windows Caddy
acceptance, ไม่มี trusted local certificate evidence และไม่มี VM100/Cloudflare acceptance. U9 เพิ่มเพียง
blocked acceptance-preparation record/checklist และ U10 เพิ่มเพียง read-only static runtime/route digest
comparison ใน [`UNIFIED_GATEWAY_ACCEPTANCE.md`](UNIFIED_GATEWAY_ACCEPTANCE.md); ทั้งคู่ไม่ปิด gate ใด

ดังนั้นห้าม claim ว่าผู้ใช้เข้า gateway ได้จริง และห้าม start/deploy/เปิด external access เพียงเพราะ
contract ผ่าน test. การเริ่มจริงต้องผ่าน source/license review, production-build audit, Owner/Admin
approval, host-specific security acceptance และ project-owned process checks ตาม
[`NATIVE_RUNTIME_GATEWAY.md`](NATIVE_RUNTIME_GATEWAY.md)
