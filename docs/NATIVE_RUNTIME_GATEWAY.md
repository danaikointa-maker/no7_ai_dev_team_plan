# Native Windows Gateway, Cloudflare Tunnel และ VM100

เอกสารนี้เป็นคู่มือปฏิบัติการประกอบของ roadmap หลักใน `01_MASTER_BLUEPRINT.md`,
`02_PHASE_PLAN.md` และ `IMPLEMENTATION_BACKLOG.md` ไม่ใช่ roadmap ชุดที่สอง. Contract ว่า browser
เข้า gateway เดียวแล้ว route ไป Kanbo/Lamplark/No7 อยู่ใน
[`UNIFIED_GATEWAY_CONTRACT.md`](UNIFIED_GATEWAY_CONTRACT.md). ค่าที่ติดตามได้
ใน repository อยู่ใน `config/runtime.example.json`; operator ต้องคัดลอกเป็น
`config/runtime.local.json` ซึ่งถูก ignore และห้าม commit.

## สถานะจริง ณ จุดนี้

โค้ดที่มีอยู่แล้วใน repository:

- `scripts/runtime_config.py` ตรวจ config แบบ fail-closed และ generate Caddyfile/Cloudflare Tunnel
  config โดยไม่ start process;
- `scripts/verify_frontend_gateway.py` audit source ของ Kanbo/Lamplark แบบอ่านอย่างเดียว;
- `scripts/check-environment.ps1`, `setup.ps1`, `setup-gateway.ps1`, `setup-tunnel.ps1`,
  `start.ps1`, `stop.ps1`, `restart.ps1`, `test.ps1`, `doctor.ps1` และ `status.ps1` เป็น native
  Windows automation; และ
- Caddy route ที่ generate มี `/` ไป Kanbo, `/office` ไป Lamplark, `/api/v1` คง prefix ให้ FastAPI,
  `/api` อื่นไป Kanbo server APIs,
  และปิด `/ws` ด้วย 404 จนกว่าจะมี WebSocket ที่ยืนยันตัวตนได้จริง.

สิ่งที่ **ยังไม่เกิดขึ้น**: ไม่มีการติดตั้ง Caddy/cloudflared, ไม่มี trusted certificate บน
Windows, ไม่มี tunnel ที่ start, ไม่มี Cloudflare DNS/Access change, ไม่มี service หรือ firewall
change, ไม่มี VM100 deployment, ไม่มี public URL ที่ตรวจสอบได้, และไม่มี Network Settings UI ใน
Kanbo. ทุก profile ใน example จึงตั้ง `external_access_enabled` เป็น `false`.

## ขอบเขตและบทบาท

| ส่วน | เจ้าของความจริง | URL/พอร์ตภายใน | กติกา |
| --- | --- | --- | --- |
| Kanbo | human project/task/approval state และ primary navigation shell | `127.0.0.1:3000` | ได้รับ route `/`; ไม่มี AI mutation ที่ข้าม approval |
| Lamplark | derived AI Virtual Office/presence state | `127.0.0.1:3001` | ได้รับ `/office`; ต้อง build ด้วย `basePath=/office` |
| No7 FastAPI | OIDC, RBAC, tenant isolation, audit, policy, projection boundary | `127.0.0.1:8000` | ได้รับ `/api/v1` โดย path ไม่ถูก strip |
| Legacy dashboard | operator viewer เดิม | `127.0.0.1:5173` | ไม่อยู่ใต้ public gateway ในแผนนี้ |
| PostgreSQL / Redis | durable data และ readiness/limiter | `127.0.0.1:5432`, `127.0.0.1:6379` | ไม่มี Caddy route และห้ามเปิด public |
| Caddy | HTTPS gateway เดียว | `127.0.0.1:8080` (staging `8081`) | listen loopback เท่านั้น |
| cloudflared | public ingress เฉพาะหลังผ่าน acceptance | เชื่อม `https://localhost:8080` | ไม่มี router port forwarding |

