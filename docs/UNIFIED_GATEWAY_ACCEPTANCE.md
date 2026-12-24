# Unified Gateway — Host-Acceptance Preparation

เอกสารนี้ครอบคลุม **U9**: ชุดเตรียม checklist, record template และ pure metadata contract สำหรับ
one-gateway / three-service browser ingress ในอนาคต และ **U10**: static runtime/route binding verifier
แบบ read-only เท่านั้น. ไม่ใช่คู่มือ start Caddy, Kanbo, Lamplark, No7 API หรือ cloudflared และไม่ใช่
ผลการยอมรับ Windows host, certificate หรือ route

No7 validator/test ใน U9/U10 ต้องไม่ run Caddy, browser, shell, source build/import, service process,
network listener, tunnel, worker, notification, release, deployment หรือ external access แทน Owner/Admin
หรือ Windows host operator

## สถานะที่ห้ามเปลี่ยนด้วย U9

| Record / control | ค่าที่ต้องคงอยู่ | ความหมาย |
| --- | --- | --- |
| U9 gateway preparation | `preparation_state=blocked_pending_owner_and_host_evidence` | มีเพียง plan/slot สำหรับหลักฐานภายหลัง |
| Owner/Admin gate | `approval_state=not_recorded` | U9 ไม่บันทึกว่ามี approval แล้ว |
| Frontend source plan | ทุก component และ plan เป็น `not_collected` | ยังไม่รับรอง source/license/build ของ Kanbo หรือ Lamplark |
| Windows/Caddy host evidence | ทุก slot เป็น `not_collected` | ยังไม่ยืนยัน Windows, Caddy หรือ local CA/browser |
| Route verification | `verification_state=not_run`; WebSocket `disabled` | ยังไม่มี route/browser test |
| Gateway policy verification | `verification_state=not_run`; gateway/internal services loopback-only | ยังไม่มี listener/network test |
| Start/import/dispatch constraints | ทั้งหมด `disabled` | U9 เปิด process, import source หรือ external access ไม่ได้ |

หากมีคำขอให้ start service, render/use Caddyfile บน host, build source, trust certificate,
เปิด Cloudflare Tunnel หรือ expose port ให้หยุดก่อน: ต้องเป็น process ที่มี source/license review,
Owner/Admin approval และ host-specific acceptance แยกต่างหาก—not a field change in U9

## Contract ที่ใช้

| รายการ | ตำแหน่ง | ขอบเขต |
| --- | --- | --- |
| Gateway route contract | `docs/UNIFIED_GATEWAY_CONTRACT.md` และ `scripts/runtime_config.py` | fixed `/` → Kanbo, `/office` → Lamplark, `/api` → No7; ไม่มี route ที่สี่ |
| U9 preparation schema | `config/unified-gateway-acceptance-preparation.schema.json` | metadata/ref/digest/state เท่านั้น |
| Pure validator | `apps/api/no7_api/unified_gateway_acceptance_preparation.py` | schema semantic, canonical digest, canonical order และ disabled constraints |
| Public wrapper | `no7_api.contracts.validate_unified_gateway_acceptance_preparation` | local validation; ไม่มี I/O/runtime operation |

`ugap_*` record ผูก environment, reviewed runtime/route/release digests และ opaque references แต่
validator ไม่อ่าน config file จริง, ไม่ตรวจ source directory, ไม่ต่อ Windows host และไม่ยืนยันว่า reference
ชี้ไป artifact จริง. การยืนยันเหล่านั้นอยู่ใน external Owner/Admin acceptance process

## U10 — Static runtime/route binding verifier (read-only, still blocked)

U10 เพิ่มการเทียบแบบ deterministic ระหว่าง U9 record ที่ยัง blocked กับ runtime profile ที่ local validator
ตรวจผ่านแล้วเท่านั้น:

- `scripts/runtime_config.py … gateway-acceptance-binding` สร้าง SHA-256 จาก sanitized runtime profile และ
  fixed three-route manifest โดยจะปฏิเสธ profile ที่ `external_access_enabled=true`
