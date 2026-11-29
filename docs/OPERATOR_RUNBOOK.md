# Operator runbook (Phase 2)

This is the short, copy-pasteable page for the operator tasks that exist today: accounts, audit queries,
backups. It describes the repository state after Phase 2 hardening and deliberately marks what is still
unverified. Run everything from the repository root.

Scope reminder: production deployment, agent execution and the OIDC login UI are **not** implemented.
Until an approved identity provider and the Proxmox staging VM are available, the API is exercised with
`NO7_ENVIRONMENT=development` and the Compose stack in `infra/compose.yaml`.

## 0. VM100 Office API connectivity preflight

This read-only helper sends no credentials. It checks only `GET /health/live` and `GET /health/ready`,
refuses redirects, verifies TLS, ignores ambient proxies and caps each response at 8 KiB. The default
origin is `https://agent.youridea168.com`; a private HTTP origin requires an explicit development flag.
Readiness passes only when every dependency reports `available`.

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/vm100_connectivity_check.py
PYTHONPATH=apps/api .venv/bin/python scripts/vm100_connectivity_check.py \
  --base-url http://192.168.1.10:8000 --allow-private-http
PYTHONPATH=apps/api .venv/bin/python scripts/vm100_connectivity_check.py \
  --base-url http://127.0.0.1:8000 --allow-loopback-http
```

Windows PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts\vm100_connectivity_check.py
.\.venv\Scripts\python.exe scripts\vm100_connectivity_check.py `
  --base-url http://192.168.1.10:8000 --allow-private-http
```

Use the private or loopback form only when the API is already bound to that approved address. A
Cloudflare Access redirect fails closed; this helper never bypasses Access or supplies a service token.
It does not create a tunnel, change firewall rules, install a service or prove authenticated worker
access. After health passes, separately verify the project-scoped worker identity through the
secret-aware procedure below.

## 1. One-shot Office task expiry sweep

The expirer calls the existing project-scoped endpoint once and handles at most 100 overdue tasks.
Inject `NO7_OFFICE_TASK_API_ORIGIN` and `NO7_OFFICE_TASK_WORKER_TOKEN` through the host's approved
secret mechanism; these are client-only environment variables, not API `Settings`. Never place the
worker credential in this file, a command line, URL or log. An external scheduler may invoke the
command periodically. No service is installed by this script. HTTPS is required except for the
explicit loopback-only development example:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/office_task_expirer.py \
  --project-id 00000000-0000-4000-8000-000000000000
PYTHONPATH=apps/api .venv/bin/python scripts/office_task_expirer.py \
  --project-id 00000000-0000-4000-8000-000000000000 --allow-loopback-http
```

One invocation makes one POST and never replays an ambiguous timeout; check server state before any
manual retry. The repository includes a hardened systemd service/timer template for Linux staging.
The timer invokes one bounded batch per project approximately once per minute, with up to 25 seconds
of timer coalescing/random delay. It does not drain a large backlog in a tight loop.

Before installation, provision `/opt/no7/office` as a root-owned, read-only checkout with its venv,
create a project-scoped worker token, and inject the origin/token into
`/etc/no7/office-task-expirer/<project-uuid>.env` via the approved secret process. The file must be
owned by root and mode `0600`; the service manager reads it before launching the dynamic service
account. Never place the token in a unit file, command line, shell history, or journal. Then install
and validate the units:

```bash
sudo install -d -o root -g root -m 0700 /etc/no7/office-task-expirer
sudo install -o root -g root -m 0644 infra/systemd/no7-office-task-expirer@.service /etc/systemd/system/
sudo install -o root -g root -m 0644 infra/systemd/no7-office-task-expirer@.timer /etc/systemd/system/
sudo chown root:root /etc/no7/office-task-expirer/00000000-0000-4000-8000-000000000000.env
sudo chmod 0600 /etc/no7/office-task-expirer/00000000-0000-4000-8000-000000000000.env
sudo systemd-analyze verify /etc/systemd/system/no7-office-task-expirer@.service /etc/systemd/system/no7-office-task-expirer@.timer
sudo systemctl daemon-reload
sudo systemctl enable --now no7-office-task-expirer@00000000-0000-4000-8000-000000000000.timer
sudo systemctl list-timers 'no7-office-task-expirer@*'
sudo journalctl -u no7-office-task-expirer@00000000-0000-4000-8000-000000000000.service --since today
```

