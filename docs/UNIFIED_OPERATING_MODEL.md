# Unified Operating Model — Kanbo + Lamplark + No7 AI Officer Team

## เป้าหมาย

เป้าหมายคือให้ผู้ใช้เห็นและบริหาร **งานหนึ่งชุดเดียวตลอดวงจรชีวิต** — รับงานใหม่หรือ
งานเดิม, วิเคราะห์, แตกงาน, จัดแผนก, ขออนุมัติ, ทำงาน, ทดสอบ, QC และส่งมอบ — โดยไม่ต้อง
ย้ายข้อมูลหรือเดาสถานะระหว่างผลิตภัณฑ์

คำว่า “รวมเป็นระบบเดียว” ในเอกสารนี้หมายถึง **one operating plane**: งานทุกชิ้นมี identity,
สถานะ, approval, หลักฐาน และ audit trail ชุดเดียวกัน ไม่ได้หมายถึงการรวม source code,
ฐานข้อมูล หรือสิทธิ์ของทุกผลิตภัณฑ์เป็น process เดียว ซึ่งจะทำลาย tenant isolation, RBAC และ
ความสามารถในการ rollback

| องค์ประกอบ | หน้าที่ที่เป็นเจ้าของ | ไม่ใช่หน้าที่ |
| --- | --- | --- |
| **Kanbo** | Main Command Center สำหรับมนุษย์: navigation, project/task board, assignment และ approval | policy engine, worker runtime หรือหลักฐานการอนุมัติแทน No7 |
| **Lamplark** | AI Virtual Office ใต้ `/office`: presence, collaboration และภาพสถานะที่ derive จากข้อมูลจริง | source of truth, อนุมัติแทนมนุษย์ หรือรัน worker |
| **No7 AI Officer Team** | Core Engine: tenant/project scope, RBAC, policy, unified lifecycle, evidence, audit และ future isolated orchestration | bypass Kanbo approval, arbitrary shell, GitHub merge หรือ production deployment |

Kanbo และ Lamplark จึงไม่ใช่ “ระบบแยกที่ต่างคนต่างทำงาน” แต่เป็นผู้ใช้คนละมุมมองของ
work lifecycle เดียวที่ No7 ควบคุมตาม policy และหลักฐาน. Browser ingress ที่ตั้งใจใช้คือ gateway
เดียวต่อ environment (`/` → Kanbo, `/office` → Lamplark, `/api` → No7) โดย service ภายในยังแยก
loopback; ดู [`UNIFIED_GATEWAY_CONTRACT.md`](UNIFIED_GATEWAY_CONTRACT.md). Contract นี้ไม่ใช่หลักฐาน
ว่า gateway หรือสาม service ได้รันจริงแล้ว

## Work identity และข้อมูลที่ใช้ร่วมกัน

ทุกงานจะมี `work_item_id`, `tenant_id`, `project_id`, `correlation_id` และ snapshot digest
ที่ใช้ติดตามข้ามผลิตภัณฑ์ได้ โดยไม่ต้องคัดลอก raw source, secret, command หรือ file path
เข้า event/UI contract

Batch U1 เพิ่ม contract สองชุดใน `config/`:

1. `unified-work-intake.schema.json` — รับ metadata ของงานใหม่/งานเดิมแบบ read-only พร้อม
   opaque origin reference และ SHA-256 snapshot digest;
2. `unified-work-plan.schema.json` — แผนแตกงานข้ามแผนกแบบ `proposal_only` ที่มี dependency,
   risk, approval และ evidence gates ชัดเจน

Contract เหล่านี้เป็น planning boundary เท่านั้น ไม่ใช่ endpoint, queue, worker job, source
checkout, Kanbo mutation, GitHub operation หรือ deployment capability

## วงจรชีวิตงานเดียว

| ช่วง | State | ผู้รับผิดชอบหลัก | หลักฐาน/ด่านก่อนผ่าน |
| --- | --- | --- | --- |
| รับเข้า | `intake` | Product / Owner | source snapshot digest, project scope, risk class |
| วิเคราะห์ | `analysis` | AI planner + Product/Architecture | ข้อเสนอและ dependency ที่ตรวจได้ |
| วางแผน | `planned` | AI planner หรือ Human planner | packages เป็น `proposal_only` |
| รออนุมัติ | `awaiting_owner_approval` | Kanbo Owner/Admin | approval record ของ Owner/Admin |
| พร้อมมอบหมาย | `approved` → `assigned` | Owner/Admin + Department lead | plan ที่อนุมัติแล้ว |
| ทำงาน | `in_progress` | Engineering / approved isolated worker ในอนาคต | execution policy และ task scope ที่อนุมัติ |
| ส่งทดสอบ | `ready_for_test` → `testing` | QA | implementation evidence + test result |
| ส่ง QC | `ready_for_qc` → `qc` | QC/Reviewer | test evidence + review evidence |
| ส่งมอบ | `ready_for_delivery` → `delivered` | Delivery + Owner/Admin | QC evidence + delivery acceptance |
| ข้อยกเว้น | `blocked`, `failed`, `cancelled` | Human owner | blocked ต้องย้อน `analysis` ก่อนเดินต่อ |

การ transition ที่กำหนดใน `no7_api.unified_work` เป็น pure validation เท่านั้น ไม่มี code path
ที่เปลี่ยน state จริงใน Batch U1

## การแบ่งแผนก

แผนหนึ่งสามารถแบ่งเป็น dependency graph ได้สูงสุด 32 work packages ใน contract รุ่นแรก:

| แผนก | งานที่วางแผนได้ | Gate หลัก |
| --- | --- | --- |
| Product | intake, analysis, acceptance framing | Owner approval |
| Architecture | design, dependency/risk review | Owner + Security review เมื่อเสี่ยง |
| Engineering | implementation proposal | approved scope, implementation evidence |
| Security | security review | security evidence / explicit owner decision |
| QA | test design, test execution | test evidence |
| QC | independent quality control | QC sign-off |
| Release | release preparation | release review; ไม่ deploy อัตโนมัติ |
| Delivery | handoff / customer acceptance | delivery acceptance ของ Owner/Admin |

