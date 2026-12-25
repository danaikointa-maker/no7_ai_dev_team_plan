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