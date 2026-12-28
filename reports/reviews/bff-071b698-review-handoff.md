# ใบส่งตรวจอิสระ — BFF baseline 071b698

วันที่เตรียม: 2026-12-28

**สถานะ: NOT_REVIEWED — เอกสารเตรียมส่งตรวจ ไม่ใช่ผล independent review**

ผู้ใช้ขอให้สร้างไฟล์นี้ใน session ปัจจุบัน ผู้จัดเตรียมคือ Cline ใน session
พัฒนาเดิม ไม่ใช่ผู้ตรวจอิสระ ไม่มีการแต่งชื่อผู้ตรวจ ผลตรวจ หรือหลักฐาน acceptance
และไม่มีการเปลี่ยนสถานะ P01/P02 หรืออนุมัติ setup จากเอกสารนี้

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

## ข้อมูลผู้ตรวจ — ยังไม่ได้รับ

| รายการ | ค่าปัจจุบัน |
| --- | --- |
| ชื่อหรือ identifier ผู้ตรวจ | unknown — ต้องกรอกโดยผู้ตรวจจริง |
| ความเป็นอิสระจากผู้เขียน | NOT_VERIFIED |
| วันเวลาที่ตรวจ | NOT_RUN |
| Commit และขอบเขตที่ตรวจจริง | NOT_RUN |
| วิธีตรวจ / tools / environment | NOT_RUN |
| Verdict ของ contract review | NOT_REVIEWED |
| ข้อจำกัดและ residual risks จากผู้ตรวจ | ยังไม่ได้รับ |

## Checklist สำหรับผู้ตรวจ

แต่ละรายการต้องบันทึก PASS/FAIL/BLOCKED/NOT_RUN พร้อม source revision,
file/line, วิธีตรวจ และเหตุผล ห้ามนับ checklist ที่เตรียมไว้เป็นผลผ่าน

| อ้างอิง acceptance | ประเด็นที่ต้องประเมิน | สถานะปัจจุบัน |
| --- | --- | --- |
| BFF-DEV-01 | Ownership, resource/version/digest, loopback/TLS, ทุก listener และ admin-route isolation, rollback | NOT_RUN |
| BFF-DEV-02 | Issuer/JWKS/audience/azp, ID-token กับ access-token non-overlap, effective claims และ incompatibility | NOT_RUN |
| BFF-DEV-03 | PKCE/state/nonce/callback binding, replay/fixation/rotation และ redirect allowlist | NOT_RUN |
| BFF-DEV-04 | Exact subject provisioning, disabled/unmapped/collision, tenant/project scope และ audit | NOT_RUN |
| BFF-DEV-05 | CSRF/Origin, forged headers, outages, fail-closed และ private-response caching | NOT_RUN |
| BFF-DEV-06 | Refresh/logout concurrency, timeout, expiry และสมมติฐาน residual admission 180 วินาที | NOT_RUN |
| BFF-DEV-07 | Protected token storage, atomic session limits, Redis OOM/restart และ failed logout | NOT_RUN |
| BFF-DEV-08 | แผน isolated PostgreSQL/browser/live-demo และ independent QA/security evidence | NOT_RUN |
| BFF-DEV-09 | Owned-process shutdown, scoped cleanup, credentials/session teardown และไม่กระทบบริการเดิม | NOT_RUN |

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

ขณะเตรียมไฟล์นี้: ไม่มี independent review เกิดขึ้น ไม่มี runtime acceptance
ไม่มี installation/setup/rollback authorization เพิ่ม และไม่มี package ถูกปิด DONE
ผู้รับช่วงถัดไปคือผู้ตรวจอิสระที่เจ้าของระบุ; ยังไม่ทราบชื่อหรือช่องทาง
