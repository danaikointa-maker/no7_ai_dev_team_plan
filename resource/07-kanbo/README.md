# Kanbo — production workspace

Kanbo is now a full-stack collaborative project-management application, built with **Next.js 16, React 19, TypeScript, libSQL/SQLite, and server-side route handlers**. The original visual language is retained, while all primary UI workflows use persistent server data rather than in-memory mock state.

## What is implemented

- First-run workspace setup, password login/logout, signed opaque server sessions, profile/password settings, and role-aware access.
- Persistent workspaces, members, invites, projects, tasks, assignees, checklists, dependencies, task activity, comments, attachments, messages, notifications, presence, and time entries.
- Board CRUD, server-persisted drag/drop/status changes, task ordering, project switching, search, timeline, workload/burndown, team time logging, inbox composition/replies/read state, and notification deep links.
- Per-request server authorization for workspace/project/task/thread/file access; client state is never the access-control boundary.
- Per-user Sign in with ChatGPT OAuth task/project assistance over the Responses API, with encrypted server-only credentials and reviewed Kanbo-side proposals. Owners/Admins can explicitly request one reviewed workspace-project proposal with up to 20 initial tasks; a model response or webhook never creates it automatically. Phase 2 adds a GitHub-App-backed, isolated Codex runner that can create a branch, commit, and Pull Request—but never merge.
- Windows local-development **Local Source intake**: an Owner/Admin can register one local project folder, run a bounded read-only static scan, choose a Kanbo destination for each scan, review a generated task plan, and atomically create Backlog tasks/assignments only after approval. It does not execute source code, modify the folder, access Drive/GitHub, or enable Codex automation.
- Local avatar SVGs in `public/avatars/` so legacy avatar paths no longer return 404. The live application also renders resilient initials-based avatars for every account.
- Production container configuration, a health endpoint, unit tests, API integration tests, and browser E2E tests.

## Quick start — local development

**Prerequisites:** Node.js 20+ and npm.

```bash
cp .env.example .env.local
npm ci
npm run dev
```

Open `http://localhost:3000` and create the first owner/workspace at `/setup`.

For a disposable local demo dataset only:

```bash
DATABASE_URL=file:./data/demo.db DEMO_PASSWORD=demo123456 npm run db:seed
npm run dev
```

Then log in as `priya@kanbo.local` with `demo123456`. Never enable `SEED_DEMO=true` on a real, initialized workspace.

## Local Source intake — Windows development host

The first Local Source milestone is for a **Windows machine running `npm run dev` and storing the source folder on that same machine**. An Owner/Admin opens **Local source** in the workspace header and then:

1. enters a fixed-drive absolute path such as `C:\\work\\legacy-crm`;
2. clicks **Scan source** to collect bounded, read-only metadata; and
3. chooses a destination project (or reviews a proposed new project) for that scan, then reviews/approves the generated Backlog plan.

No environment variable, GitHub App, Drive connector, Docker worker, build command, test command, or source upload is needed for this intake flow. The scanner never runs `npm`, PowerShell, `cmd`, build/test scripts, installers, or source code. It skips secret files such as `.env`/keys, system directories, dependency/build caches, symlinks/junctions, network/UNC paths, and files beyond its bounded scan policy. The full local path remains server-only; task plans contain only safe relative file references and scan metadata.

Approval rechecks the source fingerprint. If the folder changed after scanning, the plan becomes stale and must be scanned/planned again. Approval only creates Kanbo records in **Backlog**; it never changes the original source folder. Local Source mode fails closed outside Windows development runtime, including Docker and production deployments. Docker Desktop + WSL2 reviewed AI workers are a later milestone and are not enabled by this feature.

## Environment configuration

Copy `.env.example` and supply values through your deployment secret manager—not source control.

