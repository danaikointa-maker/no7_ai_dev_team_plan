# No7 AI — คำสั่ง VS Code สำหรับอัปเกรด v2

ทบทวน 27 ธันวาคม 2026 · ใช้คู่ [แผนอัปเกรด v2](No7-AI-Upgrade-Plan-TH.md) และ [canonical plan](01-MASTER-PLAN.md)

ใช้กับ Codex/Cline ใน workspace จริงผ่าน VS Code/Remote SSH คำสั่งเหล่านี้เป็น workflow ไม่ใช่หลักฐานว่ามี worker หรือคำอนุมัติให้ deploy ระบบ production ไม่สร้าง task engine/plan/registry อีกชุด และไม่ทับงานค้างเดิม

## 1. วิธีเลือกคำสั่งและขอบเขตสิทธิ์

| สภาพปัจจุบัน | ใช้คำสั่ง | ผลที่ต้องได้ |
| --- | --- | --- |
| ยังไม่ map แผนเก่ากับใหม่ หรือ checkpoint ล้าสมัย | A — ตรวจเทียบและรวมแผน | ใช้หลักฐานเดิมที่ยัง current และตรวจเฉพาะ gap; เลือก M0/M1 |
| มี current task registry/decision/evidence และงาน READY | B — ทำงานต่อ | ลงมือ implementation slice ที่จำเป็นสูงสุด 5 งานต่อรอบ |
| ถึง milestone ที่พร้อมรันทดสอบและมี scope อนุญาต | C — ทดสอบจริง | พฤติกรรมจริง + browser/client URL + negative cases |
| จบ bounded batch แล้วยังมีงานที่อนุญาต | D — checkpoint/เดินต่อ | รายงานชัด เลือก READY ถัดไป ไม่ถามซ้ำโดยไม่จำเป็น |

UPG-01 ถึง UPG-30 เป็น work-package IDs ของข้อเสนอ ไม่ใช่ execution tasks ที่เริ่มแล้ว U01–U30 ของ v1 เป็น alias เลขเดียวกัน และไม่ใช่ Unified Work U1–U17 เดิม ต้อง map กับ task IDs ที่ใช้อยู่ก่อนนับความคืบหน้า

สิทธิ์ที่มีอยู่: เจ้าของยืนยัน canonical Kanbo/Lamplark และอนุญาต project-use inspect/modify/build/deployment แต่ไม่ให้ redistribute source/assets คง AGENTS/target-specific approval/rollback gates รวมถึงข้อห้ามรัน worker scripts ที่ยังมีผล การใช้ prompt นี้ไม่ปลดล็อกข้อห้ามนั้นเอง ไม่ถามเจ้าของยืนยัน template-use เดิมซ้ำเพียงเพราะ historical docs ยังเขียนว่าค้าง

สิ่งที่ทำได้ทันทีในรอบเอกสาร/สำรวจ: read-only ที่ไม่อ่าน secrets, review, isolated checks ที่พิสูจน์แล้วว่าไม่กระทบของจริง, การแก้เอกสารและ scoped commits/normal pushes ตามสิทธิ์เดิม Actual service changes, real data/migration/restore, host install, worker execution, public ingress และ production ต้องมี scope/rollback/authorization ที่เกี่ยวข้องจริง อย่าขอ permission ใหม่ถ้ามีหลักฐานอนุญาตครอบคลุมแล้ว

## 2. A — ตรวจเทียบของเก่า ของใหม่ และเลือกเส้นทางทดสอบ

