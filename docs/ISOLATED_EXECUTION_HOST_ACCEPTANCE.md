# U5 Isolated Execution — Host-Acceptance Preparation

เอกสารนี้คือ **U8**: ชุดเตรียม checklist, record template และ pure metadata contract
สำหรับเก็บหลักฐานของ U5 isolated-execution pilot ในอนาคตเท่านั้น ไม่ใช่คู่มือเปิด worker
และไม่ใช่ผลการยอมรับ host. No7, validator และ test ใน batch นี้ต้องไม่ run Docker Desktop,
WSL2, container, worker/model, shell command, source checkout/mount, network rule, secret injection,
GitHub, release, deployment, notification หรือ delivery action แทน Owner/Admin หรือ Windows host operator

## สถานะที่ห้ามเปลี่ยนด้วย U8

| Record / control | ค่าที่ต้องคงอยู่ | ความหมาย |
| --- | --- | --- |
| U5 `isolated-execution-readiness` | `execution_state=blocked_pending_host_acceptance` | ยังไม่มี worker admission หรือ pilot |
| U5 host acceptance | `host_acceptance_state=unverified` | ยังไม่มี host attestation/acceptance result |
| U8 `isolated-execution-acceptance-preparation` | `preparation_state=blocked_pending_owner_and_host_evidence` | มีเพียงแผนและช่องเก็บหลักฐาน |
| Owner/Admin pilot gate | `approval_state=not_recorded` | U8 ไม่ถือว่ามีผู้อนุมัติแล้ว |
| Canonical source plan | evidence `not_collected`; license/worktree decision `not_recorded` | ยังไม่มีข้อสรุป license หรือ worktree |
| Host evidence slots | ทุก slot เป็น `not_collected` | ไม่ claim ว่า Windows/Docker/WSL2/virtualization ผ่าน |
| Policy verification | `verification_state=not_run` | ยังไม่มี isolation-control test |
| Runtime constraints | worker/source mount/external dispatch `disabled`; worker สูงสุด 1; retry 0 | ไม่มี execution capability |

หากมีผู้ต้องการ start process, mount source หรือ run host test ให้หยุดก่อน: ต้องมี U5 pilot
approval แยกต่างหากตามหลักฐานจริง ไม่ใช่แก้ค่าใน U8 record

## Contract และขอบเขตข้อมูล

| รายการ | ตำแหน่ง | ขอบเขต |
| --- | --- | --- |
| U5 readiness | `config/isolated-execution-readiness.schema.json` | immutable batch/policy ที่ blocked เท่านั้น |
| U8 preparation | `config/isolated-execution-acceptance-preparation.schema.json` | slot/ref/digest/state ที่ยังไม่เก็บหรือยอมรับ evidence |
| Pure validator | `apps/api/no7_api/isolated_execution_acceptance_preparation.py` | schema semantic, canonical digest, slot order และ disabled constraints เท่านั้น |
| Public wrapper | `no7_api.contracts.validate_isolated_execution_acceptance_preparation` | local validation เท่านั้น ไม่มี runtime/host operation |

`uiap_*` record ผูก `uir_*` readiness ID และ readiness digest ที่ review แล้ว แต่ validator ไม่อ่าน database,
ไม่ดู Windows host และไม่ยืนยันว่า opaque reference ชี้ไป artifact จริง. การตรวจความถูกต้องของ evidence
เป็นหน้าที่ของ Owner/Admin acceptance process ภายนอก contract

> **ข้อมูลที่ห้ามใส่ใน contract หรือ Git:** Windows/local path, source content, license document เต็ม,
> machine serial, user name, IP/VPN detail, registry output, token, password, cloud credential หรือ secret.
> เก็บเฉพาะ opaque reference และ SHA-256 digest ของ artifact ที่ redact แล้วใน evidence system ที่ Owner อนุมัติ

## 1. Owner/Admin isolated-execution-pilot approval checklist

ใช้ checklist นี้ก่อนมีการตัดสินใจโดยมนุษย์สำหรับ immutable batch เดียว. การติ๊กครบไม่ได้เปลี่ยน
`approval_state=not_recorded`; บันทึก approval จริงต้องเป็น record ภายนอกและต้องมี Owner หรือ Admin
คนเดียวที่ระบุตัวตนได้เป็นผู้ลงนาม

| ตรวจโดย Owner/Admin | สิ่งที่ต้องตรวจ | ต้อง retain ใน U8 |
| --- | --- | --- |
| Binding | `uiap_*`, `uir_*`, tenant/project/work-item/plan/work-package และ digests ตรงกัน | readiness binding + canonical source digest เท่านั้น |
| Immutable scope | batch เดียว, scope แคบ, ไม่มี reuse ข้าม batch/project/tenant | `approval_scope=one_approved_immutable_batch` |
| Source/provenance | canonical source, provenance และ SHA-256 ชัดเจน | opaque slot ref + digest; ไม่มี source/path |
| License/permission | license และสิทธิ์ใช้ template/derivative อนุญาต scope ที่เสนอ | `license_decision_state=not_recorded` จนกว่าจะมี external review |
| Worktree | worktree ที่เสนอแยกจาก canonical source และไม่มี secret/customer data/asset ที่ไม่มีสิทธิ์ | `worktree_approval_state=not_recorded` และไม่มี mount |
| Safety scope | ไม่มี merge, deploy, release, external dispatch, production หรือ autonomous retry | dispatch disabled, retry 0 |
| Expiry/exception | scope, expiry และ exception มี owner ของความเสี่ยงชัดเจน | ไม่เขียน approval/exception outcome ลง U8 |