| Variable | Required | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | Yes | `file:` URL for a single-node deployment, or `libsql://…` for hosted libSQL/Turso. |
| `DATABASE_AUTH_TOKEN` | Remote DB only | Token for the remote libSQL database. |
| `UPLOAD_DIR` | Yes for local files | Durable directory for uploads; mount it outside the container filesystem. |
| `UNATTACHED_UPLOAD_RETENTION_HOURS` | Optional | Retention for unsent inbox-draft uploads (default `24`); expired files enter the retryable cleanup queue. |
| `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL` | Test fixture only | Historical API-key planner settings; ignored in production unless the explicit test harness is enabled. They are not a ChatGPT/Codex fallback. |
| `AGENT_WORKER_TOKEN` | Required when connected agents are enabled | High-entropy bearer secret shared only by the app and durable worker. |
| `AGENT_JOB_MAX_ATTEMPTS`, `AGENT_JOB_LEASE_SECONDS`, `AGENT_CALLBACK_TIMEOUT_MINUTES` | Optional | Durable agent retry, recovery, and callback-timeout controls. |
| `OPENAI_CHATGPT_CLIENT_ID`, `OPENAI_CHATGPT_REDIRECT_URI` | Required for ChatGPT OAuth | OpenAI-approved OAuth client and its exact registered callback URL. |
| `OPENAI_CHATGPT_CLIENT_SECRET` | Depends on client type | Server-only secret for a confidential OAuth client; leave unset only for an approved public client. |
| `CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY` | Required for ChatGPT OAuth | Base64/base64url-encoded 32-byte AES-256-GCM key; generate with `openssl rand -base64 32`. |
| `APP_BASE_URL` | Required for the live OAuth preflight | Public HTTPS Kanbo origin; must match the registered callback origin and is also used for generated webhook URLs. |
| `GITHUB_APP_ID`, `GITHUB_APP_PRIVATE_KEY_BASE64` | Required for Phase 2 | Server-only GitHub App identity used to mint short-lived installation tokens. |
| `GITHUB_APP_SLUG` or `GITHUB_APP_INSTALL_URL` | Required for Phase 2 connection | GitHub App installation URL configuration; the App setup URL points to `/api/github/callback`. |
| `CODEX_RUNNER_TOKEN` | Required for Phase 2 runner | High-entropy secret shared only between Kanbo and its private runner. |
| `CODEX_RUNNER_EGRESS_ALLOWED_HOSTS` | Required Phase 2 network policy | Exact external DNS hosts permitted through the runner's CONNECT-only gateway; default is `api.openai.com,api.github.com,github.com`. |
| `CODEX_AUTONOMY_ENABLED`, `CODEX_KILL_SWITCH` | Required safety gates | Dispatch stays disabled unless explicitly enabled and the kill switch is off. |
| `SEED_DEMO` | No | Demo-only switch; leave `false` in production. |
| `DEMO_PASSWORD` | Demo-only | Password used only while demo seed data is created. |

Outside the explicit test harness, the interface explicitly reports **built-in planner** or **extractive** output until a user starts an approved ChatGPT OAuth-backed workflow. It does not falsely present canned data as an external AI response.

## Per-user ChatGPT and Codex

Kanbo's production ChatGPT/Codex path has **no API-key, local-model, or OpenAI-compatible fallback**. A user connects their own ChatGPT account under **Settings → Profile → ChatGPT และ Codex**, then selects **Continue with ChatGPT**. The browser never receives an OAuth access token, refresh token, PKCE verifier, client secret, or encrypted credential.

The historical multi-provider connector implementation remains only behind the test-only `NODE_ENV=test` **and** `TEST_AGENT_CONNECTORS=true` harness so the existing connector-contract tests can run. A deployment variable alone cannot re-enable it; do not set that flag or provider keys in a production deployment. See [`docs/production-go-live-checklist.md`](docs/production-go-live-checklist.md) before connecting real employee accounts or enabling Phase 2.

### Phase 1 — Kanbo task/project assistance

This integration requires an OpenAI-approved **Sign in with ChatGPT** OAuth client. It does not accept a ChatGPT password, consumer session cookie, pasted access token, or an API key as a substitute. Register the exact callback URL and set these server-side deployment secrets:

```bash
APP_BASE_URL=https://kanbo.example.com
OPENAI_CHATGPT_CLIENT_ID=oaiapp_…
# Required only for confidential clients:
OPENAI_CHATGPT_CLIENT_SECRET=…
# Use `none` instead for an approved public client.
OPENAI_CHATGPT_TOKEN_AUTH_METHOD=client_secret_post
OPENAI_CHATGPT_REDIRECT_URI=https://kanbo.example.com/api/chatgpt/callback
CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY="$(openssl rand -base64 32)"
# Configure a separate high-entropy token and start the durable agent worker.
AGENT_WORKER_TOKEN="$(openssl rand -base64 48)"
```

On the actual target host, after secret injection and before the pilot, run:

```bash
# Source/supervisor deployment
NODE_ENV=production npm run oauth:preflight -- --require-agent-worker --check-discovery

# Docker Compose deployment (the runtime image includes the script)
docker compose build kanbo
docker compose run --rm --no-deps kanbo node scripts/chatgpt-oauth-preflight.mjs --require-agent-worker --check-discovery
```

The preflight validates the exact public callback, key shape, approved issuer/resource/scopes, legacy-provider disablement, Phase 2 safety gates, shared worker token, and OpenAI discovery without printing secret values. Compose intentionally configures the worker URL only in the private worker service, so that URL is not required when the preflight runs in the web container. It does not replace OpenAI client approval or a real employee consent test.

Kanbo uses Authorization Code + PKCE, validates the OIDC ID token, encrypts renewable credentials at rest, serializes refresh-token rotation, and supports local disconnect/revocation. The selected OpenAI integration uses only the initiating user's ChatGPT plan credential, binds the queued job to that user's OIDC subject, sends `store:false` and `stream:true` to Responses, and presents Kanbo-side task/comment/project changes as reviewed proposals.

### Phase 2 — GitHub App, isolated Codex runner, branch/commit/PR only

Phase 2 is a separate Compose profile and is deliberately disabled by default. It lets a user submit a scoped code request from the **Codex** workspace button after an Owner/Admin selects a private repository under **Settings → AI agents → GitHub App และ Codex runner**.

Create a GitHub App with only these repository permissions:

| Permission | Level | Why |
| --- | --- | --- |
| Repository metadata | Read | Identify the selected repository and default branch. |
| Contents | Read & write | Clone the selected private repository and push one new branch. |
| Pull requests | Read & write | Create a Pull Request for human review. |

Set the GitHub App's setup URL to `https://kanbo.example.com/api/github/callback`, then configure the server-side secrets:

```bash
GITHUB_APP_ID=123456
GITHUB_APP_SLUG=your-kanbo-app
# Prefer base64 for a multiline PEM in a secret manager.
GITHUB_APP_PRIVATE_KEY_BASE64="$(base64 -w0 github-app-private-key.pem)"
GITHUB_API_URL=https://api.github.com
CODEX_RUNNER_TOKEN="$(openssl rand -base64 48)"
# Exact DNS hosts only; no wildcard, IP, or arbitrary port forwarding.
# Add the GitHub Enterprise API/clone host here when applicable.
CODEX_RUNNER_EGRESS_ALLOWED_HOSTS=api.openai.com,api.github.com,github.com

# Safety gates: retain these defaults until the runner has been validated.
CODEX_AUTONOMY_ENABLED=false
CODEX_KILL_SWITCH=true
```

The Owner/Admin presses **เชื่อมต่อ GitHub App**. Kanbo creates a one-time, user/workspace-bound state value and verifies the returned installation by authenticating as the App. It stores installation metadata and selected repository policy only. It never stores a GitHub installation access token. At dispatch, the server creates an RS256 App JWT (under ten minutes), mints a repository-scoped installation token (under one hour), refreshes the initiating user's ChatGPT token if needed, and supplies both only to the private runner response. Neither is returned to the browser or written to the database/audit log.

