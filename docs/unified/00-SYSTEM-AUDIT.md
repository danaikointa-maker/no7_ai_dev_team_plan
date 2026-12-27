# Phase 0 — System audit และ gap analysis

## Current correction — 2026-12-27 / Batch058

Historical snapshots below remain evidence for their dates, not current blockers.
Owner explicitly identifies this workspace/server as VM100 and confirms canonical
project-use sources resource/07-kanbo and resource/134-lamplark (see AGENTS.md).
Both package manifests still exist. Source redistribution is NOT authorized.
Read-only service-name check still lists cloudflared/Ollama/Redis, not proof of
their data/config ownership or permission to modify them. No configuration,
credentials, customer records, production DB or worker scripts were read/run.
Phase0 acceptance remains pending actual scoped service/target evidence and
independent review; do not restart inventory or repeatedly ask for VM identity.

ตรวจวันที่ 2026-12-24 บน host `ai-server`; baseline Git `ea7ea4a` สาขา local
`no7-local-ollama` ตรงกับ remote `main` ขณะเริ่มตรวจ. เป็นการตรวจเฉพาะสิ่งที่
ระบุด้านล่าง ไม่ใช่การรับรอง production และไม่ได้อ่าน secrets หรือฐานข้อมูลจริง.

## ข้อเท็จจริงและหลักฐาน

| หัวข้อ | ผลตรวจ | หลักฐาน / ขอบเขต |
| --- | --- | --- |
| Git | working tree สะอาดขณะเริ่ม; remote `main` ชี้ baseline เดียวกัน | `git status -sb`, `git ls-remote`; ไม่รวม ignored local resource |
| Platform | Python 3.11.18; FastAPI, SQLAlchemy, React/Vite ระบุใน manifest | `pyproject.toml`, `apps/dashboard/package.json`; ไม่ยืนยัน deployment จริง |
| เครื่อง | 4 logical CPUs, RAM 23 GiB, available 19 GiB ณ เวลาตรวจ; `nvidia-smi` ไม่พบ | `nproc`, `free -h`; ไม่ยืนยัน GPU อื่นหรือ capacity ภายใต้ load |
| Services | Ollama และ Redis systemd active; พบ listener loopback 11434, 6379, 6380 | `systemctl list-units`, `ss -lnt`; ไม่ระบุ owner ของ 6380 และไม่เปลี่ยน service |
| Service follow-up | `cloudflared.service` active ใน snapshot เพิ่มเติม; ไม่ทราบว่าเป็นของ No7 หรือชี้ ingress ไหน | `systemctl list-units`; ไม่อ่าน tunnel credential/config และไม่เปลี่ยน service; ห้ามอนุมานว่า domain ใช้งานได้ |
| Native target | ไม่พบ unit file ชื่อ `no7*` ในผล `systemctl list-unit-files`; ไม่พบ `nginx` ใน PATH | ไม่พิสูจน์ว่าไม่มีบริการที่ติดตั้งชื่ออื่นหรือ proxy อื่น |
| Ollama | inventory มี `qwen3.5:4b` และ `qwen3.5:9b`; คำถามสังเคราะห์ 9B ผ่าน | `ollama list`; `scripts/ollama_check.py generate qwen3.5:9b`, exit 0; ไม่พิสูจน์ offline/WAN isolation หรือประสิทธิภาพ |
| Model integration | API local advice opt-in, RBAC, pre-call audit และ process-local lock; model ปัก 4B | `apps/api/no7_api/local_advisory.py`, `local_ollama_adapter.py`; 9B probe ไม่ได้เปลี่ยน adapter |
| Auth/project | มี OIDC bearer verification, tenant/project RBAC และ audit ใน source | `auth.py`, `policy.py`, `projects.py`; IdP/browser login และ target acceptance ยังไม่ยืนยัน |
| Data | มี registry/migrations 01–11 และ metadata-only plan/runtime controls | `models.py`, `infra/migrations/versions/`; ไม่รัน migration หรือทดสอบฐานจริง |
| Runtime | status ระบุ agent execution disabled; U14/U15 เป็น metadata/review ไม่ใช่ worker | `main.py`, `unified_work_runtime_tasks.py`, `unified_work_task_control.py` |
| Realtime | มี persisted control-event HTTP snapshot/replay; stream design ไม่ได้เปิด listener | `local_control_events.py`, `local_control_stream_transport_design.py` |
| UI/runtime | root dashboard เป็น React/Vite; `node`/`npm` ไม่อยู่ใน PATH และ root `node_modules` ไม่มี | package manifests, shell inspection; frontend test/build ไม่ได้รัน |
| Kanbo | local `resource/07-kanbo` มี Next app, libsql และสคริปต์ worker ตาม manifest | package manifest เท่านั้น; ไม่รัน; root license ไม่พบในการค้นระดับ 3 |
| Lamplark | local `resource/134-lamplark` เป็น Next/Three app; scripted engine ไม่ใช่ worker จริง | local `AGENTS.md`, `package.json`, `LICENSE.md`; ห้ามอ้าง state simulation เป็น production |
| License | Lamplark license ระบุข้อจำกัดการแชร์ template source; Kanbo provenance/license ยังไม่ยืนยัน | อ่าน license ที่พบ; ไม่ใช่ข้อสรุปทางกฎหมาย; ห้าม publish source/assets ก่อน owner ยืนยันสิทธิ์ |