FastAPI คงเป็น authoritative backend; Cloudflare Access เป็นชั้น external access เพิ่มเติม ไม่แทน
OIDC/RBAC/tenant check ใน backend. Caddy เป็น reverse proxy ไม่ใช่ identity provider และไม่ควร trust
forwarded identity header ที่ผู้ใช้ส่งมาเอง.

## Python selection และ startup rollback

Windows lifecycle/config/diagnostic/test scripts ใช้ `Get-No7Python` ร่วมกัน:
เลือก `.venv/Scripts/python.exe` ใน project root ก่อน; ถ้ามี directory `.venv` แต่ไม่มี interpreter
จะหยุดแบบ fail-closed ไม่ fallback เงียบ ๆ. หากยังไม่มี `.venv` จะหา native application
`py` แล้ว `python` ตามลำดับเพื่อให้ config-only setup ยังทำได้. การพบ executable ไม่ยืนยัน
version หรือ dependencies; ต้องเตรียม environment จาก lockfile และตรวจชุด backend แยก.
API process ใช้ resolver นี้หลังตรวจ approved command template โดยไม่รับ arbitrary executable path จาก config.

เมื่อ startup ล้ม จะ cleanup เฉพาะรายการที่ start สำเร็จและบันทึกในรอบนั้นจากท้ายมาหน้า;
stop failure จะแจ้ง warning และทำรายการที่เหลือต่อ. cleanup/log failure ไม่กลบ original startup error.
offline regression ใช้คำสั่งต่อไปนี้ (PowerShell 7 ต้องอยู่บน PATH):

```powershell
python -B -m unittest discover -s apps/api/tests -p test_native_lifecycle_execution.py -v
```

test ใช้ mocks และ rollback catch จาก source จริง ไม่ start/stop service หรือแตะฐานข้อมูล.
ไม่ใช่ host acceptance ของ process ownership/tree cleanup; บนเครื่องที่ไม่มี PowerShell 7 จะ skip.
หาก execution policy ปฏิเสธ module ให้หยุดขอ operator review/signing หรือ scoped unblock;
ห้ามเปลี่ยน ExecutionPolicy หรือ bypass โดยอัตโนมัติ.

## Central runtime configuration

`runtime.example.json` มีสาม profile ที่แยก hostname, gateway port, source location, managed
process, dependency และ security origin อย่างชัดเจน:

| Profile | Local URL | Public hostname ที่ตั้งใจใช้ | Gateway port | สถานะ default |
| --- | --- | --- | --- | --- |
| development | `https://localhost:8080` | `officer-dev.youridea168.com` | 8080 | local-only |
| staging | `https://localhost:8081` | `officer-stage.youridea168.com` | 8081 | local-only |
| production | `https://localhost:8080` บน VM100 | `officer.youridea168.com` | 8080 | local-only |

ทุก web service ถูก validator บังคับให้ bind `127.0.0.1`; gateway/public hostname และ port ของแต่ละ
profile รวมถึง PostgreSQL/Redis ถูก pin ตามตารางเพื่อไม่ให้ local config เปลี่ยน route ไป service อื่น. AI server
อนุญาตเพียง private/loopback address และค่า default ยังไม่มี health port ที่ได้รับอนุญาต จึงแสดง
`not configured` แทนการเดาให้เป็น healthy.