The `codex-runner` profile has no database, uploads, Kanbo source tree, GitHub App private key, or persistent Codex home mounted. Each job gets a throwaway `/work` checkout. Only the Codex app-server child receives the initiating user's short-lived ChatGPT OAuth access token; it is launched inside a separate Bubblewrap filesystem/PID boundary with a fresh `/proc`. Codex shell commands get a strict environment allowlist, an untrusted-project setting, `workspaceWrite`, and `networkAccess:false`. The GitHub installation token is absent until the fixed publisher needs clone/push/PR operations, and repository-controlled tests get neither token nor deployment variables. Each allowlisted test command runs against a disposable copy, so its caches/snapshots cannot enter the resulting commit. Test policy is parsed as a restricted argv for recognized test runners (`npm test`, `pytest`, `go test`, and similar); shell syntax, pipelines, redirects, substitutions, environment prefixes, and installer commands are rejected. Before any GitHub credential is exposed to `git push`, the fixed publisher rejects symlinked Git metadata, rebuilds local Git config (removing repository-controlled remotes/includes/helpers/hooks), installs only the selected HTTPS remote, and verifies that remote again. Tests are selected by an administrator and pass through the bundled Bubblewrap wrapper with a fresh network namespace; if the host kernel blocks that isolation, the job fails closed instead of running raw shell. Because the sandbox allows no install/network phase, configure commands that can run from the repository/image's already-provisioned dependencies.

Docker Compose puts `codex-runner` only on an internal `codex-private` network. A separate, credential-free `codex-egress-proxy` is the sole bridge to a dedicated egress network and accepts HTTPS `CONNECT` only to the exact hosts in `CODEX_RUNNER_EGRESS_ALLOWED_HOSTS`, on port 443. The production runner pins its control plane to `http://kanbo:3000` and gateway to `http://codex-egress-proxy:3128`; an environment override cannot redirect those credentials elsewhere. Before polling, it requires that gateway's health endpoint and probes the same Bubblewrap user/pid/ipc/uts/network namespaces used for tests; a missing/blocked primitive fails startup closed. It cannot use direct external egress in a deployment. For GitHub Enterprise, list its HTTPS API/clone hostname explicitly. Do not attach the runner to the default network, weaken the allowlist with a wildcard/IP address, or enable its direct-egress test escape hatch (the code honors that escape only under `NODE_ENV=test`).

The fixed-function publisher—not Codex—then performs these exact operations after policy checks: create the `kanbo/...` branch, consolidate local changes into one commit, push that branch, and call GitHub's **create Pull Request** endpoint. It has no merge route, merge command, or merge API call. Cancellation and the kill switch are checked on runner heartbeat and immediately before push/PR. A runner lease expiry fails the job without automatic retry, avoiding a duplicated PR after an uncertain execution.

Repository policy snapshots include allowlisted test commands, required-test flag, runtime limit (maximum 30 minutes), token budget, changed-file cap, and patch-size cap. Kanbo also enforces per-user/per-workspace hourly job limits and a reserved workspace daily token budget. A successful code job requires complete integer input/output/total usage that is internally consistent and within the snapshot cap; absent or malformed usage fails closed before commit/push/PR. This prevents an unmeasured turn from publishing, while not claiming that a provider-side goal hint alone can preempt tokens already consumed. Job/event records provide an auditable branch, commit, PR, test, usage, cancellation, and failure trail.

Start the profile only after the required secrets and host sandbox support are present:

```bash
# First validate with automation disabled and the kill switch on.
docker compose --profile codex-runner up -d --build

# Only after operational approval, explicitly enable dispatch:
# CODEX_AUTONOMY_ENABLED=true
# CODEX_KILL_SWITCH=false
docker compose --profile codex-runner up -d
```

`CODEX_KILL_SWITCH=true` stops new dispatches and causes a live runner to stop before its next protected stage. Keep the runner's internal endpoint on the Compose network; never expose `/api/internal/code-runner/*` or `CODEX_RUNNER_TOKEN` publicly. Before enabling autonomy, runbooks must test cancellation, lost-runner recovery, budget exhaustion, Bubblewrap's fail-closed path, and the egress gateway's allowed and denied destinations on the target Docker host. The App Server's Codex shell-environment/network policy and `project_doc_max_bytes=0` setting are defense-in-depth configuration, not a substitute for that live runtime validation; keep autonomy disabled if their enforcement cannot be demonstrated.

