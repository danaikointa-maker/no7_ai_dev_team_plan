#!/usr/bin/env node

/**
 * Deployment-only, secret-safe readiness check for Sign in with ChatGPT.
 * It intentionally validates configuration without starting an OAuth flow or
 * printing any credential values. Run it in the target environment after the
 * secret manager has injected variables into the Kanbo service.
 */

const APPROVED_ISSUER = "https://auth.openai.com";
const APPROVED_RESOURCE = "https://api.openai.com/v1";
const APPROVED_SCOPES = ["openid", "profile", "email", "offline_access", "resource.invoke", "chatgpt.tokens.use.direct"];
const args = new Set(process.argv.slice(2));

if (args.has("--help")) {
  console.log("Usage: node scripts/chatgpt-oauth-preflight.mjs [--check-discovery] [--require-agent-worker]");
  console.log("Validates the production ChatGPT OAuth configuration without exposing secret values.");
  process.exit(0);
}
for (const arg of args) {
  if (!["--check-discovery", "--require-agent-worker"].includes(arg)) {
    console.error(`Unknown option: ${arg}`);
    process.exit(2);
  }
}

const errors = [];
const warnings = [];
const value = (name) => process.env[name]?.trim() || "";
const enabled = (name) => /^(true|1|yes)$/i.test(value(name));

function check(condition, message) {
  if (!condition) errors.push(message);
}

function publicOrigin(raw, label) {
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash || url.pathname !== "/") throw new Error("invalid");
    return url.origin;
  } catch {
    errors.push(`${label} must be an HTTPS origin without a path, query, fragment, or credentials`);
    return null;
  }
}

function redirectUrl(raw, expected) {
  try {
    const url = new URL(raw);
    if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash) throw new Error("invalid");
    if (url.toString() !== expected) throw new Error("mismatch");
    return url;
  } catch {
    errors.push(`OPENAI_CHATGPT_REDIRECT_URI must exactly equal ${expected}`);
    return null;
  }
}

function encryptionKeyIsValid(raw) {
  if (!raw || !/^[A-Za-z0-9+/_=-]+$/.test(raw)) return false;
  try {
    return Buffer.from(raw, "base64url").length === 32;
  } catch {
    return false;
  }
}

function hasApprovedScopes(raw) {
  const scopes = [...new Set((raw || APPROVED_SCOPES.join(" ")).split(/[\s,]+/).map((scope) => scope.trim()).filter(Boolean))];
  return scopes.length === APPROVED_SCOPES.length && APPROVED_SCOPES.every((scope) => scopes.includes(scope));
}

async function checkDiscovery() {
  try {
    const response = await fetch(`${APPROVED_ISSUER}/.well-known/openid-configuration`, {
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const document = await response.json();
    if (document?.issuer !== APPROVED_ISSUER) throw new Error("issuer mismatch");
    for (const name of ["authorization_endpoint", "token_endpoint", "jwks_uri"]) {
      const endpoint = new URL(document?.[name]);
      if (endpoint.origin !== APPROVED_ISSUER || endpoint.protocol !== "https:") throw new Error(`${name} is not pinned to the approved issuer`);
    }
  } catch (error) {
    errors.push(`OpenAI discovery validation failed (${error instanceof Error ? error.message : "unknown error"})`);
  }
}

async function main() {
  check(process.env.NODE_ENV === "production", "NODE_ENV must be production for the live OAuth pilot");
  const appOrigin = publicOrigin(value("APP_BASE_URL"), "APP_BASE_URL");
  check(Boolean(value("OPENAI_CHATGPT_CLIENT_ID")), "OPENAI_CHATGPT_CLIENT_ID is required");
  check((value("OPENAI_CHATGPT_ISSUER") || APPROVED_ISSUER) === APPROVED_ISSUER, `OPENAI_CHATGPT_ISSUER must be ${APPROVED_ISSUER}`);
  check((value("OPENAI_CHATGPT_RESOURCE") || APPROVED_RESOURCE) === APPROVED_RESOURCE, `OPENAI_CHATGPT_RESOURCE must be ${APPROVED_RESOURCE}`);
  check(hasApprovedScopes(value("OPENAI_CHATGPT_SCOPES")), "OPENAI_CHATGPT_SCOPES must contain exactly the approved ChatGPT scope set");
  check(encryptionKeyIsValid(value("CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY")), "CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY must decode to exactly 32 bytes");

  if (appOrigin) redirectUrl(value("OPENAI_CHATGPT_REDIRECT_URI"), `${appOrigin}/api/chatgpt/callback`);
  else check(Boolean(value("OPENAI_CHATGPT_REDIRECT_URI")), "OPENAI_CHATGPT_REDIRECT_URI is required");

  const clientSecret = value("OPENAI_CHATGPT_CLIENT_SECRET");
  const tokenAuthMethod = value("OPENAI_CHATGPT_TOKEN_AUTH_METHOD") || (clientSecret ? "client_secret_post" : "none");
  check(["none", "client_secret_post", "client_secret_basic"].includes(tokenAuthMethod), "OPENAI_CHATGPT_TOKEN_AUTH_METHOD must be none, client_secret_post, or client_secret_basic");
  if (tokenAuthMethod !== "none") check(Boolean(clientSecret), "OPENAI_CHATGPT_CLIENT_SECRET is required for the selected token auth method");
  if (tokenAuthMethod === "none" && clientSecret) warnings.push("OPENAI_CHATGPT_CLIENT_SECRET is set but unused because token auth method is none");

  check(!enabled("TEST_AGENT_CONNECTORS"), "TEST_AGENT_CONNECTORS must not be enabled in a deployment");
  check(!enabled("TEST_LEGACY_AI_PROVIDER"), "TEST_LEGACY_AI_PROVIDER must not be enabled in a deployment");
  check(!enabled("OPENAI_CHATGPT_ALLOW_CUSTOM_ISSUER"), "OPENAI_CHATGPT_ALLOW_CUSTOM_ISSUER must not be enabled in a deployment");
  check(!enabled("CODEX_AUTONOMY_ENABLED"), "CODEX_AUTONOMY_ENABLED must remain false for the Phase 1 OAuth pilot");
  check(value("CODEX_KILL_SWITCH") === "true", "CODEX_KILL_SWITCH must be true for the Phase 1 OAuth pilot");

  if (args.has("--require-agent-worker")) {
    // The worker URL belongs to the worker process, not necessarily to the
    // Kanbo web container. Compose pins it internally to http://kanbo:3000,
    // while a non-container supervisor may use its local default. The shared
    // high-entropy token is the configuration invariant this preflight can
    // safely validate in either topology.
    check(value("AGENT_WORKER_TOKEN").length >= 32, "AGENT_WORKER_TOKEN must be at least 32 characters when the agent worker is required");
  }
  if (args.has("--check-discovery")) await checkDiscovery();

  if (errors.length) {
    console.error("ChatGPT OAuth preflight FAILED:");
    for (const error of errors) console.error(`- ${error}`);
    for (const warning of warnings) console.error(`Warning: ${warning}`);
    process.exitCode = 1;
    return;
  }
  console.log("ChatGPT OAuth preflight passed. No secret values were printed.");
  for (const warning of warnings) console.log(`Warning: ${warning}`);
  if (!args.has("--check-discovery")) console.log("Tip: add --check-discovery on the target host to validate the pinned OpenAI OIDC discovery document.");
}

await main();