```text
ทำงาน No7 AI Officer Studio ใน workspace ปัจจุบัน ใช้ canonical plan และ AGENTS ที่ครอบคลุมไฟล์เป็นหลัก อ่าน No7-AI-Upgrade-Plan-TH.md v2 และ prompt นี้ให้ครบก่อนเปลี่ยนแปลง

เป้าหมาย: map งานเดิมกับ UPG packages, ปิดความไม่ชัดเจนที่ขวาง M0/M1 และออก READY tasks ที่ทำจริงได้ ห้ามเริ่ม Phase 0 ใหม่ทั้งหมดถ้าไม่มีเหตุผลจาก evidence/revision ที่เปลี่ยน

1. ยืนยัน cwd/repo/branch/HEAD/remote ที่ตัด credential/status และ dirty/ignored work อ่าน AGENTS ตามลำดับ directory; ไม่ stash/reset/clean/ย้ายไฟล์ของผู้อื่นอัตโนมัติ ไม่อ่าน .env, private keys, token หรือ customer data เพื่อ inventory
2. อ่าน README, canonical plan, progress/resume, acceptance matrix, authority/worker proposals, template seams, backlog/roadmap และ source/tests ที่เกี่ยวกับงานจริง แยก historical notes จาก current authorization หากขัดกันให้ชี้จุดและทางแก้ ไม่ถือ proposal เป็น accepted decision
3. Map requirement และ UPG packages กับ existing task IDs ระบุ REUSE / EXTEND / NEW / BLOCKED / OPTIONAL_NOT_SELECTED พร้อมเหตุผลและ acceptance ห้ามสร้าง contracts/blocked validators ซ้ำเพื่อแทน implementation ห้ามนับ metadata U14/U15 หรือ local advice เป็น worker
4. ตรวจ target identity และ read-only service/port/DB/IdP/tunnel ownership/resource metadata เท่าที่อนุญาต ชื่อ ai-server ไม่พิสูจน์ VM100, listener 6380 ไม่ใช่พื้นที่ว่าง, cloudflared active ไม่พิสูจน์โดเมนของ No7 หาก scope ขาดให้บอก UNKNOWN และทำส่วนอิสระต่อ
5. ตรวจ baseline defects ที่บันทึกท้ายแผน v2: BASE-DB (PostgreSQL migration CHECK ของ column) และ BASE-DOC (README 549 แต่ full collection 589) เทียบ revision ปัจจุบันและผูก defect tasks เดิม ไม่อ้างว่าแก้แล้วหากยังไม่ได้รัน regression จริง ตัวเลขนี้เป็น historical CI ของ commits ที่ระบุ ไม่ใช่ expected count ถาวร ตรวจ manifests/locks และคำสั่ง tests จาก repo ปัจจุบัน Python target ต้องตรง project/CI ไม่ยึด Windows ส่วนตัว ไม่รัน npm scripts ที่ bind 0.0.0.0 โดยอ้าง local-only เลือกเฉพาะ checks ที่ environment/dependencies พร้อมและไม่ชี้ฐานจริง บันทึก revision/env/command/exit/skip; ห้ามแต่งผลหรือแอบลด test gates

ผลส่งมอบของรอบนี้ใช้ registry/checkpoint เดิม: requirement→existing task→UPG mapping, current evidence/gaps, decision ที่มีแล้ว/ที่ยังต้องเลือก, milestone M0/M1 gates และ READY tasks สูงสุด 5 งานสำหรับรอบถัดไป ถ้ายัง map ไม่ครบให้จำนวนคงเหลือ UNKNOWN ไม่เดา 15 งาน/3 รอบเป็นเวลารับประกัน

ก่อนทำแต่ละงานระบุ ID/ชื่อ/ทำเพื่ออะไร/ขอบเขต/เกณฑ์ผ่าน จบงานรายงานผลจริงและงานต่อไปตามแบบรายงานท้ายไฟล์ ถ้ามี current evidence แล้วให้ reuse ตาม scope ไม่รันซ้ำเพียงเพื่อเพิ่มจำนวนงาน
```

## 3. B — ลงมือพัฒนาตาม dependency และรักษางานเดิม