### Agent execution contract and safety

Kanbo sends selected project/task context and the user instruction to the configured agent. Model connectors are asked for a structured response such as:

```json
{
  "summary": "What the agent found or completed",
  "message": "Optional detailed explanation",
  "actions": [
    { "type": "create_task", "title": "Follow up", "column": "backlog" },
    { "type": "update_task", "taskId": "tsk_…", "points": 3 },
    { "type": "add_comment", "taskId": "tsk_…", "body": "Review result" }
  ]
}
```

Actions are **proposals only**. They are persisted as an audited agent job and require Owner/Admin review before Kanbo writes tasks or comments. This prevents a remote model, MCP server, n8n flow, or inbound webhook from silently changing workspace data. The server also validates task/project scope, assignees, input limits, authorization, timeouts, rate limits, and an atomic approval lock before any change is applied.

For an explicit Owner/Admin workspace-project request, the UI starts a distinct `agent.project_proposal` job with no existing `projectId` or `taskId`. In that mode the model may return **zero or one** `create_project` proposal—not task/comment actions—with at most 20 nested initial tasks:

```json
{
  "summary": "Proposed office onboarding pilot",
  "actions": [
    {
      "type": "create_project",
      "name": "Office onboarding pilot",
      "keyPrefix": "ONB",
      "tone": "mint",
      "sprint": "Pilot",
      "initialTasks": [
        { "title": "Prepare welcome pack", "assigneeIds": ["usr_…"] }
      ]
    }
  ]
}
```

The requester and approver must both be current Owner/Admin members. Kanbo validates all nested assignees against the same workspace and writes the project, tasks, assignments, notifications, and activity audit in one database write batch while the existing approval lease is held. A standard scoped job, unscoped inbound report, or raw model output cannot upgrade itself to this path.

For an asynchronous n8n/custom workflow, retain the inbound URL shown after connection creation and POST JSON back to it. Include the exact `jobId` from Kanbo's outbound payload to complete that pending job:

```json
{
  "jobId": "ajb_...",
  "output": {
    "summary": "Workflow completed",
    "message": "Optional details",
    "actions": []
  }
}
```

A callback with an invalid token, a job from another integration, an unknown job ID, or a completed job is rejected. Callbacks without `jobId` are recorded as standalone inbound reports; their actions cannot be applied because they have no operator-selected project scope, and any inbound `create_project` action is rejected before it enters the approval queue. Treat every callback URL as a secret and rotate it if exposed.

### Durable agent worker, retries, and cost visibility

Starting an agent job only writes a durable **queued** job. Run one or more workers to claim jobs, make provider calls, retry transient failures with bounded exponential backoff, recover expired worker leases, and expire workflows that never callback. The job history shows status, progress, attempts, token use when the provider reports it, and an optional estimated cost.

For a non-container deployment, generate a high-entropy token and run the worker alongside the app:

```bash
export AGENT_WORKER_TOKEN="$(openssl rand -base64 48)"
# terminal/service 1
npm run start
# terminal/service 2 (or a supervised systemd service)
npm run agents:worker
```

The worker calls `POST /api/internal/agent-worker` using that bearer token. It is an internal pull endpoint, not a browser API: keep it private to the app/worker network, never expose the token to users, and use a separate token per environment. Configure `AGENT_WORKER_URL` only when the worker cannot reach the default `http://127.0.0.1:3000` origin. Jobs remain safely queued if no worker is running; they do not execute in the originating user request. The same worker also drains retryable filesystem-cleanup jobs after task/project/file deletion; `GET /api/health` reports their pending count.

Unsent inbox attachments are private to their uploader until attached to a message and expire after `UNATTACHED_UPLOAD_RETENTION_HOURS` (default `24`). Set `FILE_CLEANUP_RETRY_BASE_SECONDS` and `FILE_CLEANUP_LEASE_SECONDS` only when storage needs different retry/lease behavior.