## Gap matrix เทียบเป้าหมาย

| พื้นที่ | สถานะปัจจุบัน | ช่องว่าง / dependency |
| --- | --- | --- |
| Single login / shared shell | OIDC API code และ dashboard foundation | IdP/session/CSRF, shared login/navigation และ target validation |
| Shared projects/tasks | project registry + immutable Unified Work metadata | authoritative mutable task CRUD, assignment, dependencies และ migration strategy |
| Kanbo | source พบ แต่ไม่ใช่ core UI ที่รวมแล้ว | provenance/license, audit existing storage/worker, API adapter, avoid second task engine |
| Lamplark | scripted 3D template พบ | license/provenance, authoritative agent projection; ป้องกัน fake activity |
| Agent/worker | declared capability และ non-executing control records | isolated worker, atomic claim/lease/fencing, tool policy, limits, cancellation/recovery |
| Realtime | persisted HTTP control events | authorized stream, ordered replay, reconnect, loss/backpressure and isolation |
| Ollama | 4B advisory route และ 9B synthetic probe | policy for secrets, concurrency across processes, 9B model selection/performance and actual host acceptance |
| QA/security/ops | focused test coverage, proposed docs, backup source checkpoint | independent review, browser/E2E, verified DB backup/restore, observability, native staging/production acceptance |

## ทดสอบรอบนี้

- Focused Python: **50 passed**; SQLite/mock isolation where used, ไม่ใช่ PostgreSQL/IdP target acceptance.
- Documentation/README Python checks: **25 passed, 1 skipped**; the skipped test requires a
  full collection (partial run collected 4 of 73 test modules).
- Ruff lint/format เฉพาะ local advisory files: ผ่าน.
- 9B synthetic inference probe: ผ่าน; ไม่ได้ส่ง project data.
- Frontend test/build, real DB, browser, live authenticated API, worker, realtime,
  backup restore, external ingress: **NOT_RUN**. ไม่มีการแก้หรือเริ่มบริการ.

## ข้อขัดแย้ง/ข้อควรระวัง

- Master prompt ต้องการ native Ubuntu; เอกสารเก่าบางส่วนอธิบาย Windows/Compose เป็น
  historical/optional ไม่ใช่ deployment proof. แผนใหม่นี้เลือก native เป็น target แต่ยังไม่ deploy.
- `docs/SECURITY_NOTES.md` เคยละเว้น local advisory path ใน scope summary; ปรับให้ระบุ
  ข้อยกเว้น opt-in และอ้าง adapter documentation แล้ว. ไม่ใช่ worker.
- Owner ต้องยืนยันสิทธิ์ source/assets ของทั้งสอง template และเลือก IdP/session,
  policy การส่งข้อมูล/retention, sandbox, DB backup/rollback และ ingress ก่อน gate ที่เกี่ยวข้อง.
- มี source backup เฉพาะ 15 ไฟล์ที่ `/home/danai/no7-officer-source-backup-c3w0curb`;
  ไม่ใช่ DB backup หรือ restore drill.

## Phase 0 checklist — final scoped audit pass

Snapshot เพิ่มเติม 2026-12-24 baseline `97456a31739802db92e94e74a9963fbddb2cdc5b`;
working tree สะอาดและ remote `main` ตรงกันก่อนเริ่มรอบนี้. การตรวจถูกจำกัดให้
ไม่อ่าน secrets, user data, service configuration ที่อาจมี credentials หรือแก้บริการ.