- `scripts/verify_gateway_acceptance_preparation.py` อ่าน strict JSON U9 ขนาดจำกัดที่เป็น regular file
  (ไม่รับ symlink, duplicate key, NaN/Infinity หรือ identity/size ที่เปลี่ยนระหว่างเปิด/อ่าน), ตรวจ
  schema/semantic/digest ของ U9 แล้วเทียบ `environment`, route contract, external-access state, runtime
  digest และ route-manifest digest กับ config ที่เลือก
- ผลสำเร็จคืนได้เพียง `blocked_pending_owner_and_host_evidence`, `external_access_enabled=false` และ
  `host_acceptance=not_granted`; ไม่ output slot/reference/source/release digest และไม่ทำให้ gateway
  acceptance หรือ start authorization เกิดขึ้น

ตัวอย่าง local metadata check ที่อนุญาต (อ่านไฟล์เท่านั้น):

```bash
python scripts/runtime_config.py --config '<local-runtime-config>' --environment development \
  gateway-acceptance-binding
PYTHONPATH=apps/api python scripts/verify_gateway_acceptance_preparation.py \
  --config '<local-runtime-config>' --environment development \
  --preparation '<blocked-u9-preparation-record.json>'
```

U10 **ไม่** ตรวจหรือยืนยัน release manifest, source/license/build, opaque reference, Windows/Caddy/local
CA/browser evidence หรือ process/network state จริง; digest ตรงกันจึงพิสูจน์ได้แค่ static config/route
consistency ใน repository. คงต้องใช้ Owner/Admin acceptance และ host-specific authorization แยกก่อนทุก
source import/build, certificate trust, Caddy/service/tunnel start, deployment หรือ external exposure

> **ห้ามใส่ใน contract หรือ Git:** local/Windows path, source content, build artifact, package lock
> content, certificate/private key, machine serial, user name, IP/VPN detail, Caddy config output,
> token, password หรือ credential. เก็บเพียง opaque reference และ SHA-256 ของ evidence ที่ redact แล้ว
> ใน evidence system ที่ Owner อนุมัติ

## 1. Owner/Admin one-gateway approval checklist

ใช้ checklist ก่อน human decision สำหรับ **หนึ่ง environment และหนึ่ง reviewed release** เท่านั้น.
การตรวจครบไม่เปลี่ยน `approval_state=not_recorded`; approval จริงต้องเป็น external record ที่ Owner หรือ
Admin คนเดียวระบุตัวตนได้ลงนาม

| ตรวจโดย Owner/Admin | สิ่งที่ต้องตรวจ | สิ่งที่ U9 retain ได้ |
| --- | --- | --- |
| Runtime binding | environment, runtime/route/release digests และ reviewed profile ตรงกัน | opaque runtime profile ref + SHA-256 |
| Route contract | `/` Kanbo, `/office` Lamplark, `/api` No7; WebSocket ยัง disabled | fixed route-policy fields เท่านั้น |
| Source scope | Kanbo/Lamplark provenance, license, production-build review แยกกัน | opaque source/license/build refs + SHA-256 |
| Host scope | Windows gateway host เดียวและ Caddy/local-CA evidence plan ตรง environment | opaque host/evidence refs เท่านั้น |
| Safety scope | internal loopback, legacy dashboard ไม่ถูก expose, external access ยัง disabled | fixed policy/constraint states |
| Decision scope | ไม่มี source import, process start, tunnel, release/deploy หรือ reuse ข้าม environment/release | `one_environment_one_reviewed_release` |

### Owner/Admin decision record template (external, redacted)

| Field | ต้องระบุ |
| --- | --- |
| Decision record opaque reference | reference ที่ไม่เปิดเผย URL/path/credential |
| Human approver identity / role / time | evidence system ต้องตรวจได้; role เป็น `owner` หรือ `admin` |
| Bound IDs and digests | `ugap_*`, environment, runtime/route/release and source digests |
| Scope / expiry / prohibitions | environment + reviewed release เดียว; prohibition ของ start/exposure ชัดเจน |
| Decision | `hold_blocked` สำหรับ U9; host acceptance/start authorization เป็น record แยก |
| Exceptions / refusal | reason, remediation owner และ expiry; ไม่มี verbal/AI bypass |

