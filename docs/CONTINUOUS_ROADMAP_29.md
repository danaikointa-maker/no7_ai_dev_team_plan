# Continuous roadmap — 29 high-level workstreams

> **Historical namespace:** Phase/P3–P6 IDs here belong to this roadmap, not
> the same-numbered phases in `unified/01-MASTER-PLAN.md`. Its 29/24 counts are
> a historical workstream snapshot, not whole-project progress. Current owner
> decisions and outstanding gates are reconciled in `unified/22-PLAN-AUDIT.md`.

เอกสารนี้แปลง roadmap ที่ยังไม่ปิดใน G2–G4 และ Phase 3–6 ให้เป็นลำดับงานต่อเนื่องที่ตรวจสอบได้
โดยใช้สถานะ ณ commit `8d407c0` เป็นจุดเริ่มต้น และบันทึกการปิด U14/U15/U16/U17, P4.1,
P4.2/P4.3 design slices, P5.1/P5.2 persisted-dashboard sub-slices, P5 blocked extension-admission
D slice, P5.3 blocked demo/E2E-admission D preparation, P6.1 blocked scene-architecture-admission D
preparation และ P6.2 blocked office-projection-admission D preparation ที่ตามมา

> **ขอบเขตสำคัญ:** 29 รายการนี้เป็น workstream ระดับ roadmap ไม่ใช่สิทธิ์ให้เริ่ม Caddy, service,
> Cloudflare Tunnel, Windows/VM100 command, Docker/WSL2, worker, source import/build, certificate trust,
> public exposure, deployment หรือ delivery. รายการที่ต้องใช้ source/license, Owner/Admin decision,
> host evidence หรือ credential จะคง `blocked_external` จนกว่ามนุษย์ที่มีอำนาจจะอนุมัติและให้หลักฐาน
> แยกต่างหาก

## 1. วิธีนับและสถานะปัจจุบัน

| กลุ่ม | จำนวน workstream | สถานะ |
| --- | ---: | --- |
| G2 — licensed frontend + native lifecycle | 5 | external/source/host gated |
| G3 — VM100 staging + controlled production readiness | 5 | VM100/credential/host gated |
| G4 — approved production deployment + post-deploy QA | 5 | production approval/host gated |
| Phase 3 — orchestration MVP | 4 total / 0 remaining | U14/U15/U16/U17 completed locally; control-plane work ครบเฉพาะ safe local slices |
| Phase 4 — realtime event pipeline | 3 total / 2 remaining | P4.1 durable ledger/cursor/checkpoint/replay completed; P4.2 transport and P4.3 verification-design slices are local-only, while service/acceptance remain gated |
| Phase 5 — dashboard/task board | 3 | P5.1/P5.2 persisted P4.1 checkpoint-board sub-slices plus blocked extension-admission and P5.3 demo/E2E-preparation D gates are local; wider board/runtime state remains bounded by evidence |
| Phase 6 — virtual office | 4 | P6.1 scene-architecture and P6.2 office-projection blocked D preparations are local; any source/asset/state/mapping/scene remains bounded by evidence |
| **รวม** | **29 baseline / 24 remaining** | U14/P3.1, U15/P3.2, U16/P3.3, U17/P3.4, P4.1, P4.2/P4.3 local design slices, P5.1/P5.2 persisted-board sub-slices, P5 extension-admission, P5.3 demo/E2E-preparation, P6.1 scene-architecture และ P6.2 office-projection D gates completed locally; no transport or office workstream is closed |