```text
Resume No7 จาก canonical plan/task registry/checkpoint ปัจจุบัน ตรวจ HEAD/dirty state/current evidence ก่อนเริ่ม อย่าเลือกงานจากแชทเก่าโดยไม่ดู repo

เลือก READY execution tasks ที่ได้รับอนุญาตและ dependency ผ่าน สูงสุด 5 งานต่อ batch ใช้ IDs เดิมและ map กลับ UPG packages อย่าถือว่าทั้ง package เท่ากับหนึ่ง change เสมอ

ก่อนลงมือแต่ละงาน:
- ระบุ milestone/requirement/observable behavior ที่จะได้ และ existing implementation ที่ reuse
- ระบุ allowed paths, base/output revision, principal, resources/ports/DB/browser profile, required checks และ rollback
- ตรวจ accepted task authority/identity/data/provider/sandbox policy ที่จำเป็น หาก decision ยังไม่ครบ เสนอทางเลือกจากผลตรวจครั้งเดียว ทำงานอิสระอื่นต่อ ไม่เปิดสิทธิ์เอง

Implementation:
- รักษา No7 เป็นเป้าหมาย core เดียว แต่ห้ามสลับ Kanbo writers/routes/storage โดยยังไม่ปิด authority/cutover decision คง /api/v1, Kanbo /api, /office และ /ws-denied ตาม contract จนผ่าน change gates
- M1 ใช้ minimum private operator task UI ใน dashboard เดิมได้ ไม่สร้าง public route ที่สี่หรือ framework/task engine ใหม่ ส่วน Kanbo shell/Lamplark full integration ไปตาม dependency ของ M3
- Feature flags เริ่มปิด, additive compatible schemas, disposable DB/worktree, scoped credentials และ baseline regression ก่อนเปิด pilot ไม่แก้ blocked-only schema ให้สั่ง execute ได้เงียบ ๆ
- อย่าใช้ worktree/process user เป็นหลักฐาน sandbox isolation ต้องมี host-specific acceptance การรัน worker scripts ต้องมี authorization ที่ครอบคลุมแก้ข้อห้ามใน AGENTS จริงก่อน
- Basic provider/data policy มาก่อน real model/embedding call Cloud fallback ปิดเป็นค่าเริ่มต้น ห้ามใช้ source/secret/template ส่ง cloud โดยปริยาย การเปลี่ยนผู้ให้บริการต้องตรวจ policy ใหม่
- Pilot execution retry เป็น 0 จนมี accepted bounded retry policy Tool timeout ไม่พิสูจน์ว่าไม่มี side effect และ lease expiry ไม่พิสูจน์ process stopped; fence protected side effects หรือ isolate attempt ที่ promote ไม่ได้
- Cancellation ต้อง verify process-tree stop; ถ้ายืนยันไม่ได้ให้ UNKNOWN/quarantine ไม่ retry หรือตีว่าเสร็จ
- Reviewer read-only ใช้ exact patch/revision; การตรวจคนเดียวให้บอก self-review ห้ามสร้างชื่อ agent อื่นเพื่ออ้าง independent review
- ทดสอบ feature ที่เปลี่ยนและ negative cases ที่มีเหตุผล รัน required repository/CI checks ก่อนส่งมอบจริง ไม่ปรับ lockfiles/ลด assertions/ปิด tests เพื่อให้เขียว

หลังงานแต่ละชิ้น เก็บ evidence กับ exact tested revision/patch digest และ update registry เดิม CODE_COMPLETE ไม่ใช่ DONE ถ้า required checks ยัง NOT_RUN ให้ BLOCKED หรือ review state ที่ตรงจริง

รอบจบแล้วใช้คำสั่ง D เดินต่อภายใต้ authorization เดิม เป้าหมายคือพฤติกรรมใช้งานได้ ไม่เพิ่มเอกสาร/validators ซ้ำเพื่อเลี่ยง runtime gap
```

## 4. C — ทดสอบจริง เปิด browser และให้ URL ที่เข้าได้