## 2. Canonical frontend source / license / production-build template

`frontend_source_plan` มี component ตามลำดับคงที่คือ `kanbo`, `lamplark`. แต่ละ component ยังเป็น
`not_collected`; template ไม่ใช่ source import หรือ build result

| Field | ต้องคงไว้ใน U9 | สิ่งที่ human reviewer ตรวจภายนอกภายหลัง |
| --- | --- | --- |
| `component_source_sha256` | SHA-256 ของ source snapshot ที่เสนอ | snapshot ตรง reviewed release/provenance |
| `source_provenance_slot_ref` | opaque reference | source ownership/chain of custody |
| `license_review_slot_ref` | opaque reference | license/NOTICE/permission สำหรับ integration, derivative และ deployment scope |
| `production_build_slot_ref` | opaque reference | production-build review evidence—not an executed U9 build |
| Kanbo `base_path_policy` | `root_only` | Kanbo เป็น root navigation shell และไม่ claim `/office` |
| Lamplark `base_path_policy` | `office_only` | Next.js `basePath=/office`, asset/client-route compatibility |
| `collection_state` | `not_collected` | ห้ามใช้ U9 เพื่อ claim source/build review complete |

อย่าใส่ worktree/source path หรือ package source ลง record. หาก license/provenance ยังไม่ชัด ให้ report
`hold_blocked` และอย่า substitute checkout อื่น

## 3. Windows / Caddy / local-browser host evidence checklist

Windows host operator เก็บหลักฐานแบบ manual/read-only และ redact ก่อนส่ง Owner review. ทุก slot อยู่ตาม
ลำดับ canonical และยัง `not_collected` ใน U9

| Slot ID | ผู้เก็บ | หลักฐานที่ Owner จะ review ภายหลัง | ไม่ใช่หลักฐาน |
| --- | --- | --- | --- |
| `windows_gateway_host_inventory` | Windows host operator | pseudonymized host/support posture และ environment binding | serial/user/path/IP ดิบ |
| `caddy_binary_provenance` | Windows host operator | verified Caddy binary provenance/version review plan | การ start Caddy หรือ service install |
| `caddy_configuration_validation_design` | Owner/Admin + operator | planned validation ของ generated fixed gateway config | Caddy validate result ที่ U9 สร้างเอง |
| `local_ca_browser_acceptance_design` | Owner/Admin + operator | planned trusted-local-CA/browser checks | certificate trust change หรือ browser result |
| `loopback_route_and_external_boundary_design` | Owner/Admin + operator | planned `/`, `/office`, `/api` isolation and no-public-port checks | network scan/exposure result |

ก่อนอ้าง evidence slot ใน report ต้องตรวจ redaction, host/environment consistency, collector identity และ
ว่าหลักฐานไม่ได้ถูกตีความเป็น Caddy/host acceptance ก่อน Owner/Admin decision

## 4. Non-executing route and policy verification procedure

นี่เป็นการ review metadata/design เท่านั้น ไม่ใช่ test บน Windows/browser

1. อ่าน reviewed runtime/route/release bindings และ U9 plan แบบ read-only; compare digest ใน external
   evidence system โดยไม่ import source หรือ contact host
2. ตรวจ local validator ว่า route contract ถูกตรึงเป็น `/` → Kanbo, `/office` → Lamplark, `/api` → No7,
   WebSocket `disabled` และ admission helper คืน `blocked_pending_owner_and_host_evidence`
3. ตรวจ source plan ว่ามี Kanbo/Lamplark ครบตาม order, base path policy ถูกต้อง และ evidence ยัง
   `not_collected`
4. ตรวจ policy โดยไม่เปิด listener: gateway/internal services `loopback_only`, legacy dashboard
   `loopback_operator_only`, external access `disabled_pending_separate_acceptance`, verification `not_run`
