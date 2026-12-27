# Isolated browser runner — proposed design and blockers

Status: **BLOCKED / LIVE_BROWSER_PENDING**. This is a design, not a working
runner. VM100 identity, isolated test server, Windows execution environment,
SSH credentials/host verification and test database are not yet verified.
Never use an existing service or old Kanbo data as the test target.

## Intended boundaries

- Use the repository's npm workspace and lockfile; add Playwright as a reviewed
  dev dependency only when Node/npm are available. Pin resolved dependency and
  browser versions, inspect install scripts and browser download provenance, and
  record installation scope and cleanup. No system-wide install is necessary.
- An operator starts a Windows runner in an interactive user session. A reviewed
  SSH connection pins/verifies host identity and forwards a Windows loopback port
  to an explicitly isolated VM loopback test service. Both ends must verify their
  target and lifecycle; no binding to an external interface by default.
- Proposed request protocol: Windows polls a fixed, dedicated directory/service
  through a restricted SSH identity with minimum read/write access. Accept only
  a strict fixed schema including request ID and an allowlisted suite identifier;
  reject paths, commands, URLs, unknown fields, duplicates, replays, oversized
  requests and unapproved target configurations. A suite ID maps locally to
  reviewed test code. The server cannot supply executable content. Use atomic
  transitions and explicit timeouts, protect request/result directories, and
  define restart/replay semantics. SSH authentication alone does not isolate an
  overprivileged account; forced-command/subsystem restrictions require review.
- Return sanitized status/metadata and approved artifacts through a constrained
  channel. Retention, consent, access control and secret removal are required;
  screenshots, video and trace can contain passwords or private project data.
  Do not commit generated evidence or copied third-party template source.
- Provide start/stop controls that only own and terminate their own processes;
  prevent overlapping runs, verify cleanup and handle interruption. No daemon or
  listener is assumed to exist. Windows browser evidence must be collected on an
  actual Windows interactive desktop before reporting a headed demo as passed.

## Acceptance matrix (all NOT_RUN)

| Check | Minimum evidence |
| --- | --- |
| Transport | Host-key verification, authenticated least-privilege channel, loopback-only isolated forward and denied untrusted connection |
| Protocol | Unknown suite/fields, shell/path/URL injection, replay, oversize and duplicate IDs rejected; one valid fixed suite succeeds |
| Lifecycle | Start, clean stop, interrupted runner, occupied port, missing server, timeout and duplicate run do not affect other processes |
| Isolation | Test DB/account and target are demonstrably separate from existing and production data |
| Reporting | Actual Windows report returned; redaction and retention verified; no secrets in logs/artifacts |
| Browser | Headless and Windows headed Chromium, API/console/network assertions, video/trace/screenshots and requested viewport checks |

## Ordered implementation tasks

### Operator-assisted Windows preflight (observed, not a No7 demo)

The operator reported an interactive Windows session, Node 26.15.0, npm.cmd
11.21.3 and local Chrome/Edge executables. The operator opened a local `data:`
page in Chrome and supplied a screenshot showing its test heading. The operator
also reports using VS Code Remote–SSH for this Linux project. These are
operator-provided observations, not proof of remote host identity, test service,
browser automation, port forwarding, API/DB isolation or a No7 live workflow.
An earlier launch command split an HTML URL into arguments and opened multiple
tabs; do not reuse it. No SSH credential, host key or existing service was tested.

### Proposed operator-assisted path — gates before execution

1. Owner identifies the exact Linux host and an explicitly disposable test
   environment; verify host identity out of band and record only non-secret
   identifiers. VS Code's forwarded-port label alone is not target verification.
2. Review the intended frontend, API and DB start/stop commands and configuration:
   loopback-only binds, explicit frontend proxy, isolated database and synthetic
   identity, no existing services or Kanbo data, no real credentials. Verify DB
   identity and isolation independently before any migration or write. Obtain
   required operator approval and define cleanup, interruption and ownership.
3. Verify listeners and port ownership before and after starting only the
   approved test processes. Handle occupied ports by stopping, not by connecting
   to an unknown listener. Confirm the actual target and both ends before any
   approved loopback-only forward; remove only the forward/processes owned by
   this rehearsal and verify cleanup. Never assume local port 8000 is safe.
4. Operator opens the verified test URL in Windows Chrome and performs supported
   synthetic flows. Record browser/viewport, visible UI, sanitized network and
   console observations, API responses and corresponding test DB state; capture
   screenshots without credentials or private data. Mark unavailable flows
   NOT_RUN; do not claim the agent directly controlled the Windows browser.
5. Record results, failures, isolation proof and cleanup. An operator-assisted
   manual demo does not itself satisfy automated runner, independent security/QA,
   PostgreSQL concurrency or production-readiness gates.

All steps above are a proposal, not authorization to start a listener, tunnel,
database, migration, identity service or deployment. Exact host, resource
ownership, test identity and data lifecycle are still unresolved.

**Observed dashboard safety blocker:** `apps/dashboard/package.json` starts
Vite with `--host 0.0.0.0`, and `apps/dashboard/vite.config.ts` also configures
`0.0.0.0` plus a default proxy for `/api`, `/health`, and `/metrics` to
`http://127.0.0.1:8000`. Do not use the default dev command for a rehearsal:
it could expose the UI and reach an unrelated existing service. Before starting
any preview, use a reviewed, verified loopback-only configuration and point all
proxies to an explicitly isolated test API; verify its identity and disposable
database. Do not assume an unused port or that loopback means test data.

1. Resolve Node/npm and Windows availability, choose isolated ports/database and
   secure SSH capability; approve installation scope and cleanup. Never assume
   the reported VM100 IP identifies the currently connected host.
2. Review and lock Playwright dependency using npm; implement a local-only
   headless configuration and narrowly scoped real tests; verify no production
   target or accidental public host binding before starting any dev server.
3. Implement Windows setup/start/stop and allowlisted request protocol with
   negative tests; independently review security before enabling remote requests.
4. Execute isolated browser and real Windows headed tests, collect sanitized
   evidence, then report actual gate results. No live display claim before this.

Current checks found Python 3.11 / pytest but no Node/npm, Chromium, Playwright or
PowerShell in PATH, and no root `node_modules`. Tool absence was not proven for
every possible installation location. No dependency was installed or browser run.