การแบ่งงานเป็นความสามารถของ planner แต่ไม่ใช่สิทธิ์ให้ planner สั่งเครื่องมือหรือ assign
คน/worker จริงโดยลำพัง

## ระดับ autonomy ที่อนุญาต

| ระดับ | สิ่งที่ AI ทำได้ | สิ่งที่ยังห้าม |
| --- | --- | --- |
| A — discover/plan | อ่าน metadata ที่ได้รับอนุญาต, วิเคราะห์, แตกงาน, สร้าง dependency graph, เสนอ department/gate/test/QC plan | self-approval, Kanbo mutation, source write, command execution |
| B — approved task creation | อนาคต: สร้าง/ปรับ Kanbo task ผ่าน signed adapter หลัง Owner/Admin อนุมัติ | เลือก destination project เอง, mutate โดยไม่มี approval |
| C — isolated execution | อนาคต: run immutable approved batch ใน worktree/container sandbox ที่มี allow-list | arbitrary shell, host-drive mount, secret access, autonomous merge/deploy |
| D — release/delivery | อนาคต: สร้าง release evidence และ handoff proposal | GitHub merge, production deployment หรือ delivery acceptance โดย AI |

ใน Batch U1 มีเพียงระดับ A ในรูปของ **contract validation**; ไม่มี model/worker/runtime ถูกเปิด
และไม่มี action ภายนอกเกิดขึ้น

## การรับงานใหม่และงานเก่า

1. **งานใหม่:** Kanbo หรือ Lamplark ส่งเฉพาะ metadata ที่ผ่าน policy เข้า intake; Owner/Admin
   เลือก project ปลายทางทุกครั้ง
2. **งานเก่า:** future read-only adapter จะสร้าง inventory + digest ก่อนวิเคราะห์ ไม่ import source,
   credential, file path หรือ task body แบบไม่จำกัดเข้าระบบ
3. **การวิเคราะห์:** planner สร้าง `proposal_only` plan พร้อม risk/gates; plan ไม่สามารถกลายเป็น
   `approved` หากไม่มี approval record ของ human Owner/Admin
4. **การทำ/ทดสอบ/QC:** จะเพิ่มเฉพาะหลัง canonical source, licensed provenance, isolated runtime และ
   acceptance tests พร้อมแล้ว
5. **ส่งมอบ:** ต้องมี evidence จาก QA/QC และ Owner/Admin acceptance; No7 เก็บ audit/evidence,
   Kanbo แสดง task/approval, Lamplark แสดง derived status

## Batch U1 — Unified Planning Foundation

Batch นี้เป็นชุดงาน 5 งานที่เริ่มใน checkout ปัจจุบัน:

1. กำหนด operating model ร่วมและ ownership boundary ของสามผลิตภัณฑ์
2. เพิ่ม intake contract สำหรับงานใหม่/legacy work แบบ metadata-only
3. เพิ่ม proposal-only plan contract สำหรับแบ่งแผนก, dependency และ quality gates
4. เพิ่ม fail-closed lifecycle/approval validator ที่ AI อนุมัติหรือส่งมอบเองไม่ได้
5. เพิ่ม regression tests และเอกสารสถานะที่บอกชัดว่าไม่มี worker/execution/UI integration

**ผลลัพธ์ของ Batch U1:** code สามารถ validate รูปแบบแผนและ gate อย่าง deterministic ใน local test
ได้ แต่ยังไม่รับงานจริงจาก Kanbo/Lamplark. Batch U7 ภายหลังเพิ่ม persistence/API เฉพาะ metadata
ที่ผ่าน validator สำหรับ intake/plan/evidence/QC เท่านั้น; ไม่ได้เปลี่ยน U1 ให้รับงานหรือ execute จริง

## Batch U2 — Read-only Reconciliation Foundation

Batch U2 เพิ่มชั้นเตรียมรับงานเก่าโดยไม่ให้ source system สร้างหรือเปลี่ยนงานใน No7:

1. `unified-work-inventory` contract รับเฉพาะ bounded metadata, source provenance reference และ
   SHA-256 snapshot; ไม่มี task body, source path, command, credential หรือ URL
2. `unified-work-reconciliation-report` contract รายงาน new/changed/missing/stale work เท่านั้น
3. `unified_reconciliation.py` เปรียบเทียบ snapshot แบบ deterministic, project-scoped และไม่มี
   I/O, database write, queue หรือ mutation
4. regression tests ป้องกัน duplicate origin, tampered digest, stale source, cross-project snapshot,
   raw-field bypass และ report status/count ที่ไม่ตรงข้อเท็จจริง
5. backlog/phase plan บันทึกผลตามจริง: นี่คือ local contract foundation ไม่ใช่ Kanbo/Lamplark adapter

ก่อนมี inventory จริง ต้องมี canonical source provenance/licensing และ Owner/Admin-approved
`provenance_ref` เสมอ. Contract ไม่ทำให้ candidate folder, browser session หรือ event ใดมีสิทธิ์
ถูก import โดยอัตโนมัติ

## Batch U3 — Approval-Gated Kanbo Command Proposal

Batch U3 เพิ่ม contract สำหรับ **เสนอ** การสร้าง Kanbo task หนึ่งรายการจาก work package ที่อยู่ใน
approved plan โดยไม่เปิด outbound adapter:

1. proposal ต้องผูก `work_item_id`, `plan_id`, `work_package_id`, plan snapshot digest และ UUID
   idempotency key
2. Kanbo destination มี `workspace_ref`/`project_ref` ที่ Owner/Admin เลือกด้วยตนเองทุก proposal
3. AI หรือ human proposer ส่งได้เพียง opaque brief/acceptance references; ห้ามส่ง title/body,
   command, source path, URL หรือ credential ผ่าน contract
4. Owner/Admin approval ต้องเกิดหลัง proposal และหลัง destination selection; canonical digest ผูกทุก
   reference, destination และ approval record เข้าด้วยกัน
5. `adapter_state` เป็น `disabled` แบบ const และ module ไม่มี Kanbo client/endpoint/webhook/queue