Staging ใช้ internal loopback ports 3100/3101/8100/5174/5433/6380 เพื่ออยู่พร้อม production ได้; production
และ development คง baseline 3000/3001/8000/5173/5432/6379. Caddy administration API ถูกปิด (`admin off`)
โดยเจตนา: ไม่มี local unauthenticated control surface; การเปลี่ยน gateway ต้องมาจาก config ที่ review แล้วและ
restart เฉพาะ unit ที่ได้รับอนุมัติเท่านั้น. ตัว validator ไม่รับ executable อิสระ: command
ของ Kanbo/Lamplark/dashboard ยอมรับเพียง `npm` และ API ยอมรับเพียง Python launcher พร้อม argument template
ที่ fixed ตาม host/port ของ profile และ working directory ต้องตรงกับ path Kanbo/Lamplark/API/dashboard ที่
กำหนดภายใน reviewed release; Caddy กับ cloudflared ถูกสร้างโดย fixed plan ภายในเท่านั้น จึงใส่เป็น service
command เพื่อ bypass external gate ไม่ได้. Environment
ของแต่ละ service ก็ allow-list เป็นค่าคงที่ที่ review แล้ว (เช่น `NODE_ENV=production`, `PYTHONPATH=apps/api`,
`NEXT_PUBLIC_NO7_API_BASE=/api`) และห้าม override `PATH`, `COMSPEC`, `PYTHONHOME`, `NODE_OPTIONS` หรือ process-resolution
variable อื่น. PowerShell scripts quote validated argv values
ตาม Windows command-line rules และไม่ใช้ string shell evaluator.

## Native Windows installation: ขั้นที่ทำได้แล้ว

ทำบน Windows Notebook ใน PowerShell ปกติ (ยกเว้นขั้น trust certificate ที่ต้อง elevated):

```powershell
Set-Location D:\project_backup\no7_ai_dev_team_plan
.\scripts\setup.ps1 -Environment development
.\scripts\check-environment.ps1 -Environment development -AsJson
```

คำสั่งแรกสร้าง `config/runtime.local.json` หากยังไม่มี และสร้าง `.runtime` ที่เป็น local state เท่านั้น.
คำสั่งไม่ติดตั้ง package, ไม่ start service, ไม่สร้าง tunnel และไม่เปิด port ผ่าน firewall. แก้ local config
หลังจากตรวจ source path, credentials ที่เก็บนอก repository, OIDC redirect URI และ dependency ของ
environment นั้นแล้ว.

เมื่อ operator ติดตั้ง **Caddy native Windows binary ที่เชื่อถือได้** ไว้บน `PATH` แล้ว ให้ generate และ
validate gateway ก่อน:

```powershell
.\scripts\setup-gateway.ps1 -Environment development
```

หลัง Caddy configuration ถูก review และต้องการให้ browser trust `https://localhost:8080` จริง จึงเปิด
PowerShell แบบ Administrator แล้ว run:

```powershell
.\scripts\setup-gateway.ps1 -Environment development -TrustLocalCA
```

ขั้นนี้ใช้ Caddy local CA เท่านั้น: private key ยังคงอยู่ใน Caddy data directory; script คัดลอกเฉพาะ
public root certificate ไป `.runtime/caddy/pki/authorities/local/root.crt` เพื่อเป็น `caPool` ของ cloudflared. ห้ามคัดลอก
private key เข้า repository หรือแชร์ผ่าน chat/documentation.

`status.ps1` ใช้ HTTP, TCP และ TLS probes จริง; หากไม่มี service, CA ไม่ trusted, port ไม่ได้ตั้งค่า หรือ
connection ล้มเหลว มันรายงาน failure/not configured แทน connected. `-WriteStatusFile` เขียนรายงานแบบ atomic
ไป `.runtime/status/<environment>.json` ตาม `config/network-status.schema.json`; `automation_logs` ในรายงานคือ
log ของ lifecycle script ที่ project เป็นเจ้าของเท่านั้น ไม่ได้อ้างว่าเป็น Cloudflare/Caddy connection log.
output นี้เป็น contract read-only สำหรับ Network and Cloudflare Settings UI ใน Kanbo ในงานถัดไป ไม่ใช่ data จำลอง
และไม่ใช่ช่องทางให้ browser สั่ง process.