U1–U17 เป็น local, read-only/proposal-only/blocked-only/non-enqueued foundation ที่ทำเสร็จแล้ว.
U14/P3.1 ถูกบันทึก local เป็น commit `1885542`; U15/P3.2 ถูกบันทึก local เป็น commit `fb2956b` และเพิ่ม
เพียง deterministic review-only task-control model; U17/P3.4 ถูกบันทึก local เป็น commit `e647b84` และเพิ่ม
bounded, time-limited request/decision metadata ที่ audit ได้บน U14 task เท่านั้น. U16/P3.3 ถูกบันทึก local
เป็น commit `476e40c`: เพิ่ม GET-only, RBAC-scoped adapter ที่อ่าน immutable U7 plan, ตรวจ canonical digest
และคืน deterministic structural metadata โดยไม่รับ body หรือสร้าง proposal/decision. การตรวจ local ของ U16 ผ่าน
`ruff format --check apps/api scripts`,
scoped `ruff check`, `pip check`, offline Alembic SQL ถึง `20261202_10`, และ `pytest -q` (`488 passed, 6 skipped`;
รวม `494` tests ที่ collect ได้), พร้อม `git diff --check`. ไม่มี external gate ใหม่และไม่มี runtime authorization;
U14/U15/U16/U17 ปิดเฉพาะ persisted non-executing/model-only control-plane slices และไม่ปิด workstream ด้าน queue
runtime, worker, host, source, execution หรือ delivery ใดที่ยังเหลือในตารางนี้

P4.1 ถูกบันทึก local เป็น commit `418fb28`: เพิ่ม distinct local `control.*` envelope ที่ bind กับ U14 task,
durable event-id/digest deduplication, contiguous per-run cursor, one bounded latest checkpoint, redacted audit และ
HTTP-only replay/snapshot ภายใต้ project RBAC. ไม่มี worker-event-v1 wiring, Kanbo transport mutation, WebSocket,
queue, scheduler, worker, source/artifact access, model/shell/test invocation, external dispatch หรือ retention/delete
path. การตรวจ local ผ่าน focused contract/HTTP/migration/refusal tests, docs/API/diagram checks, scoped Ruff,
`pip check`, offline Alembic SQL ถึง `20261202_11`, `git diff --check` และ full `pytest -q`
(`498 passed, 6 skipped`; รวม `504` tests ที่ collect ได้).

P4.2 design slice ถูกบันทึก local เป็น commit `183cf0b`: เพิ่ม strict blocked-only transport-design schema,
canonical digest/semantic validator และ refusal tests ที่ bind เฉพาะ P4.1 safe event/snapshot/HTTP replay และ
cursor `run_id`/`after_sequence`/`after_event_id`. Record ที่ผ่านได้เพียง
`blocked_pending_owner_and_transport_evidence`; WebSocket credential/session และ allowed exact-origin source ยัง
`not_selected`, Owner approval/evidence ยัง `not_recorded`/`not_collected`, project/run RBAC revalidation และ
snapshot/reconnect/privacy conditions ยังเป็น requirement ที่ไม่ implement. `/ws` ยัง `not_registered`, listener /
connection acceptance / queue fanout / worker / source-model-shell-test / external dispatch ยัง disabled. การตรวจ
local ผ่าน P4.2 contract/refusal, route-surface, CI-manifest, docs/security, P4.1 regression tests, scoped Ruff,
`pip check`, offline Alembic SQL ถึง `20261202_11`, `git diff --check` และ full `pytest -q`
(`505 passed, 6 skipped`; รวม `511` tests ที่ collect ได้). Slice นี้ **ไม่ปิด P4.2**: ไม่มี authenticated
WebSocket service, credential/session/origin selection, gateway/host/browser acceptance หรือ collected evidence.

P4.3 design slice ถูกบันทึก local เป็น commit `707480d`: เพิ่ม strict blocked-only verification-design schema,
canonical digest/semantic validator และ refusal tests ที่ bind P4.1/P4.2 safe event/snapshot/HTTP replay/cursor/order/
privacy boundary ไปยัง canonical nine-scenario matrix: snapshot/cursor/resume/gap/duplicate, project-run isolation,
privacy refusal, reconnect atomicity, backpressure และ target-host/browser/load acceptance. ทุก scenario/evidence/
measurement ยัง `not_run`/`not_collected`; credential/session/origin, raw event body, network connection, fixture
runner, `/ws` route/listener/connection, load generator, target hardware, queue fanout, worker, external network และ
dispatch ยัง absent/disabled/not authorized. การตรวจ local ผ่าน P4.3 contract/refusal, P4.2/P4.1 regression,
route-surface, CI-manifest, docs/security tests, scoped Ruff, `pip check`, offline Alembic SQL ถึง `20261202_11`,
`git diff --check` และ full `pytest -q` (`512 passed, 6 skipped`; รวม `518` tests ที่ collect ได้). Slice นี้
**ไม่ปิด P4.3**: ไม่มี fixture runner, WebSocket/service test, measured load, browser/gateway/host result หรือ
acceptance evidence. P4.2/P4.3 actual service and acceptance continue to require separate authorization.