นี่ไม่เปลี่ยน Phase A: signed Kanbo → No7 projection receiver ยังคง read-only และไม่มี No7 → Kanbo
mutation transport. Batch U7 เก็บเฉพาะ plan/approval metadata ใน local registry ได้ แต่ **ไม่รับหรือเก็บ
U3 Kanbo command proposal**, ไม่มี signed adapter, replay หรือ Kanbo transport; ทั้งหมดนั้นยังต้อง review
ภายหลังพร้อม canonical source และ Owner/Admin evidence

## Batch U4 — QA/QC Evidence and Handoff Gate

Batch U4 สร้าง local contract chain สำหรับส่งงานเข้า QA, QC และเตรียม handoff โดยไม่ส่งมอบจริง:

1. `unified-work-evidence` เก็บเฉพาะ artifact reference/digest ที่ redaction verified แล้ว; evidence
   แต่ละชนิดผูกกับแผนก Engineering, QA หรือ Security โดยตรง
2. `unified-work-qc-decision` ผูก evidence IDs และ bundle digest เข้ากับ QC reviewer ที่เป็น human
   role `reviewer`/`owner`/`admin`
3. QC gate บังคับ implementation evidence + QA test evidence, scope เดียวกัน, bundle integrity,
   reviewer independence และเวลาตรวจหลัง evidence
4. QC จะ `passed` ได้เมื่อ evidence ที่อ้างทั้งหมดเป็น `passed`; `rework_required`/`blocked` อ้างว่า
   ready for delivery ไม่ได้
5. QC pass ส่งกลับได้เพียง `handoff_state=ready_for_delivery` กับ
   `delivery_dispatch_state=disabled`; ไม่มี client ส่งมอบ, release, merge หรือ deploy

สิ่งที่ยังไม่มีคือ artifact store, artifact/source reader, actual test runner, Kanbo/Lamplark work
import, Owner delivery acceptance และ external delivery transport. Batch U7 เก็บได้เพียง redacted
metadata/evidence references และ QC decision ที่ผ่าน validator ไม่ได้เก็บหรืออ่านข้อความ artifact และจึงไม่มี
การอ้างว่า test/QC ของงานจริงเกิดขึ้นจาก batch นี้

## Batch U5-R — Isolated Execution Readiness (Blocked-Only)

Batch U5-R เป็นการเตรียม contract เพื่อไม่ให้ isolated worker ถูกเปิดโดยเผลอ:

1. readiness record ผูก immutable batch, canonical source digest, approved-plan digest และ
   Owner/Admin batch-approval reference
2. isolation provider ถูกตรึงเป็น `docker_desktop_wsl2`; ไม่มี path, command, mount, credential หรือ
   environment value ใน contract
3. network, shell และ secrets policy ถูกตรึงให้ deny-by-default; source mount จำกัดเชิงนโยบายไว้ที่
   approved worktree only
4. concurrency ถูกตรึงที่ worker เดียว, retry เป็นศูนย์ และ tool เป็น opaque approved references เท่านั้น
5. `execution_state=blocked_pending_host_acceptance` กับ `host_acceptance_state=unverified` เป็น const;
   validator ไม่มีทางตอบว่า ready หรือ start process ได้

Batch นี้ **ไม่ใช่ U5 pilot** และไม่พิสูจน์ Docker Desktop, WSL2, image, host attestation หรือ source
isolation บนเครื่องจริง. Sandbox ปัจจุบันไม่มี runtime เหล่านั้น จึงไม่มี command/process/container ถูกเริ่ม

## Batch U6-R — Delivery Readiness (Blocked-Only)

Batch U6-R สร้าง contract ปลายทางของ lifecycle โดยยังไม่ส่งงานออกจริง:

1. ผูก QC-passed handoff (`qc_decision` + evidence bundle digest) เข้ากับ work package เดียว
2. ต้องมี Owner/Admin delivery authorization reference แต่ไม่ถือว่าเป็น customer acceptance หรือ
   สิทธิ์ publish
3. ผูก release candidate digest และ rollback reference เพื่อให้ตรวจความครบของ handoff ภายหลัง
4. `publication_state=not_started`, `external_dispatch_state=disabled` และ
   `delivery_state=blocked_pending_external_delivery` เป็น const
5. validator ไม่มี GitHub client, release publisher, deployment, notification หรือ external handoff

ดังนั้น U6-R ยืนยันได้เฉพาะ **รูปแบบ readiness** ไม่ยืนยันว่า QC จริง, release artifact, rollback,
owner acceptance, PR, production deployment หรือ customer delivery เกิดขึ้นแล้ว

## Batch U7 — Local Unified Work Registry (Metadata-Only)

Batch U7 เพิ่ม persistence/API ภายใน No7 ให้กับ chain ที่ปลอดภัยแคบ ๆ โดยไม่เปิด execution:

1. ตาราง `unified_work_records` เก็บ document ที่ผ่าน validator แล้วได้เฉพาะ `intake`, `plan`,
   `evidence` และ `qc_decision`; บันทึก tenant/project scope, immutable record key, SHA-256 ของ
   document, ผู้บันทึก และเวลา
2. ก่อนเขียน API ตรวจ JSON Schema + semantic validator เดิม, scope ตรงกับ project URL, ขนาด metadata
   และ credential-shaped values; ไม่เก็บ source, artifact body, path, command, URL, secret หรือ token
3. plan ต้องอ้าง intake ที่บันทึกแล้วและ snapshot/risk ตรงกัน; approved/rejected plan ต้องให้ current
   caller เป็น Owner/Admin คนเดียวกับ approval record จริง
4. evidence ต้องอ้าง approved plan/work package ที่บันทึกแล้ว; human producer ต้องเป็น caller เอง;
   QC ต้องเป็น reviewer จริง, อ้าง evidence ที่บันทึกครบ และผ่าน integrity/independence gate เดิม
5. record เป็น immutable: retry document digest เดิมตอบ `duplicate`, เนื้อหาเดิมที่ต่างกันตอบ conflict,
   ไม่มี PATCH/DELETE. การเปลี่ยน plan ใช้ plan ID/version ใหม่พร้อม approval ใหม่ และทุก write มี
   `unified_work.recorded` audit; plan ที่มี approval เพิ่ม `unified_work.approval_recorded`

