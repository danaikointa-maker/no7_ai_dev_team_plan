import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const script = path.join(root, "scripts", "chatgpt-oauth-preflight.mjs");
const secretMarker = "client-secret-must-not-appear";
const baseEnv = {
  ...process.env,
  NODE_ENV: "production",
  APP_BASE_URL: "https://kanbo.example.test",
  OPENAI_CHATGPT_CLIENT_ID: "oaiapp_preflight_test",
  OPENAI_CHATGPT_CLIENT_SECRET: secretMarker,
  OPENAI_CHATGPT_TOKEN_AUTH_METHOD: "client_secret_post",
  OPENAI_CHATGPT_ISSUER: "https://auth.openai.com",
  OPENAI_CHATGPT_RESOURCE: "https://api.openai.com/v1",
  OPENAI_CHATGPT_REDIRECT_URI: "https://kanbo.example.test/api/chatgpt/callback",
  OPENAI_CHATGPT_SCOPES: "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct",
  CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY: randomBytes(32).toString("base64url"),
  TEST_AGENT_CONNECTORS: "false",
  TEST_LEGACY_AI_PROVIDER: "false",
  OPENAI_CHATGPT_ALLOW_CUSTOM_ISSUER: "false",
  CODEX_AUTONOMY_ENABLED: "false",
  CODEX_KILL_SWITCH: "true",
  AGENT_WORKER_TOKEN: "a".repeat(48),
  // Intentionally omit AGENT_WORKER_URL: Compose gives that URL only to the
  // worker service, while this preflight is run in the web container.
  AGENT_WORKER_URL: "",
};

function run(overrides = {}, args = []) {
  return spawnSync(process.execPath, [script, ...args], {
    cwd: root,
    env: { ...baseEnv, ...overrides },
    encoding: "utf8",
  });
}

const passed = run({}, ["--require-agent-worker"]);
assert.equal(passed.status, 0, `${passed.stdout}\n${passed.stderr}`);
assert.match(passed.stdout, /preflight passed/);
assert.doesNotMatch(`${passed.stdout}\n${passed.stderr}`, new RegExp(secretMarker));

const badRedirect = run({ OPENAI_CHATGPT_REDIRECT_URI: "https://attacker.example/api/chatgpt/callback" });
assert.equal(badRedirect.status, 1);
assert.match(badRedirect.stderr, /REDIRECT_URI/);

const legacyFlag = run({ TEST_AGENT_CONNECTORS: "true" });
assert.equal(legacyFlag.status, 1);
assert.match(legacyFlag.stderr, /TEST_AGENT_CONNECTORS/);

const phaseTwoEnabled = run({ CODEX_AUTONOMY_ENABLED: "true", CODEX_KILL_SWITCH: "false" });
assert.equal(phaseTwoEnabled.status, 1);
assert.match(phaseTwoEnabled.stderr, /CODEX_AUTONOMY_ENABLED/);
assert.match(phaseTwoEnabled.stderr, /CODEX_KILL_SWITCH/);

console.log("✓ ChatGPT OAuth deployment preflight validates pinned, secret-safe Phase 1 configuration");