Each project needs its own environment file and worker credential. Check the worker identity is
project-scoped and has a sufficient TTL before activation. To roll back, stop and disable the
instance timer first, then remove the two unit files and run `systemctl daemon-reload`; revoke its
worker credential through the owner API. These templates are not installed on VM100 by this change.

### Worker credential rotation and revocation

There is no dedicated rotate endpoint. A project owner issues a replacement through
`POST /api/v1/projects/{project_id}/office-tasks/worker-credentials`; the response contains the
secret once. Keep the new token in the approved secret manager while updating the project's
EnvironmentFile atomically. Preserve root ownership and mode `0600`, then verify the replacement
identity with `GET /api/v1/projects/{project_id}/office-tasks/worker-identity` through an approved
secret-aware client. Do not pass the token as a command argument or print it into a terminal,
shell history, CI log, or journal. Each project must use its own credential and environment file.

After identity verification, revoke the old credential with the owner-only
`POST /api/v1/projects/{project_id}/office-tasks/worker-credentials/{credential_id}/revoke` route.
If a credential may be exposed, revoke it immediately and issue a replacement; accept downtime
until the new secret has been safely installed. Keep the credential ID, issue/revoke timestamps and
operator identity in the audit trail, but never copy the token into the change record. This procedure
does not provide mTLS or a transport certificate; that acceptance is still open.

Worker credentials are limited to **120 requests per 60-second window each**. Configure
`NO7_REDIS_URL` on every API instance to share the counter; without Redis, the API uses a bounded
per-process counter, so the effective budget can multiply across instances. The worker receives
HTTP `429 office_worker_rate_limited` with `Retry-After` when the budget is exhausted; client
polling should wait for that header instead of retrying rapidly. This limit and Redis behavior have
unit/API coverage, but target VM100 multi-instance behavior remains NOT TESTED.

## 2. Bounded Office metadata review

The review client checks manifest consistency only. It does not read repository files, run tests, call an
LLM, write code or execute an approval. Provision its API origin and project-scoped reviewer credential via
the operator's secret injection process; never put the credential in a command, URL, log or repository.
The client requires HTTPS except for an explicit local-only development run:

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/office_review_worker.py \
  --project-id 00000000-0000-4000-8000-000000000000 --cycles 1 --interval 5
PYTHONPATH=apps/api .venv/bin/python scripts/office_review_worker.py \
  --project-id 00000000-0000-4000-8000-000000000000 --cycles 1 --interval 5 --allow-loopback-http