การอ่านถูก paginate และอยู่ใต้ No7 project RBAC (viewer อ่านได้; writer ต้องไม่ใช่ viewer; tenant
Owner/Admin มี inherited access). Registry นี้ยัง **ไม่รับ** U3 Kanbo command proposal หรือ U5/U6 readiness
record, และไม่มี worker, queue, shell, Docker/WSL, source/artifact access, Kanbo mutation, GitHub,
release, deploy, notification หรือ external delivery capability

## Batch U8 — U5 Host-Acceptance Preparation (Blocked-Only)

Batch U8 ลดความคลุมเครือของ U5 โดยสร้าง preparation contract และ checklist สำหรับให้มนุษย์เก็บ
หลักฐานภายหลัง แต่ไม่ได้เก็บหรือยอมรับหลักฐานจริง:

1. `isolated-execution-acceptance-preparation` ผูก `uiap_*` plan กับ U5 `uir_*` readiness digest,
   tenant/project/work package และ state ที่ยัง blocked/unverified
2. owner pilot gate ถูกตรึงเป็น `not_recorded`; ระบุเพียงว่า human Owner หรือ Admin หนึ่งคนเป็นผู้มีสิทธิ์
   ลงนาม approval ของ immutable batch แยกต่างหาก
3. canonical-source plan ผูก source digest กับ provenance/license/approved-worktree opaque slots เท่านั้น;
   หลักฐานยัง `not_collected` และ license/worktree decision ยัง `not_recorded`
4. host evidence plan มีช่องคงที่สำหรับ Windows host inventory, Docker Desktop, WSL2, virtualization และ
   isolation-control test design; ทุกช่องยัง `not_collected`
5. policy verification คง network/shell deny-by-default, secret deny, approved-worktree policy และ
   `not_run`; execution constraints คง worker/source mount/external dispatch เป็น disabled
6. canonical digest และ regression tests ป้องกันการสลับ readiness/source/slot/policy หรือแอบกล่าวว่า
   approval/evidence ผ่านแล้ว

เอกสารปฏิบัติการอยู่ที่ `ISOLATED_EXECUTION_HOST_ACCEPTANCE.md`. U8 ไม่มี Docker/WSL invocation,
container, worker, shell, source mount, network, GitHub, release, deployment, notification หรือ delivery
capability และไม่ใช่ U5 pilot หรือ host acceptance result

## Batch U9 — Unified Gateway Host-Acceptance Preparation (Blocked-Only)

Batch U9 ทำให้ one-browser-entry gateway มี acceptance-preparation boundary ที่ตรวจได้โดยไม่ start
service หรือเปิด network:

1. `unified-gateway-acceptance-preparation` ผูก environment เดียวกับ reviewed runtime/route/release
   digests และ fixed `one_gateway_three_service_routes_v1` contract
2. owner gate ถูกตรึงเป็น `not_recorded`; scope คือ reviewed release เดียวใน environment เดียวเท่านั้น
3. source plan มี Kanbo/Lamplark provenance/license/production-build slots ตาม canonical order พร้อม
   root-only/office-only base-path policy; ทุกหลักฐานยัง `not_collected`
4. host plan มี Windows gateway host, Caddy provenance/configuration design, local CA/browser design และ
   loopback-route/external-boundary design slots; ทุก slot ยัง `not_collected`
5. route/policy/constraints ตรึง `/`, `/office`, `/api`, WebSocket disabled, loopback-only services,
   external access disabled และ gateway/service/tunnel/source-import/dispatch disabled

เอกสารปฏิบัติการอยู่ที่ `UNIFIED_GATEWAY_ACCEPTANCE.md`. U9 ไม่มี Caddy/Kanbo/Lamplark/No7/cloudflared
invocation, source import/build, certificate trust, browser test, listener, tunnel, external access, release,
deployment หรือ delivery capability และไม่ใช่ gateway host acceptance result

## Batch U10 — Runtime/Route Binding Verification (Read-Only, Blocked-Only)

Batch U10 เพิ่ม local static consistency check โดยไม่เปลี่ยน U9 state หรือ acceptance boundary:

1. `gateway-acceptance-binding` คำนวณ canonical SHA-256 ของ sanitized validated runtime profile และ fixed
   `/`, `/office`, `/api` route manifest; profile ที่เปิด external access ถูกปฏิเสธ
2. `verify_gateway_acceptance_preparation.py` รับเฉพาะ bounded regular JSON file ที่ไม่ใช่ symlink, ตรวจ
   U9 schema/semantic/canonical digest แล้วเทียบ binding กับ environment ที่เลือก
3. เมื่อทุกอย่างตรงกัน ผลยังคงเป็น `blocked_pending_owner_and_host_evidence` และ
   `host_acceptance=not_granted` เท่านั้น—not a release, source, evidence, host or runtime attestation

U10 ไม่เริ่มหรือ inspect Caddy/Kanbo/Lamplark/No7/cloudflared, browser, certificate, source/release/evidence
artifact, listener, tunnel, deployment หรือ external access. Digest match ยืนยันเพียง static local
runtime/route consistency; Owner/Admin และ host-specific gate ใน U9 ยังคงต้องผ่านก่อนทำงานจริง

## Batch U11 — Proposal-Only Unified Work Topology (Read-Only)

Batch U11 เพิ่ม projection ที่ใช้ review dependency graph ของ Unified Work plan โดยไม่เปลี่ยน planning
boundary ของ U1:

1. `no7_api.unified_work_topology.unified_work_plan_topology` รับเฉพาะ plan ที่ผ่าน full JSON Schema และ
   semantic contract แล้ว และคำนวณ canonical SHA-256 ของ metadata plan
2. dependency graph ถูกฉายเป็น topological layers ที่ stable โดยเรียง package ID ภายในแต่ละ layer จึงใช้
   review ลำดับก่อนหลังได้โดยไม่สร้าง task/queue จริง
3. report เปิดเผยเพียง plan/package ID, digest, status, risk และ derived layer; ไม่ echo opaque
   input/output/evidence/approval references หรือ source/artifact details
4. ทุก report ถูกตรึงเป็น `proposal_only_not_scheduled`, `queue_state=not_created`,
   `worker_assignment_state=not_created`, `execution_state=disabled` และ
   `source_access_state=not_granted`