P5.1 persisted-dashboard sub-slice ถูกบันทึก local เป็น commit `0e52a17`: เพิ่ม authenticated
`GET /api/v1/projects/{project_id}/control-events/board` ที่ count/page เฉพาะ scoped P4.1
`local_control_run_snapshots` (default 25, bounded HTTP/RBAC) และ dashboard panel ที่ operator เลือก
project ก่อนอ่าน first page. Response/parser ตรึง `persisted_local_control_metadata_only`,
`http_read_only`, `not_available` WebSocket/live-progress states และ safe checkpoint fields only;
valid empty แตกต่างจาก refusal/malformed/unavailable. ไม่มี raw event/actor/U14 document/approval outcome,
audit write, worker/task execution/activity claim, polling/subscription, WebSocket, credential/session/origin
selection, gateway/host/browser acceptance, queue, source/model/shell/test access หรือ external dispatch.
การตรวจ local ผ่าน P5.1 API/RBAC/privacy/isolation/refusal/method-absence tests, dashboard contract/parser tests,
Node 22 helper tests (`56 passed`), dashboard type/build, scoped Ruff, `pip check`, schema parsing,
`git diff --check` และ full `pytest -q` (`515 passed, 6 skipped`; รวม `521` tests ที่ collect ได้).

P5.2 persisted-board fixture sub-slice ถูกบันทึก local เป็น commit `0d8fecb`: คง P5.1 persisted-only
contract และ fixed `limit=25`, เพิ่ม manual previous/next page ด้วย `offset` ที่ browser normalize เองจาก
current page/scoped total, และ ignore response เก่าที่กลับมาหลังเลือก project/page/token ใหม่. Search text และ
`open`/`closed` selector กรองเฉพาะ safe metadata ที่ parser เก็บไว้แล้วในหน้าที่ดาวน์โหลดอยู่—ไม่ส่ง query
filter ใหม่, ไม่อ่านหน้าถัดไป และไม่แปล marker เป็น lifecycle/progress. Panel มี Thai/English label fixture,
semantic fieldset/table/caption/focus, mobile horizontal table viewport และ reduced-motion-compatible styling;
สิ่งเหล่านี้ไม่ใช่ full localization หรือ browser/accessibility acceptance evidence. ไม่มี endpoint, mutation,
polling/subscription, WebSocket, raw event/actor/U14 document/approval outcome, worker/task/runtime/live claim,
credential/session/origin selection, gateway/host/browser acceptance, queue/source/model/shell/test access หรือ
external dispatch เพิ่มขึ้น. การตรวจ local ผ่าน API/dashboard contract fixture, Node 22 helper tests (`60 passed`),
dashboard type/build, scoped Ruff, `pip check`, JSON parsing, `git diff --check` และ full `pytest -q`
(`516 passed, 6 skipped`; รวม `522` tests ที่ collect ได้).

Post-P5.2 extension-admission D slice เพิ่ม strict schema/semantic validator ที่ valid ได้เพียง
`blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence`. มัน bind P5 existing persisted-only
source/scope/HTTP/no-live boundary และตรึง P4.2/P4.3 เป็น non-authoritative dashboard data; six canonical
surfaces (campus/tenant aggregate, task/worker inspector, activity/log timeline, remote search/alerts,
roles/assignment, approval console) ล้วนยัง `not_selected`/`not_implemented`/`not_collected`/`not_recorded`.
ไม่มี selected persisted source/materialization, aggregate RBAC, safe projection/privacy refusal, query/order/
freshness/empty semantics, route, migration, read model, UI, poller/subscription, WebSocket/live state, worker/
runtime, source/model/shell/test path หรือ external dispatch. การตรวจ local ผ่าน admission contract/refusal,
route-absence, CI-schema-manifest และ documentation tests, scoped Ruff, `pip check`, JSON parse 23 config files,
Node 22 dashboard tests (`60 passed`), dashboard build, `git diff --check` และ full `pytest -q`
(`522 passed, 6 skipped`; รวม `528` tests ที่ collect ได้). สิ่งเหล่านี้ยืนยันเฉพาะ boundary ไม่ใช่
source/evidence/authorization result; ดู
[`P5_DASHBOARD_READ_MODEL_ADMISSION.md`](P5_DASHBOARD_READ_MODEL_ADMISSION.md).

