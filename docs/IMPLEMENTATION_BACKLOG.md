# No7 AI Dev Team V2 — Implementation Backlog

สถานะเริ่มต้น: **Phase 0 reports complete; architecture approval pending.** แบ่งงานตาม dependency; Phase 1+ ยังไม่เริ่มจนกว่าเจ้าของงานยืนยัน target และ ADR.

## P0 — Decisions blocking implementation

| ID | งาน | Depends on | Definition of done |
|---|---|---|---|
| D-01 | ยืนยัน deployment mode (Windows local / hybrid / hosted) และข้อจำกัดเครื่องจริง | — | **เลือก hybrid/Proxmox แล้ว**; เก็บรายละเอียดผู้รัน Docker/DB/Redis, worker host, network boundary และ path policy ในการออกแบบ integration |
| D-02 | อนุมัติ/แก้ ADR-001..005 | D-01 | ADR มีสถานะ Accepted และไม่มี decision conflict |
| D-03 | เลือก identity provider/session strategy | D-01 | กำหนดผู้ใช้/roles, session lifetime, MFA/SSO, CSRF/Origin policy |
| D-04 | เลือก model/connectors ที่อนุญาต | D-01 | ระบุ adapters/capability; credentials อยู่ใน secret manager นอก repo |
| D-05 | เลือก pilot repository และ project scope | D-01 | repository ที่ได้รับอนุญาต, branch/worktree policy และ test commands ถูกบันทึก |
| D-06 | อนุมัติ budget, retention และ data residency | D-02, D-04 | กำหนด cost caps, event/log retention, deletion/audit rules |
| D-07 | บันทึกขอบเขต AI Development Office บน VM100 แยกจาก Windows Trading Pro/MT5 | D-01 | **เอกสารเริ่มต้นแล้ว** ใน `docs/VM100-DEVELOPMENT-OFFICE-BOUNDARY-V1.md`; worker, API contract, identity, VM, Cloudflare และ runtime acceptance ยังไม่ทำ/ไม่ผ่าน |

## P1 — Phase 1: reproducible runtime

| ID | งาน | Depends on | Acceptance evidence |
|---|---|---|---|
| P1-01 | สร้าง monorepo folders, Python/TypeScript package manifests และ pinned dependencies | P0 target selected | **Implemented**; `requirements.lock`, `requirements-dev.lock`, `package-lock.json` checked in; local install/build passed |
| P1-02 | เพิ่ม format/lint/typecheck/unit-test commands และ shared CI checks | P1-01 | **Implemented and enforced in CI**; Ruff lint + format check, `pip check`, pytest with a PostgreSQL 16 service, Alembic offline SQL, schema/YAML parsing and the dashboard build/audit run on every push and PR; no Python type checker is configured yet |
| P1-03 | สร้าง config loader/validator สำหรับ team config | P1-01 | **Implemented** for example team YAML; project/model/policy config loaders remain future work |
| P1-04 | สร้าง event contract validator จาก JSON Schema | P1-01 | **Implemented**; valid sample and unknown-field rejection tested |
| P1-05 | สร้าง API skeleton, health/readiness, versioned OpenAPI และ safe status | P1-01 | **Implemented**; readiness fails closed and seven local tests pass; production auth/logging remain future work |
| P1-06 | Compose dev-only Postgres/Redis/API/dashboard (ถ้า target รองรับ) | P0, P1-01 | **Drafted, not verified**; loopback-only app ports, no DB/Redis host ports, health checks/volumes; Docker unavailable here |
| P1-07 | Add env example, setup guide, backup/restore baseline | P1-01 | **Partially implemented**: env/setup docs and guarded dev-only PostgreSQL backup/restore helper exist; actual restore drill awaits Docker-enabled target |

## P2 — Phase 2: API, identity, project registry
<!--
Continuous hardening queue. Each entry is one loop: keep it small, tested, and shippable on its own.
Only work that needs no external credential is queued here; anything that needs a real IdP, the
Proxmox target or Docker/Compose stays in the "Remaining" line of P2 below.

Batch 2 (queued, same rules — small, tested, shippable alone):

Batch 3 outcome: item 12 is blocked on the login/session UI (the dashboard cannot send a super-admin
bearer token without it, and fabricating data is not acceptable); item 13 shipped with the runbook; item 14
needed nothing — `execution.test_commands` has been schema-validated data only since the onboarding
groundwork, and nothing in the code reads it.

Batch 4 outcome: items 16 (dashboard readiness panel), 17 (data-only `execution.test_commands` pinned by
tests), 18 (audit `?resource_id=`) and 19 (Compose bring-up order) are all merged. Item 19 shipped as
`docs/COMPOSE_BRINGUP.md`: the sequence, the failure map and the evidence record are written down, but the
sequence itself has never executed because no Docker daemon or target VM is reachable from here.

Every remaining exit item needs an owner input (an OIDC provider, a pilot repository under D-05, a shared
rate-limit store) or the target machine. Further iterations therefore harden what executes today — a guard,
a test or a document that keeps an existing guarantee honest — and must say which exit row they do *not*
close.

Batch 5 outcome (items 20-33, all merged; every item kept the system working and shipped with tests):

- 20 smoke check reads the four security headers from a real response; an unreachable API is one failed
  `http_reachable` row, not a traceback.
- 21 `provision_user.py --list` takes `--role user|super_admin` and `--inactive`.
- 22 all three audit readouts are pinned to `AUDIT_QUERY_PARAMETERS` by an OpenAPI-schema test.
- 23 the smoke check survives HTML/proxy answers and requires the dependency map.
- 24 audit details redact credential-shaped values, not only sensitive key names.
- 25 `docs/SECURITY_NOTES.md` collects the enforced controls and the open gaps; a test keeps the quoted
  limits equal to the code constants.
- 26 oversized audit details keep `request_id` through the size fallback.
- 27 the dashboard readiness panel re-checks every 30 s, shows the last check, cannot overlap.
- 28 the destructive restore is one transaction (`--single-transaction`).
- 29 readiness failures are logged server-side by exception class; the public body stays coarse.
- 30 the team config that pins `execution.*` to `deny` is validated at startup.
- 31 `NO7_REDIS_URL` scheme is validated at settings load instead of surfacing at readiness.
- 32 startup states which OIDC case it is in (`provided=none` / `provided=<names>`), names only.
- 33 the audit `since`/`until` window is pinned as inclusive on both ends.
- 34 this close-out: the queue above is complete and the next items need something from outside the repo.