### Owner/Admin decision record template (external, redacted)

| Field | ต้องระบุ |
| --- | --- |
| Approval record opaque reference | reference ที่ไม่เปิดเผย URL/path/credential |
| Human approver identity / role / time | identity ที่ evidence system ตรวจได้; role เป็น `owner` หรือ `admin` |
| Bound IDs and digests | `uiap_*`, `uir_*`, tenant/project/work-item/plan/work-package, readiness/source/plan digest |
| Authorized scope | immutable batch เดียว, expected expiry และ explicit prohibitions |
| Decision | `hold_blocked` สำหรับ U8; U5 pilot authorization ต้องเป็น record แยกนอก U8 |
| Exceptions / refusal | ระบุ reason และ stop owner; ไม่มี bypass จาก verbal/AI instruction |

## 2. Windows host evidence checklist

Windows host operator เก็บหลักฐานแบบ manual/read-only ที่ redact แล้วเท่านั้น. Slot ต้องอยู่ตามลำดับ
canonical ด้านล่างและยังเป็น `not_collected` ใน U8; checklist นี้ไม่สั่งให้เปิด Docker Desktop,
WSL2 หรือ virtualization

| Slot ID | ผู้เก็บ | หลักฐานที่ Owner จะ review ภายหลัง | ห้ามบันทึก | U8 state |
| --- | --- | --- | --- | --- |
| `windows_host_inventory` | Windows host operator | host identity ที่ pseudonymized, OS/support posture และ relationship กับ target environment | user/serial/path/IP | `not_collected` |
| `docker_desktop_state` | Windows host operator | Docker Desktop prerequisite/state evidence ที่ redact แล้ว | output ที่มี path/token/registry credential | `not_collected` |
| `wsl2_state` | Windows host operator | WSL2 prerequisite/state evidence ที่ redact แล้ว | distro home path, user, source path | `not_collected` |
| `virtualization_state` | Windows host operator | virtualization prerequisite/state evidence ที่ redact แล้ว | firmware serial/config dump ที่ sensitive | `not_collected` |
| `isolation_control_test_design` | Owner/Admin + host operator | test design สำหรับ proving controls ในอนาคต—not a test result | command, network target, source content, secret | `not_collected` |

ก่อนอ้าง slot ใดใน external acceptance report ให้ตรวจว่า artifact ถูก redact, host reference สอดคล้องกัน,
ได้รับการเก็บโดย operator ที่เหมาะสม และไม่มี evidence ใดถูกนำมาแทน host acceptance ที่ยังไม่เกิดขึ้น

## 3. Canonical source, license และ approved-worktree acceptance-record template

`canonical_source_plan` เป็น **template binding** ไม่ใช่ source/license/worktree acceptance result.
ค่าทุกช่องด้านล่างต้องอ้าง artifact ภายนอกแบบ opaque เท่านั้น และไม่อนุญาต path, source content หรือ credential

| Field ใน U8 | ค่า/สถานะที่ต้องคงไว้ | ข้อมูลที่ Owner ต้องตรวจภายนอกในอนาคต |
| --- | --- | --- |
| `canonical_source_sha256` | SHA-256 ของ canonical source ที่ผูกกับ immutable batch | digest ตรงกับ U5 readiness/batch และ source ที่ได้รับอนุญาต |
| `source_provenance_slot_ref` | opaque reference | chain of custody/provenance ของ canonical source |
| `license_review_slot_ref` | opaque reference | license, NOTICE และ permission สำหรับ pilot/derivative/publishing scope |
| `approved_worktree_slot_ref` | opaque reference | worktree identity ที่แยกได้และ policy/redaction review แล้ว—not a local path |
| `collection_state` | `not_collected` | ห้ามเปลี่ยนใน U8 เพื่ออ้างว่าหลักฐานพร้อม |
| `license_decision_state` | `not_recorded` | License conclusion ต้องอยู่ใน external review record |
| `worktree_approval_state` | `not_recorded` | Worktree approval ต้องอยู่ใน external Owner/Admin record |

### External acceptance-record skeleton (ยังไม่ใช่ authorization)

| Field | Placeholder / rule |
| --- | --- |
| Record reference / created time | externally issued opaque reference; timestamp with timezone |
| Batch and U5/U8 binding | immutable batch ref, `uir_*`, `uiap_*`, project scope และ digests |
| Canonical source provenance | redacted artifact ref + SHA-256; no source checkout/path |
| License review | redacted review ref, reviewer identity, conclusion/expiry held outside U8 |
| Approved worktree review | opaque worktree ref, reviewer identity, isolation/redaction findings; no mount is performed |
| Disposition | `hold_blocked` unless a separately authorized U5 pilot process says otherwise |
| Redaction confirmation | confirms no secret/path/source content is in the report or references |

