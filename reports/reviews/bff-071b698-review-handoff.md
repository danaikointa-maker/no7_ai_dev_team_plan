# ใบส่งตรวจอิสระ — BFF baseline 071b698

วันที่เตรียม: 2026-12-28; อัปเดตผล review และข้อมูล gate: 2026-12-29

**สถานะ: STATIC REVIEW COMPLETE — separate security-review agent; ไม่ใช่ runtime acceptance หรือ setup approval**

ผู้จัดเตรียมคือ Cline ใน session พัฒนาเดิม; ผู้ใช้เลือกเส้นทาง separate review agent
และ review ดำเนินการใน agent session แยกจาก session ผู้เขียนตามรายงานของ agent
ข้อจำกัด: agent ระบุว่าตัวตนนี้ยังไม่ใช่ reviewer identity หรือ QA attestation
ที่โครงการรับรองอย่างเป็นทางการ ผลนี้จึงเป็น static review ไม่ใช่ runtime acceptance
และไม่เปลี่ยน P00/P01/P02 หรืออนุมัติ setup

## เป้าหมายและ baseline

- Project: `/home/danai/no7_ai_dev_team_plan`
- งานที่เกี่ยวข้อง: P01-T001; prerequisite P00-T001 ยังไม่ผ่าน acceptance
- Commit ที่ต้องตรวจ: `071b698f7ce9bd9b886f0752947668d2fb55d25d`
- Contract: `/home/danai/no7_ai_dev_team_plan/docs/unified/08-BFF-REHEARSAL-CONTRACT.md`
- เจ้าของอนุมัติ baseline นี้สำหรับ independent review เท่านั้น
- ไฟล์ contract ใน HEAD มีการเพิ่มบันทึก owner decision หลัง baseline;
  ผู้ตรวจต้องใช้ไฟล์จาก commit ที่ pin ไม่ใช้เลขบรรทัด HEAD แทนโดยไม่ระบุ revision
- เวอร์ชันและพฤติกรรม provider ใน contract เป็นข้อเสนอที่ต้องตรวจสอบ
  เอกสารนี้ไม่ได้ยืนยัน upstream versions หรือ provider interoperability เพิ่ม

คำสั่งอ่านแบบไม่เปลี่ยน working tree จาก project root:

```sh
git show 071b698f7ce9bd9b886f0752947668d2fb55d25d:docs/unified/08-BFF-REHEARSAL-CONTRACT.md
git diff 071b698f7ce9bd9b886f0752947668d2fb55d25d HEAD -- docs/unified/08-BFF-REHEARSAL-CONTRACT.md
```

## ขอบเขตการตรวจและข้อจำกัด

ตรวจ contract แบบ read-only และ source ที่เกี่ยวข้อง ได้แก่
`/home/danai/no7_ai_dev_team_plan/apps/api/no7_api/auth.py`,
`/home/danai/no7_ai_dev_team_plan/apps/api/no7_api/settings.py`,
`/home/danai/no7_ai_dev_team_plan/apps/api/no7_api/provisioning.py` และ
`/home/danai/no7_ai_dev_team_plan/apps/api/tests/test_auth.py`
โดยระบุ revision ของ source ทุกครั้งที่ใช้เป็นหลักฐาน

ไม่ติดตั้ง dependency ไม่เริ่ม service/worker ไม่เปิด tunnel/port ไม่อ่าน credentials
ไม่แตะ production หรือฐานจริง และไม่เรียก external model เพิ่มจากใบส่งตรวจนี้
การตรวจ design ไม่ทดแทนการทดลอง provider/browser/PostgreSQL จริง

## ข้อมูลผู้ตรวจ