`AGENT_JOB_MAX_ATTEMPTS` (default `3`), `AGENT_JOB_RETRY_BASE_SECONDS` (default `15`), `AGENT_JOB_LEASE_SECONDS` (default `300`), `AGENT_APPROVAL_LEASE_SECONDS` (default `300`), and `AGENT_CALLBACK_TIMEOUT_MINUTES` (default `30`) tune recovery and approval-lock recovery. Optionally enter input/output price per one million tokens in the integration form; Kanbo computes an estimate only when the provider returns token usage. It never invents a provider charge.

For production egress, keep `ALLOW_PRIVATE_AGENT_ENDPOINTS=false` and `ALLOW_INSECURE_AGENT_ENDPOINTS=false`. Enable either only for an intentionally trusted private network. Set `APP_BASE_URL` to the public HTTPS app origin so generated callback URLs are correct behind a reverse proxy. `AGENT_JOBS_PER_HOUR` caps manually started jobs per user (default 30).

## Docker deployment

1. Create a production environment file and set durable locations/secrets:

   ```bash
   cp .env.example .env
   # Edit .env: keep SEED_DEMO=false; configure DATABASE_URL, UPLOAD_DIR, and optional AI values.
   ```

2. Before the pilot, run the runtime-image OAuth preflight, then start the web service **and durable agent worker** when connected agents are enabled:

   ```bash
   # Set a high-entropy AGENT_WORKER_TOKEN plus the OAuth values in .env first.
   docker compose build kanbo
   docker compose run --rm --no-deps kanbo node scripts/chatgpt-oauth-preflight.mjs --require-agent-worker --check-discovery
   docker compose --profile agents up -d --build
   ```

   The Compose worker receives its fixed private `http://kanbo:3000` URL separately; the preflight checks the shared token rather than requiring a web-container URL. For an installation that deliberately has no connected-agent integrations, `docker compose up -d --build` starts only the web service. Do not enable an agent connection until its worker is running; jobs otherwise stay queued rather than running synchronously in a browser request.

   Phase 2 is independent of this worker. After configuring the GitHub App, `CODEX_RUNNER_TOKEN`, and exact egress-host allowlist, use `docker compose --profile codex-runner up -d --build`. That profile starts both the private runner and its credential-free CONNECT gateway. It is deliberately safe to run while `CODEX_AUTONOMY_ENABLED=false` or `CODEX_KILL_SWITCH=true`: the runner will poll but cannot claim a code job. Do not put `GITHUB_APP_PRIVATE_KEY`, ChatGPT credentials, the application data volume, or uploads in the runner service, and do not attach that service to Docker's default network.

3. Open `http://YOUR_HOST:3000/setup` and create the initial owner. After an owner exists, `/setup` is closed and login is used instead.

4. Configure your reverse proxy/TLS terminator to forward the original `Host` header and strip untrusted client-supplied `X-Forwarded-For` headers. The app has a same-origin mutation check and secure cookies in production.

The container runs as an unprivileged user, exposes `/api/health`, uses the Next standalone build, and mounts `/app/data` plus `/app/storage/uploads`. For a single replica, a mounted SQLite file is supported. For multiple replicas, use remote libSQL and a shared/durable upload filesystem (or replace the local upload adapter with object storage before horizontally scaling).

### Backups and upgrades

- Back up the database **and** `UPLOAD_DIR` together. For a local SQLite file, take a consistent copy while the app is stopped or use an SQLite/libSQL backup mechanism.
- Test application upgrades against a restored copy first. Schema initialization is non-destructive; keep normal database backup/migration discipline for production operations.
- Monitor `GET /api/health` and keep the health endpoint private to infrastructure where appropriate.

## Verification

