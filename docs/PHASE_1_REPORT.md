# Phase 1 — Reproducible Runtime Foundation

**Target:** hybrid/Proxmox (confirmed by owner)
**Status:** foundation implemented; Phase 1 exit criteria **not yet met** because Docker/Compose is unavailable here and the stack could not be started end-to-end.
**Safety:** no real project/repository was onboarded; no agent, shell execution, external model, secret, or deployment feature is enabled.

## Delivered

- Python monorepo foundation: FastAPI API package, pinned runtime/dev dependency locks, pytest/Ruff configuration.
- API endpoints:
  - `GET /health/live` — process liveness only.
  - `GET /health/ready` — checks configured Postgres/Redis and fails closed if missing/unavailable.
  - `GET /api/v1/status` — non-sensitive runtime/version flags; explicitly reports execution/deployment disabled.
- Contract/config validation for the event JSON Schema and team YAML; tests include example acceptance, rejection of unknown event fields, and missing-dependency readiness.
- React + TypeScript/Vite dashboard shell with backend-sourced API status. Project/event/workers are not populated from fake data; disconnected state is explicit. Browser code uses relative URLs, proxied by Vite.
- Development-only Compose definition for Postgres, Redis, API and dashboard. DB/cache have no published ports; API/dashboard bind to host loopback only; persistent volumes and health checks are defined.
- Development-only PostgreSQL backup/restore helper: writes private custom-format dumps, validates archives before publishing or restoring, refuses overwrite, and requires explicit apply/database confirmation for destructive restore; `/backups` is Git-ignored. See `docs/DEV_DATABASE_BACKUP.md`.
- CI workflow for locked Python checks/tests and TypeScript build; `.env.example`, `.gitignore`, `scripts/dev.sh`, README setup notes.
- npm audit finding in Vite 6.3.5 was fixed by updating to Vite 6.4.6 and refreshing lockfile.

## Validation executed

| Check | Result |
|---|---|
| `.venv/bin/ruff check apps/api` | Passed |
| `PYTHONPATH=apps/api .venv/bin/pytest -q` | Passed: 7 tests |
| `npm ci --workspace @no7/dashboard` | Passed; 0 npm audit findings |
| `npm run dashboard:build` | Passed: TypeScript compile + Vite production build |
| API runtime + Vite proxy smoke test | Passed: `/api/v1/status` returned backend status via API and dashboard proxy; readiness correctly returned 503 while DB/Redis are unconfigured |
| Dependency readiness bounds | Tests cover the all-healthy ready response, database connect/close timeouts and failures, plus Redis connect/read timeouts and malformed URL/ping/cleanup failures; dependency failures report unavailable rather than 500 |
| Request correlation and access log | Every response carries `X-Request-ID` (client value reused only when it matches `[A-Za-z0-9._-]{8,64}`, otherwise a fresh UUID hex); the `no7_api.request` log record contains method, path, status, duration and request id, and never query strings, headers or bodies |
| Request body limit | Request bodies are capped at 64 KiB before routing (including chunked uploads); larger payloads get 413 `request_too_large` with the standard security headers |
| API response headers | Every API response sets `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer`, including health, status and error responses |
| Backup helper timeouts | `pg_dump`/`pg_restore` calls are bounded to 300 seconds; a timeout discards partial dumps and reports a recovery message for restores |
| Unconfigured database access | The request-session dependency returns 503 before attempting to create a database engine |
| API database connection bounds | SQLAlchemy engine configuration passes a 5-second connection timeout to asyncpg; pool pre-ping remains enabled |
| CI enforcement | Python job runs Ruff lint **and** `ruff format --check` over `apps/api` and all scripts, `pip check`, pytest against an ephemeral PostgreSQL 16 service, Alembic offline SQL generation, and JSON/YAML parsing for the event schema, project-manifest schema, Compose file and workflow; dashboard job runs `npm ci`, `npm audit` and the production build. Jobs are bounded to 20 minutes and superseded runs are cancelled. |
| `npm audit` | Passed: 0 vulnerabilities after Vite update |
| PyYAML parse: team config, Compose, CI workflow | Passed |
| JSON Schema validator with example event | Passed in unit tests |
| `git diff --check` | Passed |
| Backup/restore helper unit tests | Passed with mocked Compose commands; checks atomic backup, mode 0600, overwrite refusal, archive validation and restore confirmation |
| Actual PostgreSQL backup/restore drill | Not run: Docker and Compose are not installed in the available Debian sandbox |
| Docker Compose config/build/up/health | Not run: Docker and Compose are not installed in the available Debian sandbox |
| Browser E2E / Windows / Proxmox deployment | Not run: target hosts are not accessible from this sandbox |

## Hybrid/Proxmox security boundary

- ติดตั้ง Compose stack ใน Linux VM แยกบน Proxmox; ไม่ติดตั้ง workload บน Proxmox hypervisor host โดยตรง.
- Compose ports bind only to `127.0.0.1` on the server; Postgres/Redis stay on the private Compose network.
- The current stack is **development-only**, has no authentication/TLS, and must not be exposed directly to the Internet.
- Before connecting Windows/VS Code or any Proxmox service, design and review TLS termination, identity, firewall rules, secure tunnel, short-lived project-scoped credentials, backup/restore and monitoring.
- Do not expose an agent shell/SSH service. No worker bridge exists yet; this scaffold cannot run repository tasks.
- `.env.example` contains only a local development placeholder. Never copy it as production configuration or commit `.env`.

## Remaining work / exit blockers

1. Run `docker compose -f infra/compose.yaml config`, `build`, `up` and health checks on a Docker-enabled host; correct any environment/Compose issues and record evidence.
2. Add and test DB/Redis startup/readiness failure and shutdown behavior against actual services.
3. Add database migrations/schema bootstrap after Phase 2 data model approval.
4. Select identity provider, TLS/tunnel topology, secrets management and host/network policies before exposing any route outside loopback.
5. Complete reproducible setup and backup/restore verification on the target Proxmox host, including a clean Windows/VS Code bridge plan.
6. Run CI in GitHub and browser smoke/E2E checks; local command success is not evidence that remote CI or Compose passed.

**Next safe step:** use a Docker-enabled staging Linux VM on Proxmox (or equivalent) to validate this dev stack while keeping binds loopback-only. Do not begin Phase 2 auth/data changes or enable worker execution until ADR/network requirements are approved.