P5.3 demo/E2E-admission D preparation เพิ่ม strict schema/semantic validator ที่ valid ได้เพียง
`blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence`. มัน bind P5 persisted-only
boundary และ extension-admission blocked state; persisted event/approval authority, linkage, pilot scope/repository,
retention, label/copy และ workflow/E2E scope ทั้งหมดยัง `not_selected`. Demo/UI/synthetic fixture/test data ยัง
not-created, browser E2E ยัง `not_run`, runner/browser automation ยัง disabled, live state/transport ยัง unavailable,
demo-to-live equivalence เป็น forbidden, refusal/unavailable ห้าม render เป็น demo success, และ raw/actor/
approval/cross-project data ยัง excluded. ไม่มี route, migration, read model, UI, browser operation, poller/
subscription, WebSocket, worker/runtime, source/model/shell/test path หรือ dispatch; evidence/Owner approval ยัง
not collected/not recorded. การตรวจ local ผ่าน P5.3 contract/refusal, route-absence, CI-schema-manifest และ
documentation tests, scoped Ruff, `pip check`, JSON parse 24 config files, Node 22 dashboard tests (`60 passed`),
dashboard build, `git diff --check` และ full `pytest -q` (`528 passed, 6 skipped`; รวม `534` tests ที่ collect
ได้). สิ่งเหล่านี้ยืนยันเฉพาะ boundary—not a demo, pilot, label, browser/E2E, source model หรือ authorization
result; ดู [`P5_DASHBOARD_DEMO_E2E_ADMISSION.md`](P5_DASHBOARD_DEMO_E2E_ADMISSION.md).

P6.1 scene-architecture-admission D preparation เพิ่ม strict schema/semantic validator ที่ valid ได้เพียง
`blocked_pending_authoritative_state_frontend_source_asset_license_and_owner_evidence`. มัน bind P5 persisted-only
HTTP/no-live boundary, P4.1/P4.2/P4.3 non-authoritative office-scene input, future `/office` route เป็น
contract-only/not accepted และ P6.2 projection admission ที่ยัง blocked; canonical frontend source/provenance/
revision/license, asset/derivative permission, build/base-path/network policy, Phaser dependency,
scene/isometric/state-input architecture, truthfulness/accessibility, RBAC/privacy/refusal, evidence และ
Owner/Admin approval ล้วนยัง `not_selected`/`not_defined`/`not_created`/`not_run`/`not_collected`/`not_recorded`.
ไม่มี source import/copy/patch, dependency/package change, frontend build, scene/layout/asset/loader/UI/route,
browser runtime, network asset fetch, poller/subscription, WebSocket/live progress, worker/runtime, source/model/
shell/test path หรือ dispatch. การตรวจ local ผ่าน P6.1 contract/refusal, route-absence, CI-schema-manifest
และ documentation tests, scoped Ruff, `pip check`, JSON parse 26 config files, Node 22 dashboard tests (`60
passed`), dashboard build, `git diff --check` และ full `pytest -q` (`540 passed, 6 skipped`; รวม `546` tests
ที่ collect ได้). สิ่งเหล่านี้ยืนยันเฉพาะ boundary—not a source/license/asset/scene/build/browser result หรือ
authorization; ดู [`P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md`](P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md).