## 4. Non-executing verification procedure

ขั้นตอนนี้ตรวจเฉพาะ policy design และ metadata; **ไม่** เป็น isolation-control test บน host

1. อ่าน U5 readiness record ที่ review แล้วและ U8 plan แบบ read-only; compare tenant/project/work-item,
   plan/work-package IDs, readiness digest และ canonical-source digest ใน external evidence system
2. ตรวจว่า U8 validator ยอมรับเฉพาะ `acceptance_preparation_only` และ admission helper คืน
   `blocked_pending_owner_and_host_evidence`; ผลนี้ไม่ใช่ worker admission
3. ตรวจ policy fields ต่อไปนี้โดยไม่เปิด runtime หรือ policy engine: network/shell `deny_by_default`,
   secrets `deny`, source mount `approved_worktree_only`, verification `not_run`
4. ตรวจ execution constraints โดยไม่ start anything: max worker `1`, retry `0`, worker start/source mount/
   external dispatch ทั้งหมด `disabled`
5. ตรวจ slot ordering, redaction requirement, owner/admin checklist และ stop criteria; หากข้อใดขาดให้บันทึก
   `hold_blocked` ใน external report และไม่ run host test
6. เตรียม `isolation_control_test_design` สำหรับ review ภายหลังเท่านั้น. หากจะทดสอบจริง ต้องมี separate
   approval, bounded scope และ evidence plan ที่ Owner/Admin อนุมัติก่อน—not this procedure

| Control | ค่า required | Failure/refusal condition |
| --- | --- | --- |
| Network | `deny_by_default` | allow-list, URL, network target หรือ rule ที่ไม่ได้อนุมัติ |
| Shell | `deny_by_default` | command/terminal/runner field หรือ suggestion to execute |
| Secrets | `deny` | secret reference/value/injection/read request |
| Source policy | `approved_worktree_only` | canonical source path, arbitrary source, checkout หรือ mount request |
| Concurrency | 1 worker, 0 retry | count > 1, retry > 0 หรือ scheduler claim |
| Runtime/delivery | all disabled | worker/container/start, source mount, external dispatch/publish/notify |

## 5. Acceptance report template และ explicit stop criteria

ใช้ report นี้เป็น **human-facing external report** เท่านั้น. U8 report ไม่มี field ที่เปลี่ยน U5
`execution_state` หรือ `host_acceptance_state`; default/required disposition คือ
`hold_blocked_pending_host_acceptance`

### Acceptance report skeleton

| Section | ต้องมี | Rule |
| --- | --- | --- |
| Identity | report opaque ref, author/reviewer identities/roles, issued time | no credential or private local detail |
| Binding | `uiap_*`, `uir_*`, batch/work scope, readiness/source/plan digests | mismatch = stop |
| Owner/Admin gate | decision-record reference and expiry/status | U8 itself remains `approval_state=not_recorded` |
| Source/license/worktree | three opaque refs, digest comparison, redaction attestation | missing/unclear = stop |
| Host evidence | all five canonical slot refs, collector/time/redaction status | missing/non-redacted = stop |
| Policy review | all values from section 4 and test-design review status | any loosened control = stop |
| Exceptions | exception reference, owner, expiry, remediation | no implied waiver or bypass |
| Disposition | `hold_blocked_pending_host_acceptance` | retain U5 blocked/unverified states and start nothing |

### Stop immediately; retain `blocked_pending_host_acceptance`

Stop the acceptance flow and keep the U5 readiness state blocked if **any** condition below is true:

- Owner/Admin approval is absent, not independently verifiable, out of scope, expired or conflicts with the batch
- readiness, source, plan, work-package, tenant or project digest/identity does not match
- canonical source provenance/license/derivative permission is missing, unclear or unreviewed
- approved worktree is not independently identified, is not approved, contains prohibited content, or its evidence
  contains a local path/source/credential
- any Windows/Docker Desktop/WSL2/virtualization/isolation-design slot is missing, stale, unredacted or tied to
  a different host
- network/shell/secrets/source-mount policy is loosened, verification is misrepresented as run, worker count is not
  one, retry is not zero, or any runtime/external-dispatch flag is enabled
- a request is made to use the preparation record as approval to start a worker, mount source, run a container,
  mutate Kanbo, merge, release, deploy or deliver externally

A later decision to run a narrowly scoped U5 pilot requires a **new, separately approved process and record**.
It cannot be inferred from a passing local validator or a completed checklist, and it cannot mutate this U8 plan
into an acceptance result.

## Local metadata validation (permitted)

The following validates only schema/semantic guards in the local repository; it does not contact a Windows host
or operate Docker/WSL2:

```bash
PYTHONPATH=apps/api .venv/bin/python -m pytest -q \
  apps/api/tests/test_isolated_execution_acceptance_preparation.py
```

Passing local tests proves only that the blocked preparation contract rejects unsafe claims. It does **not** prove
Docker Desktop, WSL2, virtualization, source permission, human approval, host acceptance or U5 pilot readiness