```bash
npm run typecheck          # TypeScript validation
npm test                   # Unit tests
npm run test:oauth-preflight # Secret-safe pinned Phase 1 deployment-config contract
npm run test:agent-gate    # Persisted legacy connector cannot queue in production
npm run test:agent-projects # Manager-only reviewed project-proposal/race/webhook contract
npm run test:local-sources # Windows Local Source read-only scan, stale-plan, approval and race contract
npm run test:github        # GitHub App + runner lease/budget fail-closed contracts
npm run test:compose       # Compose/Docker source topology and issuer-pinning contract
npm run test:egress        # CONNECT gateway exact-host/port/IP denial contract
npm run test:runner        # Mocked Codex JSONL, test/push/PR/cancel runner contract
npm run test:acceptance    # Clean production build + isolated API + browser E2E suite
npm run verify             # All of the above
```

`test:acceptance` builds the application, starts the same Next standalone server used by the container against a fresh temporary libSQL database, seeds only test/demo data, exercises the API and a real Chromium browser, and removes its test runtime afterward.

The acceptance suite covers login/session flow, board/task CRUD and reload persistence, checklist/comment/search behavior, project and team operations, production rejection of legacy agent fallback even when its old environment flag is present, ChatGPT and GitHub/Codex endpoints failing closed without deployment secrets, GitHub App state/scoped-token and runner lease/budget contracts, a mocked Codex JSONL/test/push/PR/cancel contract, exact-host egress-proxy denial behavior, member-versus-admin authorization, planner fallback, private-thread participant authorization (including search and attachments), inbox threads/replies, draft-file privacy and durable cleanup queues, file upload/download, notifications, invitations, settings, health checks, and browser navigation across Board/Timeline/Team/Inbox. Legacy multi-provider adapter fixtures remain restricted to explicit Node test runs.

## Roles and security model

- **Owner/Admin:** create, update, and delete projects; rename the workspace; create invites; register/scan Local Sources and create, approve, or reject their work plans; configure ChatGPT/GitHub integrations and repository policy; start and approve/reject the explicit workspace-level agent project-proposal path; and approve or reject all Kanbo-side agent proposals.
- **Member:** collaborate on tasks, comments, inbox threads, uploads, time logs, and start enabled ChatGPT agent or scoped code jobs inside their workspace. Members cannot register/scan Local Sources, start an agent project proposal, configure integrations, change repository policy, or merge a Pull Request through Kanbo (Kanbo exposes no merge operation).
- Every API mutation validates input with Zod, checks the authenticated session and applicable workspace/project/task/thread ownership server-side, and enforces same-origin requests. Inbox threads, message search results, and message attachments require explicit thread participation; workspace membership alone is not enough.
- Passwords use salted `scrypt`; sessions are stored as hashes, use `HttpOnly`/`SameSite=Lax` cookies, and are marked `Secure` in production.
- Login and AI endpoints are rate limited; uploads are authenticated, size-limited (10 MB), MIME allow-listed, stored outside public web roots, and downloaded with attachment disposition.
- Task dependency updates reject self-references, cross-project links, and cycles.

## External services not configured in this repository

No third-party credentials were supplied with the project. The following are deliberately documented rather than silently mocked:

- **AI:** production uses the built-in heuristic/extractive helpers until the approved per-user ChatGPT OAuth path is configured. The historical `AI_API_KEY` planner is test-fixture-only and cannot become an API-key/local-model fallback in deployment.
- **OAuth/OIDC:** local password authentication remains available. Sign in with ChatGPT is implemented but does not become live until OpenAI approves the client/scopes and the deployment registers its exact callback URL and secret-manager values.
- **Email sending:** invitations create a cryptographically random, 7-day invite URL for the administrator to copy/share. SMTP/transactional email delivery requires provider credentials and is not hard-coded.
- **Object storage:** files use the configured persistent filesystem. Use a shared mount for a single deployment footprint or provide an object-storage adapter before multi-replica deployment.

## Useful endpoints

- `GET /api/health` — liveness/readiness database check.
- `/setup` — first owner provisioning only when there are no users.
- `/login` — session login.
- `/invite/<token>` — invite acceptance.

All original Drive/source content remains untouched; this production implementation is maintained separately in this directory.