```

The second command is for loopback-only development endpoints. Keep polling bounded (at most 300 cycles,
1–30 seconds between rounds); a transport-ambiguous POST stops without retry. Review details and known
limitations are in [OFFICE_REVIEW_WORKER_P3.md](OFFICE_REVIEW_WORKER_P3.md).

## 3. Health and status

```bash
curl -fsS http://127.0.0.1:8000/health/live      # process liveness only
curl -fsS http://127.0.0.1:8000/health/ready     # 200 when every dependency reports "available"
curl -fsS http://127.0.0.1:8000/api/v1/status    # non-sensitive runtime summary
```

`/health/ready` returns `503` with a `dependencies` map when a dependency is missing. Never report the
service as ready based on `/health/live` alone. The body stays coarse (it is unauthenticated); the reason is
logged server-side as `dependency_unavailable dependency=<database|redis> error=<ExceptionClass>` — an
exception class only, never the host, the DSN or a driver message.

### Triage in one diagram

Start from liveness, never from a guess. Every branch below names the artifact to read next; the
codes are the fixed refusal codes the API returns, not driver messages.

```mermaid
flowchart TD
    probe(["start at /health/live"]) --> live{"/health/live = alive"}
    live -->|"no"| down["process is down: docker compose ps, then logs api"]
    live -->|"yes"| ready{"/health/ready = 200"}
    ready -->|"no: 503"| deps["read the dependencies map in the response body"]
    deps --> dbdep["database unavailable: check NO7_DATABASE_HOST, NO7_DATABASE_PORT, NO7_DATABASE_NAME and logs postgres"]
    deps --> redep["redis unavailable: logs redis; the limiter falls back and warns once a minute"]
    ready -->|"yes"| smoke["run smoke_check.py --check-migrations, then --check-fail-closed"]
    smoke --> refused{"did a protected route answer 2xx or an unknown code"}
    refused -->|"yes"| stop["stop the bring-up: authentication is not being enforced"]
    refused -->|"no"| bycode{"which refusal code came back"}
    bycode -->|"identity_provider_not_configured"| idp["set NO7_OIDC_ISSUER, NO7_OIDC_AUDIENCE and NO7_OIDC_JWKS_URL, then restart"]
    bycode -->|"database_not_configured"| nodb["set NO7_DATABASE_HOST, NO7_DATABASE_USER, NO7_DATABASE_PASSWORD, NO7_DATABASE_NAME: fail-closed is correct, not a bug"]
    bycode -->|"invalid_identity_token"| badtok["expired token or wrong issuer and audience: watch no7_auth_failures_total"]
    bycode -->|"too_many_authentication_failures"| throttle["wait for Retry-After, then check the auth_failure_limiter backend"]
    bycode -->|"user_not_provisioned"| prov["provision_user.py --subject ... --email ... --display-name ..."]
    idp --> done(["grep the request id, then re-run the smoke check"])
    nodb --> done
    badtok --> done
    throttle --> done
    prov --> done
```

### One-command smoke check

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/smoke_check.py --base-url http://127.0.0.1:8000
PYTHONPATH=apps/api .venv/bin/python scripts/smoke_check.py \
  --base-url http://127.0.0.1:8000 --check-migrations                        # needs the database
PYTHONPATH=apps/api .venv/bin/python scripts/smoke_check.py \
  --base-url http://127.0.0.1:8000 --check-fail-closed                       # auth really refuses
```

`--check-fail-closed` probes five protected `GET` routes (`/api/v1/me`, `/api/v1/platform/tenants`,
`/api/v1/tenants`, `/api/v1/tenants/{tenant_id}/audit` — the nested route the audit panel calls, probed with a
fixed UUID and `?limit=20` — and `/api/v1/projects` with a constant dummy token) and passes only when each one answers
with a known refusal code (`bearer_token_required`, `identity_provider_not_configured`,
`invalid_identity_token`, `too_many_authentication_failures`, `user_not_provisioned`) on 401/403/429/503.
A `2xx`, an unknown code or a wrong status is a failure — that is how a deployment whose authentication was
switched off gets caught. No write route is probed, so the check can never create data. When the API answers
`503 database_not_configured` the rows are `skipped` (`authentication was not exercised`) instead of `ok`,
because that request never reached the auth step.

`--check-metrics` adds `metrics_endpoint`, which fails naming any missing series and explains a `404` as
“metrics disabled (production default) — set NO7_METRICS_ENABLED”. It sends one `GET /health/live` before
scraping, because the scrape itself is rendered before its own request is counted, and then requires the
histogram to hold samples: a `no7_http_request_duration_seconds` that is declared but has `_count 0` fails
with `histogram_samples=0 … the middleware is not timing requests`. A series that exists and says nothing is
exactly the failure this row is for, so “the name is there” is not a pass.

`--check-dashboard --dashboard-url http://127.0.0.1:5173` adds three rows for the dashboard container:
`dashboard_page` (the page is served with a mount point and a module script), `dashboard_api_proxy`
(`/health/live` answered *through* the dashboard, so a wrong `VITE_API_PROXY_TARGET` is caught) and
`dashboard_audit_proxy` — `GET /api/v1/tenants/00000000-0000-4000-8000-000000000000/audit?limit=20&offset=0`
through the dashboard with no token. That last row is the one that matches what the panels actually do: a
nested API path **with** a query string must come back as the API's own refusal (401/403/429/503 with a
`detail` code) carrying an `x-request-id`. A `404`/`405` means the dev server is dropping nested paths or the
query, and no credentials are ever sent.

