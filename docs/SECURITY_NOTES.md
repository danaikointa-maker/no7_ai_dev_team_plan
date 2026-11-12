# Security notes (what is enforced today, and what is not)

This page is the one-file summary an owner, reviewer or auditor can read before the Phase 2 exit review. It
lists only controls that exist in the code, names where each one lives, and states plainly what is still
missing. If a control is not on this page, do not assume it exists. The aspirational criteria live in
[`03_ACCEPTANCE_AND_SECURITY.md`](03_ACCEPTANCE_AND_SECURITY.md); this page is the honest, current state.

Scope reminder: the repository contains a control-plane API and a read-only dashboard. Agent execution and
production deployment are disabled by design, so there is no shell, no worker and no outbound fetch to a
repository in this build.

## Enforced controls

| Control | What it does | Where |
| --- | --- | --- |
| Safety file is validated at startup | `NO7_CONFIG_PATH` is parsed and validated before the API serves anything, so a config that no longer says `execution.shell_default: deny` or `production_deploy: deny` (or that is not valid YAML) stops startup instead of being ignored; a missing file is logged, not fatal | `apps/api/no7_api/main.py`, `apps/api/no7_api/contracts.py` |
| Execution stays off | `/api/v1/status` always reports `agent_execution` and `production_deployment` as `disabled`; the manifest schema pins `execution.shell_default` and `execution.production_deploy` to the constant `deny` | `apps/api/no7_api/main.py`, `config/project-manifest.schema.json` |
| Commands are data only | `execution.test_commands` is validated and echoed in the onboarding report; a test fails if any runtime module or CLI ever reads that field | `apps/api/tests/test_onboarding.py` |
| OIDC verification | Bearer tokens are verified as RS256 with issuer, audience and expiry checks; the issuer and JWKS URL must be HTTPS; a token longer than 8192 characters is rejected before any JWKS lookup | `apps/api/no7_api/auth.py` |
| Fail closed | With no identity configuration the API answers `503 identity_provider_not_configured` instead of trusting a caller | `apps/api/no7_api/auth.py` |
| No credentials in logs | Access logs carry method, path, status, duration and the request id — never headers, bodies, query strings or tokens; authentication failures log only a stable reason code | `apps/api/no7_api/request_context.py`, `apps/api/no7_api/auth.py` |
| Authorization | Tenant and project roles gate every route; platform readouts require `super_admin`; a caller without visibility gets a non-disclosing `404` rather than a hint | `apps/api/no7_api/tenants.py`, `apps/api/no7_api/projects.py`, `apps/api/no7_api/platform.py` |
| Audit trail | Every mutation writes one row with `domain.event`, `resource_type`, `resource_id`, redacted details and the correlation id | `apps/api/no7_api/audit.py` |
| Redaction | Sensitive **keys** are dropped at any depth, and credential-shaped **values** (`Bearer …`, JWTs, `sk_live_…`) are replaced before truncation, on write and again on read | `apps/api/no7_api/redaction.py` |
| Readiness reasons stay internal | `/health/ready` is unauthenticated, so its body reports only `available` / `unavailable` / `not_configured`; the failure reason is logged server-side as an exception class name | `apps/api/no7_api/main.py` |
| Response headers | Every response, including `413` and error bodies, carries `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` | `apps/api/no7_api/main.py` |
| Input bounds | Request bodies are capped at 64 KiB before routing; pagination is bounded; the onboarding manifest is capped at 32 KiB and validated with `additionalProperties: false` | `apps/api/no7_api/request_limits.py`, `apps/api/no7_api/onboarding.py` |
| Path safety | Manifest paths must stay inside the repository; manifests, dumps and the repository root must not be symlinks | `apps/api/no7_api/onboarding.py`, `scripts/db_maintenance.py` |
| Failure throttle | 20 authentication failures in 60 seconds per client address answer `429` with `Retry-After`; the key store is bounded so cycling identities cannot grow memory | `apps/api/no7_api/rate_limit.py` |
| Operator token in the dashboard | A pasted bearer token is kept in component memory only: no `localStorage`, `sessionStorage` or cookie, never in a URL or the rendered output, sent only on the explicit registry call (not on the readiness poll), and dropped by reload or “ล้าง token” | `apps/dashboard/src/App.tsx` |
| Refusal logging | Each 401/403/429/503 from the auth dependency logs one warning with the reason code, the status and the request id — never the token, subject or claims — so a refused request can be traced without exposing anything | `apps/api/no7_api/auth.py` |
| Secret handling | `.env` is not committed (only `.env.example` placeholders), dumps live in a git-ignored `/backups/`, and the CLIs never accept or print bearer tokens | `.gitignore`, `scripts/provision_user.py` |
| API surface | The set of routes, and which of them may answer without a credential, is pinned by a test: a new route, a removed route or an accidentally unauthenticated route fails CI before it ships | `apps/api/tests/test_route_surface.py` |
| Metrics exposure | `/metrics` returns only bounded counters (status class, refusal code, limiter backend) — no path, address, request id, user id or token — and it is **off in production** unless `NO7_METRICS_ENABLED` is set explicitly | `apps/api/no7_api/metrics.py`, `apps/api/no7_api/main.py` |
| Docs exposure | `/docs`, `/redoc` and `/openapi.json` are off when `NO7_ENVIRONMENT` is production unless `NO7_EXPOSE_DOCS` overrides it | `apps/api/no7_api/main.py` |

