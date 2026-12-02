# Kanbo production go-live checklist

This checklist is the release gate for the per-user ChatGPT OAuth workflow and the optional GitHub/Codex runner. It does not contain credentials and must be completed in the target deployment environment.

## 1. Keep the safe defaults

Before any live validation:

```dotenv
CODEX_AUTONOMY_ENABLED=false
CODEX_KILL_SWITCH=true
TEST_LEGACY_AI_PROVIDER=false
# Do not set TEST_AGENT_CONNECTORS in a deployment.
```

Production code accepts only the per-user OpenAI ChatGPT OAuth Responses path. API-key, local-model, and historical multi-provider agent connectors remain unavailable even if `TEST_AGENT_CONNECTORS=true` is accidentally set outside `NODE_ENV=test`.

## 2. Register the OpenAI OAuth client

Use an OpenAI-approved **Sign in with ChatGPT** client and register the exact public callback:

```text
https://kanbo.example.com/api/chatgpt/callback
```

Set server-side secrets through the deployment secret manager, never through browser configuration or a Kanbo form:

```dotenv
APP_BASE_URL=https://kanbo.example.com
OPENAI_CHATGPT_CLIENT_ID=oaiapp_...
OPENAI_CHATGPT_CLIENT_SECRET=...       # only for a confidential client
OPENAI_CHATGPT_TOKEN_AUTH_METHOD=client_secret_post
OPENAI_CHATGPT_ISSUER=https://auth.openai.com
OPENAI_CHATGPT_RESOURCE=https://api.openai.com/v1
OPENAI_CHATGPT_REDIRECT_URI=https://kanbo.example.com/api/chatgpt/callback
CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY=<base64-encoded 32 random bytes>
# Required before an office agent job can leave its durable queue.
AGENT_WORKER_TOKEN=<high-entropy worker-only secret>
# For a non-container worker only; Compose supplies its own fixed private URL.
AGENT_WORKER_URL=http://127.0.0.1:3000/api/internal/agent-worker
```

Generate the encryption key with:

```bash
openssl rand -base64 32
```

After the target host has injected the real secrets, run the secret-safe release preflight there (it never prints secret values):

```bash
# Source/supervisor deployment
NODE_ENV=production npm run oauth:preflight -- --require-agent-worker --check-discovery

# Docker Compose deployment; the runtime image includes the same script.
docker compose build kanbo
docker compose run --rm --no-deps kanbo node scripts/chatgpt-oauth-preflight.mjs --require-agent-worker --check-discovery
```

The command verifies the exact public callback, encryption-key length, approved issuer/resource/scopes, disabled legacy providers, Phase 2 kill switch, the shared worker token, and the pinned OpenAI OIDC discovery document. Compose intentionally gives `AGENT_WORKER_URL=http://kanbo:3000/...` only to the worker service, so the web-container preflight does not require that URL. A pass is configuration readiness only—not proof that OpenAI has approved the client or that a user has completed consent.

The production implementation fixes the issuer to `https://auth.openai.com` and resource to `https://api.openai.com/v1`. Custom issuer support exists only in the Node test harness.

## 3. Validate the Phase 1 office workflow

Perform this with a small pilot group before general availability:

1. Sign in to Kanbo as a pilot user and open **Settings → Profile → ChatGPT และ Codex**.
2. Select **Continue with ChatGPT** and complete the OpenAI consent flow.
3. Confirm that the connection status shows the expected account and ChatGPT-plan permission.
4. As an Owner/Admin, create the approved OpenAI/ChatGPT OAuth integration.
5. Start a narrowly scoped task-assistance job against a non-sensitive pilot project.
6. Confirm the job is bound to the initiating user's ChatGPT account and that token values do not appear in the browser, job record, audit event, or application logs.
7. Confirm the agent creates only a **proposal**; an Owner/Admin must review and approve task/comment/project changes.
8. As an Owner/Admin only, choose **AI agents → ขอบเขตข้อเสนอ → เสนอโปรเจกต์ใหม่สำหรับเวิร์กสเปซ** and request one pilot project with initial tasks. Confirm no project appears before approval, then inspect the name, dates, key prefix, initial tasks, and assignees before approving.
9. Confirm a Member cannot start this workspace-level proposal path, configure integrations, or approve another person's proposal.
10. Disconnect the pilot account and verify that Kanbo immediately stops using the credential.

Current Phase 1 actions support reviewed task creation, assignment, task updates, comments, and a deliberately separate project-proposal path. A project proposal must be explicitly started by an Owner/Admin with no existing project/task scope, can contain one project and at most 20 initial tasks, and is created atomically only after an Owner/Admin approves it under the approval lease. The server revalidates every assignee against the same workspace and records project/task activity. A normal task job, raw model response, or standalone inbound webhook cannot create a project.

## 4. Run the application verification suite

From the release candidate source tree:

```bash
npm run verify
```

This covers TypeScript, unit tests, encrypted OAuth/PKCE/refresh/revocation mocks, the secret-safe OAuth deployment-preflight contract, manager-only/race-safe project-proposal guards, production rejection of persisted legacy connectors, GitHub lifecycle/usage-budget guards, runner protocol guards, egress proxy denial behavior, and a production-build API/browser acceptance suite.

It is not a substitute for live OpenAI OAuth consent or Docker kernel isolation validation.

## 5. Optional Phase 2: GitHub/Codex runner

Do not enable this phase until all of the following are complete:

- A GitHub App has only the required repository-scoped permissions: Metadata read, Contents write, Pull requests write.
- `CODEX_RUNNER_TOKEN` is a new high-entropy, header-safe secret shared only by Kanbo and the runner.
- The target host successfully builds and runs the Compose `codex-runner` profile.
- The runner starts only with its internal `codex-private` network, fixed `kanbo` control-plane origin, and credential-free `codex-egress-proxy` gateway.
- Bubblewrap starts successfully under the deployment kernel for both the App Server and repository test wrappers.
- Allowed OpenAI/GitHub HTTPS traffic succeeds through the proxy; direct egress, IP destinations, non-443 traffic, and prohibited hosts fail.
- A test job proves cancellation, missing usage, usage-budget excess, failed tests, failed push, and failed PR creation all stop before an unsafe completion.
- Human reviewers confirm a created PR. Kanbo must never merge it.

Only after these checks may an operator set both:

```dotenv
CODEX_KILL_SWITCH=false
CODEX_AUTONOMY_ENABLED=true
```

Keep `CODEX_KILL_SWITCH=true` as the immediate rollback path. If Bubblewrap, Codex shell-environment restrictions, or the gateway cannot be demonstrated live, leave autonomy disabled.

## 6. Operational response

- OAuth issue or unexpected consent screen: disable the affected OAuth client and investigate before reconnecting users.
- Suspected token exposure: rotate `CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY` according to the incident plan, revoke affected connections, and require users to reconnect.
- Runner issue: set `CODEX_KILL_SWITCH=true`; this stops new claims and tells active runners to stop at their next protected stage.
- GitHub App issue: disconnect or disable the installation/repository in Kanbo and revoke GitHub App installation access as appropriate.