```text
เลือก milestone ที่ dependency และ scope อนุญาตพร้อม:
M0: existing API health/dashboard read-only/fail-closed/private URL ไม่อ้าง worker หรือ shared login
M1: login/create task/real implementer/review/test/evidence/reload/cancel/error ใน synthetic repo และ isolated PostgreSQL
M2: M1 + สอง permitted providers + memory/handoff Windows↔Ubuntu/new session/offline/revoke/budget
M3/M4: integrated Kanbo/Lamplark/transport, private canary/recovery หรือ public/release เฉพาะ scope ที่อนุมัติ

ตรวจ target identity/DB/credentials/resource ownership ก่อน start ห้ามใช้ฐานจริงเพราะชื่อคล้าย staging ห้ามสร้าง service ซ้ำหรือเปลี่ยน DNS/firewall/Tunnel เดิมเดาสุ่ม ใช้ synthetic fixtures และ cleanup ที่ไม่ลบ user data

ให้ใช้ browser ที่มีจริงผ่าน VS Code หรือ Windows ตาม capability เปิดหน้าและกดตาม acceptance พร้อม assertions เช่น persist หลัง reload, wrong project denied, stale/cancelled worker เขียนผลไม่ได้, evidence เก่าปิดงานไม่ได้ เก็บ redacted console/network errors และ screenshots/video ที่จำเป็น Screenshot อย่างเดียวไม่ใช่ PASS

Remote SSH: bind loopback, ตรวจ port collision และ forward เฉพาะ port ที่อนุญาตผ่านช่องทางที่มีอยู่ ตรวจ HTTP/app readiness แล้วเปิดจาก client จริง localhost ของ VM ไม่ใช่ localhost ของ Windows หากทดสอบได้แค่ server curl ให้ระบุ client/browser NOT_RUN ห้ามส่ง URL ว่าพร้อมใช้

เมื่อแจ้ง URL ระบุ environment, server/client mapping, auth requirement, ขอบเขต private/public, readiness ที่ตรวจ และ service lifetime/วิธีหยุดที่เป็นจริง ห้ามใส่ access token ใน URL ห้ามอ้าง officer-dev/officer domains ออนไลน์ถ้ายังไม่ตรวจ DNS/TLS/Access/route จริง

M1 ต้องมี actual worker/tool tests บน host ที่ยอมรับ, PostgreSQL claim/fence tests, real selected identity และ browser flow Mock/SQLite/metadata simulation ไม่แทน target acceptance การใช้ human review ให้ติดป้าย human review ไม่อ้างหลาย agent ต่างค่าย

ก่อนอ้าง M2 ต้องแสดงผล real adapter อย่างน้อยสอง providers ที่ policy อนุญาต พร้อม cost จริงหรือระบุ unknown, bounded conversation และไม่มี unauthorized cloud fallback ไม่มี credential พร้อมให้ BLOCKED เฉพาะ gate ไม่เปลี่ยนไปค่ายอื่นเอง

รัน restore ไป directory/database ใหม่ที่ workers/network side effects ปิด ทดสอบ app/roles/invariants และ tombstone/revocation หลัง restore Rollback หลัง writes ใหม่ต้อง preserve/reconcile; ไม่ restore snapshot เก่าทับงานใหม่เงียบ ๆ

ทุก check ส่ง PASS/FAIL/NOT_RUN/BLOCKED พร้อม command/exit/expected/actual/artifact/revision ผู้ตรวจและเวลา ไม่มี browser/host/IdP/DB ที่ต้องใช้ให้ NOT_RUN ไม่บอก “เสร็จ” และทำงานที่ยังอิสระต่อ
```

## 5. D — รายงาน checkpoint และเดินงานต่อ

```text
หลังจบทุก execution task และ bounded batch อัปเดต canonical registry/checkpoint เดิม ไม่สร้างแผนอีกชุด ใช้แบบรายงานข้างล่าง

เลือก READY tasks ถัดไปสูงสุด 5 งานต่อ batch และทำต่อทันทีเมื่อยังอยู่ใน authorization/resource/session เดิม ไม่ถามว่าจะทำต่อหรือไม่ซ้ำ หากต้องรอ decision/access/unsafe unknown จริง ให้บันทึกผลตรวจ ทางเลือก ผลกระทบ และคำแนะนำ ถามเฉพาะสิ่งจำเป็นและทำ independent unblocked work ต่อ

อย่าเลี่ยง blocker ด้วยการสร้าง mock/metadata-only contract เพื่อปิด milestone หากไม่มีงานที่เดินได้ให้จบด้วย blocker ที่ระบุชัดและ concrete next action ไม่อ้างว่าจะทำเบื้องหลังหลัง session จบ

ก่อน push ใช้ explicit file allowlist และตรวจ diff/source/assets/secrets ไม่ commit resource templates; ตรวจ tests/CI ตาม requirement และ branch/PR current state ห้าม force-push/merge/deploy โดยถือว่า permission push ครอบคลุม ถ้า PR เปลี่ยนให้ fetch SHA ใหม่และหยุดเมื่อ conflict/uncertainty ไม่เขียนทับ
```