The operator-facing proof that these are on in a running deployment is `scripts/smoke_check.py`
([`OPERATOR_RUNBOOK.md`](OPERATOR_RUNBOOK.md) §1): it checks readiness, the two `disabled` switches and the
four headers against the real service, and exits `1` when any of them is wrong. With `--check-fail-closed` it
also probes five protected `GET` routes — including the nested `/api/v1/tenants/{id}/audit?limit=20` that the
dashboard panel calls — and fails unless each one refuses with a known reason code on
401/403/429/503 — a `2xx` there means the route is open on that deployment. It never calls a write route, so
the probe cannot create data even when the deployment is broken.

## Not implemented — do not claim these

- **TLS and a reverse proxy.** Compose binds the API and dashboard to guest loopback only. There is no
  certificate, no proxy and no WAF. Exposing either port to a LAN or WAN needs a deployment security design
  first.
- **A real identity provider and browser sign-in.** The API verifies bearer tokens, but no IdP has been
  configured and there is no login page or session store, so nobody can sign in yet. The dashboard can send a
  token an operator pastes into it (memory only), which is a manual step, not sign-in.
- **A distributed rate limiter on the target VM.** The Redis-backed limiter is selected whenever
  `NO7_REDIS_URL` is set (`auth_failure_limiter backend=redis` at startup), and CI now runs it against a real
  `redis:7-alpine` service (`NO7_TEST_REDIS=1`): hashed keys, a TTL on the counter, one window shared by two
  clients, a success clearing it for both, and a refused connection degrading to the in-process limiter. What is
  still missing is the target: nobody has seen `backend=redis` on the Proxmox VM, so until then assume the
  per-process figure there. The old note stands for the in-process path: more than one
  API process needs the shared store,
  counter **and** an agreed trusted-proxy header, otherwise every client behind a proxy collapses into one
  key. Neither exists; see `docs/IMPLEMENTATION_BACKLOG.md` blocker 5.
- **Metrics and log shipping.** Nothing exports counters or ships logs, so there is no alerting.
- **Audit retention.** There is no prune or delete path, on purpose. ADR-006 lists the questions the owner
  has to answer before any code is written.
- **Database-level isolation.** Tenants are separated by application-level scope checks; there is no
  row-level security policy in PostgreSQL.
- **Verified backups.** `verify` and the gated restore exist, but a real backup → restore drill on the target
  VM has never run.
- **Third-party security review, dependency scanning in CI, secret scanning.** Dependencies are pinned in
  `requirements.lock` and `requirements-dev.lock`, and `pip check` runs in CI; nothing else does.

## Reporting a problem

This is a private repository with no published disclosure channel. Record the finding in the issue tracker or
in `docs/IMPLEMENTATION_BACKLOG.md` with the affected route or script, and do not paste live tokens, dumps or
personal data into the report — redact first, exactly as the audit trail does.