| รายการ | ค่าปัจจุบัน |
| --- | --- |
| ชื่อหรือ identifier ผู้ตรวจ | `bff-baseline-review` — security-review agent; agent ID `97833227-e0b8-4658-8dbc-8df3c46efa57` |
| ความเป็นอิสระจากผู้เขียน | แยก session จากผู้เขียนตามรายงานของ agent; ยังไม่ใช่ reviewer identity/QA attestation ที่โครงการรับรอง |
| วันเวลาที่ตรวจ | 2026-12-29; เวลาเริ่ม/จบที่แน่นอน unknown |
| Commit และขอบเขตที่ตรวจจริง | baseline `071b698f7ce9bd9b886f0752947668d2fb55d25d`; ไม่ได้ review workspace HEAD `acad4f24c5eee2c6360b1c3c9b090753113c7dce` |
| วิธีตรวจ / tools / environment | Read-only `git show`, `git ls-tree`, `git grep`, `git diff`; ไม่ใช้ network, ไม่เริ่ม services, ไม่อ่าน credentials/ข้อมูลจริง, ไม่ติดตั้งและไม่รัน tests |
| Verdict ของ contract review | Static review พบ token-purpose finding ระดับ HIGH; BFF runtime acceptance ยัง BLOCKED/NOT_RUN |
| ข้อจำกัดและ residual risks จากผู้ตรวจ | ไม่มี live IdP, PostgreSQL, browser, Windows demo หรือ runtime tests; agent ระบุว่า report นี้ไม่ใช่ project-approved QA attestation |

## Checklist สำหรับผู้ตรวจ

แต่ละรายการต้องบันทึก PASS/FAIL/BLOCKED/NOT_RUN พร้อม source revision,
file/line, วิธีตรวจ และเหตุผล ห้ามนับ checklist ที่เตรียมไว้เป็นผลผ่าน