P6.2 office-projection-admission D preparation เพิ่ม strict schema/semantic validator ที่ valid ได้เพียง
`blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence`. มัน bind P5 persisted-only
HTTP/no-live boundary และตรึง P4.1 local control data รวมถึง P4.2/P4.3 designs เป็น non-authoritative for
office state; persisted worker/task authority, ordered input/linkage, scope/retention/freshness, safe visual
projection/refusal, event-to-animation mapping/transitions, stale/unreachable behavior, reduced-motion/static
fallback, target-device/browser accessibility, frontend source/assets, evidence และ Owner/Admin approval ล้วนยัง
`not_selected`/`not_defined`/`not_created`/`not_run`/`not_collected`/`not_recorded`. ไม่มี reducer, Phaser
scene, isometric layout, sprite/asset, office UI, route, browser runtime, poller/subscription, WebSocket/live
progress, worker/runtime, source/model/shell/test path หรือ dispatch; activity inference, idle-activity claim
และ demo-to-live equivalence ถูกห้าม. การตรวจ local ผ่าน P6.2 contract/refusal, route-absence,
CI-schema-manifest และ documentation tests, scoped Ruff, `pip check`, JSON parse 25 config files, Node 22
dashboard tests (`60 passed`), dashboard build, `git diff --check` และ full `pytest -q` (`534 passed, 6
skipped`; รวม `540` tests ที่ collect ได้). สิ่งเหล่านี้ยืนยันเฉพาะ boundary—not an authoritative state model,
mapping, source/license, scene, browser/accessibility/performance result หรือ authorization; ดู
[`P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md`](P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md).

P5.1/P5.2 sub-slices, extension-admission D gate, P5.3 demo/E2E preparation, P6.1 scene-architecture และ
P6.2 office-projection preparations นี้ **ไม่ปิด Phase 5/6 workstreams**: ไม่มี campus/tenant aggregate,
worker inspector, log/activity stream, remote search/alert, approval console, demo/live mode, E2E/pilot evidence,
authoritative office state, canonical source/license/asset, mapping, scene, browser or accessibility/performance
evidence.

### สัญลักษณ์การเดินงาน

- **C — code-only:** ทำ code/test/document ได้ใน checkout โดยไม่เรียก runtime ภายนอก
- **D — design-only:** ทำ contract, interface, test fixture หรือ acceptance design ได้ แต่ยังไม่มี runtime
  implementation ที่เปิดใช้
- **E — external gate:** ต้องหยุดรอ Owner/Admin, source/license, host, credential หรือ evidence ที่อนุมัติ
- **A — authorized operation:** ทำได้ต่อเมื่อ E ที่เกี่ยวข้องครบและมี authorization แยก; ไม่ทำอัตโนมัติ

## 2. กติกาการทำงานต่อเนื่อง

1. เลือกงานที่เป็น C หรือ D ที่ dependency ครบเพียง **หนึ่ง bounded change** ต่อ commit
2. ทุก change ต้องมี test เชิงลบ/positive, lint, format, full Python suite, `pip check`, documentation และ
   `git diff --check` ก่อน commit
3. ถ้างานพบ E ให้บันทึก blocker และสลับไปยัง C/D ที่ dependency ไม่ถูก block; ห้าม substitute source,
   fabricate evidence หรือถือว่า config/test ผ่านเท่ากับ host acceptance
4. ไม่มี worker, queue, assignment, shell, source access, external action หรือ deployment ถูกเปิดจาก
   contract/preview เพียงอย่างเดียว
5. ก่อนเปลี่ยนจาก D/C ไป A ต้องมี Owner/Admin approval, scope, stop condition, evidence retention และ
   rollback/containment plan ที่ตรวจได้
6. ทุก commit เป็น local-only จนกว่าจะมี GitHub credential และ Owner อนุมัติ push/PR แยกต่างหาก

## 3. ลำดับงานต่อเนื่องที่เสนอ