U11 ไม่มี database write, API endpoint, queue, worker assignment, lifecycle mutation, source/artifact reader,
shell, Kanbo/Lamplark mutation, GitHub action, release, deployment หรือ delivery capability. แม้ plan มี
human approval แล้ว topology report ก็ยังไม่ใช่ authorization ให้ assign หรือ execute งาน

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_topology.py
```

## Batch U12 — Declared Agent Capability Registry (Deny-by-Default)

Batch U12 ทำให้ agent declarations ใน `team.example.yaml` มี projection ที่ตรวจได้โดยไม่เปิด agent
runtime:

1. `no7_api.agent_capability_registry.declared_agent_capability_registry` รับเฉพาะ agent ID/role ที่ bounded
   และ exact `id`/`role`/`permissions` fields; duplicate, unknown capability, command field หรือ delegate
   นอก orchestrator ถูกปฏิเสธ
2. permissions ที่รับได้เป็นเพียง declaration สำหรับ review (`read`, `plan`, `delegate`, `patch`,
   `propose_migration`, `run_tests`, `propose_deployment`) และทุก agent ต้องมี `read`
3. registry output เรียง agent ID แบบ deterministic และไม่ echo config environment/model setting หรือ
   command/source/evidence data
4. แม้ declaration มี `patch`, `run_tests` หรือ proposal capability อยู่ ทุก agent ยังคง
   `assignment_state=not_created`, `execution_state=disabled`, `shell_state=disabled`,
   `source_access_state=not_granted` และ `external_action_state=disabled`; scheduler/queue/worker runtime
   ทั้งหมดก็ยังไม่ถูกสร้างหรือ disabled

U12 ไม่มี agent process, queue, worker, database/API write, source checkout, shell/test invocation, network,
Kanbo/Lamplark/GitHub mutation, release, deployment หรือ delivery capability. Declaration ไม่ใช่ grant ของ
source access หรือ execution authorization

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_agent_capability_registry.py
```

## Batch U13 — Static Schedule, Capacity and Budget Preview (Not Enqueued)

Batch U13 เพิ่ม arithmetic review preview จาก proposal-only plan, topology และ inactive agent registry โดยไม่
สร้าง scheduler runtime:

1. `no7_api.unified_work_schedule_preview.proposal_only_schedule_preview` รับเฉพาะ plan ที่ผ่าน U11 และ
   team policy/agent registry ที่ผ่าน U12 แล้ว
2. ค่า policy ถูก bound เป็น parallelism ไม่เกิน 32, timeout 60–3600 วินาที, retry ไม่เกิน 3 และ
   `max_cost_usd_per_task` ต้องเป็น finite non-negative value ไม่เกิน 10,000 USD สำหรับป้องกัน metadata ที่
   ผิดปกติ—not a spending policy or approval
3. output ให้เพียง dependency layer, declared-agent count, upper bound ของ planning parallelism,
   timeout/retry envelope และ arithmetic cost ceiling จาก `cost per task × package count`; ไม่มี agent
   selection หรือ package assignment
4. ทุก state ยังเป็น `proposal_only_not_enqueued`, `quota_reservation_state=not_reserved`,
   `budget_allocation_state=not_allocated`, queue/assignment `not_created` และ worker/execution/source/
   external dispatch `disabled`/`not_granted`

U13 ไม่มี queue persistence, task-state persistence, budget reservation, model invocation, agent assignment,
worker process, source access, shell/test invocation, network, mutation, release, deployment หรือ delivery
capability. แม้ plan approved แล้ว preview ก็ไม่ใช่ authorization ให้ enqueue, spend หรือ execute งาน

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_schedule_preview.py
```

## Batch U14 — Persisted Runtime-Task Controls (Not Enqueued)

Batch U14 เพิ่ม storage/API boundary สำหรับ control record ที่ immutable ของ package เดียวใน plan ที่
บันทึกและ `approved` แล้ว โดยยังไม่สร้าง orchestration runtime:

1. `unified-work-runtime-task.schema.json` รับ only bounded tenant/project/work-item/plan/package identity
   และ exact plan digest; ไม่มี agent ID, command, source path, task payload, credential, queue name หรือ
   external target
2. `unified_work_runtime_tasks` ผูกหนึ่ง record ต่อ `(tenant, project, plan, package)` และ one public
   runtime-task ID; retry document digest เดิมตอบ `duplicate`, ความต่างใด ๆ ตอบ conflict และไม่มี
   PATCH/DELETE endpoint
3. `POST /api/v1/projects/{project_id}/unified-work/runtime-tasks` ต้องเป็น project Owner หรือ inherited
   tenant Admin/Super Admin, scope ต้องตรง, plan ต้องอยู่ใน U7 registry, `approved`, digest/work-item/package
   ต้อง match; viewer/developer ไม่สามารถลงทะเบียน control record ได้
4. ทุก state ถูก DB/schema/semantic validator ตรึงเป็น `registered_not_enqueued`, `not_admitted`,
   queue/assignment `not_created`, quota/budget `not_reserved`/`not_allocated`, worker/execution/external
   dispatch `disabled` และ source `not_granted`; ทุก write มี `unified_work.runtime_task_registered` audit

U14 เป็น state persistence สำหรับ future control plane เท่านั้น—not a queue/scheduler/worker. ไม่มี queue
backend, admission, assignment, heartbeat, cancellation, retry, timeout, dead letter, source checkout, model call,
shell/test invocation, Kanbo/Lamplark/GitHub mutation, release, deployment หรือ delivery capability. Owner/Admin
ที่ลงทะเบียน record ไม่ถือว่าอนุมัติให้ execute งาน

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_runtime_tasks.py
```

## Batch U15 — Review-Only Task-Control Transition Model

Batch U15 กำหนด deterministic transition/refusal model บน U14 document โดยไม่แก้ U14 record หรือสร้าง
runtime ใด:

1. `no7_api.unified_work_task_control.review_only_task_control_transition` รับเฉพาะ U14 document ที่
   schema/semantic validator ยืนยันว่า non-enqueued อยู่แล้ว พร้อม `modeled_state`, event, attempt number
   และ retry limit ที่ bound 0–3