แบบรายงานที่ต้องใช้ (กรอกเฉพาะข้อเท็จจริง):

```text
รอบ/เป้าหมาย/Milestone:
งาน [existing task ID] → [UPG package] / Requirement:
ทำเพื่ออะไร และจะเห็นพฤติกรรมใด:
ผลตรวจ/สิ่งที่เปลี่ยน/ไฟล์/base-output-tested revision:
ผลต่อ workflow เดิม และ rollback:
Checks: ชื่อ / required? / environment / command / exit / expected-actual / PASS-FAIL-NOT_RUN-BLOCKED / evidence
Review: self / human / distinct agent session / independent review ตามที่เกิดจริง
สถานะงานและเหตุผล:
ความคืบหน้ารอบ: x/y ที่เลือก (y ไม่เกิน 5)
Milestone gates: ผ่าน / ค้าง / BLOCKED พร้อมเหตุผล
คงเหลือ: unique required tasks หลัง deduplicate; READY/BLOCKED/UNKNOWN แยก
Roadmap เดิม: รายงานแยก scope ไม่บวกกับ 30 UPG packages
งานถัดไป: ID / ทำเพื่ออะไร / dependency / สิ่งที่จะทดสอบ
URL ถ้ามี: environment / private-public / auth / client-server mapping / verified readiness / lifetime
```

## 6. วิธีคำนวณและข้อห้ามการประกาศเสร็จ

- แสดงเปอร์เซ็นต์เฉพาะ denominator/scope/weight ที่ตรึงและ current evidence ครบ; ไม่ใช้ 5/29 ของ roadmap บางส่วนเป็น overall readiness
- จำนวน packages ไม่ใช่จำนวน code tasks และไม่ใช่เวลา อย่ารับประกัน 15 งานหรือ 3 sessions ถึงเปิดระบบได้
- Required NOT_RUN/BLOCKED, stale tested SHA, skipped target suite, missing independent review ที่ถูกกำหนด ห้ามปิด acceptance gate
- ตัวเลข tests จาก README/ประวัติไม่ใช่ผลรอบนี้ ไม่แก้ count/CI เพื่อยืนยันคำอ้างที่ยังไม่มีหลักฐาน
- โค้ดเขียนแล้ว เอกสารส่ง GitHub แล้ว หรือ bot review ไม่มี findings ไม่เท่ากับทดสอบ VM100/browser/หลายค่ายผ่าน
- ไม่เก็บหรือเผย private model reasoning; ใช้สรุปข้อเสนอ เหตุผลสั้น และ evidence ที่ตรวจได้

## 7. สถานะเอกสาร

v2 แก้ ID collision, dependency/retry conflict, first-test milestones, real browser URL, evidence/progress และ scoped authorization ตามการทบทวน แทน v1 ในไฟล์นี้โดยคงประวัติ Git ไม่ได้เริ่ม UPG tasks หรือเปลี่ยนสถานะโครงการเป็น DONE

บันทึก CI ประกอบ v2: ก่อนทบทวนและ commit 2983e9d ให้ backend 587 passed / 2 failed ที่ baseline defects เดียวกัน; dashboard job ผ่าน ข้อมูลนี้ไม่ยกเว้น required checks ของ revision ถัดไป และไม่ใช่ผล VM100/browser ต้องจัด defect tasks ใน UPG-04/08 ก่อนปิด gates ที่เกี่ยวข้อง ไม่เปลี่ยนเอกสารว่า runtime พร้อมใช้เพียงเพราะ PR เอกสารตรวจโครงสร้างผ่าน