`start.ps1` audit source/license/basePath, production build marker, generated Caddyfile และ port ownership ก่อน
start เฉพาะ process ที่ profile ระบุ. `stop.ps1`/`restart.ps1` ใช้ PID record พร้อม process start time และหยุด
เฉพาะ process tree ที่ script เริ่มเอง; listener/service/tunnel อื่นจึงไม่ถูกยึด ownership. `test.ps1` รัน Python
regression, source audit และ Node 22 frontend tests เมื่อ source ถูกอนุมัติ; `doctor.ps1` รวบรวม diagnostics
แบบอ่านอย่างเดียว. ทั้งชุดต้องใช้ PowerShell 7+ บน Windows และยังไม่เคย execute บน Windows/VM100 ในงานนี้.

## Caddy routing contract

Caddyfile ที่ generate มี route order ดังนี้:

1. source map และ Next development hot-reload path ถูกตอบ 404;
2. `/api` และ `/api/*` ส่งไป FastAPI โดยไม่ rewrite prefix และมี `Cache-Control: no-store`;
3. `/ws` และ `/ws/*` ตอบ 404 จนกว่าจะมี authenticated WebSocket service;
4. `/office` และ `/office/*` ส่งไป Lamplark; และ
5. route ที่เหลือส่งไป Kanbo เป็นลำดับสุดท้าย.

Lamplark ต้องตั้ง `basePath: "/office"` ใน Next config และต้อง audit static asset ที่ root-relative
ก่อน deploy. การใช้ basePath ทำให้ Next asset namespace เป็น `/office/_next` จึงไม่ชน Kanbo ที่ `/_next`.
Browser code ต้องเรียก FastAPI ผ่าน `/api` relative URL เท่านั้น; ห้าม hardcode localhost หรือ IP ของ
VM100 ใน client code.

## Cloudflare Tunnel และ TLS gate

`setup-tunnel.ps1` เป็น **config validation only**; มันไม่ install/start/stop/restart Windows service,
ไม่ยึด ownership ของ tunnel อื่น และไม่แก้ Cloudflare account. Script จะปฏิเสธจนกว่าจะครบทุกข้อ:

1. local config ของ profile นั้นเปิด `external_access_enabled` หลังจาก security acceptance;
2. profile บังคับ Cloudflare Access;
3. operator พิมพ์ public hostname ตรงกับ profile;
4. มี cloudflared native binary;
5. public Caddy root certificate สำหรับ `caPool` มีอยู่; และ
6. credential file path เป็น absolute path ที่ local config ระบุและ validator บังคับให้อยู่นอก project/repository.

generated ingress ใช้ค่าที่สำคัญดังนี้:

- service: `https://localhost:8080` (หรือ staging port ของ profile);
- `originServerName: localhost` เพื่อ match certificate จาก Caddy internal CA;
- `httpHostHeader` เป็น public hostname ของ profile เพื่อให้ Caddy route host นั้นได้;
- `caPool` ชี้ public Caddy root certificate; และ
- `noTLSVerify: false` เสมอ.

ก่อนให้ traffic external ต้องสร้าง DNS route และ Cloudflare Access application/policy ในบัญชีที่ได้รับ
อนุญาต, ยืนยันว่าผู้ไม่ผ่าน Access ถูก block, และเก็บ evidence ใน acceptance record. ห้ามใช้
`noTLSVerify`, ห้าม router port forwarding, และห้าม expose 3000/3001/8000/5173/5432/6379/MCP โดยตรง.

## Development, staging และ VM100 production

### Development notebook

Kanbo และ Lamplark เป็น native production builds บน Notebook; FastAPI development service อาจอยู่บน
VM100 ได้ แต่ต้องเข้าผ่าน secure LAN policy หรือ SSH forwarding ที่ bind `127.0.0.1:8000` เท่านั้น.
Notebook ไม่ควร route browser ไปยัง private VM100 address โดยตรง. Credentials ที่ inject นอก repository ต้อง
ชี้ database `no7_development` (หรือ owner-approved equivalent) และ Redis namespace ที่แยกจาก staging/production;
h้ามเขียน development data ไป database/Redis production. VM100 development-data provisioning ยังไม่ได้ run
เพราะยังไม่มี approved SSH/resource evidence.