2. future-model transitions ครอบคลุม queue admission, worker assignment, start attempt, heartbeat, timeout,
   retry pending/requeue, cancel และ dead letter; state/event/attempt ที่ไม่เป็นลำดับถูกปฏิเสธแบบ deterministic
3. timeout ที่ยังมี retry capacity จึง model ได้เพียง `timed_out → retry_pending → queued`; dead letter
   model ได้เมื่อ retry limit exhausted เท่านั้น และ `max_attempts = retry_limit + 1`
4. แม้ transition structurally valid report ยังคง `review_only_transition_not_applied`,
   `transition_application_state=refused_runtime_not_authorized` และ U14 persistence `unchanged`; queue,
   assignment, worker, execution, source, quota, budget และ external dispatch ยังคง
   not-created/disabled/not-granted/not-reserved/not-allocated

U15 ไม่มี endpoint, database write, queue backend, scheduler, worker, heartbeat clock, assignment, cancellation
mutation, retry scheduling, timeout process, dead-letter store, source/model/shell/test/network invocation,
Kanbo/Lamplark/GitHub mutation, release, deployment หรือ delivery capability. `would_target_state` เป็น only
static future-runtime model—not task state ที่ถูก apply หรือ authorization ใด

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_task_control.py
```

## Batch U16 — RBAC-Scoped Read-Only Planner/Reviewer Metadata Adapter

Batch U16 เป็น adapter แรกที่รับเฉพาะ metadata ที่ No7 อนุญาตให้ caller อ่านแล้ว—not an AI/model
planner or a reviewer that can decide anything:

1. มีเพียง `GET /api/v1/projects/{project_id}/unified-work/planner-reviews/{plan_id}`; ไม่มี request body,
   POST/PATCH/DELETE หรือ persistence route. ก่อนอ่าน server ใช้ project RBAC ก่อนและ inherited tenant
   Owner/Admin/Super Admin เฉพาะเมื่อไม่มี direct membership
2. endpoint อ่านเฉพาะ immutable U7 `plan` record ใน tenant/project เดียวกัน แล้ว revalidate U1 plan
   contract/topology และเทียบ canonical digest กับ stored document digest; missing plan, malformed stored plan
   หรือ digest mismatch ถูกปฏิเสธ
3. report เปิดเผยเฉพาะ bounded plan/work-item IDs, status/risk, declared gates, sorted dependency layers และ
   package ID/department/action/dependency-count/gates. ไม่ echo `input_refs`, `output_refs`, approval ref,
   approver identity, source/artifact/path/command/URL/credential หรือ caller-supplied text
4. report เป็น deterministic structural metadata check เท่านั้น: `planner_proposal_state=not_generated`,
   `review_decision_state=not_generated`, plan persistence `unchanged` และ lifecycle transition `not_applied`
5. ทุก runtime state ยังคง `not_authorized`/`not_admitted`/`not_created`/`disabled`/`not_granted`; model,
   shell และ test invocation ถูกตรึง `disabled` และ read path ไม่เขียน audit row หรือ state ใด

U16 ไม่มี model client, source/artifact reader, shell/test runner, queue, scheduler, worker, runtime or lifecycle
mutation, Kanbo/Lamplark/GitHub client, release, deployment, delivery หรือ external dispatch. Digest match และ
local test ผ่านยืนยันเพียง metadata/RBAC boundary—not source authorization, model authorization, human review,
execution authorization หรือ host acceptance.

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_planner_reviewer.py \
  apps/api/tests/test_unified_work_planner_reviews.py
```

## Batch U17 — Time-Bounded Human Risky-Action Approval Metadata

Batch U17 เพิ่ม local approval registry ที่ผูกกับ U14 control record เพื่อเก็บ request/decision metadata
ที่ตรวจสอบได้ก่อน future adapter ใด ๆ—not an execution path:

1. `POST /api/v1/projects/{project_id}/unified-work/risky-action-approvals` รับเฉพาะ request ที่มี
   bounded request key, opaque reason reference, U14 `runtime_task_id` ที่อยู่ใน project เดียวกัน และ
   future-action label จาก exact allow-list: `queue_admission`, `worker_assignment`, `worker_start`,
   `worker_retry`, `source_access`, `shell_test_execution`, `external_dispatch`
2. server snapshot work-item/plan/digest/package จาก U14 record, จำกัด expiry เป็น 5–60 นาที และ hash
   request payload เพื่อให้ retry เดิมตอบ `duplicate`; request key เดิมที่ payload ต่างกันตอบ conflict
3. project Owner/Developer/Reviewer หรือ inherited tenant Owner/Admin/Super Admin สร้าง request ได้; decision
   ต้องมาจาก Owner/Admin/Super Admin ที่ไม่ใช่ requester และตัดสินได้ครั้งเดียวเป็น `approved` หรือ
   `rejected`. ทั้ง request และ decision เขียน scoped audit event
4. pending request ที่เลย `expires_at` แสดง `expired` แบบ derived ตอน read/decision และปฏิเสธ decision;
   ไม่มี clock worker, scheduler หรือ write side effect จากการอ่าน expiry
5. แม้ decision เป็น `approved` API ยังคง `runtime_authorization_state=not_authorized`, U14 persistence
   `unchanged`, `registered_not_enqueued`/`not_admitted`, queue/assignment `not_created`, worker/execution/
   external dispatch `disabled`, source `not_granted` และ quota/budget `not_reserved`/`not_allocated`

