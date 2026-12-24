# Compose bring-up order (target VM only)

This page is the copy-paste sequence for starting the development stack on the approved Linux VM:

1. `docker compose up` (builds, waits for PostgreSQL/Redis health, runs the migration gate),
2. `alembic upgrade head` (explicit, idempotent confirmation that the schema is at head),
3. `scripts/smoke_check.py --check-migrations` (run inside the api container: proves readiness and that the
   schema is at head, with the container's own database settings).

Step 0 is a read-only preflight, because the usual reason step 1 fails is boring: a missing path, a `.env`
that is world-readable or short of a variable the compose file refuses to default, or Docker installed without
the Compose v2 plugin.

```bash
PYTHONPATH=apps/api .venv/bin/python scripts/preflight.py
```

It prints one row per check (`repository`, `compose_file`, `env_file`, `docker`, `docker_compose`, `backups`,
`migrations`) and exits `1` when any row failed. The required variable names are read out of
`infra/compose.yaml` itself (`${NAME:?...}`), so this list cannot drift from the file the stack runs, and no
value is ever printed — only names. `migrations` is `skipped` on purpose: it needs the stack, which is step 3.
Passing preflight proves nothing about the target; it only says the preconditions are ready.

The same order as a diagram — every "no" branch sends you back to the failing gate, never past it:

```mermaid
flowchart TD
    pre["Preconditions: .env with NO7_POSTGRES_PASSWORD, docker group, ssh tunnel"] --> up["1. docker compose up -d"]
    up --> healthy{"postgres and redis healthy"}
    healthy -->|"no"| logs1["logs postgres and logs redis, then up -d again"]
    healthy -->|"yes"| migrated{"migrate exited 0"}
    migrated -->|"no"| fixmig["read logs migrate: fix the migration or the connection, never skip the gate"]
    migrated -->|"yes"| ready2{"api /health/ready = 200"}
    ready2 -->|"no"| fixapi["the dependencies map names the failing dependency"]
    ready2 -->|"yes"| head["2. alembic current = 20261202_11_local_control_events"]
    head --> smoke2["3. smoke_check.py --check-migrations inside the api container"]
    smoke2 --> dash2["4. dashboard on 5173 shows the same readiness"]
    dash2 --> evidence["6. save the evidence file outside Git"]
    evidence --> row["only then update the exit-checklist row in PHASE_2_REPORT.md"]
    logs1 --> healthy
    fixmig --> migrated
    fixapi --> ready2
```

**Status: not executed anywhere yet.** The development sandbox this repository was built in has no Docker
daemon, no Compose plugin and no PostgreSQL 16 server, so neither the stack nor this sequence has ever been
run, and the api image was never built either — including the copy of `scripts/smoke_check.py` that §3
depends on. CI exercises PostgreSQL 16 as a service container and runs Alembic against it, which is *not* the
same evidence. Treat every "expected" line below as a prediction until the operator records the real output —
see [§6](#6-record-the-evidence). Do not tick the "Compose + PostgreSQL 16 on the Proxmox VM" row of the exit
checklist ([`PHASE_2_REPORT.md`](PHASE_2_REPORT.md#phase-2-exit-checklist)) before that record exists.

Run everything from the repository root on the VM. Nothing here belongs on the Proxmox host itself.

## Preconditions

- Linux VM with Docker Engine 24+ and the Compose v2 plugin (`docker compose version` must print `v2.x`;
  the standalone `docker-compose` binary is not supported).
- About 2 vCPU, 4 GB RAM and 20 GB free disk for images plus the two named volumes.
- The checkout is at a reviewed commit. Record it first:

  ```bash
  git rev-parse HEAD          # copy this into the evidence record in §6
  git status --short          # must be empty: never bring up an unknown tree
  ```

- Local environment file, created from the template and edited before the first `up`:

  ```bash
  cp .env.example .env
  ${EDITOR:-vi} .env          # set NO7_POSTGRES_PASSWORD to a fresh value; keep it out of Git
  chmod 600 .env
  ```

  `infra/compose.yaml` interpolates `${NO7_POSTGRES_PASSWORD:?...}`; with the variable unset Compose aborts
  with `Set NO7_POSTGRES_PASSWORD in .env` instead of starting a database with a blank password. That
  failure is expected and correct. Leave the three `NO7_OIDC_*` values blank until an issuer is approved:
  database and Redis still report `available`, while `/api/v1/status` keeps saying
  `identity_provider: not_configured`.

- Leave `NO7_CROSS_PROJECT_EVENTS_ENABLED=false` and the Phase A HMAC secret blank by default. Setting it to
  `true` is not a worker switch, but it does expose the signed projection receiver: do so only after the Kanbo
  and No7 owners have reviewed the allow-list, HMAC secret handling, timestamp policy, and manual-dispatch
  procedure. It never enables agents, source mounts, shell, GitHub, patches, merges, or deployment.

- Ports: `api` binds `127.0.0.1:8000` and `dashboard` binds `127.0.0.1:5173`, both to guest loopback only.
  Reach them through an SSH tunnel (`ssh -L 8000:127.0.0.1:8000 -L 5173:127.0.0.1:5173 <vm>`). Do not edit
  the port bindings to `0.0.0.0` — there is no TLS or reverse proxy in front of this stack.

- Images and probes (from the file, not from memory): `postgres:16-alpine` probed with
  `pg_isready -U no7 -d no7` and `redis:7-alpine` probed with `redis-cli ping`, both on a 5s interval,
  3s timeout and 12 retries; `api` probes `/health/ready` every 10s with a 3s timeout and 6 retries, so
  the dashboard never starts against an API that has not answered readiness yet.

- Addresses inside the network: `api` gets `NO7_REDIS_URL: redis://redis:6379/0`, and `dashboard` gets
  `VITE_API_PROXY_TARGET: http://api:8000`. `api` reads its team config from
  `NO7_CONFIG_PATH: /app/config/team.example.yaml` — the example file shipped in the image, never a real
  team file; mounting one is a deliberate change, not a default.

- State lives in two named volumes, `no7-postgres-data` and `no7-redis-data`, on one bridge network
  `no7-private`. Nothing is bind-mounted from the host, so deleting the volumes (§5) is the only way to
  lose the dev database.

## 1. Bring the stack up

```bash
docker compose -f infra/compose.yaml --env-file .env up -d --build
docker compose -f infra/compose.yaml --env-file .env ps
```

Expected: `postgres` and `redis` report `healthy`, `migrate` reports `Exited (0)`, and `api` plus
`dashboard` report `Up (healthy)`. The migration log tail should name the head revision and then stop:

```bash
docker compose -f infra/compose.yaml --env-file .env logs --tail=20 migrate
```

The order is enforced by the file itself, not by the operator: `migrate` waits for
`postgres: service_healthy`, `api` waits for `migrate: service_completed_successfully` plus healthy
PostgreSQL and Redis, and `dashboard` waits for `api: service_healthy`. That is why a single
`up -d --build` is correct and why `--no-deps`, `up api` alone, or editing `depends_on` while debugging
are all wrong: they let the API start on an empty schema.

## 2. Confirm the schema is at head

The gate above already ran `alembic upgrade head`. Confirm it from two independent places — inside the app
image, and in the database itself:

```bash
docker compose -f infra/compose.yaml --env-file .env run --rm migrate
docker compose -f infra/compose.yaml --env-file .env exec -T postgres \
  psql -U no7 -d no7 -c 'select version_num from alembic_version;'
```

Expected: the `run` prints nothing new (or `Running upgrade ... -> 20261202_11_local_control_events` on a
fresh volume), and the query returns exactly one row equal to the script head in
`infra/migrations/versions/` — currently `20261202_11`. Re-running `alembic upgrade head` is idempotent; it
is the safe way to re-check after pulling new migrations. A second row, an empty table, or a revision you
cannot find in `infra/migrations/versions/` stops the bring-up: do not run the smoke check "to see".

## 3. Run the smoke check

Run it **inside the API container**: that is the only place with both a reachable database and the right
`NO7_DATABASE_*` values, because `infra/compose.yaml` deliberately publishes no PostgreSQL port.

```bash
docker compose -f infra/compose.yaml --env-file .env exec -T api \
  python scripts/smoke_check.py --base-url http://127.0.0.1:8000 --check-migrations \
  --check-fail-closed
```

The dashboard is a second container, so check it from the VM once it is up:

```bash
python3 scripts/smoke_check.py --base-url http://127.0.0.1:8000 \
  --check-fail-closed --check-metrics --check-dashboard --dashboard-url http://127.0.0.1:5173
```

`metrics_endpoint` proves `/metrics` answers with the documented counters; a `404` is reported as
“metrics disabled (production default)” rather than as a network failure, so the two cannot be confused.
`dashboard_page` proves the page itself is served (mount point plus module script, not a proxy error page) and
`compose.yaml` sets `NO7_REDIS_URL`, so the API log must show `auth_failure_limiter backend=redis`; record
that line with the smoke-check output, and record one `/metrics` scrape (`no7_http_requests_total`,
`no7_auth_failures_total`, `no7_auth_failure_limiter{backend="redis"}` and a non-empty
`no7_http_request_duration_seconds_count`, which proves the histogram is filled on a real stack). `dashboard_api_proxy` calls `/health/live` **through the dashboard**, which is the only way to catch a wrong
`VITE_API_PROXY_TARGET` before an operator concludes "the dashboard is broken". `dashboard_audit_proxy` goes one
step further and calls a real panel path — `GET /api/v1/tenants/…/audit?limit=20&offset=0` — again through the
dashboard and without a token, so it proves nested `/api` paths and their query strings survive the proxy; the
answer must be one of the API's fail-closed codes with an `x-request-id`. Record all three rows.

`--check-fail-closed` is the step that proves authentication is actually on in this deployment: it calls
five protected `GET` routes without a usable token — including the nested `/api/v1/tenants/{id}/audit` route
the audit panel calls, probed with a fixed UUID and `?limit=20` — and records the refusal code each returned.
Record that output next to the readiness output — "the API answered 401/503
`identity_provider_not_configured` on all five" is the evidence, "the dashboard looked fine" is not.

`apps/api/Dockerfile` copies `scripts/smoke_check.py`, `alembic.ini` and `infra/migrations` into the image, so
the six checks run unchanged there: `health_live`, `health_ready` (every dependency `available`),
`api_status` (service identified, `agent_execution` and `production_deployment` still `disabled`),
`execution_disabled`, `security_headers` (the four headers on a real response) and `migrations_at_head`. Expected output is one JSON document (`sort_keys`, two-space
indent) with `"ok": true`. The command exits `1` on any failure and is safe inside `set -e`.

From the host, with a tunnel, the same script runs without `--check-migrations`:

```bash
PYTHONPATH=apps/api python3 scripts/smoke_check.py --base-url http://127.0.0.1:8000
```

That reaches the published API port and reports `migrations_at_head` as `skipped`, never as `ok`; the
revision is then covered only by the §2 query. Record which variant ran (§6) — a skipped row is not evidence
for the schema.

When anything fails, read the detail before changing a setting:

```bash
curl -sS http://127.0.0.1:8000/health/ready | python3 -m json.tool
docker compose -f infra/compose.yaml --env-file .env logs --tail=50 api
```

## 4. Confirm the dashboard sees the same state

With the tunnel open, load `http://127.0.0.1:5173/`. The readiness panel must show `LIVENESS · ALIVE`,
`READINESS · READY`, and `database`/`redis` both `available`. `UNKNOWN` means the browser could not reach an
endpoint (usually a missing tunnel), and `not_configured` on a dependency means the API has no connection
settings — neither is a green light. The `Operator registry` panel reads the tenant registry only when a
super-admin token is pasted into it; with OIDC still unconfigured the API answers
`identity_provider_not_configured`, which the panel shows verbatim instead of an empty table; the Projects
panel is loaded by the same token and stays empty-with-a-reason until one is accepted. The audit panel follows the same token: press "กิจกรรม" on a tenant row and the last 20 rows of `GET /api/v1/tenants/{id}/audit` appear with the action, the actor and the `request_id` that ties the row to the API log. On a fresh stack that table is empty because nothing has been mutated yet — an empty audit trail is the expected first state here, not a broken panel. No sign-in
is possible yet, so these two panels are the whole dashboard scope on the target. The readiness panel re-checks every 30 seconds and prints the time of its last read, so a
dependency that recovers shows up without a reload.

The metrics panel reads `/metrics` through the same proxy on every refresh: the `2xx/4xx/5xx`
counters, the limiter backend and one row per status class with `_sum / _count` as the mean and the
first bucket that holds every sample as the upper bound. `NO7_ENVIRONMENT=development` in this file
keeps the scrape open on purpose; if it answers 404 the panel says the scrape is closed instead of
drawing zeros, so a production default is never mistaken for "no traffic".

## 5. Stop or reset

```bash
docker compose -f infra/compose.yaml --env-file .env down        # keeps both named volumes
docker compose -f infra/compose.yaml --env-file .env down -v     # DELETES no7-postgres-data and no7-redis-data
```

`down -v` is a data-loss command. Only run it after `scripts/db_maintenance.py backup` has produced a dump and
`verify` accepted it ([`OPERATOR_RUNBOOK.md`](OPERATOR_RUNBOOK.md) §4); there is no other copy of the dev
database.

## 6. Record the evidence

The exit criterion is met by evidence, not by this page. Save one file (for example
`/var/log/no7/compose-bringup-<date>.txt`, outside Git) containing:

- `git rev-parse HEAD` of the checkout and the date/time,
- `docker compose ps` after §1, plus `logs --tail=20 migrate`,
- the `alembic_version` row from §2,
- the full JSON from §3, stating whether it came from inside the container (with `--check-migrations`) or
  from the host (revision `skipped`, so §2 alone covers the schema),
- a screenshot or copied text of the dashboard readiness panel from §4,
- `docker compose version` and `docker --version`.

Then update the exit checklist row in [`PHASE_2_REPORT.md`](PHASE_2_REPORT.md) and the Compose gap line in
[`OPERATOR_RUNBOOK.md`](OPERATOR_RUNBOOK.md) §5, quoting that record. Until it exists, every statement about
this stack stays "documented, not run".

## Failure map

| Symptom | Likely cause | Next step |
| --- | --- | --- |
| `Set NO7_POSTGRES_PASSWORD in .env` | No `.env`, or the variable is empty | §Preconditions: create and edit `.env` |
| `NO7_REDIS_URL must start with redis:// or rediss://` at start | The Redis URL has a typo or another scheme | Fix the value in `.env`; the process refuses to start rather than failing readiness later |
| `migrate` exits non-zero, `api` never starts | Migration failure; `api` waits on `service_completed_successfully` on purpose | Read `logs migrate`; fix the migration or the connection settings, never bypass the gate |
| `api` restarts, `/health/ready` returns `503` with `database: unavailable` | Wrong host/port/password, or PostgreSQL still starting | `logs postgres`, then re-run `up -d`; `/health/live` staying `alive` during this is expected |
| Readiness shows `redis: unavailable` | Redis container unhealthy | `logs redis`; the stack does not fall back to in-process state |
| `bind: address already in use` on 8000/5173 | A previous stack or a local dev server still holds the port | `docker compose ... ps`, then `down`; stop local `uvicorn`/`vite` |
| `permission denied` on `/var/run/docker.sock` | User not in the `docker` group | `sudo usermod -aG docker "$USER"`, then re-login |
| Dashboard shows `UNKNOWN` for everything | Tunnel closed or a proxy target mismatch | Re-open `ssh -L`; the Compose target is `http://api:8000` inside the network |
| `security_headers` fails with `missing=[...]` | Something in front of the API strips headers (proxy) or the middleware was removed | Check `curl -D- -o /dev/null http://127.0.0.1:8000/health/live` and whatever sits in front; do not relax the check |