```text
Lane C/D — local control plane
  U14 persisted non-enqueued runtime-task control (completed; no queue worker)
    → U15 review-only task-control state model (completed `fb2956b`; no queue worker)
    → U17 human risky-action approval metadata (completed `e647b84`; no runtime authorization)
    → U16 read-only planner/reviewer boundary (completed `476e40c`; no model or runtime authorization)
    → P4.1 local event schema/persistence/deduplication (completed `418fb28`; no worker or WebSocket)
    → P4.2 blocked authenticated-WebSocket transport design (`183cf0b`; no route or service)
    → P4.3 blocked replay/reconnect/order/privacy/load verification design (`707480d`; no runner/socket/load)
    → P5.1 persisted P4.1 checkpoint-board read model (`0e52a17`; no live/runtime state)
    → P5.2 bounded page/current-page-filter/language/responsive/accessibility fixtures (`0d8fecb`; no new state)
    → P5.3 blocked demo/E2E admission preparation (`919ec8b`; no demo or browser)
    → P6.1 blocked scene-architecture admission preparation (local; no source import/license approval/dependency/build/scene/asset/UI/browser)
    → P6.2 blocked office-projection admission preparation (`76afafb`; no state mapping, scene, asset, UI, or browser)
    → P6 office projection only from later authoritative persisted state and source/asset scope

Lane E/A — source, gateway and host acceptance
  G2.1 source/license evidence
    → G2.2 Kanbo root integration and G2.3 Lamplark /office build evidence
    → G2.4 Windows lifecycle host acceptance + G2.5 host-bound security tests
    → G3.1 VM100 inventory/approval
    → G3.2 scoped staging runtime acceptance
    → G3.3 staging deploy → G3.4 Cloudflare acceptance → G3.5 recovery evidence
    → G4.1 production approval → G4.2 deployment → G4.3–G4.5 post-deploy evidence
```

สอง lane เดินขนานกันได้ แต่ lane E/A ต้องไม่ถูกเร่งด้วยการข้าม evidence gate. Phase 5/6 ใช้เฉพาะ
state/event ที่ authoritative; ห้ามเติม progress demo เพื่อกลบข้อมูลที่ยังไม่มี

## 4. รายการงานทั้ง 29

### G2 — licensed frontend and native lifecycle integration (5)

| ID | Workstream | Class ตอนนี้ | Dependency / completion evidence |
| --- | --- | --- | --- |
| G2.1 | รับ canonical Kanbo/Lamplark source, provenance และ license/deployment permission | E | Owner-provided source identity, license/NOTICE review และ approved paths; ห้ามใช้ candidate folder แทน |
| G2.2 | Kanbo root production shell + authorized Network/Cloudflare Settings UI | D → E/A | G2.1, reviewed UI/build, real measured status only; ไม่มี fabricated connected state |
| G2.3 | Lamplark `basePath=/office`, relative API, asset audit และ production-build verification | D → E/A | G2.1, approved source, base-path/build/browser evidence |
| G2.4 | Windows project-owned start/stop/restart/test/doctor acceptance | E/A | approved source/build + Windows operator authorization; code scaffold มีแต่ยังไม่มี host evidence |
| G2.5 | Exact CORS/OIDC redirect/CSRF/session host-bound integration tests | D → E/A | chosen IdP, canonical frontend, trusted local host/browser test scope |

### G3 — VM100 staging and controlled production readiness (5)

| ID | Workstream | Class ตอนนี้ | Dependency / completion evidence |
| --- | --- | --- | --- |
| G3.1 | VM100 resource/service inventory และ isolated path/port/credential plan | E | approved SSH/health endpoint and scope; no probing without authorization |
| G3.2 | Scoped Ubuntu setup/deploy/rollback/health/backup + systemd acceptance | D → E/A | G3.1; scripts may be reviewed, but no remote execution until approval |
| G3.3 | Staging deployment | A | G2 evidence, database/Redis isolation, gateway checks, staging approval |
| G3.4 | Cloudflare DNS/Access/Tunnel staging acceptance | A | G3.3 plus Access policy, TLS origin verification and separate authorization |
| G3.5 | Backup/restore, rollback, security and end-to-end evidence | A | live staging authority, redacted retention plan and explicit test stop conditions |

### G4 — approved production deployment and post-deploy QA (5)

| ID | Workstream | Class ตอนนี้ | Dependency / completion evidence |
| --- | --- | --- | --- |
| G4.1 | Recheck production approval, reviewed release/license/secrets/capacity | E/A | reviewed production decision and G3 evidence |
| G4.2 | Deploy reviewed production build and project-owned units | A | G4.1; no broad/global service control |
| G4.3 | Verify HTTPS/Access/routes/RBAC/persistence/internal-port boundary | A | G4.2 with measured evidence, not generated config alone |
| G4.4 | Verify restart/recovery/backup/rollback/connection-log evidence | A | G4.2/3 and approved recovery drill scope |
| G4.5 | Mark only evidenced gates complete; retain WebSocket/agent execution disabled | A | G4.3/4 reviewed by Owner/Admin |