It prints one JSON summary and exits `1` when any check fails. It asserts `/health/live` is alive,
`/health/ready` reports **every** dependency as `available`, `/api/v1/status` identifies the service and
still reports `agent_execution`/`production_deployment` as `disabled` (a re-enabled switch is a failure),
that a `/health/ready` body without the dependency map is a failure rather than an unverifiable pass, that a
`200` answered by something else (an HTML proxy page, a JSON list) fails instead of crashing the script,
that a real `/health/live` response still carries the four security headers (`Cache-Control: no-store`,
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` — a proxy that
strips them fails the check), and, with `--check-migrations`, that `alembic current` equals the script head.
Without `--check-migrations` that row is reported as `skipped`, never as `ok`. If nothing answers at all the
script prints a single failed `http_reachable` check instead of a traceback.

Request caps are enforced before routing: a body over 64 KiB is refused with `413` (declared or chunked),
a bearer token over 8 KiB is refused before any JWKS lookup, and list endpoints cap `limit` at 200
(default 100). Raising any of these means changing a constant and the sentence above it — `test_runbook_claims.py`
fails when the two disagree.

Starting the stack in the first place has one order and one page: `docs/COMPOSE_BRINGUP.md`
(`docker compose up` → `alembic upgrade head` → `scripts/smoke_check.py --check-migrations`), including the
stop/reset commands and the evidence to save. It has never been executed — no Docker daemon or target VM
is reachable from the build environment — so do not treat it as tested.

### Why was a request refused?

Every authentication/authorization failure writes one `no7_api.auth` warning that carries the reason code,
the status and the request id of that request:

```
authentication_failed code=super_admin_required status=403 request_id=8f14e45fceea167a
```

Join it to the access-log line for the same request (the same id is in `X-Request-ID` on the response, and in
the audit row's `details.request_id`). Grep by that id instead of by token — the token, the subject and the
claims are never logged.

```bash
docker compose -f infra/compose.yaml logs api | grep 'request_id=8f14e45fceea167a'
```

If the caller sends an `X-Request-ID` header, it is reused only when it matches a strict pattern
(`[A-Za-z0-9._-]{8,64}`); anything else is replaced with a generated id, so a client cannot choose what
appears in the log.

## 2. Accounts

Provisioning requires an HTTPS OIDC issuer, audience and JWKS URL to be configured first, because the
account is keyed by the IdP `sub` claim. On startup the API states which case it is in: `oidc_not_configured
provided=none` (nothing set), `oidc_settings_ignored provided=oidc_issuer,...` (some values set but not a
usable HTTPS trio), or silence (configured). Only setting names are logged, never their values — and
authentication stays fail-closed in every case.

```bash
# provision (email and display name are required for a new account)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<sub-claim>' --email '<verified-email>' --display-name '<name>'

# grant the platform role only for an explicitly approved operator
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<sub-claim>' --email '<email>' --display-name '<name>' --super-admin

# inventory (read-only, needs only the database, works while the IdP is misconfigured)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py --list --limit 50

# who holds the platform role, and which accounts were retired (before demoting or re-provisioning)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py --list --role super_admin
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py --list --inactive

# promote/demote the platform role of an existing account (audited as account.global_role_changed)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<sub-claim>' --promote --actor-subject '<operator-sub>'
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<sub-claim>' --demote --actor-subject '<operator-sub>'

# retire and restore an account (reversible; memberships and history are kept)
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<sub-claim>' --deactivate --actor-subject '<operator-sub>'
PYTHONPATH=apps/api .venv/bin/python scripts/provision_user.py \
  --subject '<sub-claim>' --reactivate --actor-subject '<operator-sub>'
```

Rules the CLI enforces today:

- `--list` cannot be combined with any mutating flag, and `--role`/`--inactive` only apply to `--list`
  (`--role` accepts `user` or `super_admin`; both compose with `--limit`/`--offset`).
- Deactivation refuses to orphan a tenant or project (the last **active** owner is counted), and the last
  active super administrator cannot be deactivated.
- Repeating the same mode reports `changed: false` instead of failing.
- `--actor-subject` attributes the account audit row to the named operator account; without it the row
  records no actor.
- `--promote`/`--demote` change the platform role of an existing account; the last active super
  administrator cannot be demoted (nobody could restore it), and repeating a role reports `changed: false`.
- Only creating a new account requires a configured HTTPS OIDC issuer; `--list`, `--promote`, `--demote`,
  `--deactivate` and `--reactivate` work with just the database.

### How much audit history is there?

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py audit-age --older-than-days 365

# What a cutoff would actually touch, month by month and by subject, before anyone decides:
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py audit-retention-plan --older-than-days 365
```

Add `--json` to either command to get one JSON object on a single line (`report_version`, `tool`,
`read_only: true` and the same numbers, including the month buckets) — that is the form to paste into the ADR-006
decision record or a ticket.

Read-only: it prints `total`, `older_than_days`, `older_than_cutoff`, `oldest` and `newest` for `audit_logs`
and deletes nothing. It is the input to ADR-006 (`docs/ARCHITECTURE_DECISIONS.md`), which is still **Proposed**:
there is no prune/retention code in this build and none will be added before the owner approves a policy.

### Metrics

```bash
curl -s http://127.0.0.1:8000/metrics
```

| Metric | Meaning |
| --- | --- |
| `no7_http_requests_total{class="2xx"}`, `4xx`, `5xx` | responses handled, by status class only (no paths, no addresses) |
| `no7_auth_failures_total{code="…"}` | refusals by reason code — a jump in `invalid_identity_token` or `too_many_authentication_failures` is the first sign of a credential-stuffing attempt |
| `no7_auth_failure_limiter{backend="redis"}`, `in_process` | which limiter this process uses (see the section above) |
| `no7_http_request_duration_seconds_bucket{class="2xx",le="0.05"}` … `_sum` / `_count` | how long a response took, in a fixed ladder of buckets (5 ms … 10 s) and only by status class. This is the only latency signal in the build: `_count` is the number of timed responses and `_sum / _count` is their mean, so a class that stays in the slow buckets after a deploy is visible without reading the access log |

`/metrics` is a plain text scrape, needs no credentials, and carries nothing request-specific by design.

The histogram uses a **fixed** bucket ladder and the status class as its only label, so a scrape cannot
grow with traffic: at most six classes × twelve lines (`5 ms`, `10 ms`, `25 ms`, `50 ms`, `100 ms`,
`250 ms`, `500 ms`, `1 s`, `2.5 s`, `5 s`, `10 s`, `+Inf`) plus one `_sum` and one `_count` line each.
A request whose duration was not measured is still counted by `no7_http_requests_total` but adds no
histogram sample — a missing sample is better than an invented one. There is no percentile summary, no
`_created` series and no exemplar, so read the buckets, not a p99 you did not compute.
In `NO7_ENVIRONMENT=production` it answers **404** unless `NO7_METRICS_ENABLED=true`: decide who may scrape
it before opening it. These counters are not shipped anywhere — there is still no metrics backend.

### Which rate limit is in force?

The API logs exactly one line at startup:

```
INFO no7_api.startup auth_failure_limiter backend=redis
```

- `backend=redis` — failures are counted in `NO7_REDIS_URL`, shared by every API process. This is what a
  multi-process target must show.
- `backend=in_process` — each process counts on its own, so N processes allow roughly N× the failures
  (20 failures / 60 s per client address by default). Fine for a single process, not for a scaled one.

The Redis path is exercised against a real `redis:7-alpine` service in CI (`NO7_TEST_REDIS=1`): hashed keys,
a TTL set once per window, two clients sharing one window, a success clearing both, and a refused connection
falling back without raising. That still does not prove the target VM — check the startup line there.

If Redis becomes unreachable while `backend=redis`, the limiter falls back to the in-process counter and logs
`failure_limiter_fallback_backend=redis` at most once a minute: requests are still throttled, none are let
through. Investigate with `GET /health/ready` (the `redis` dependency will read `unavailable`).

## 3. Audit trail

Every mutation writes one row with `action = domain.event`, `resource_type` (`tenant`, `project` or
`account`), `resource_id`, redacted `details`, and `details.request_id` matching the `X-Request-ID` of
the request that caused it (the access log uses the same id).

| Readout | Path | Who can read it |
| --- | --- | --- |
| Tenant trail (tenant **and** project events) | `GET /api/v1/tenants/{id}/audit` | tenant owner, admin, super admin |
| Project trail | `GET /api/v1/projects/{id}/audit` | project owner, super admin, tenant owner/admin |
| Account/platform trail | `GET /api/v1/platform/audit` | super admin only (`403 super_admin_required`) |

All three accept the same filters and pagination:

- `?action=project.member_added` — exact action.
- `?action_prefix=project.` — a whole domain (lowercase `domain.` prefix; anything else is `422`).
- `?request_id=<id>` — correlate with one access-log line.
- `?resource_type=tenant|project|account`.
- `?resource_id=<id>` — one tenant, project or account row.
- `?actor_user_id=<uuid>` — one account's actions.
- `?since=<ISO-8601 with timezone>`, `?until=<ISO-8601 with timezone>` — both ends are **inclusive**,
  so a row created exactly at the boundary is returned; naive timestamps are `422`.
- `?limit=` 1–200 (default 100), `?offset=` ≥ 0.

Details larger than 4096 bytes are reduced to `{"truncated": true, "keys": [...]}` — and the
`request_id` survives that reduction, so `?request_id=` and the access-log join keep working for a row
whose details were too large to store. Rows are bounded and re-sanitized on read, so secrets and oversized payloads cannot leak even from rows
written before the redaction guard existed. Dropping sensitive *keys* is not the whole guard: a credential
pasted into an ordinary field (`note`, `reason`, an item in a list) is replaced too, because its shape gives
it away — `Bearer <token>` becomes `[redacted:bearer]`, a JWT becomes `[redacted:jwt]`, and provider keys
such as `sk_live_…` become `[redacted:key]`. Redaction runs before truncation so a cut string can never leave
half a token behind.

In the dashboard the audit panel builds the same query from the same names, and refuses in the browser
anything the API would answer `422` for: an action that is not `domain.event` in lower case, a prefix without
its trailing dot, a request id shorter than 8 characters, a resource id with characters outside
`[A-Za-z0-9._:-]`, an actor that is not a UUID, a timestamp without a timezone, or `since` after `until`
(shown with the API's own `invalid_audit_window` code). The panel names the values it dropped instead of
sending them. It reads 20 rows at a time and walks the trail with `offset`; the "ก่อนหน้า"/"ถัดไป" buttons
disable themselves when there is nowhere to go, and a page shorter than 20 is the last page.

Account trail example:

```bash
curl -fsS -H "Authorization: Bearer $TOKEN" \
  "$NO7_API/api/v1/platform/audit?action_prefix=account.&limit=20"
```

### Registry view for a super admin

```bash
curl -fsS -H "Authorization: Bearer $TOKEN" \
  "$NO7_API/api/v1/platform/tenants?status=suspended"
```

Returns each tenant with `active_member_count` and `project_count`, so the operator can see what a
suspended tenant would bring back before restoring it. `403 super_admin_required` for everyone else.

The dashboard has the same view: paste a super-admin bearer token into **Operator registry** and press
“ใช้ token นี้”. Rules that come with it:

- The token is held in the page's memory only — not `localStorage`, not `sessionStorage`, not a cookie,
  never in a URL, never rendered, never logged. Reload or “ล้าง token” drops it.
- It is sent as `Authorization: Bearer …` to `GET /api/v1/platform/tenants` only when you press a button;
  the 30-second readiness poll never sends it.
- Rejections are shown as the API's own code (`super_admin_required`, `user_not_provisioned`,
  `invalid_identity_token`, `identity_provider_not_configured`, `database_not_configured`), not as an
  invented "no data" state. There is still no login page or server-side session.
- When the call is refused, the panel also shows the `request` id from the response's `X-Request-ID`, so the
  same refusal can be found in the API log (see “Why was a request refused?” above) instead of guessing by
  timestamp. The id is only displayed when it matches the API's own id pattern.
- After a successful load the panel shows **which token is loaded** (`GET /api/v1/me`: email, global role and
  whether the account is active). It comes from the API, not from decoding the token in the browser, so a
  swapped or deactivated account is visible before it causes a confusing 403.
- A **status** selector narrows the registry to `active` or `suspended` by adding `?status=` to the same
  call (the API accepts only those two; anything else is a 422 there and is never sent from the page). The
  selector takes effect on the next “ใช้ token นี้” / “โหลดใหม่” — changing it does not fire a request by itself.
- The registry reads **100 rows at a time** and pages with `offset` ("100 ก่อนหน้า" / "100 ถัดไป"). A page
  shorter than 100 is the last page and the buttons disable themselves; loading a new token, clearing it or
  changing the status filter puts the table back on page one.
- The same token loads the **Projects** panel (`GET /api/v1/projects?limit=50&offset=…`), which pages in
  steps of 50 with its own buttons. That list is scoped to the caller's memberships, so an empty table means
  *this token sees no projects*, not that the platform has none — the panel says which of the two it is, and
  a rejected call shows the API's code instead of an empty list.

### A table is empty or missing rows — which is it?

Three different things look the same on screen: a filter that excludes everything, a page beyond the end, and
a token that genuinely cannot see the resource. Work down this order before touching the database:

```mermaid
flowchart TD
    empty["ตารางว่าง หรือ แถวหาย"] --> code{"มีแถบ error พร้อมรหัสไหม"}
    code -->|"มี"| api["อ่านรหัสของ API: super_admin_required · user_not_provisioned<br/>invalid_identity_token · identity_provider_not_configured · database_not_configured"]
    code -->|"ไม่มี"| filters{"มีตัวกรองค้างอยู่ไหม<br/>(status · action/prefix · resource · actor · since/until)"}
    filters -->|"มี"| clear["กดปุ่มล้างตัวกรอง แล้วโหลดใหม่"]
    filters -->|"ไม่มี"| offset{"อยู่หน้าไหน<br/>(ข้อความ 'รายการที่ N–M')"}
    offset -->|"ไม่ใช่หน้าแรก"| first["กลับหน้าแรก: ปุ่มก่อนหน้า หรือ ใส่ token ใหม่"]
    offset -->|"หน้าแรก"| scope{"หน้านี้ไม่เต็มหน้าสุดท้าย<br/>และ API ตอบ 200 ไหม"}
    scope -->|"ใช่"| allowed["token นี้เห็นเท่านี้จริง<br/>ตรวจ membership ที่ API ไม่ใช่ในเบราว์เซอร์"]
    scope -->|"ไม่"| request["เอา request id จากแถบ error ไป grep ใน log ของ API"]
    api --> request
    clear --> first
```

The page never invents rows and never hides a refusal: if the API answered, the panel shows its code, and if
it answered with fewer rows than the page size, that page is the end of the list.

### Member listings

`GET /api/v1/tenants/{id}/members` and `GET /api/v1/projects/{id}/members` both accept `?role=` and
`?account_active=true|false` on top of `limit`/`offset`. Use `?account_active=false` to find accounts that
were deactivated but still hold a membership row. Project member listings are also readable by tenant
owners/admins, not only project owners.

## 4. Backups (development stack only)

```bash
# write a mode-0600 custom-format dump (never overwrites; validated before publication)
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py backup

# the same, to a path you choose (default: backups/no7-<UTC timestamp>.dump)
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py backup --output /backups/no7-manual.dump

# check an existing dump without touching the database
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py verify backups/no7-<timestamp>.dump

# validate only, then the destructive restore of the dev database
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore backups/no7-<timestamp>.dump
PYTHONPATH=apps/api .venv/bin/python scripts/db_maintenance.py restore backups/no7-<timestamp>.dump \
  --apply --confirm-database no7
```

`verify` rejects symlinks, non-regular files, empty files, files that do not start with the `PGDMP`
custom-format magic, and dumps readable by group or others, before it starts a container. The apply step
runs `pg_restore` with `--clean --if-exists --exit-on-error --single-transaction`, so a failure halfway
through rolls the whole restore back instead of leaving the dev database dropped and half-restored — the
migrations build no `CONCURRENTLY` indexes, which is what would make one transaction impossible. `/backups/` is
git-ignored because dumps contain personal and audit data.

**Not yet verified:** an actual backup followed by a restore and an application health check on the
approved Proxmox staging VM. `scripts/db_maintenance.py restore-drill` automates the restore-into-a-scratch-
database comparison — row counts for `tenants`, `projects` and `audit_logs`, plus the `alembic_version` revision
on both sides, because a dump taken before a migration can match row for row and still restore a schema this
code cannot use — but it has not been run against the target either. That drill is a Phase 2 exit item; do
not record it as done until it runs against the target. When it does run, keep the result: add
`--report /backups/drill-<timestamp>.json` to `restore-drill` and the JSON file (mode `0600`, never
overwritten) records the dump path, the live and restored counts and whether they matched — the pair of dump
and report is the evidence, and a mismatch is recorded as well so a failed drill cannot be lost.

`scripts/db_maintenance.py list-backups --directory /backups --older-than-days 30` answers the question that
comes before any of that: is there a dump here worth drilling? It reports counts and sizes, the oldest and
newest dump, dumps older than the cutoff, dumps readable by group or others, files that are not `PGDMP`
archives, unreadable files and `*.dump` symlinks — and exits `1` on those problems, so an over-shared or
truncated dump is caught before it is copied or restored.

## Before a bring-up on the target VM

`scripts/preflight.py` is the cheap, read-only go/no-go that runs *before* anything starts. Every row is a
question that otherwise costs an afternoon:

| Row | Question | What a failure means |
| --- | --- | --- |
| `repository` | Are `infra/compose.yaml`, `apps/api/Dockerfile`, `infra/migrations` and `alembic.ini` present? | The checkout is incomplete or you are not in the repository root |
| `compose_file` | Does `yaml.safe_load` accept it, and which services does it declare? | A YAML error, or an empty `services:` map |
| `env_file` | Does `.env` exist with mode `600`, and does it define every `${NAME:?...}` the compose file demands? | The missing names are printed; values never are |
| `docker`, `docker_compose` | Do `docker --version` and `docker compose version` answer? | Docker is absent, or only Compose v1 is installed |
| `backups` | Does the dump directory hold anything that should not be trusted? | Names the dump that is over-shared, not an archive, unreadable or a symlink |
| `migrations` | Deliberately `skipped`: this needs the stack | Run `scripts/smoke_check.py --check-migrations` after step 3 of the bring-up |

Add `--json` for a single object (exit code still carries the verdict). `--env-file`, `--compose-file` and
`--backup-directory` point the checks elsewhere, which is how the tests run them against a fake repository.
Preflight is read-only: it starts no container, writes nothing and proves nothing about the target.

## 5. Known gaps (do not claim these are done)

The enforced controls, their code locations and this same gap list are collected in
[`SECURITY_NOTES.md`](SECURITY_NOTES.md); read it before describing the platform to anyone outside the team.

- Real OIDC issuer and the browser login/session UI: the API verifies bearer tokens, but no IdP has been
  configured and there is no login page or session store.
- Compose/PostgreSQL 16 and the backup/restore drill on the Proxmox VM. The bring-up order and the record to
  store are written in `docs/COMPOSE_BRINGUP.md`, but nobody has run it yet.
- Onboarding a real pilot repository end to end (decision D-05). Manifest validation and read-only
  inspection exist; no real repository has been onboarded.
- Distributed rate limiting: the authentication failure throttle is per process, so more than one API
  process needs a shared limiter before it is meaningful.
- Production exposure remains disabled: `/docs`, `/redoc` and `/openapi.json` are off when
  `NO7_ENVIRONMENT` is production unless `NO7_EXPOSE_DOCS` overrides it.
- Audit retention: there is no delete/prune path, on purpose. ADR-006 lists the questions the owner has to
  answer before any code is written.