U17 ไม่มี endpoint ที่ enqueue, assign, start, retry, access source, invoke model/shell/test, reserve quota or
budget, mutate U14 task, call Kanbo/Lamplark/GitHub, release, deploy หรือ dispatch externally. Action labels,
request, decision และ `approved` คือ metadata for a separately authorized future adapter only; adapter ยังไม่มี
ใน build นี้ และไม่มี PATCH/DELETE/execute route

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_risky_action_approvals.py
```

## P4.1 — Local Durable Control-Event Persistence

P4.1 เพิ่ม ledger ของ metadata event ที่อยู่ **หลัง** U14 identity แต่ยังไม่ใช่ worker/event runtime:

1. `POST /api/v1/projects/{project_id}/control-events` รับ envelope ใต้ key `event` ที่เป็น `control.*`
   finite allow-list เท่านั้น (`run.opened`, review/approval metadata, `run.closed`) และต้อง bind กับ U14
   `runtime_task_id` ใน project เดียวกัน. ไม่มี agent ID, worker state, source/artifact/log ref, command,
   credential, test result, URL หรือ dispatch instruction
2. UUID `event_id` และ canonical SHA-256 ทำให้ retry ที่ identical เป็น `duplicate`; ID เดิมที่ envelope/scope
   ต่างกันเป็น conflict. run `ucr_…` เริ่ม event open ที่ sequence 0 และทุก event ใหม่ต้องต่อจาก cursor exactly
   one step; stale/gap/retarget/closed stream ถูกปฏิเสธ
3. transaction เดียวบันทึก immutable event, per-run cursor, one current bounded snapshot และ redacted audit row;
   no successful/refused path ทิ้ง half row. snapshot มีแต่ metadata/checkpoint digest และ fixed
   `not_authorized`/not-enqueued/not-created/disabled/not-granted states—not a state transition
4. `GET .../snapshot` และ `GET .../replay?after_sequence=…&limit=…` เป็น HTTP read ที่ project-RBAC-scoped,
   bounded และเรียง sequence ขึ้น. cursor ที่ตอบกลับเป็น positional metadata ไม่ใช่ bearer capability; ไม่มี
   actor identity ใน history response
5. direct Owner หรือ inherited tenant Owner/Admin/Super Admin เขียนได้; direct active project members อ่าน safe
   metadata ได้, outsider ถูก conceal เป็น `project_not_found`. ไม่มี PATCH/DELETE/retention job

P4.1 แยกจาก `event-schema.json` worker-event-v1 และ Phase A Kanbo signed envelope โดยเจตนา. P4.2 มีเพียง
blocked-only schema/validator ที่บันทึก requirement ของ future `/ws` ให้ bind P4.1 cursor/RBAC/privacy,
แต่ยังไม่เลือก credential/session/origin และยังไม่ register route หรือรับ connection. P4.3 มีเพียง blocked-only
schema/validator ที่ตรึง matrix ของ snapshot/cursor/resume/gap/duplicate/order/privacy/isolation/reconnect/
backpressure/host-load requirement โดยทุก scenario/evidence/measurement ยังไม่ run/collect. ดังนั้นยังไม่มี
WebSocket, queue, scheduler, worker, source/model/shell/test invocation, external dispatch, Kanbo mutation, host
action หรือ deployment. รายละเอียด contract/retention/privacy/replay อยู่ที่
[`P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md`](P4_LOCAL_CONTROL_EVENT_PERSISTENCE.md),
[`P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md`](P4_LOCAL_CONTROL_STREAM_TRANSPORT_DESIGN.md) และ
[`P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md`](P4_LOCAL_CONTROL_STREAM_VERIFICATION_DESIGN.md).

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_local_control_event_contract.py \
  apps/api/tests/test_local_control_events.py \
  apps/api/tests/test_local_control_events_migration_sqlite.py
```

## P5.1/P5.2 — Persisted Checkpoint Dashboard Read Model

P5.1 เปิดเพียง read model ที่เล็กที่สุดบนข้อมูล P4.1 ที่ persist แล้ว; P5.2 เพิ่มได้เฉพาะ fixture รอบ
read model เดิมนั้น:

1. `GET /api/v1/projects/{project_id}/control-events/board` อ่าน `local_control_run_snapshots` ของ project
   เดียวภายใต้ RBAC เดิม และคืน page bounded (default 25, `limit` 1–200, `offset >= 0`) เรียง checkpoint
   `updated_at` ล่าสุดก่อน พร้อม total ที่ scope เดียวกัน
2. response ตรึง `board_state=persisted_local_control_metadata_only`, `transport_state=http_read_only`,
   `websocket_state=not_available` และ `live_progress_state=not_available`. `open`/`closed` เป็น marker ของ
   local control ledger เท่านั้น—not worker liveness, queue/assignment/execution outcome หรือ approval result
3. direct Project member อ่าน safe checkpoint ได้; tenant Owner/Admin/Super Admin inherit ได้; non-member
   ได้ `404 project_not_found` โดยไม่เปิดเผย project. Route ไม่มี mutation, audit write, subscription,
   replay raw event, join opaque U14 document หรือ cross-project aggregate
4. dashboard จะส่ง GET หลัง operator กดเลือก project ที่ token มองเห็นเท่านั้น; P5.2 เดินก่อนหน้า/ถัดไป
   ทีละ 25 ผ่าน `offset` ที่ browser สร้างเอง โดยหยุด next จาก total ของ response ปัจจุบัน. ทุก click ยังเป็น
   bounded HTTP observation ใหม่ ไม่ใช่ cursor หรือ live-consistency promise; ไม่ poll
5. search และ `open`/`closed` selector ของ P5.2 ทำงานเฉพาะ safe snapshot ที่ parser ยอมรับแล้วใน **หน้า
   ปัจจุบัน** ไม่ส่ง filter/search query, ไม่อ่านหน้าเพิ่ม, ไม่สร้าง lifecycle/state category. แผงมี
   Thai/English label, semantic filter/table/focus fixture และ mobile table viewport แต่ยังไม่ใช่ full dashboard
   localization หรือ browser/accessibility acceptance evidence

P5.1/P5.2 ยังไม่ใช่ campus board, worker inspector, activity/log timeline, remote search/filter, alert,
demo mode หรือ E2E workflow. P4.2/P4.3 `/ws` design/evidence ไม่ได้ถูกอ่านหรือแปลเป็นสถานะในหน้า และยังไม่มี
credential/session/origin selection, browser/gateway/host acceptance, worker, queue, source/model/shell/test
access หรือ external dispatch.

`dashboard_read_model_admission` เพิ่มเพียง D design gate ที่ valid ได้แค่
`blocked_pending_authoritative_source_rbac_privacy_and_owner_evidence`. มันตรึง six future surfaces
(campus/tenant aggregate, task/worker inspector, activity/log timeline, remote search/alerts,
roles/assignment, approval console) ให้ source/RBAC/safe projection/refusal/query/freshness ยัง
`not_selected`, implementation ยัง `not_implemented`, evidence/Owner approval ยัง
`not_collected`/`not_recorded`. ไม่มี route, migration/materialization, UI, poller/subscription, WebSocket/live
state, worker/runtime, source/model/shell/test access หรือ external dispatch; P4.2/P4.3 ยังคง
non-authoritative สำหรับ dashboard.

