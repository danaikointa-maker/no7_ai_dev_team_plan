# Batch 090 — Gateway baseline smoke mode correction

2027-01-01 · M0 PARTIAL · read-only Gateway 8082 verification.

- Confirmed the existing Gateway 8082 reports `/api/v1/status` as `synthetic-preview`; dashboard and two assets return 200. Gateway asset fingerprints differ from local `/tmp/no7-batch087-final2`, so the gateway is an older Dashboard build and does not contain the Motion preference control.
- Full current-feature shell smoke against the gateway correctly failed at the missing Motion preference control; this is an artifact/version mismatch, not API failure. The `--baseline` mode also failed because it still entered the reduced-motion feature assertions. Corrected runner control flow so baseline mode captures the five viewports and skips assertions requiring newer Motion UI.
- TDD/verification: `node --check tools/browser-runner/dashboard-shell-smoke.mjs` **PASS**; read-only baseline smoke against existing Gateway 8082 **PASS**, output `/tmp/no7-dashboard-shell-BrdMUA`. No token or task writes were sent. Current-feature gateway smoke remains **BLOCKED** by old artifact fingerprint; no deployment/restart was attempted.
- Task-detail smoke independently re-ran against local artifact `/tmp/no7-batch087-final2`: `node --check` and all five viewport cases **PASS**.
- No build/product source/API changes. No network, Cloudflare, service, database or template mutation. Register remains 1 DONE / 11 WAITING / 2 BLOCKED / 0 READY; no parent acceptance promoted. No CI, stage, commit or push. Preserve existing unrelated preview diagnostics/backups.