### Phase 3 — orchestration MVP control plane (4 total; 0 remaining)

| ID | Workstream | Class ตอนนี้ | Continuous next action |
| --- | --- | --- | --- |
| P3.1 / U14 | Persisted runtime task state and queue controls | **Completed C** | immutable approved-plan/package control record, digest/RBAC/audit and fixed non-enqueued states are local-only; no queue worker |
| P3.2 / U15 | Assignment/heartbeat/cancel/retry/timeout/dead-letter control model | **Completed C** (`fb2956b`) | local pure model validates U14 documents and reports deterministic hypothetical transitions/refusals; no transition is applied, no task is queued/assigned/run, and no runtime capability exists |
| P3.3 / U16 | Read-only planner/reviewer adapter | **Completed C/D** (`476e40c`) | GET-only RBAC boundary reads one immutable U7 plan, verifies stored digest and projects structural metadata only; no source reader, model/shell/test invocation, plan/review decision or Kanbo mutation |
| P3.4 / U17 | Human approval flow for risky actions | **Completed C/D** (`e647b84`) | scoped request/decision metadata binds an immutable U14 task, expires in 5–60 minutes and audits both steps; separate human decision only, no auto-execution or runtime authorization |

### Phase 4 — realtime event pipeline (3 total; 2 remaining)

| ID | Workstream | Class ตอนนี้ | Dependency / completion evidence |
| --- | --- | --- | --- |
| P4.1 | Durable event persistence, deduplication, per-run sequencing, snapshot/cursor | **Completed C** (`418fb28`) | local `control.*` ledger binds U14 identity; event/cursor/one latest checkpoint/audit are atomic, replay is bounded HTTP/RBAC only, and duplicate/gap/stale/privacy/refusal/migration tests pass; no worker/Kanbo/WebSocket/runtime authorization |
| P4.2 | Authenticated WebSocket with replay/reconnect/privacy filtering | **D design slice completed** (`183cf0b`) → A | strict blocked transport-design contract binds P4.1 cursor/RBAC/privacy and requires revalidation/evidence; actual credential/session/origin selection, route, service and gateway/host/browser acceptance remain external gates, so `/ws` stays denied |
| P4.3 | Replay/reconnect/order/privacy/load tests | **D design slice completed** (`707480d`) → A | strict blocked verification matrix binds P4.1/P4.2 cursor/order/privacy and leaves every scenario/evidence/measurement unexecuted; a separately approved service plus target-hardware/browser/gateway authorization and retained evidence remain required |

### Phase 5 — dashboard and task board (3)

| ID | Workstream | Class ตอนนี้ | Dependency / completion evidence |
| --- | --- | --- | --- |
| P5.1 | Campus/project summary, board, inspector, logs, roles/search/alerts | **C persisted-checkpoint sub-slice + D extension-admission gate completed** (`0e52a17` + local contract) | scoped P4.1 snapshot page + strict dashboard parser/UI; the admission contract separately blocks campus aggregate, inspector/log/activity, remote search/alerts, roles/assignment and approval-console work until persisted authority/RBAC/privacy/refusal/query/evidence/Owner gates exist; no P4.2/P4.3 inference |
| P5.2 | Filtering/pagination/language/responsive theme | **C persisted-board fixture sub-slice completed** (`0d8fecb`) | manual bounded `offset` pages, current-page safe filtering, Thai/English + responsive/accessibility fixtures; no API filter, lifecycle/progress, polling or live-state claim |
| P5.3 | Clearly labeled demo mode and E2E workflow | **D blocked admission/preparation completed** (local contract) → A | no selected persisted event/approval model or pilot; preparation fixes demo/fixture/UI/E2E/browser to absent and requires truthfulness/RBAC/privacy/evidence/Owner gates before any implementation; a demo may never masquerade as live state |

### Phase 6 — virtual office (4)