Batch 5 follow-ups landed after the close-out: 35 gave the dashboard its first tests (`node --test` on the
registry helpers), 36 added the in-memory operator token panel that reads the tenant registry, 37 reuses
that token for the membership-scoped Projects panel, 38 added `--check-fail-closed` to the smoke check
so the target bring-up records that authentication actually refuses, not just that the process is alive,
39 put the request id into every authentication-failure log line so a refused request can be traced, 40
shows that id in the dashboard when the registry call is refused, 41 added the registry status filter
with a bounded page size, 42 added `--check-dashboard` so a bring-up also proves the dashboard serves its
page and can still reach the API through its own proxy, 43 shows which token is loaded, and 44 added the Redis-backed failure limiter (with an in-process fallback)
plus startup logging that makes `no7_api.*` INFO lines visible in a container, and 45 added the `/metrics`
endpoint (bounded counters, closed in production by default). Item 46 added the read-only `audit-age` report
that feeds the ADR-006 decision; the decision itself is still waiting for the owner. Item 48 taught the smoke
check to verify `/metrics` too, and 49 pinned the API surface (routes + which ones are public) so an
accidental exposure fails CI.

Item 50 rebuilt the README as a 20-section Thai guide with a Compose topology section, the dashboard request
lifecycle, the CI gate table and the ADR status table. Item 51 made the document diagram-first: nine Mermaid
blocks GitHub renders itself (architecture, request sequence, fail-closed decision tree, data model, install
choice, Compose bring-up order, dashboard lifecycle, operator walkthrough, CI gates) with prose that repeats
the essentials so an unrendered viewer still reads the same story, plus `test_readme_diagrams.py`. That test
parses every block structurally (`subgraph`/`end` balance, paired brackets and quotes, no dangling edge, every
node declared and connected, declared sequence participants) and ties the document to the code: an endpoint
inside a diagram must exist in `app.openapi()`, a `NO7_*` name must exist in `Settings`, a named repository
path must exist, the table of contents must match the `##` headings, and the published test count must equal
the collected suite (captured once in `conftest.py`, skipped for partial runs). Nine blocks were additionally
parsed with the real Mermaid parser outside the suite. Neither item closes an exit row: OIDC sign-in, the
Compose run on the target and the backup/restore drill are still open.

Item 52 widened that guard to the whole documentation set and turned two operator pages into diagrams.
`test_docs_markdown.py` reads `README.md` and every `docs/*.md` and checks a supported diagram type,
balanced `subgraph`/`end`, paired brackets and quotes, no dangling edge, every node declared and connected,
declared sequence participants and ER cardinality; it also proves that every local link resolves to a real
file **and** a real heading, that no link escapes the repository, that every code fence closes, that headings
are unique per page and that every page under `docs/` is indexed by the README. `test_readme_diagrams.py`
kept only the README-specific promises (ten numbered captions, table of contents, existing paths, published
test count). `docs/OPERATOR_RUNBOOK.md` gained a refusal-triage flowchart (liveness → readiness → smoke check
→ refusal code → the artifact to read next) and `docs/COMPOSE_BRINGUP.md` a gate-by-gate flowchart where every
"no" branch returns to the failing gate instead of past it. No exit row is closed by this either: sign-in, the
Compose run on the target and the restore drill still need the owner or the machine.

Item 53 pointed the same idea at the API table. `test_readme_api_contract.py` compares section 6 of the README
with `app.openapi()` in both directions (28 pairs, `/metrics` the only exemption) and forbids the `...`
shorthand that made the old rows ambiguous; it also AST-walks `no7_api` for every stable refusal code
(`HTTPException(detail=...)` and `_auth_failure`) and requires an exact match with the documented code table.
Writing the test found three real gaps — eight routes hidden behind `...`, the missing
`GET /api/v1/tenants/{id}/projects` row, and `invalid_identity_subject`, which the API could emit but the
document never named — all three are fixed. The README also gained an eleventh diagram: the trust boundary,
separating what the build enforces today from what is still a gap. No exit row moves: this is documentation
and contract work, not sign-in, Compose on the target, or the restore drill.

Item 54 took the same contract idea to the operator surface with `test_operator_surface.py`: the README
environment table must list exactly the `Settings` fields (plus the Compose-only password, with the
`_PORT`-style siblings expanded), no operational document may name a `NO7_*` variable that does not exist,
every `--flag` written after `scripts/<name>.py` in a bash block must be accepted by that script's
`argparse`, every flag a script defines must be documented somewhere, and every `db_maintenance.py`
subcommand must be mentioned. It found four real gaps — `backup --output`, `onboard_project.py --manifest`
and `--compact`, and `provision_user.py --offset` — now documented in the README, the runbook and the
onboarding page. The README also gained a twelfth diagram: which `NO7_*` variable configures which part of
the system, and what a missing one does. No exit row moves.

Item 55 pointed the guard at the numbers inside the runbook: `test_runbook_claims.py` requires the
`--check-fail-closed` probe paths to equal `FAIL_CLOSED_PROBES` (promoted to a constant in the script), the
named refusal codes to be a subset of `REFUSAL_CODES`, the limiter sentence to quote the real defaults, the
request caps to quote 64 KiB and 8 KiB, every `SECURITY_HEADERS` pair to appear verbatim, and the metrics
table to name the three scraped series. It also found the runbook never stated the request caps, which are
now written down. The README gained a thirteenth diagram: what a refused request leaves behind — log line,
metric counter and (for authenticated mutations) the audit row — and how one `request_id` joins them. No exit
row moves.

Item 56 did the same for the backup page: `test_backup_docs_claims.py` requires `docs/DEV_DATABASE_BACKUP.md`
to quote the real timeout, `PGDMP` magic, `0600`/`0700` modes, the four `pg_restore` flags,
`--confirm-database no7`, the default `backups/no7-<UTC>.dump` destination and the `/backups/` ignore, and to
keep the promise that no password reaches the command line. The literals became `BACKUP_FILE_MODE`,
`BACKUP_DIR_MODE` and `RESTORE_FLAGS`, so code and page quote the same symbol; the directory mode was
undocumented and is now written down. The README gained a fourteenth diagram: backup → verify → restore,
with the two free stop points and the single step that changes the database. No exit row moves — the drill
still needs the target machine.

Item 57 closed the documentation family with the onboarding page: `test_onboarding_docs_claims.py` pins
`docs/PROJECT_ONBOARDING.md` to `onboarding.py` and `config/project-manifest.schema.json` — the 32 KiB cap,
the `.no7/project.yaml` path, the loaded schema file, the report shape against the page's JSON example, the
schema bounds the page quotes, and the `deny` constants — while `SECURITY_NOTES.md` must keep quoting the same
size limit. The README gained a fifteenth diagram: what onboarding reads, what it refuses, and the two things
it deliberately does not do (call a model, execute `execution.test_commands`). The three operator pages that
quote numbers (runbook, backup, onboarding) now each have a test that fails when those numbers stop matching
the code. No exit row moves.