P5.3 `dashboard_demo_e2e_admission` เพิ่มเพียง D preparation gate ที่ valid ได้แค่
`blocked_pending_authoritative_event_approval_model_pilot_and_owner_evidence`. Persisted event/approval
model, pilot tenant/project/repository, retention, demo label/copy และ workflow/E2E scope ยัง `not_selected`;
demo/UI/synthetic fixture/test data ยัง not-created, browser E2E ยัง `not_run` และ runner/browser automation
ยัง disabled. Live state/transport ยัง not available, demo-to-live equivalence เป็น forbidden, refusal/unavailable
ห้าม render เป็น demo success; raw event/actor/approval outcome/cross-project data ยัง excluded จนกว่าจะมี safe
projection contract แยกต่างหาก. ไม่มี route, migration/materialization, poller/subscription, WebSocket,
worker/runtime, source/model/shell/test access หรือ external dispatch. ดูรายละเอียดที่
[`P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md`](P5_AUTHORITATIVE_DASHBOARD_READ_MODEL.md),
[`P5_DASHBOARD_READ_MODEL_ADMISSION.md`](P5_DASHBOARD_READ_MODEL_ADMISSION.md) และ
[`P5_DASHBOARD_DEMO_E2E_ADMISSION.md`](P5_DASHBOARD_DEMO_E2E_ADMISSION.md).

P6.1 `virtual_office_scene_architecture_admission` เพิ่มเพียง D preparation gate ที่ valid ได้แค่
`blocked_pending_authoritative_state_frontend_source_asset_license_and_owner_evidence`. Unified gateway `/office`
ยังเป็น contract-only/not accepted และ P6.2 state admission ยัง blocked; canonical frontend source/provenance/
revision/license, asset/derivative permission, build/base-path/network policy, Phaser dependency, scene/isometric/
input architecture, source import/build, evidence และ Owner/Admin approval ยัง `not_selected`/`not_defined`/
`not_created`/`not_collected`/`not_recorded`. ไม่มี source import/copy/patch, dependency/package change, frontend
build, scene/layout/asset/loader/UI/route, browser, poller/subscription, WebSocket/live progress, worker/runtime
หรือ dispatch; ดูรายละเอียดที่
[`P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md`](P6_VIRTUAL_OFFICE_SCENE_ARCHITECTURE_ADMISSION.md).

P6.2 `virtual_office_projection_admission` เพิ่มเพียง D preparation gate ที่ valid ได้แค่
`blocked_pending_authoritative_persisted_state_rbac_privacy_and_owner_evidence`. P4.1 local control data และ
P4.2/P4.3 designs ถูกตรึงเป็น non-authoritative for office state; persisted worker/task authority, ordered
input/linkage, safe visual projection, event-to-animation mapping/transitions, stale/unreachable behavior,
reduced-motion/static fallback, project RBAC/privacy/refusal, frontend source/assets, evidence และ Owner/Admin
approval ยัง `not_selected`/`not_defined`/`not_created`/`not_collected`/`not_recorded`. ไม่มี reducer, Phaser
scene, isometric layout, sprite/asset, office UI, route, browser, poller/subscription, WebSocket/live progress,
worker/runtime, source/model/shell/test access หรือ dispatch; ห้าม infer activity หรือใช้ demo แทน live state.
ดูรายละเอียดที่ [`P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md`](P6_VIRTUAL_OFFICE_PROJECTION_ADMISSION.md).

```bash
PYTHONPATH=apps/api pytest -q apps/api/tests/test_local_control_events.py \
  apps/api/tests/test_dashboard_endpoints.py \
  apps/api/tests/test_dashboard_read_model_admission.py \
  apps/api/tests/test_dashboard_demo_e2e_admission.py \
  apps/api/tests/test_virtual_office_scene_architecture_admission.py \
  apps/api/tests/test_virtual_office_projection_admission.py \
  apps/api/tests/test_route_surface.py
npm run dashboard:test
npm run dashboard:build
```

## External gates ที่เหลือก่อนทำงานจริง

1. **Unified browser gateway:** ต้องมี separate Owner/Admin decision, canonical Kanbo/Lamplark
   source-license-build review, Windows/Caddy/local-CA/browser and three-route boundary evidence ก่อน;
   U9/U10 เป็นเพียง preparation/static consistency check จึงไม่ปิด gate ใด
2. **U5 — Isolated execution pilot:** ต้องมี separate Owner/Admin approval, canonical licensed source,
   Docker Desktop + WSL2 acceptance evidence, immutable approved batch และ host-specific test ก่อน;
   U8 เป็นเพียง preparation/checklist จึงไม่ปิด gate ใด
3. **U6 — Authorized delivery pilot:** ต้องมี protected PR/release/rollback evidence, human acceptance,
   GitHub write credential, target-host/VM100 evidence และ production approval ตามนโยบายเดิม

## Blockers และข้อเท็จจริงที่ต้องคงไว้

- Canonical licensed Kanbo/Lamplark source ยังไม่อยู่ใน sandbox จึงไม่ import, patch หรือ deploy
  candidate folders
- Lamplark `/office` base path, real UI integration, OIDC/session และ Cloudflare/VM100 acceptance
  ยังไม่ผ่าน
- GitHub write authentication ของ sandbox ยังไม่มี จึงยัง push/PR/merge ไม่ได้
- Worker/model/shell, Kanbo mutation, automatic merge และ production deployment ยังคง disabled
  จนกว่าจะมี policy, isolation, explicit approval และ evidence ครบ

## Acceptance ของ Batch U1

```bash
ruff check apps/api
ruff format --check apps/api
PYTHONPATH=apps/api pytest -q apps/api/tests/test_unified_work_contract.py
```

การผ่านคำสั่งเหล่านี้พิสูจน์เฉพาะ contract/lifecycle validation ใน local environment ไม่พิสูจน์ว่า
Kanbo, Lamplark, worker, GitHub, Cloudflare หรือ VM100 ทำงานจริง