### Staging VM100

staging ใช้ domain `officer-stage.youridea168.com`, gateway port 8081, root
`/opt/no7-officer-stage`, systemd target `no7-officer-staging.target` และ service account `no7staging`.
เพื่อรันพร้อม production โดยไม่ชนกัน profile staging กำหนด Kanbo 3100, Lamplark 3101, API 8100,
legacy dashboard 5174, PostgreSQL 5433 และ Redis 6380 ทุกตัว bind loopback. Runtime/approval/credential
files อยู่ใต้ `/etc/no7-officer/staging`, release/current/runtime state อยู่ใต้ staging root และ backup อยู่
`/var/backups/no7-officer/staging`; ห้าม reuse database, Redis namespace, credentials หรือ approval ของ
production. ก่อน enable tunnel ต้อง run integration, security และ acceptance tests บน production frontend build.
การมี profile/unit ใน config ไม่ได้หมายความว่ามี VM100 service, DNS, database หรือ tunnel.

### Production VM100

production target คือ `/opt/no7-officer` บน VM100 และ `officer.youridea168.com`, target
`no7-officer.target` และ service account `no7officer`. มันคง default loopback ports Kanbo 3000,
Lamplark 3001, API 8000, legacy dashboard 5173, PostgreSQL 5432 และ Redis 6379. Runtime/approval/credential
files อยู่ใต้ `/etc/no7-officer/production` และ backup อยู่ `/var/backups/no7-officer/production`.
ทุก application service ต้องรันบน VM100 แบบ loopback and be managed by scoped systemd units; Notebook ต้องไม่เป็น dependency.
Repository มี `server-setup.sh`, `deploy.sh`, `rollback.sh`, `health-check.sh`, `backup.sh`,
`deployment_gate.py` และ `infra/systemd/no7-officer-*` แล้ว แต่ยังเป็น **unexecuted scaffold**: ไม่มี SSH
credential/VM100 resource inventory, ไม่มี package installation, ไม่มี unit install/start, ไม่มี release symlink,
ไม่มี database backup และไม่มี public tunnel change เกิดขึ้นในงานนี้.

VM100 scripts map `staging` only to `/opt/no7-officer-stage/releases/<release-id>` and `production` only to
`/opt/no7-officer/releases/<release-id>`; each has its own atomic `current` symlink. ก่อน `server-setup`,
`deploy`, `rollback` หรือ `health-check` ใช้ release นั้น script จะ require release directory เป็น real directory,
ทุก path ใน release ต้อง owner `root` และไม่มี path ที่ group/other writable (`find -xdev ! -uid 0` และ
`-perm /022`). `<root>`, `releases` และ `runtime` ต้องเป็น root-controlled directory. `server-setup.sh` ให้
service group มีเพียง read/traverse (`chgrp -R` + `chmod -R g=rX`) หลัง verify เพื่อรัน artifact ได้ แต่ไม่มี
สิทธิ์เขียน release/current หรือ gateway/tunnel input: Caddyfile เป็น `root:<service-user> 0640` ใต้
`<root>/runtime/gateway`; service เขียนได้เฉพาะ Caddy state ใต้ `<root>/runtime/caddy`. Windows
`deploy-staging.ps1`/`deploy-production.ps1` call only the selected reviewed release's fixed `deploy.sh` command through
strict known-host SSH ไปยัง private VM100 IP และ SSH user ที่ Owner ระบุเมื่อสั่งงาน; scripts ไม่ upload source,
ไม่ disable host-key verification และไม่รับ arbitrary remote shell. `deploy.sh`/`rollback.sh` require `--apply`,
root via approved sudo policy, root-owned mode-600 external approval JSON under the matching
`/etc/no7-officer/<environment>/approvals/` directory, reviewed `RELEASE_MANIFEST.json`, exact commit match,
source-license approval, approval ที่มีอายุไม่เกิน 24 ชั่วโมงและยังไม่หมดอายุ, และ local health check. Script
canonicalize และยอมรับ approval เฉพาะชื่อ `.json` ที่อยู่ใต้ approval directory ของ environment ที่เลือก ไม่รับ
path ข้าม staging/production. Initial selection ของ `current` ต้องเพิ่ม `--initial-deployment`; failure ของ transaction จะ restore prior project-owned release
หรือ remove initial pointer แล้ว stop เฉพาะ `no7-officer-*` units. Tunnel อยู่ นอก target และ scripts ไม่
enable/start `no7-officer-tunnel.service`; tunnel ต้องผ่าน Cloudflare approval แยกต่างหาก. `backup.sh` require
`--apply` และอ่านเฉพาะ root-owned mode-600 PostgreSQL environment file ด้วย parser ที่ไม่ `source`/`eval`;
password ไม่ผ่าน command line หรือ stdout.