Item 58 closed the last operator page in that family: `test_compose_docs_claims.py` loads
`infra/compose.yaml` and holds `docs/COMPOSE_BRINGUP.md` to it — the five services, the two loopback ports
(and the absence of a PostgreSQL port), all three `depends_on` conditions, the named volumes and network, the
required `${NO7_POSTGRES_PASSWORD:?...}` interpolation, both image tags with their probe commands and
healthcheck timings, the in-network addresses and the config path, the files `apps/api/Dockerfile` copies in,
the six check names the script returns, the head revision and the four fail-closed probes. Four facts the page
had only implied are now written down. The same item fixed three prose references that earlier renumbering had
left pointing at the wrong diagram ("อ่านภาพที่ 7/11/13" under captions 9/15/16) and added the check that
makes that class of drift impossible: an "อ่านภาพที่ N" paragraph must sit under caption N. The README gained
a sixteenth diagram — which page is pinned to which artefact, and which pages are deliberately historical.
No exit row moves; the page itself still says the sequence has never run.

Item 59 gave the build its first latency signal. `/metrics` could say *what* failed but never *how slow*:
the middleware already measured every request for the access log and then threw the number away. That
measurement now fills `no7_http_request_duration_seconds`, a histogram with the status class as its only
label and a fixed ladder of eleven buckets plus `+Inf` (5 ms … 10 s), so the series count is bounded at six
classes × twelve lines and cannot grow with traffic. A request that was never timed still increments the
counter but adds no histogram sample, and a negative measurement is clamped instead of skewing `_sum`.
`--check-metrics` now expects the fourth series, the runbook table lists every bucket (compared with
`DURATION_BUCKETS` by `test_runbook_claims.py`, arithmetic included) and the README must name every series
the runbook documents. The README gained a seventeenth diagram: which series answers which question during
an incident, and what the build still does not have (no metrics backend, no retention, no alerting, no
p95/p99). No exit row moves — the numbers exist, the backend that would keep them does not.

Item 60 made that histogram prove itself. `--check-metrics` used to accept a scrape that merely declared
the series; a histogram with `_count 0` says nothing and would have passed. The probe now sends one
`GET /health/live` before scraping (the scrape is rendered before its own request is counted) and fails on
`histogram_samples=0` with the reason in the detail. `LATENCY_METRIC` became a constant so the script, the
page and the tests quote one name, and `test_runbook_claims.py` now checks that the page describes the probe
the script actually runs, not a weaker one. Verified against a live local API: `histogram_samples=5`,
`_sum 0.04711`, sane `le="0.05"` and `+Inf` buckets. No exit row moves.

Item 61 pointed the same guard at the workflow itself. `test_ci_workflow_claims.py` reads
`.github/workflows/ci.yml` and compares it with the pages in both directions: every gate in the README
section 13 table must exist as a step (and every step must be documented), the job set and the `dashboard`
command order must match, `python-version 3.11` / `node-version 22` must equal the README prerequisites, the
CI `postgres:16-alpine` service must be the same image and the same `pg_isready -U no7 -d no7` probe as the
Compose stack, every `NO7_*` in the CI environment must be a real `Settings` field, `permissions` must stay
`contents: read`, and the manifest-parsing step must name files that exist. All eight tests passed on the
first run — this time the documentation was already right, and the guard exists so it stays right when a gate
is added, renamed or quietly dropped. No exit row moves.

Item 62 gave the new numbers a place to be read. The dashboard could show readiness and the registry, but
an operator who wanted the counters had to `curl /metrics`. A dependency-free parser
(`apps/dashboard/src/metrics.ts`, no React and no DOM) now feeds a metrics panel: the status-class counters,
the refusal codes, the limiter backend, and one latency row per class with `_sum / _count` as the mean and
the first bucket that holds every sample as the upper bound. A `404` renders "the scrape is closed" instead
of zeros, and a network failure renders an error, so "no data" can never be read as "no traffic". Nine new
`node --test` cases pin the parser (17 dashboard tests in total), `vite.config.ts` proxies `/metrics` beside
`/api` and `/health`, and the README gained a fifth diagram — which panel calls which endpoint, and what is
still `NOT CONFIGURED`. Verified against the live stack: the scrape through the dashboard origin reported
`missing=none histogram_samples=10`, and the parser read a real scrape (`2xx 9 · 0.8 ms · upper 0.005`).
Writing it caught one real bug in my own helper: because histogram buckets are cumulative, "highest bucket
with samples" was always `+Inf`, so the panel would have claimed every request needed more than 10 s. The
helper now returns the first full bucket. No exit row moves — there is still no login page, no metrics
backend and no p95/p99.

Item 63 gave that page the trail it was missing. The registry listed tenants and stopped there; an operator
asking "what happened in this tenant" had to leave the dashboard. Each row now has a "กิจกรรม" button that
loads one bounded page of `GET /api/v1/tenants/{id}/audit` with the same in-memory token and shows time,
action, domain, actor, resource and the `request_id` from `details` — the value that connects a mutation to
its log line. `apps/dashboard/src/audit.ts` keeps the rules pure and testable (nine new `node --test` cases):
the tenant id must be a UUID before it becomes a path, a row missing an id/an action/a timestamp is skipped
rather than half-shown, `limit` is clamped, and only a well-formed `request_id` is offered for search. The
README gained a row in the section 7 table and the dashboard diagram gained the audit edge. Verified in the
running stack that the route refuses without a database and still returns `x-request-id`; **the panel has not
rendered a real audit row, because no PostgreSQL is reachable here**. No exit row moves.

Item 64 tied the page to the API by test. The dashboard now calls eight paths and nothing checked that
they still exist, that the README table describes them, or that the browser can reach them.
`test_dashboard_endpoints.py` scans the TypeScript sources and compares both directions with
`app.openapi()`: a call to a removed route fails, a panel the README promises but the page never calls fails,
each prefix must be proxied, no file may set a request method or body (the page stays a viewer), and
`VITE_API_PROXY_TARGET` must still agree with the Compose file. Running it immediately caught two
normalisation bugs in the test itself — query templates were being read as path segments — which is the same
class of mistake the file exists to catch. No exit row moves.

