# Batch 072 — Officer Dashboard shell

2027-01-01 · M0 PARTIAL · baseline `c859656` includes `72c17f6`.

1. Fetched the checkpoint branch; baseline was clean and 0 ahead / 0 behind.
2. Recorded the owner's successful public Access OTP and fixed the browser
   runner's stale default from 8080 to the permanent No7 gateway 8082.
   No service port, Cloudflare setting, or NetBird setting was changed.
3. Audited routes through the VM100 loopback gateway: `/`, `/dashboard`,
   `/preview` returned 200. `/projects`, `/board`, `/timeline`, `/office`,
   `/agents`, `/chat`, `/development`, `/testing`, `/approvals`, `/knowledge`,
   `/monitoring`, `/settings` and `/login` returned 404. Dashboard's project,
   board, service and connection menus are in-page views; office is disabled.
4. Extended the existing tokens and shell: keyboard-accessible anchors, direct
   links and browser Back support, stable pre-bearer board entry, explicit demo
   badge from runtime and improved form text. No task/auth/storage change.
5. Staged the build, copied fingerprinted assets, and atomically replaced the
   preview index without restarting the user service. Retained old assets and
   saved the previous index privately for rollback. Public anonymous 302 and
   loopback Chromium are separate from the owner's reported OTP success.

Dashboard 64/64, runner 10/10, host/preview 4/4, TypeScript/Vite build and
Chromium shell smoke passed at 1920×1080, 1600×900, 1366×768, 768×1024 and
390×844. Shell checks cover keyboard links, Back, board deep link, disabled
office, startup API response, JS exceptions and overflow. Offline smoke
passed with expected network failures only. Before/after images are on VM100
at `/tmp/no7-dashboard-shell-qGfaKQ` and `/tmp/no7-dashboard-shell-qdFWJG`;
no screenshots or template material committed. Windows, 3D canvas, drag and
drop, production DB and worker E2E were not run.

Try `https://officer.youridea168.com/dashboard#tasks` after Access OTP: expect
the board heading and a connection link until the synthetic bearer is applied.
Project and task requests reach the No7 API backed by synthetic SQLite only.
Git tracking contains no Kanbo or Lamplark template files. The local audit
still flags Kanbo provenance and a Lamplark `next/link` in `app/not-found.tsx`;
neither is an integration/build acceptance result. Register remains 1 DONE,
11 WAITING, 2 BLOCKED, 0 READY.