Caddy unit ของ VM100 กำหนด `XDG_DATA_HOME` แยกตาม environment: production คือ
`/opt/no7-officer/runtime` และ staging คือ `/opt/no7-officer-stage/runtime`. ดังนั้น Caddy internal public roots
คือ `<root>/runtime/caddy/pki/authorities/local/root.crt` ตรงกับ `caddy_root_ca_path` ใน generated config.
Caddy admin API ถูกปิดและ unit ไม่มี `ExecReload`; config ที่ review แล้วจะถูก validate, root-protect และใช้
scoped `systemctl restart` เท่านั้น. เฉพาะ FastAPI unit ที่ require
`/etc/no7-officer/<environment>/api.env` แบบ root-owned ก่อนเริ่ม; Kanbo/Lamplark รับเพียง environment
ค่าคงที่ที่ไม่เป็น secret จึงไม่ inherit database/OIDC credential ของ API.
VM100 ไม่ trust CA เข้า global store; health check (ต้อง run ด้วย root policy) ใช้ `curl --cacert` แบบไม่ follow
redirect และ Cloudflare (เมื่อได้รับอนุมัติ) ใช้ `caPool` path ของ environment เดียวกัน.

การ stage release เป็น action แยกที่ต้องทำด้วย root policy และไม่ใช่หน้าที่ของ deploy script. ก่อน copy
artifact ที่ review แล้ว ให้สร้างเฉพาะ root/release parent ของ environment นั้นเป็น `root:root 0750`
(ห้ามใช้ symlink และห้าม copy ไปไว้ใต้ production/staging อื่น); จากนั้น artifact ทั้งต้นไม้ต้องเป็น root-owned
และไม่ group/other-writable ก่อน `server-setup.sh` จะยอมอ่าน unit template. ตัวอย่าง bootstrap ที่ต้อง review
ตาม environment คือ `install -d -o root -g root -m 0750 /opt/no7-officer-stage /opt/no7-officer-stage/releases`
หรือ `install -d -o root -g root -m 0750 /opt/no7-officer /opt/no7-officer/releases`; หลังผ่าน release check
`server-setup.sh` จะสร้าง service account ที่ scope แล้วและปรับ group ที่ต้องอ่านได้เอง. คำสั่ง bootstrap นี้ไม่
copy source, install package หรือ start service.

หลัง owner stage release ที่ review แล้วและก่อน first deployment ของ **แต่ละ environment** ให้สร้าง config
นอก release หนึ่งครั้งจาก script ใน staged release (ยังไม่ deploy และไม่ใส่ secret):