Item 65 gave the audit panel the filters the API already documented. Before it, an operator could only see
the newest 20 rows of a tenant and had to guess which page held the history. `auditQueryFor` now builds the
query from `action_prefix`, `request_id`, `resource_type`, `since` and `until`, and refuses locally anything
the API would refuse: a prefix without its trailing dot, a request id shorter than eight characters, a time
without a timezone, an inverted window (reported with the API's own `invalid_audit_window` code). Dropped
values are named on screen so the operator learns why, instead of reading a bare 422. The duplicated rules
are not trusted: `test_dashboard_endpoints.py` now reads `AUDIT_ACTION_PREFIX_PATTERN`,
`AUDIT_REQUEST_ID_PATTERN` and `MAX_PAGE_SIZE` from the API and requires the same text in `audit.ts`. Four
new `node --test` cases cover the builder (30 dashboard tests in total). No exit row moves.

Item 66 put the last untested script under test. `scripts/dev.sh` is what the README tells a developer to run
for the whole stack, and it was nine lines that ran `docker compose up --build` with no checks at all — no
daemon, no Compose plugin, no `.env` and the wrong directory all failed halfway through Docker. It now
refuses outside the repository root, without `.env`, without `docker` and without the Compose v2 plugin
(each with the fix in the message), warns when `.env` is not mode 600, and forwards `--detach`/`-d` once.
`test_dev_script.py` (10 tests) drives it with a fake `docker` on `PATH`, so every refusal and the exact
Compose invocation are checked without a daemon, and the README section on the script is pinned too. The
first CI run failed for a reason worth keeping: the runner has a real `docker`, so the test now builds a PATH
from `sh`/`env`/`stat` shims only. No exit row moves.

Item 67 gave the audit panel its second page. With filters in place the panel could still only reach the
newest 20 rows of a tenant, so anything older was invisible. `auditQueryFor` now sends `offset` (only when it
moves the page, never a negative or non-finite one), and `auditStep` decides whether "ก่อนหน้า"/"ถัดไป" can
go anywhere: a page shorter than the page size is the end, and no step can land before zero. Applying a
filter resets to the first page — a filter that silently kept an old offset would look empty. `auditPage`
also reports how many rows it had to skip, and the panel says it out loud rather than showing a quietly
shorter page. Four new `node --test` cases (34 dashboard tests in total). No exit row moves.

Item 68 removed a crash waiting for a schema change. Two table cells called
`new Date(created_at).toISOString()`, which throws `RangeError` on a timestamp `Date` cannot parse, and a
throw during render unmounts the panel — the operator would see a blank page and no audit trail. `createdDay`
returns the UTC day or an em dash, and the two `node --test` cases feed it garbage including `2026-13-45` and
`null`. The audit table already had this guard; now every date cell does. No exit row moves.

Item 69 made the remaining plan readable instead of implied. README §19 now states what the dashboard track has
finished, and pairs every open exit row with the thing that unblocks it and the evidence that would close it
(ภาพที่ 20). The value is honesty at a glance: nothing on that diagram can be claimed from a sandbox, and the
diagram is the list an owner can act on. No code changes, no exit row moves.

Item 70 finished the paging story the audit panel started. `platform/tenants` was capped at one page of 100
with no way forward, so an operator with 101 tenants could not see the last one. `registryQuery` now takes
`{limit, offset}` and the registry has its own page buttons. Rather than copy the audit arithmetic, the step
rule moved into `paging.ts` (`pageStep`) and `auditStep` delegates to it — both tables now share one
definition of "a short page is the last page" and "never step below zero", and `paging.test.ts` (5 tests)
feeds it nonsense arguments. A new check in `test_dashboard_endpoints.py` requires every parameter the
registry page sends to be declared on the route. 42 dashboard tests in total. No exit row moves.

Item 71 closed the gap between what the API documents and what the panel offers. `AUDIT_QUERY_PARAMETERS` has
ten names; the page sent six. The three that an operator hunting one change actually needs — the exact action,
the resource id and the actor — are now inputs, validated before the request with the API's own patterns, and
dropped with their names shown rather than sent to earn a 422. The API-side test reads `AUDIT_ACTION_PATTERN`
and `AUDIT_RESOURCE_ID_PATTERN` from `no7_api.audit` and requires the same text in `audit.ts`, so the copy
cannot drift. 45 dashboard tests in total. No exit row moves.

Item 72 finished the last unpaged table. The projects fetch lived inside `loadRegistry`, which meant any paging
of the tenant registry would also reset the project list; `loadProjects` now owns it, with `projectsQuery` and
its own 50-row steps. "โหลดใหม่" refreshes both panels, and a token change or clear puts both back on page one.
The API-side check pins the parameters against `GET /api/v1/projects` (limit, offset, tenant_id, status), so
the page cannot send one the route does not accept. 46 dashboard tests in total. No exit row moves.

Item 73 wrote down the operator side of four items of panel work. Someone staring at an empty table had no
documented order of checks, so the runbook now walks it as a flowchart: is there an API code, is a filter still
applied, is this a page past the end, is a short page simply the end of the list? It also states the panel's
contract plainly — it never invents rows and never hides a refusal — and records the two page sizes and the
values the page refuses locally. No code changes, no exit row moves.

Item 74 made `--check-dashboard` prove the path every panel actually uses. `/health/live` being forwarded says
nothing about `/api/v1/tenants/{id}/audit?limit=20`, and a dev server that drops nested paths or query strings
would still pass the old check. The new probe asks for that exact path without a token and requires the API's
own refusal: a known code in `detail` plus an `x-request-id` that matches the middleware pattern, which a proxy
error page cannot produce. `404`/`405` is reported as "not proxied". Five tests cover the probe with an injected
fetcher, so the suite needs no network. No exit row moves.

Item 75 turned the item-74 probe into a pair. `--check-fail-closed` now includes the same nested route
(`/api/v1/tenants/{fixed-uuid}/audit?limit=20`) it had been ignoring: four flat collections could all refuse
while a mis-mounted router or a query-dropping proxy left the panel looking functional. The fixed id is a valid
UUID on purpose — otherwise the route answers `422` and a validation error would read as a security answer.
Three documentation gates (`test_runbook_claims`, `test_compose_docs_claims`, the README count) failed until
the runbook, security notes and bring-up page said "five" — which is the gates doing their job. No exit row
moves.

Item 76 gave ADR-006 the numbers it asks for. `audit-age` reported one total, which says nothing about *what*
a retention window would remove. `audit-retention-plan` groups the rows a cutoff would touch by month and
`resource_type`, and counts how many still carry a `request_id` — the link back to an access-log line. It is
read-only by construction, the tests assert no write verb appears in the SQL, the cutoff travels as a psql
variable, and no row content is printed. This is decision input, not a retention policy: ADR-006 stays
Proposed, and there is still no delete path anywhere in the codebase.

Item 77 made the audit page portable. An operator who has to put an incident in a ticket was retyping rows. The
panel now saves exactly the rows on screen as CSV — no request, no extra columns — and the serialiser is a pure
function tested for the two things that make a CSV dangerous to open: quoting (comma, quote, newline) and a
formula-shaped cell (`=`, `+`, `@`, tab, CR) that a spreadsheet would execute. The file name names the tenant,
the offset and the time, and a tenant name cannot smuggle a path into it. 50 dashboard tests in total. No exit
row moves.

Item 78 closed the last filter gap. `GET /api/v1/projects` accepts `status` (`registered`, `active`,
`archived`); the panel had no way to ask. `projectsQuery` now takes it, keeps only a declared value (whitespace
trimmed, anything else dropped rather than sent to earn a `422`), and the panel resets to page one when the
filter changes. The enum is not retyped on trust: the API-side check reads it from the OpenAPI schema and
requires the same three strings in `operator.ts`. 51 dashboard tests in total. No exit row moves.

Item 79 built the tool the backup→restore exit row needs. Until now the only proof available was "the archive
lists", which is not the question: the question is whether the data comes back. `restore-drill` dumps the
database, restores that dump into a scratch database, counts three tables on both sides and compares, then
drops the scratch database in a `finally` — including after a failure, so a retry never starts from a half
state. The live database is only read, an empty database is refused (an empty restore "matching" an empty
source proves nothing), and a mismatch exits `1`. The exit row **remains open**: this is the instrument, not
the evidence, and it has not been run against the Proxmox VM.

Item 80 made the drill leave a record. It printed to a terminal, which nobody can attach to a change ticket, so
`restore-drill --report PATH` writes a JSON evidence file: version, tool, UTC timestamp, dump path, the counts on
both sides and `matched`. The file is created `0600` with `O_EXCL` and is never overwritten — a second run with
the same path stops with exit `2`, so the first record stays intact — and a mismatch is written too, with exit
`1`, because a failed drill is exactly the evidence that must not be lost. Four tests hold it: the file's shape
and `0600` mode, the refusal to overwrite (bytes unchanged), the CLI writing on a mismatch and exiting `2` on the
second run, and a documentation contract that every field written is named on the backup page. Still no exit
row: recording a drill is not running one, and no drill has run on the target.

Item 81 looked at the directory instead of one file. `verify` judges a dump when someone already suspects it;
what nobody did was notice that one dump in the directory is world-readable, truncated, or a symlink. `list-backups
--directory DIR --older-than-days N` is a read-only inventory: counts and bytes, oldest and newest, and four
problem lists (`too_open`, `not_archives`, `unreadable`, `symlinks`) plus `stale` for dumps past the cutoff. It
starts no container, reads five bytes per dump, never writes, and exits `1` only for a real problem — an old
dump is a policy question (ADR-006), not a failure. Five tests cover the counts, every problem class, staleness
against an injected `now`, a missing directory, and the CLI exit codes. No exit row moves.

Item 82 made the two audit reports machine-readable. `audit-age --json` and `audit-retention-plan --json` emit one
JSON object on one line — `report_version`, `tool`, `read_only: true` and the same numbers, month buckets
included — so the input to ADR-006 can be filed verbatim instead of retyped. The flag adds no query and no write:
the same read-only statement runs either way, and the human output is byte-for-byte unchanged when the flag is
absent. Two tests hold the key set, the one-line body and the unchanged summary. No exit row moves; the owner
still has to decide the retention policy.

Item 83 fixed the hole the drill left. Counting rows proves data came back, not that it came back *usably*: a dump
taken before a migration carries the same rows into a schema the running code cannot query. The drill now reads
`alembic_version` on both sides, reports `live_revision`, `restored_revision` and `schema_matched`, records them
in the evidence file, and exits `1` with "Schema revisions differ" when they disagree — `matched` still means row
counts only, so the two failures stay distinguishable in a log. An unreadable revision (no `alembic_version`) is
`null` and explicitly not a pass. Four tests. The exit row still needs the target VM; the drill itself has never
run there.

Item 84 closed the gap that drill left at its own door. It accepted any regular file, then failed inside
`pg_restore` — after dropping and recreating the scratch database — and it never refused a dump with mode `644`,
which is a file full of personal data readable by anyone on the host. The four cheap local checks `verify`
already ran are now a single helper (`_require_private_archive`) that both `verify` and the drill call, so a
symlink, an over-shared dump, an empty file or a wrong magic is refused before a single `psql` command runs. Two
tests assert both refusals happen with zero database calls. No exit row moves.

Item 85 put the operator tool in CI for real. Every existing gate ran `smoke_check.py`'s functions; none proved it
works against a process speaking HTTP, and `alembic upgrade head --sql` only prints statements. The python job now
migrates the service database, boots `uvicorn` on port 8000, waits for `/health/live`, and runs the tool with
`--check-fail-closed --check-metrics --check-migrations`, keeping the JSON with `tee` and taking the step's exit
code from `ok` in that document — "every check skipped" cannot pass. `trap` stops the server on any exit. Four new
tests in `test_ci_workflow_claims.py` hold the step to the script's own flags, the server lifecycle, the
document-based verdict and the order (migrate, then smoke). It does **not** close the exit rows: CI's PostgreSQL 16
service is not the Proxmox target, and no backup drill ran there.

Item 86 attacked the Redis row with the tool the last item brought: CI now has a real Redis, so the limiter's
opt-in suite (`NO7_TEST_REDIS=1`) runs against `redis:7-alpine` instead of a fake client. It pins what a fake
cannot: the real client is selected, three failures block with a `retry_after` inside the window, the counter
lives under `no7:authfail:<40 hex>` with the raw key absent and a TTL no longer than the window, a second client
shares the count, a success clears both, and a refused connection falls back to the in-process limiter without
raising. The exit row stays open and is now phrased that way everywhere (README, `SECURITY_NOTES`, runbook, phase
report): what is missing is the target VM line `auth_failure_limiter backend=redis`, not a test.

The item also closed the loophole it would have created: an opt-in suite that is *skipped* looks green. CI now
reads the JUnit report and fails when more than one test skipped (the single allowed skip is the PostgreSQL-gated
one, which CI normally runs anyway), printing the skipped names as an annotation. Without that step, "the Redis
tests pass in CI" would be a claim nobody could check from a green checkmark.

Item 87 gave the inventory the same machine-readable form as the audit reports: `list-backups --json` prints one
object with `report_version`, `tool`, `read_only: true`, the counts, `oldest`/`newest`, the four problem lists and
a `problems` summary, and keeps the verdict in the exit code — in this mode nothing else is printed, so a nightly
check does not have to scrape text. The shared helper is now `_json_document(payload, tool=...)` with one
`REPORT_VERSION`, so the three read-only reports cannot drift into three different shapes. Two tests: a clean
directory and a `644` dump with empty stderr. No exit row moves.

Item 88 moved one step earlier than every other tool in this thread. `scripts/preflight.py` is the read-only
go/no-go before a bring-up: required paths, `yaml.safe_load` on the compose file, `.env` present with mode
`600` and defining every `${NAME:?...}` the compose file demands (names read from the file itself, values never
printed), `docker --version` and `docker compose version` answering, and a clean dump inventory. `migrations` is
`skipped` on purpose and the summary says it proves nothing about the target. Eleven tests cover each failure
mode by name, because "preflight failed" without a reason is worthless at 2 a.m. No exit row moves — this is
the tool that tells an operator the row is ready to be attempted, not the attempt.

Batch 6 needs an owner input or the target machine, in this order:

1. OIDC provider, client audience and credentials, then the browser login/session UI. The dashboard registry
   view is no longer hard-blocked — an operator can paste a token (memory only) — but sign-in itself is still
   missing, so real users still cannot authenticate (batch 5 item 12 is therefore only partly unblocked).
2. The approved pilot repository under D-05, so onboarding runs against something real.
3. The Proxmox staging VM: run `docs/COMPOSE_BRINGUP.md` end to end and store its evidence record; then the
   backup -> restore drill with an application health check on top.
4. A shared rate-limit store plus an agreed trusted-proxy header (blocker 5), and a retention decision
   (ADR-006) before any audit prune path is written.
-->

**Progress:** project registry, tenant/workspace boundary, membership RBAC and audit foundations are implemented and locally tested; Phase 2 exit criteria are not met.

- **Implemented:** OIDC RS256 bearer-token verification (HTTPS issuer/JWKS, issuer/audience/expiry checks), provisioned-user lookup and fail-closed behavior when identity settings are absent.
- **Implemented:** composite `audit_logs` indexes for the tenant/project audit readouts (migration `20261110_03`, reversible).
- **Implemented:** paginated tenant audit readout for owners/admins/super-admins (`GET /api/v1/tenants/{tenant_id}/audit`) and project audit readout for project owners/super-admins (`GET /api/v1/projects/{project_id}/audit`); lower roles are forbidden and cross-tenant/project access is not visible.
- **Implemented:** read-only onboarding report plus `scripts/onboard_project.py` CLI (`docs/PROJECT_ONBOARDING.md`), including a guard against manifest paths that resolve outside the repository.
- **Implemented:** onboarding manifest schema/validator (`.no7/project.yaml`) plus read-only repository inspection that detects ecosystems without modifying or executing anything; no real pilot repository has been onboarded yet (D-05).
- **Implemented:** auth failure throttle (20 failures / 60 s per client address → 429 with `Retry-After`), in-process by default and Redis-backed when `NO7_REDIS_URL` is set; keys are hashed and storage is bounded on both paths. The Redis path is unit-tested with a fake client and has **not** been run against a real Redis yet, so a multi-process target must still be validated.
- **Implemented:** request correlation (`X-Request-ID`) and redacted access logging of method/path/status/duration without query strings, headers or bodies.
- **Implemented:** request bodies are capped at 64 KiB before routing, with 413 for oversized declared or chunked payloads.
- **Implemented:** every API response sets no-store/no-sniff/frame/referrer security headers through shared middleware.
- **Implemented:** auth boundary tests cover 401/403/503 paths and oversized bearer tokens are rejected before any JWKS lookup.
- **Implemented:** provisioning validates and normalizes operator-supplied email/display name input instead of relying on database errors.
- **Implemented:** PostgreSQL port is a first-class validated setting shared by the API engine, readiness probe and Alembic, so non-default ports no longer fall back silently to 5432.
- **Implemented:** project, tenant, project-member and tenant-member list endpoints require bounded pagination (`limit` 1–200, default 100, plus `offset`) with stable ordering.
- **Implemented:** audit rows record the `request_id` of the request that produced them, correlating the audit trail with the access log.
- **Implemented:** `?action=` filtering on the tenant and project audit readouts, validated against a strict `domain.event` pattern.
- **Implemented:** `GET /api/v1/projects/{id}` is readable by tenant owners/admins with `role: null`, matching the tenant project listing.
- **Implemented:** dashboard readiness panel (liveness, readiness, per-dependency state from the live API; `UNKNOWN` and `not_configured` are never rendered as healthy).
- **Implemented:** operator `--promote`/`--demote` for the platform role, guarded against removing the last active super admin and audited as `account.global_role_changed`.
- **Implemented:** read-only smoke check (`scripts/smoke_check.py`) covering health, the disabled execution switches and the Alembic head; CI now lints all of `scripts/`.
- **Partly unblocked:** the dashboard shows the platform tenant registry when an operator pastes a
  super-admin bearer token into the `Operator registry` panel (held in memory only, sent only on that
  call, rejection shown as the API's own code). There is still no login page or session store, so real
  users cannot sign in and nothing is fetched automatically — that part stays queued with blocker 1/3.
- **Decision recorded:** ADR-006 (audit retention) is Proposed, listing the questions the owner must answer before any delete path is written.
- **Implemented:** super-admin `GET /api/v1/platform/tenants` registry view with member/project counts and a status filter.
- **Implemented:** `?resource_id=` filtering on all three audit readouts.
- **Implemented:** documented manifest contract plus tests proving `execution.test_commands` is data only (no runtime module reads it, and a declared `touch` command never runs).
- **Implemented:** versioned onboarding report (`report_version: 1`) with a documented, test-guarded shape and a `--compact` single-line mode.
- **Implemented:** project member listing is also available to tenant owners/admins, again without widening access for plain tenant members.
- **Implemented:** project audit readout is also available to tenant owners/admins, without widening access for plain tenant members.
- **Implemented:** `GET /api/v1/tenants/{tenant_id}/projects` for tenant owners/admins, exposing projects they are not a member of with `role: null`.
- **Implemented:** `?resource_type=tenant|project` filtering on the audit readouts.
- **Implemented:** `?action_prefix=` filtering on the audit readouts, compiled to a sargable half-open range instead of a LIKE pattern.
- **Implemented:** `?actor_user_id=` filtering on the audit readouts, so one account can be followed across a trail.
- **Implemented:** composite `(scope, actor_user_id, created_at, id)` audit indexes (migration `20261110_05`, reversible) backing that filter.
- **Implemented:** authentication/authorization failures are logged with a reason code only (no token, subject or claims).
- **Implemented:** audit readouts re-sanitize `details`, covering rows persisted before the write-side redaction guard existed.
- **Implemented:** last-owner guards (API demotion/removal and operator deactivation) count only owners whose account is active, so a deactivated co-owner cannot mask an orphaned tenant or project.
- **Implemented:** promoting a deactivated account to project `owner` is refused (409 `user_not_active`), matching the tenant ownership-transfer rule.
- **Implemented:** tenant ownership cannot be transferred to a deactivated account (409 `user_not_active`), preventing an unmanageable tenant.
- **Implemented:** `?until=` completes the audit time window, validated against `since` with a timezone requirement on both bounds.
- **Implemented:** `?since=` time-window filtering on the audit readouts, timezone-required and index-friendly.
- **Implemented:** `?request_id=` filtering on the audit readouts, completing two-way correlation between audit rows and access-log lines.
- **Implemented:** operator runbook (`docs/OPERATOR_RUNBOOK.md`) covering accounts, the audit trail taxonomy and filters, backup create/verify/restore, and the remaining gaps.
- **Implemented:** offline `scripts/db_maintenance.py verify` for existing dumps (regular file, mode 600, `PGDMP` magic, then container-side `pg_restore --list`).
- **Implemented:** `?role=` and `?account_active=` filters on the tenant member listing.
- **Implemented:** the same `?role=` / `?account_active=` filters on the project member listing.
- **Implemented:** `?tenant_id=` filter on `GET /api/v1/projects` (registry-wide for a super admin, membership-scoped for everyone else).
- **Implemented:** tenant/project member readouts report `account_active` separately from the membership flag, so deactivated accounts are visible to operators.
- **Implemented:** `/docs`, `/redoc` and `/openapi.json` are disabled in production by default, with `NO7_EXPOSE_DOCS` as an explicit override.
- **Implemented:** deactivation refuses to orphan a tenant or project by retiring its last active owner, mirroring the API last-owner guards.
- **Implemented:** account-level audit trail — provisioning/deactivation rows with an optional attributed actor (migration `20261110_06`), and a super-admin-only `GET /api/v1/platform/audit` readout.
- **Implemented:** read-only operator account inventory (`scripts/provision_user.py --list`, bounded by `--limit`/`--offset`), usable without a working IdP.
- **Implemented:** operator account deactivation/reactivation (`--deactivate`/`--reactivate`), with last-super-admin protection and reversible, idempotent semantics.
- **Implemented:** access-log values derived from the request are stripped of control characters and truncated, preventing encoded-newline log forging and oversized-path log flooding.
- **Implemented:** `?status=` filtering on `GET /api/v1/projects`, matching the tenant list filter and the project lifecycle.
- **Implemented:** suspension freeze and operator filtering — suspended tenants refuse project creation even for super admins, and `GET /api/v1/tenants?status=` filters by lifecycle for super admins.
- **Implemented:** tenant suspension (migration `20261110_04`, `tenants.status`), a super-admin-only platform action; suspended tenants disappear for their members while super admins can restore them.
- **Implemented:** project lifecycle status transitions with an archived-project write guard (audited as `project.status_changed`).
- **Implemented:** `GET /api/v1/me` identity profile for the signed-in user, exposing only safe self fields.
- **Implemented:** audit details are redacted, size-bounded and depth-limited before persisting, so secrets and oversized payloads cannot reach the readable audit trail.
- **Implemented:** membership role-change endpoints for tenants (owner/super-admin) and projects (owner/super-admin) with audit of previous/new roles and last-active-owner protection.
- **Implemented:** tenants, owner/admin/member roles, membership lifecycle and ownership transfer; tenant-scoped projects; project membership requires active tenant membership; removing a tenant member revokes active project memberships; audited tenant/project mutations; project and tenant API models/routes; backfill migration for existing projects; tenant-row locking serializes project writes with tenant membership revocation.
- **Tested locally:** API and access-control behavior with SQLite async integration tests, including tenant/project isolation, role changes, ownership protection, removal/revocation and non-implicit reactivation; Ruff; PostgreSQL Alembic offline SQL generation; `git diff --check`.
- **Verified in CI:** PostgreSQL 16 service runs migration backfill/downgrade, tenant/project authorization and member-revocation checks, super-admin access for users outside a tenant, project-creation/member-revocation races, and concurrent project-owner removals/tenant-owner transfers that preserve one active owner. Local PostgreSQL-backed checks skip when the service is unavailable.
- **Remaining:** select/configure the real OIDC issuer; build browser login/session and provisioning UI (operator CLI exists); validate Compose, backups, and target-specific concurrency/security on the hybrid/Proxmox VM; run onboarding end-to-end against an approved pilot repository (D-05) and prove the source tree is untouched, since manifest validation and read-only inspection exist but no real repository has been onboarded.
- **Exit:** approved identity flow and onboarding leave source untouched; PostgreSQL migration/authorization tests pass on the target runtime; production exposure remains disabled until network/TLS controls are approved.

## P3 — Phase 3: orchestration MVP

P3 slice 2 (2026-11-28): bounded metadata review worker, lease/fencing/checkpoint, polling client and reviewer UI action implemented in source; see [scope and evidence](OFFICE_REVIEW_WORKER_P3.md). Hosted PostgreSQL/CI passed on head `2d7089e` (run #829); no artifact-content verification, coding/operational dispatch or target rollout.

P3 artifact slice (2026-11-28): content-addressed UTF-8 storage primitive plus project-scoped upload/read routes bound to the manifest hashes; development Compose mounts a persistent named volume; Approval dialog uses escaped plain-text artifact previews and classifies unified-diff file/hunk/add/delete/context lines without interpreting HTML. Approval now refuses to queue until patch, evidence and rollback artifacts are present and their content still matches the manifest digests. Hosted PostgreSQL/CI for head `e098b33` (run #837) passed with the artifact gate and dashboard viewer. Backup/restore drill, retention and production storage acceptance remain NOT IMPLEMENTED.

P3 slice 1 (2026-11-28): approval inbox + durable queued intents + Dashboard decision dialog implemented in source; see [test evidence and rollback](OFFICE_APPROVALS_P3.md). Approval-specific claim/dispatch and target rollout remain NOT IMPLEMENTED/NOT TESTED; Office backlog task leases were added separately in later slices.

- Task DAG/state machine, bounded scheduler, quota/budget, agents registry.
- Queue assignment, heartbeats, cancellation, retry cap/timeouts/dead-letter.
- Read-only planner/reviewer adapter only; risky actions blocked pending approval.
- Exit: deterministic/idempotent transitions and auditable approval controls.

### VM100 Development Office / Windows Trading Pro boundary (user-directed scope)

The requested ownership split is recorded in `docs/VM100-DEVELOPMENT-OFFICE-BOUNDARY-V1.md`. Task schema validation and a persistent project-scoped submit/list/cancel API are implemented, alongside bounded worker claim/lease/heartbeat/release/completion-report operations. These APIs manage backlog state and auditable reports only; no agent or worker can execute source code or operational commands.

1. **P3-01 — Task contract:** **Partially implemented** — schema validation, bounded task kinds/capabilities/path scopes, project identity and expiry are enforced. New Office task lifecycle audit events include `details.event_version=1`; older events without this field are treated as legacy version 0 without backfill. Expiry scheduling semantics remain open until an external scheduler cadence and target runtime are accepted.
2. **P3-02 — Durable Office queue:** **Partially implemented** — project-scoped persistence, normalized dependency edges, idempotent create, paged read, cancellation, expiring lease claim/heartbeat/release and fenced worker completion reports exist. Tasks with `human_review_required=true` enter `review` after a worker report, and only an independent accepted approval explicitly bound by `office_task_id` can complete the task and release dependents (migration `20261129_16`); cancellation and expiry also handle this state. Default tasks retain prior behavior. Dependency fanout is capped at 100 children per prerequisite, with parent row locks serializing concurrent submissions. `limits.max_attempts` caps claims; exhausted tasks become audited `dead_letter` records (migration `20261128_13`). A worker-authenticated expiry endpoint marks up to 100 overdue queued/blocked/leased/review tasks per call (migration `20261128_14`). `scripts/office_task_expirer.py` and per-project systemd service/timer templates provide a proposed one-batch-per-minute schedule; they have not been installed or accepted on VM100. Claim order is equal-priority FIFO per project by `(created_at, id)` with `SKIP LOCKED`; cross-project scheduling remains an external orchestrator responsibility. Task artifacts now reuse the content-addressed store under a distinct task namespace: worker upload is fenced by the active lease generation, a task records one immutable digest per artifact kind, project members with read role can fetch verified text, and audit stores digest/size metadata only (migration `20261130_17`). Upload is capped at 64 KiB and rejects recognized secret material. Target-side PostgreSQL reconciliation evidence remains. Worker reports and artifacts still do not prove code execution or correctness.
3. **P3-03 — Worker identity:** **Partially implemented** — project owner can issue/revoke short-lived project-scoped token; only hash persists and expiry/revocation are checked. Worker operations recheck the project and tenant are still active under the same project → tenant → credential lock order used by owner mutations. A per-credential budget allows 120 requests per 60-second window, shared through Redis when configured and bounded per process otherwise. The operator runbook documents secret-aware replacement, identity verification and revocation. Still required: verified secret-manager injection on VM100, mTLS or equivalent transport proof, and target-side rate-limit acceptance.
4. **P3-04 — Isolated Linux worker:** **Design/API contract and VM100 identity provisioned; rootful broker policy builder added, execution blocked on prerequisites and confinement acceptance** — `docs/ISOLATED_LINUX_WORKER_P3.md` specifies the fail-closed controller/worktree/OCI contract and the rootful broker candidate. `scripts/office_rootful_podman_policy.py` builds but does not execute a fixed Podman argv with digest-pinned image, no network, non-root UID, explicit seccomp/AppArmor profiles, resource ceilings and one validated worktree mount. Unit tests reject task-supplied commands, unpinned images, unconfined profiles and unsafe paths. The dedicated non-login `no7-office-worker` account and reviewed subordinate-ID mappings exist on VM100; SSH verification confirms no sudo/LXD/Docker groups. Privileged verification passes identity, rootless Podman and seccomp checks, and reports host AppArmor enabled with 51 enforced profiles. Rootless Podman 3.4.4 reports `apparmorEnabled=false`; the isolated rootful temporary-storage probe reports Podman/seccomp/AppArmor available, but no container was started and effective in-container confinement is unproven. No image was pulled and no service or sudo rule was installed. Next: bind the policy builder to the existing project-scoped task controller and artifact contract, then supply an approved immutable image digest and worker API identity before running the no-network canary. Do not weaken the MAC gate or enable source task execution before fixture acceptance.
5. **P3-05 — Human review gate:** **Partially implemented** — approval queueing requires patch/evidence/rollback artifacts with matching manifest SHA-256 values; a separate reviewer can record one-time `accepted` or terminal `changes_requested` after bounded metadata review and a fresh artifact hash check. Optional task linkage now holds marked tasks in `review` until independent acceptance; this does not authorize execution or prove artifact content was verified by the service. Hosted CI passed for commit `8b0bb08`; target-side PostgreSQL reconciliation and human acceptance remain; merge/deploy remain separate approvals.

Each item needs unit + PostgreSQL/integration/security evidence before changing status. VM100 runtime, Cloudflare, real service identity, Windows worker, video pipeline and any trading integration remain separate NOT TESTED gates. The Trading Pro integration must not be used as an Office execution adapter.

## P4 — Phase 4: real-time event pipeline

- Durable event persistence, deduplication, per-run sequencing, snapshots/cursors.
- Authenticated WebSocket; replay/reconnect and privacy filtering.
- Exit: duplicate/out-of-order/reconnect tests preserve authoritative state.

## P5 — Phase 5: dashboard/task board

- Campus/project summary, task board, worker inspector, logs, roles, search and alerts.
- Demo fixtures visibly marked; live mode never fabricates events/progress.
- Exit: E2E onboarding, task filtering, approval and audit views.

## P6 — Phase 6: Virtual Office 2.5D

- Phaser isometric office and worker state reducer driven by persisted real events.
- Inspector links, navigation zones, camera; reduced-motion and keyboard/static views.
- Exit: all task states represented; performance/accessibility checks meet agreed targets.

## P7 — Phase 7: hybrid AI, skills and memory

- Policy-aware model router/adapters, budgets/fallback/health, approved skill registry.
- Project-scoped memory with provenance/review and connector capability matrix.
- Exit: model outage, denied permission, exhausted budget and tenant isolation tests.

## P8 — Phase 8: Git, coding, testing and QA automation

- Per-run isolated worktrees, sandboxed commands, scoped patches/PR evidence.
- CI quality/secret gates, bounded diagnose-fix-retest loop, recovery/rollback.
- Exit: concurrent task isolation and recoverable failure verified.

## P9 — Phase 9: monitoring, cost, replay, notifications

- Logs/traces/metrics, usage ledger, historical replay and budget/worker alerts.
- Optional LINE/Telegram adapters only after secure credentials/rate policy configured.
- Exit: cost/alerts/replay tie to run/task and match event history.

## P10 — Phase 10: hardening and rollout

- Threat testing, restore drill, performance/reliability, reusable installer and migration.
- Pilot on approved test repository before real VVA/PDA/Trading repositories.
- Exit: UAT, operator/rollback docs, versioned release approval.

## Global gates (apply to every phase)

- Small vertical slice; one bounded scope at a time; tests and evidence recorded.
- No production deployment by default; no unapproved destructive operation.
- Least privilege, explicit project scoping, redaction, bounded retries/timeouts/cost.
- Demo/live states clearly separated; offline/stale states not represented as active.
- Stop when permission, approval, or unverified runtime is required.
