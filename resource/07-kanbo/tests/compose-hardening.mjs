import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const compose = await readFile(new URL("../docker-compose.yml", import.meta.url), "utf8");
const webDockerfile = await readFile(new URL("../Dockerfile", import.meta.url), "utf8");
const runnerDockerfile = await readFile(new URL("../Dockerfile.codex-runner", import.meta.url), "utf8");
const testSandbox = await readFile(new URL("../scripts/kanbo-test-sandbox.sh", import.meta.url), "utf8");
const appSandbox = await readFile(new URL("../scripts/kanbo-codex-app-sandbox.sh", import.meta.url), "utf8");

function service(name) {
  const marker = `\n  ${name}:`;
  const start = compose.indexOf(marker);
  assert.notEqual(start, -1, `missing ${name} service`);
  const after = compose.slice(start + marker.length);
  const next = after.search(/\n  [A-Za-z0-9_-]+:\n|\nnetworks:\n/);
  return next === -1 ? after : after.slice(0, next);
}

const kanbo = service("kanbo");
const agentWorker = service("agent-worker");
const runner = service("codex-runner");
const proxy = service("codex-egress-proxy");

// Web process: OpenAI ChatGPT plan identity is fixed to the approved issuer,
// resource, and least-privilege scope set. Test-only issuer override is not
// propagated into a deployable container.
assert.match(kanbo, /OPENAI_CHATGPT_ISSUER: "https:\/\/auth\.openai\.com"/);
assert.match(kanbo, /OPENAI_CHATGPT_RESOURCE: "https:\/\/api\.openai\.com\/v1"/);
assert.match(kanbo, /OPENAI_CHATGPT_SCOPES: "openid profile email offline_access resource\.invoke chatgpt\.tokens\.use\.direct"/);
assert.doesNotMatch(kanbo, /OPENAI_CHATGPT_ALLOW_CUSTOM_ISSUER/);
assert.doesNotMatch(kanbo, /AI_API_KEY|OPENAI_AGENT_KEY|ANTHROPIC_AGENT_KEY|GEMINI_AGENT_KEY|TEST_AGENT_CONNECTORS/);
assert.match(kanbo, /CODEX_AUTONOMY_ENABLED: "\$\{CODEX_AUTONOMY_ENABLED:-false\}"/);
assert.match(kanbo, /CODEX_KILL_SWITCH: "\$\{CODEX_KILL_SWITCH:-true\}"/);
// The operator preflight is copied into the production standalone image, not
// left only in the build context, so `docker compose run kanbo node scripts/...`
// can validate real injected configuration before the pilot.
assert.match(webDockerfile, /scripts\/chatgpt-oauth-preflight\.mjs/);

// Phase 1's durable worker uses the same token as the web process but a fixed
// private Compose URL. The web-container preflight must not accidentally
// require this worker-only environment variable.
assert.match(agentWorker, /AGENT_WORKER_TOKEN: "\$\{AGENT_WORKER_TOKEN:-\}"/);
assert.match(agentWorker, /AGENT_WORKER_URL: "http:\/\/kanbo:3000\/api\/internal\/agent-worker"/);
assert.match(agentWorker, /kanbo:\n        condition: service_healthy/);

// Runner: no default network, no direct egress/test override, fixed private
// control plane/gateway, read-only rootfs, bundled Bubblewrap wrappers, and a
// healthy dependency on the only permitted egress bridge.
assert.match(runner, /networks:\n      - codex-private/);
assert.doesNotMatch(runner, /- default/);
assert.match(runner, /CODEX_RUNNER_URL: "http:\/\/kanbo:3000"/);
assert.match(runner, /CODEX_RUNNER_EGRESS_PROXY: "http:\/\/codex-egress-proxy:3128"/);
assert.match(runner, /CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS: "false"/);
assert.match(runner, /CODEX_TEST_SANDBOX_WRAPPER: "\/usr\/local\/bin\/kanbo-test-sandbox"/);
assert.match(runner, /CODEX_APP_SERVER_SANDBOX_WRAPPER: "\/usr\/local\/bin\/kanbo-codex-app-sandbox"/);
assert.match(runner, /codex-egress-proxy:\n        condition: service_healthy/);
assert.match(runner, /read_only: true/);
assert.match(runner, /cap_drop:\n      - ALL/);

// Proxy alone bridges the private backplane to dedicated egress.
assert.match(proxy, /networks:\n      - codex-egress\n      - codex-private/);
assert.match(proxy, /healthcheck:/);
assert.match(compose, /codex-private:\n    internal: true/);

// Image and wrappers retain the two distinct boundaries: no-network tests and
// a separate App Server filesystem/PID boundary.
assert.match(runnerDockerfile, /kanbo-test-sandbox\.sh/);
assert.match(runnerDockerfile, /kanbo-codex-app-sandbox\.sh/);
assert.match(runnerDockerfile, /USER 1001:1001/);
assert.match(testSandbox, /--unshare-net/);
assert.match(testSandbox, /--proc \/proc/);
assert.match(appSandbox, /--unshare-pid/);
assert.match(appSandbox, /--proc \/proc/);
assert.match(appSandbox, /--bind "\$repository"/);
assert.match(appSandbox, /--bind "\$codex_home"/);

console.log("✓ Compose/Docker sources preserve ChatGPT issuer pinning and isolated Codex topology");