```bash
# staging (separate root/config/current/runtime)
sudo install -d -o root -g root -m 0750 /opt/no7-officer-stage/config
sudo python3 /opt/no7-officer-stage/releases/<release-id>/scripts/runtime_config.py \
  init-vm100-config --project-root /opt/no7-officer-stage \
  --output /opt/no7-officer-stage/config/runtime.local.json
sudo chown root:root /opt/no7-officer-stage/config/runtime.local.json
sudo chmod 0600 /opt/no7-officer-stage/config/runtime.local.json

# production (separate root/config/current/runtime)
sudo install -d -o root -g root -m 0750 /opt/no7-officer/config
sudo python3 /opt/no7-officer/releases/<release-id>/scripts/runtime_config.py \
  init-vm100-config --project-root /opt/no7-officer \
  --output /opt/no7-officer/config/runtime.local.json
sudo chown root:root /opt/no7-officer/config/runtime.local.json
sudo chmod 0600 /opt/no7-officer/config/runtime.local.json
```

คำสั่ง generator ปฏิเสธการ overwrite และตั้ง `release_directory` เป็น `current`; service working directory
จึงเปลี่ยน atomically พร้อม symlink ของ environment นั้น แต่ runtime/Caddy CA state และ generated tunnel path
อยู่คงที่ใต้ `<root>/runtime` ของ environment นั้น (ไม่ใช่ `.runtime` ของ Windows checkout).
คัดลอก `infra/systemd/api.staging.env.example` หรือ `api.production.env.example` ไปเป็น
`/etc/no7-officer/<environment>/api.env` (root-owned `0600`) แล้ว inject secret ผ่าน mechanism ที่ได้รับ
อนุมัติเท่านั้น. สร้าง `/etc/no7-officer/<environment>/database.env` แบบ root-owned `0600` แยกต่างหากสำหรับ
`backup.sh`; มันรับเพียง `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE`, `PGPASSWORD` และไม่ `source`/`eval`
ไฟล์นั้น. `deploy.sh`, `rollback.sh` และ `health-check.sh` ปฏิเสธ runtime config, API environment หรือ approval
file ที่ไม่ใช่ root-owned regular file mode `0600`.

ลำดับที่ operator ต้อง review บน VM100 คือ: stage reviewed release แยก environment → validate release/approval
→ preview `server-setup.sh --environment <environment> --release-id <id>` → apply project-owned unit files →
provision protected runtime config/secret files → deploy staging (ครั้งแรกเพิ่ม `--initial-deployment`) → run
health/backup/rollback evidence → ขอ approval
production. ตัวอย่าง wrapper ที่ operator ต้องเติมเฉพาะค่า approved และ pinned จริง (ไม่มี default host/user/key)
มีดังนี้:

```powershell
.\scripts\deploy-staging.ps1 -ReleaseId '<reviewed-release-id>' `
  -RemoteApprovalFile '/etc/no7-officer/staging/approvals/<staging-approval>.json' `
  -SshUser '<approved-ssh-user>' -SshHost '<approved-rfc1918-vm100-ip>' `
  -KnownHostsFile '<pinned-known-hosts-file>' -InitialDeployment -Apply

.\scripts\deploy-production.ps1 -ReleaseId '<reviewed-release-id>' `
  -RemoteApprovalFile '/etc/no7-officer/production/approvals/<production-approval>.json' `
  -SshUser '<approved-ssh-user>' -SshHost '<approved-rfc1918-vm100-ip>' `
  -KnownHostsFile '<pinned-known-hosts-file>' `
  -ConfirmPublicHostname 'officer.youridea168.com' -Apply