5. ตรวจ constraints โดยไม่ start/import anything: gateway/service/tunnel/source import/external dispatch
   ทั้งหมด `disabled`
6. ถ้าต้องการ Caddy/browser/network test จริง ให้สร้าง separate test authorization ด้วย scope, host,
   source/release, stop condition และ evidence retention ที่ Owner/Admin อนุมัติก่อน—not this procedure

| Control | Required state | Refuse/stop when |
| --- | --- | --- |
| Browser route map | fixed three-service contract | route เพิ่ม, root shell เปลี่ยน หรือ route mapping ไม่ตรง |
| Internal visibility | gateway/services loopback-only | public listener, arbitrary upstream หรือ legacy dashboard exposure |
| WebSocket | `disabled` | WebSocket service/transport ถูกอ้างว่า ready |
| External ingress | disabled pending separate acceptance | tunnel/public host/access policy ถูกเปิดหรือ claimed as tested |
| Source/build | evidence not collected | source/path/build output/license conclusion ถูก claim ว่าผ่าน |
| Process controls | all disabled | Caddy/service/tunnel/source import/external dispatch starts or is requested |

## 5. Acceptance report template and explicit stop criteria

รายงานนี้เป็น **external human-facing report** เท่านั้น. ไม่มี U9 field ที่เปลี่ยน state ของ runtime,
certificate, source, gateway หรือ external access. Default/required disposition คือ
`hold_blocked_pending_gateway_host_acceptance`

### Acceptance report skeleton

| Section | ต้องมี | Rule |
| --- | --- | --- |
| Identity | report opaque ref, author/reviewer identities/roles, issued time | no credential/private local detail |
| Binding | `ugap_*`, environment, runtime/route/release/source digests | mismatch = stop |
| Owner/Admin gate | decision-record reference, scope, expiry/status | U9 remains `approval_state=not_recorded` |
| Frontend source | Kanbo/Lamplark provenance/license/build opaque refs + redaction attestation | missing/unclear = stop |
| Host evidence | five slot refs, collector/time/redaction status | missing/stale/non-redacted = stop |
| Route/policy review | three paths, WebSocket disabled, loopback/external-disabled values | loosened control = stop |
| Exceptions | exception ref, owner, expiry, remediation | no implied waiver/bypass |
| Disposition | `hold_blocked_pending_gateway_host_acceptance` | starts nothing and retains all disabled states |

### Stop immediately and retain blocked state

Stop the acceptance flow if any condition is true:

- Owner/Admin approval is absent, unverifiable, expired, out of environment/release scope or conflicts with a digest
- runtime, route, release or Kanbo/Lamplark source identity/digest does not match
- canonical source provenance, license or derivative/deployment permission is missing, unclear or unreviewed
- a source/build/host evidence artifact reveals path, source content, certificate/private key, token, credential or
  other non-redacted sensitive data
- any of the five Windows/Caddy/local-CA/route-boundary slots is missing, stale, unredacted or tied to another host
  or environment
- route map changes, WebSocket is enabled, listener/internal-service policy is not loopback-only, legacy dashboard
  is exposed, or external access is enabled/claimed as tested
- any request uses this preparation record as authority to start a service/tunnel, import source, trust a certificate,
  publish, deploy or deliver externally

A later host-specific gateway acceptance or start authorization requires a **new separately approved process and
record**. It cannot be inferred from a passing local validator, a completed checklist, or a generated Caddyfile

## Local metadata validation (permitted)

The following validates only schema/semantic guards in the local repository. It does not access Windows, Caddy,
Kanbo, Lamplark, No7 API, a browser, a certificate store or network listener:

```bash
PYTHONPATH=apps/api .venv/bin/python -m pytest -q \
  apps/api/tests/test_unified_gateway_acceptance_preparation.py
```

Passing local tests proves only that the preparation contract rejects unsafe claims. It does **not** prove source
license, production build, Caddy installation, local CA trust, browser routing, host acceptance or gateway readiness