| รายการตาม master prompt | ผล / หลักฐาน | สถานะ |
| --- | --- | --- |
| Directory, branch, remote, local changes, commit | `git status -sb`, `git log`, `git ls-remote` | OBSERVED ตาม baseline ข้างต้น; ignored resource ไม่อยู่ใน Git status |
| Documentation / architecture | ตรวจ README, ADR, gateway, security, unified operating model และ source ที่อ้างใน audit นี้ | SCOPED; เอกสารเก่าบางส่วนขัด master prompt; ดู `02-ARCHITECTURE.md` |
| Backend, frontend, API, auth | manifests, routes, `models.py`, `auth.py`, `projects.py` และ route surface tests | SCOPED source inventory; ไม่ใช่ full runtime acceptance |
| Database / migrations | migration files 01–11; disposable SQLite checks และ PostgreSQL SQL compilation ใน focused tests | SCOPED; ไม่ได้เชื่อม DB จริงหรือตรวจข้อมูล/migration state บน target |
| Workers / AI | No7 status source ปิด execution; Lamplark เป็น scripted simulation; local advisory opt-in | SCOPED; ไม่รัน worker, ไม่มีหลักฐาน real production worker หรือ source/permission อื่นบน host |
| Kanbo / Lamplark | พบ local source และ license Lamplark; ไม่พบ license Kanbo ในขอบเขตค้น root ถึง depth 3 ยกเว้น vendor/generated | OBSERVED; สิทธิ์/provenance ทั้งสองยังต้องยืนยัน; ไม่สร้าง template จำลอง |
| Dependencies / tests | Python 3.11 venv, `pip check` ผ่าน; root Node/npm ไม่พบใน PATH/locations ที่ตรวจ; 73 backend test files, 5 dashboard `.test.ts` | SCOPED; ไม่สำรวจระบบทั้งหมดและไม่ติดตั้ง dependency |
| Services / ports / Nginx / systemd | `systemctl list-units`, `list-unit-files no7*`, `ss -lnt`, executable PATH; พบ Ollama, Redis, cloudflared active | SCOPED; ไม่รู้ ownership/config ของ listener/tunnel; Nginx ไม่อยู่ใน PATH ไม่พิสูจน์ว่าไม่มี Nginx ในตำแหน่งอื่น |
| Ollama | inventory 4B/9B และ 9B synthetic test จากรอบก่อน | SCOPED; retention, actual WAN boundary, context/performance/concurrency ไม่ยืนยัน |
| Existing errors | ก่อนแก้ Ruff `I001` ใน `main.py`; แก้เฉพาะลำดับ import แล้ว lint/format ผ่าน 137 files | VERIFIED เฉพาะ local code quality; ไม่ใช่ runtime/security acceptance |

**Checks รอบปิด audit:** `pip check` ผ่าน; `ruff check --no-cache apps/api scripts`
ผ่านหลังแก้; `ruff format --check --no-cache apps/api scripts` ผ่าน 137 files;
focused API/SQLite/migration tests **44 passed**. SQLite tests ใช้ DB ชั่วคราว และ
SQL compilation ไม่ใช่ PostgreSQL target test. Frontend, real DB/IdP, browser,
external ingress, concurrency/load, full suite และ independent review **NOT_RUN**.

**Phase 0 verdict: BLOCKED, ไม่ใช่ DONE.** ข้อมูลและการตรวจข้างต้นเพียงพอส่งต่อ
gap analysis แต่ยังไม่ใช่ “full system audit” ตามคำขอ: ต้องยืนยันสิทธิ์และ
provenance ของ templates, ตัวตน/ขอบเขต service และ deployment target รวมถึง
IdP/DB/ingress และ policy สำหรับตรวจอย่างปลอดภัย. การปิด audit แบบจำกัดขอบเขต
ไม่เท่ากับ owner acceptance, security sign-off หรือ production readiness.

## Owner-authorized redacted service inventory

Owner authorized a read-only, redacted inventory of service names/status and
relationships, excluding credentials and user data, without changing services.
On 2026-12-24 `hostname` and `hostnamectl --static` both returned `ai-server`;
this alone does **not** establish that the host is VM100. Local systemd listed
Ollama, Redis and cloudflared as active; matching No7, Kanbo, Lamplark, PostgreSQL,
Caddy, Nginx, Keycloak or Authentik service names were not listed by the scoped
name filter. This is not evidence that these components are absent, since they
could use other names, processes, hosts or external providers.

Local `ss -lnt` showed listeners, but process ownership, application identity,
tunnel destination and DB/IdP/ingress relationships were not established. No
configuration, environment, credentials or database content was read; no active
network probing or service change was performed. This snapshot does not establish
public reachability, authorization policy, backup, identity or target acceptance.
Full Phase 0 audit remains **BLOCKED**, including target identity confirmation,
permitted configuration metadata scope and template provenance/rights.