| ID | Workstream | Class ตอนนี้ | Dependency / completion evidence |
| --- | --- | --- | --- |
| P6.1 | Phaser scene / isometric architecture | **D blocked admission/preparation completed** (local contract) → A | no selected canonical frontend source/provenance/revision/license, asset/derivative permission, build/base-path/network policy, dependency, scene/isometric/input architecture, evidence, or Owner decision; `/office` is contract-only and P6.2 remains blocked |
| P6.2 | Event-to-animation reducer, navigation/camera | **D blocked admission/preparation completed** (`76afafb`) → A | no selected persisted worker/task state, ordered input/linkage, safe visual projection, mapping, reduced-motion/static fallback, source/assets, evidence, or Owner decision; P4.1/P4.2/P4.3 cannot be office state |
| P6.3 | Worker inspector/project switch/real-state animation | D → A | P5/P6.2 and real persisted events; no fabricated worker activity, identity, task assignment, or animation |
| P6.4 | Accessibility fallback and performance/keyboard QA | C/D → A | P6.1–P6.3 implementation plus target-device test plan, source/assets, and separately authorized browser evidence |

## 5. Rolling priority and handoff rules

### Current local coding priority

1. **P5 admission promotion gate** — the local blocked admission contract is complete; do not add a campus aggregate, inspector, timeline, remote search/alert, roles/assignment, or approval panel until a separately authorized persisted authority/materialization, scope-RBAC/non-disclosure refusal, safe projection/privacy, query/freshness/empty contract, retained evidence, and scoped Owner/Admin decision exist. P4.2/P4.3 designs are never a source of live state.
2. **P4.2/P4.3 external gates** — session/credential and exact-origin selection, Owner approval, collected evidence, approved service, gateway/host/browser/target-hardware acceptance, load profile and any actual `/ws` implementation/test remain paused until separately authorized
3. **P5.3 promotion gate / later E2E** — the local blocked demo/E2E preparation is complete; do not create a demo, fixture, UI, browser runner, or workflow until an approved persisted event/approval model, one pilot, truthful label/refusal behavior, scoped RBAC/privacy, workflow/test-data/cleanup plan, retained evidence, and Owner/Admin decision exist. A demo cannot stand in for live state.
4. **P6.1 scene-architecture promotion gate** — the local blocked source/asset/scene preparation is complete; do not import/copy/patch a source, install a dependency, build a frontend, create a scene/layout/asset/UI/route, or run a browser until canonical source/provenance/revision/license, asset/derivative permission, build/base-path/network policy, approved P6.2 state input, truthful/accessibility/RBAC/privacy boundary, retained evidence, and Owner/Admin decision exist. The `/office` contract does not authorize a source or scene.
5. **P6.2 projection promotion gate** — the local blocked office-projection preparation is complete; do not create a reducer, mapping, Phaser scene, asset, marker, UI, route, browser run, or worker view until an approved persisted worker/task state model and ordered input, safe projection/RBAC/privacy/refusal, truthful stale/unreachable and reduced-motion/static behavior, canonical source/asset-license scope, retained performance/accessibility evidence, and Owner/Admin decision exist. P4.1/P4.2/P4.3 cannot supply office state.

P4–P6 must pause if they require source, host, browser, live agent or external integration not yet
separately authorized. While paused, continue with contracts, test fixtures, documentation and refusal-path tests
only.

### External-gate escalation order

1. Owner supplies canonical source/provenance/license evidence for G2.1
2. Owner approves a bounded Windows host-acceptance scope for G2.4/G2.5
3. Owner supplies approved VM100 access/scope for G3.1
4. Staging/Cloudflare work begins only after G2/G3 prerequisites pass
5. Production starts only after reviewed G4.1 authorization; G4.2–G4.5 are never inferred from staging success

## 6. Completion and re-planning rule

After each bounded commit, update this document and the phase/backlog documents with:

- completed workstream/sub-slice and exact commit
- tests actually run and results
- new blocker or external gate
- next unblocked C/D item
- whether the count of high-level workstreams changed

A workstream may be marked complete only when its stated completion evidence exists. Passing local unit tests
proves local contract behavior, not source license, host acceptance, browser routing, worker safety, Cloudflare,
VM100 readiness, production deployment or delivery authorization.