| อ้างอิง acceptance | ประเด็นที่ต้องประเมิน | สถานะปัจจุบัน |
| --- | --- | --- |
| BFF-DEV-01 | Ownership, resource/version/digest, loopback/TLS, ทุก listener และ admin-route isolation, rollback | BLOCKED (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-02 | Issuer/JWKS/audience/azp, ID-token กับ access-token non-overlap, effective claims และ incompatibility | BLOCKED (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-03 | PKCE/state/nonce/callback binding, replay/fixation/rotation และ redirect allowlist | BLOCKED (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-04 | Exact subject provisioning, disabled/unmapped/collision, tenant/project scope และ audit | BLOCKED (static/design PASS; runtime NOT_RUN) |
| BFF-DEV-05 | CSRF/Origin, forged headers, outages, fail-closed และ private-response caching | BLOCKED (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-06 | Refresh/logout concurrency, timeout, expiry และสมมติฐาน residual admission 180 วินาที | BLOCKED (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-07 | Protected token storage, atomic session limits, Redis OOM/restart และ failed logout | BLOCKED (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-08 | แผน isolated PostgreSQL/browser/live-demo และ independent QA/security evidence | NOT_RUN (static/design FAIL; runtime NOT_RUN) |
| BFF-DEV-09 | Owned-process shutdown, scoped cleanup, credentials/session teardown และไม่กระทบบริการเดิม | NOT_RUN (static/design BLOCKED; runtime NOT_RUN) |

Checklist นี้อ้างอิง requirement จาก contract ไม่ได้ลดขอบเขต acceptance
ทุก BFF-DEV runtime acceptance ยังเป็น NOT_RUN แม้ design review ภายหลังจะผ่าน

## รูปแบบ findings ที่ต้องส่งกลับ

สำหรับแต่ละ finding ให้ระบุ identifier, severity และเหตุผล, baseline/source
revision พร้อม file/line, ปัญหาและผลกระทบ, หลักฐานหรือสถานการณ์ที่รองรับ,
แนวทางแก้ที่เสนอ, วิธีตรวจรับ และ residual risk
หากไม่พบ finding ให้ผู้ตรวจบันทึก verdict และขอบเขตที่ตรวจจริงอย่างชัดเจน;
ช่องว่างหรือรายการที่ไม่มีข้อมูลไม่ใช่หลักฐานว่าไม่มีปัญหา

## เงื่อนไขรับผลและ handoff

1. ได้รับชื่อผู้ตรวจจริงและหลักฐานความเป็นอิสระตาม gate ของโครงการ
2. ยืนยันว่าตรวจ pinned baseline และระบุ source revisions ที่ใช้ประกอบ
3. มี verdict, findings, evidence, ข้อจำกัด และ residual risks ที่ตรวจสอบย้อนกลับได้
4. คัดแยก findings เป็นงานแก้ bounded scope; ขออนุมัติแยกเมื่อกระทบ setup/runtime
5. หลังแก้ให้ผู้ตรวจตรวจซ้ำตามความจำเป็น ไม่ให้ session ผู้เขียนรับรองตนเองแทน

ผลข้างต้นเป็น static review เท่านั้น ไม่มี runtime acceptance หรือ setup/rollback
authorization เพิ่ม และไม่มี package ถูกปิด DONE

## แบบฟอร์มข้อมูลปัจจุบัน — กรอกตามหลักฐานที่มี

บันทึกเมื่อ 2026-12-29; ปรับปรุงด้วยข้อมูลที่ผู้ใช้ให้และผล review agent
ช่อง `unknown` / `ยังไม่ยืนยัน` ต้องให้บุคคลหรือ gate ที่เกี่ยวข้องยืนยันก่อน
ห้ามใช้บันทึกนี้แทน independent review, P00 acceptance หรือ setup approval

### Independent review

| รายการ | ข้อมูล |
| --- | --- |
| Reviewer/ทีม | `bff-baseline-review` — separate security-review agent; agent ID `97833227-e0b8-4658-8dbc-8df3c46efa57`; ผู้ใช้เลือกเส้นทาง separate agent |
| ยืนยันว่าแยกจากผู้เขียน | แยก session ตามรายงานของ agent; agent เตือนว่ายังไม่ใช่ reviewer identity/QA attestation ที่โครงการรับรอง |
| ตรวจ baseline | ตรวจ contract และ source ที่ commit `071b698f7ce9bd9b886f0752947668d2fb55d25d`; ไม่ได้ review HEAD `acad4f24c5eee2c6360b1c3c9b090753113c7dce` |
| ตำแหน่งรายงานผล | ไฟล์ handoff นี้: `reports/reviews/bff-071b698-review-handoff.md`; ส่ง handoff ให้ agent ผ่าน review task แล้ว; ปลายทางภายนอกยัง unknown |
| ผลและข้อจำกัด | Static review complete; พบ HIGH token-purpose finding. Runtime/provider/PostgreSQL/browser/Windows tests ทั้งหมด NOT_RUN; ไม่ใช่ acceptance หรือ setup approval |

หลักฐาน baseline: [BFF rehearsal contract](../../docs/unified/08-BFF-REHEARSAL-CONTRACT.md);
การอนุมัติในเอกสารปัจจุบันครอบคลุม baseline สำหรับ independent review เท่านั้น
และไม่ใช่ setup approval

### P00 target/service/data scope

| รายการ | ข้อมูล |
| --- | --- |
| Target identifier | Native VM100 เป็น target ตาม project instructions; ผู้ใช้ยังไม่ระบุ exact host/VM identifier (`unknown`) |
| Service/listener และ owner ที่อนุญาตให้ตรวจ | ผู้ใช้ให้ `ดนัย / dev` เป็น owner และ `read-only` เป็น scope; identity/authority ยังไม่ยืนยัน และยังไม่ระบุ service/listener ที่อยู่ใน scope |
| Data environment และวิธียืนยันว่าเป็น isolated test | ผู้ใช้ยังไม่ระบุ environment/หลักฐาน isolation; ไม่มีหลักฐานว่า BFF test DB/account provision แล้ว |
| ขอบเขต read-only ที่อนุญาต | ผู้ใช้ระบุ `read-only` แต่ไม่ได้ระบุ host/service/configuration/data ขอบเขตนี้จึงใช้ได้เฉพาะการอ่าน repository/baseline; ยังไม่ถือเป็นอนุญาตให้ตรวจ live system |
| สิ่งที่ห้ามแตะ / rollback owner | ห้ามเริ่ม/หยุด/แก้ service, listener, network/tunnel, database หรือ worker และห้ามแตะ production/ข้อมูลจริง; rollback owner ยัง unknown |

อ้างอิงข้อจำกัด: [System Audit](../../docs/unified/00-SYSTEM-AUDIT.md)
และ [Progress Tracker](../../docs/unified/14-PROGRESS-TRACKER.md)

### BFF/IdP setup

| รายการ | ข้อมูล |
| --- | --- |
| อนุมัติ action ใดโดยเฉพาะ | ที่บันทึกไว้ก่อนหน้า: review baseline เท่านั้น. ข้อมูลใหม่จากผู้ใช้ `rollback owner / 29/12/2026 / ดนัย` ไม่ระบุ action ที่อนุมัติ จึงไม่ใช่ setup approval |
| Target/profile/version | ข้อเสนอ: native VM100, Keycloak `26.8.4`, OpenJDK `21`, realm `no7-isolated`; ยังไม่ยืนยัน target/version/digest และยังไม่ติดตั้ง |
| Port และ network scope | ข้อเสนอ: BFF `https://no7.test:8443`, IdP `https://idp.no7.test:8444`, API `127.0.0.1:8100`, PostgreSQL `127.0.0.1:55432`, Redis `127.0.0.1:56379`; loopback/private forwarding ตาม profile เท่านั้น; ยังไม่มี port reservation, listener หรือ tunnel ที่ยืนยัน |
| Synthetic DB/account isolation | ข้อเสนอ: dedicated PostgreSQL `16.x`, Redis `7.x`, synthetic `.test` accounts และ tenant/project fixtures; ยังไม่ provision และยังไม่มีหลักฐานแยกจากข้อมูล/service อื่น |
| Rollback และผู้รับผิดชอบ | ผู้ใช้กรอกข้อความ `rollback owner`; ยังไม่มีชื่อผู้รับผิดชอบ, process/data paths หรือขั้นตอน rollback ที่ชัดเจน |
| วัน/ผู้อนุมัติ | ผู้ใช้ระบุ `29/12/2026 / ดนัย`; authority/role และ action ที่อนุมัติไม่ยืนยัน; target/isolation/rollback ยังไม่ครบ จึงยังไม่อนุญาต setup |

อ้างอิงค่า proposal และ gates: [BFF rehearsal contract](../../docs/unified/08-BFF-REHEARSAL-CONTRACT.md);
ค่าข้างต้นเป็น candidate เท่านั้น

### Windows visible demo

| รายการ | ข้อมูล |
| --- | --- |
| Windows operator/เครื่อง | ผู้ใช้กรอก `windown`; เข้าใจได้เพียงว่าหมายถึง Windows, ไม่ใช่ชื่อ operator หรือ machine identifier; operator/เครื่องยัง unknown |
| URL และหลักฐาน target/forward | ผู้ใช้ให้ `http://127.0.0.1:8765/preview`; เป็น URL ที่ผู้ใช้ระบุ แต่ target identity, service owner, port-forward mapping และ isolation proof ยัง unknown; URL นี้ไม่ใช่ BFF URL ที่เสนอ `https://no7.test:8443` |
| Isolated service owner | unknown |
| Synthetic flow และ evidence ที่เก็บได้ | ยังไม่มี Windows BFF flow/evidence; เมื่ออนุมัติ ให้ทดสอบ synthetic login/callback, project-scope allow/deny และ logout พร้อมเก็บ sanitized viewport, console/network/API, synthetic DB/audit evidence และ screenshot ที่ไม่มี secret |
| วันเวลาหรือเงื่อนไขเริ่มทดสอบ | วันทดสอบ: unknown; เริ่มเมื่อยืนยัน operator/machine, target/forward/isolation, P00 scope และ approvals ที่เกี่ยวข้องครบ |

อ้างอิงข้อจำกัด: [Browser Runner Plan](../../docs/unified/09-BROWSER-RUNNER-PLAN.md)
และ [Batch 062 evidence](../batches/batch-062/summary.md)

**สถานะรวมหลังกรอก:** static independent-agent review เสร็จแต่ยังไม่ใช่ project-approved QA
attestation; P00 `BLOCKED`; BFF/IdP setup `NOT_AUTHORIZED`; Windows visible demo
`LIVE_BROWSER_PENDING`. ข้อมูลที่ผู้ใช้ให้ยังไม่พอเปลี่ยนสถานะ gate เหล่านี้

## ผล static review จาก separate security-review agent

ตรวจเฉพาะ baseline `071b698f7ce9bd9b886f0752947668d2fb55d25d`
ด้วยการอ่าน Git tree/source แบบ read-only; workspace HEAD ไม่ได้เป็น baseline ที่ตรวจ
ไม่มี network, service, credentials, database จริง, test execution หรือ Windows demo.
เลขบรรทัดด้านล่างอ้างอิงไฟล์ที่ baseline commit เท่านั้น

### Findings

| ID | Severity | หลักฐาน baseline | Finding / ผลกระทบ | แนวทางปิด |
| --- | --- | --- | --- | --- |
| F-01 | HIGH; confidence 8/10 | `apps/api/no7_api/auth.py:86-103`; `apps/api/tests/test_auth.py:138-179` | JWT verifier ตรวจ RS256, issuer, audience, lifetime และ conditional `azp` แต่ไม่บังคับ token-purpose แยกจาก ID token. หาก issuer ออก ID token ที่มี effective API audience ซ้อนกัน token ดังกล่าวอาจผ่าน API verifier; ยังไม่มีหลักฐานว่า provider จริงออก claim แบบนั้น | กำหนด provider/verifier contract ที่แยก API access token อย่างชัดเจน; เพิ่ม positive/negative tests และพิสูจน์ effective audience/scope mappers ด้วย sanitized claims จาก isolated issuer. ห้ามถือ `typ`, `azp` หรือ arbitrary claim เป็นหลักฐานเพียงอย่างเดียว |
| F-02 | MEDIUM; confidence ไม่ได้ระบุโดย reviewer | `apps/api/no7_api/auth.py:189-198`; `apps/api/no7_api/provisioning.py:59-109,157-195`; `apps/api/no7_api/projects.py:191-215` | Static code ใช้ subject lookup, active-account checks, collision rejection และ project membership แต่ issuer namespace ไม่ได้พิสูจน์ว่าแยกใน runtime; subject เดียวกันข้าม issuer อาจชนกันหากรองรับหลาย issuer ในอนาคต. Profile ปัจจุบันเสนอ issuer เดียวและห้าม repoint DB | คง issuer เดียวตาม profile หรือออกแบบ namespace แยกก่อนรองรับหลาย issuer; ทดสอบ collision, disabled/unmapped, membership revocation และ audit บน isolated PostgreSQL |

F-02 เป็น residual risk/static limitation ไม่ใช่หลักฐานว่ามีการโจมตีหรือ runtime exploit

### ผล BFF acceptance gates

| Gate | Gate status | Static/design | Runtime | สรุปหลักฐานและเงื่อนไขปิด |
| --- | --- | --- | --- | --- |
| BFF-DEV-01 | BLOCKED | FAIL | NOT_RUN | Target/resource/version/digest/listener owner/TLS trust/isolation/rollback ยังไม่ยืนยัน. Contract `docs/unified/08-BFF-REHEARSAL-CONTRACT.md:97-111,231,250-258`. ต้องมี target approval, inventory, isolated resources, route/admin isolation และ loopback verification |
| BFF-DEV-02 | BLOCKED | FAIL | NOT_RUN | Token-purpose separation ยังไม่มี. `auth.py:51-103`, `settings.py:21-23`, `tests/test_auth.py:73-179`, contract `:232`. ต้องมี real discovery และ sanitized effective claims พร้อม negative ID-as-bearer/issuer/audience/algorithm tests |
| BFF-DEV-03 | BLOCKED | FAIL | NOT_RUN | Baseline ไม่มี BFF authorization-code callback, PKCE, state/nonce transaction, callback allowlist หรือ session rotation implementation. Contract `:212-225,233`; API references `auth.py:139-200`, `main.py:158-168`. ต้อง implement แล้วทดสอบ replay/mismatch/fixation/expiry/redirect |
| BFF-DEV-04 | BLOCKED | PASS | NOT_RUN | Static subject lookup, active account, collision rejection, deactivation และ project membership มีหลักฐานใน `auth.py:189-198`, `provisioning.py:59-109,157-195`, `projects.py:191-215`, tests `test_auth_boundary.py:121-162`, `test_provisioning.py:24-66`. ยังต้องพิสูจน์ issuer namespace, fixtures, revocation และ audit บน isolated PostgreSQL |
| BFF-DEV-05 | BLOCKED | FAIL | NOT_RUN | ไม่มี BFF session-bound CSRF หรือ exact-Origin enforcement. Contract `:212-225,235`; API `main.py:175-189`, `auth.py:171-187` ไม่ทดแทน BFF mutation protection. ต้องทดสอบ CSRF/Origin/forged headers/outages/cache behavior |
| BFF-DEV-06 | BLOCKED | FAIL | NOT_RUN | ไม่มี BFF session expiry/refresh/logout/revocation/concurrency/timeout implementation. Contract `:156-209,236`; API verifier `auth.py:86-103`. ไม่มีหลักฐาน 180-second bound. ต้องมี fake-clock และ real-provider expiry/revocation/concurrency measurements |
| BFF-DEV-07 | BLOCKED | FAIL | NOT_RUN | Redis ใน source ใช้ auth failure throttling; ไม่มี BFF server-side session store, protected token storage หรือ atomic session admission. Contract `:160-192,237`; `auth.py:30-48`, `settings.py:20-47`. ต้องทดสอบ restart/key loss/partial write/OOM/logout failure และ concurrency |
| BFF-DEV-08 | NOT_RUN | FAIL | NOT_RUN | Tests ที่พบเป็น synthetic/in-memory; ไม่มี isolated PostgreSQL, real IdP, browser persistence หรือ Windows evidence. Contract `:238`; tests `test_auth.py:73-179`, `test_auth_boundary.py:22-54`, `test_provisioning.py:24-66`. ต้องเก็บ provider/DB/browser/five-viewport และ independent QA evidence |
| BFF-DEV-09 | NOT_RUN | BLOCKED | NOT_RUN | ยังไม่มี exact process ownership, dedicated paths, cleanup manifest หรือ rollback owner. Contract `:239,250-258`. ต้องมี approved cleanup manifest และ operator evidence ว่าหยุด/ลบเฉพาะทรัพยากรที่เป็นเจ้าของ พร้อมยืนยัน no leftovers/no unrelated changes |

**Overall:** ไม่มี P00 acceptance, setup approval, P01/P02 acceptance หรือ Windows demo
acceptance. BFF-DEV-01 ถึง 09 ยังไม่ผ่าน runtime acceptance; findings ต้องถูกคัดแยก
เป็นงานแก้แบบ bounded และส่ง review ซ้ำก่อนปิด gate.