```

Wrapper ปฏิเสธ public/hostname target, missing known-hosts file, host-key bypass, missing `-Apply`, unsafe release ID
หรือ arbitrary remote command; ใช้ `sudo -n` จึง fail แทนการเปิด password prompt หาก sudo policy ไม่ถูกอนุมัติ.
`-InitialDeployment` ใช้เฉพาะเมื่อ `current` ยังไม่มี และ production ไม่ใช้
ตัวเลือกนั้นนอกจาก owner review เป็น first approved production selection โดยชัดแจ้ง. การตรวจ TCP จาก sandbox นี้ไม่พบ VM100
port ที่ระบุ และไม่มี SSH credential/authorized health endpoint จึงยังไม่มีการตรวจ resource, service, database
หรือ AI workload บน VM100 และต้องไม่กระทบ AI-Trading-Pro หรือบริการอื่น.

## Source/license audit gate

แหล่งที่ผู้ขอระบุคือ `resource/07-kanbo` และ `resource/134-lamplark`. ไม่มี source ทั้งสองใน checkout
นี้ให้ integrate โดยตรง. การ audit read-only ของ local candidate ที่พบใน workspace จึงให้ผล blocker สองกลุ่ม:

- ไม่พบ root LICENSE/NOTICE/COPYRIGHT จึงยังยืนยัน provenance/permission ของ template ไม่ได้; และ
- Lamplark candidate ยังไม่มี `basePath=/office`.

ผลนี้ **ไม่ใช่** ข้อสรุปว่า template ไม่มี license; เป็นเพียงหลักฐานว่า checkout ที่ตรวจไม่มี metadata
พอให้อนุญาต copy/publish/deploy. จึงไม่มี template source, texture, model, image หรือ derivative ถูกคัดลอก
เข้า repository นี้ และไม่มีการเผยแพร่ public. หลังเจ้าของยืนยัน license และให้ source ที่ถูกต้องแล้ว ให้
run audit ต่อไปนี้ก่อน integration:

```powershell
python .\scripts\verify_frontend_gateway.py --strict
```

ต้องได้ `ok: true` ก่อน build/gateway/start; ถ้าไม่ผ่านให้แก้ source ที่ได้รับอนุญาตแล้ว ไม่ใช่ bypass
validator หรือ substitute checkout อื่น.

## Acceptance evidence ที่ยังต้องเก็บ

| Gate | หลักฐานที่ต้องมี | สถานะปัจจุบัน |
| --- | --- | --- |
| Local HTTPS trusted | Windows browser ไม่มี certificate warning + `status.ps1` ระบุ trusted/expiry | ยังไม่รันบน Windows |
| Kanbo root + Lamplark `/office` | production builds, asset/client-route audit, browser test | blocked by source/license/basePath |
| FastAPI security | OIDC/RBAC/tenant/audit regression และ real readiness | core test มี; gateway integration ยังไม่รัน |
| Cloudflare Access | unauthorized block, allowed user login, Access policy evidence | ยังไม่ตั้งค่า |
| Tunnel/TLS | cloudflared ingress validation, CA chain, public domain test | ยังไม่ตั้งค่า |
| VM100 | resource inventory, isolated staging data, systemd health, rollback/backup drill | VM100 ยังเข้าถึงไม่ได้จาก workspace |
| U5 isolated worker | separate Owner/Admin pilot approval, canonical-source/license/worktree review, Windows Docker Desktop/WSL2/virtualization evidence และ isolation-control test | U8 มีเพียง blocked preparation/checklist ใน `ISOLATED_EXECUTION_HOST_ACCEPTANCE.md`; ยังไม่มี host acceptance หรือ pilot |
| Unified browser gateway | separate Owner/Admin decision, canonical Kanbo/Lamplark source-license-build review, Windows/Caddy/local-CA/browser and three-route boundary evidence | U9 มีเพียง blocked preparation/checklist ใน `UNIFIED_GATEWAY_ACCEPTANCE.md`; ยังไม่มี host acceptance, start authorization หรือ external access |
| WebSocket | authentication, origin check, reconnect/snapshot test | ยังไม่ implement; gateway ปิด route |

ไม่มี gate ใดปิดด้วย configuration file เพียงอย่างเดียว. Public access, agent orchestration, AI control,
worker execution, source mount, patch application, GitHub merge และ deployment ยังคง disabled/fail-closed
จนกว่าจะมี implementation, test evidence และ approval แยกต่างหาก.
