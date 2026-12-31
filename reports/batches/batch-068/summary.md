# Batch 068 — No7 preview lifecycle and Officer route verification

2026-12-31 · M0 PARTIAL · base `84756a9`.

- Checked the requested routes against VM100 and the public hostname. Port
  8080 with Officer Host still serves NetBird (`/` and `/settings` are NetBird,
  not No7). The remotely managed connector's last observed Officer origin
  remains `http://localhost:8080`. Anonymous public probes returned 302 to
  Access; this does not prove authorized application requests succeed.
- Managed the existing loopback preview on 8082 with an enabled user systemd
  unit and `Linger=yes`. Copied the existing synthetic SQLite with SQLite's
  backup API, kept the original directory, and checked integrity and logical
  contents after a service restart. Verified continued liveness; no VM reboot.
- Dashboard/API use the same origin. Other UI modules or realtime routes were
  not mounted. No changes to cloudflared, nginx, DNS, Access, NetBird, or any
  production DB. No credentials or restricted template source committed.
- Preview tests: 3 passed; CLI test first reproduced the missing option.
  Ruff format/lint and systemd unit verification passed. Chromium executable
  unavailable; VM/Windows browser checks and signed-in public flow pending.
- Next: existing Officer rule needs HTTP 127.0.0.1:8082 and loopback Host,
  with connector Access assertion validation and an authorized browser check.
  Kanbo needs authorized provenance and isolated data; Lamplark needs an
  isolated dependency setup/build, base-path asset checks and WebGL proof.
  Register unchanged: 1 DONE, 11 WAITING, 2 BLOCKED, 0 READY.