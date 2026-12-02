import assert from "node:assert/strict";
import http from "node:http";
import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { randomBytes } from "node:crypto";
import { exportJWK, generateKeyPair, SignJWT } from "jose";

async function main() {
  const { privateKey, publicKey } = await generateKeyPair("RS256");
  const jwk = await exportJWK(publicKey);
  jwk.kid = "kanbo-oauth-test-key";
  let issuer = "";
  let expectedNonce = "";
  let refreshCalls = 0;
  let revokeCalls = 0;

  const server = http.createServer(async (request, response) => {
    const requestUrl = new URL(request.url || "/", issuer);
    const json = (status: number, body: unknown) => {
      response.writeHead(status, { "content-type": "application/json" });
      response.end(JSON.stringify(body));
    };
    if (request.method === "GET" && requestUrl.pathname === "/.well-known/openid-configuration") {
      return json(200, {
        issuer,
        authorization_endpoint: `${issuer}/authorize`,
        token_endpoint: `${issuer}/token`,
        jwks_uri: `${issuer}/jwks`,
        revocation_endpoint: `${issuer}/revoke`,
      });
    }
    if (request.method === "GET" && requestUrl.pathname === "/jwks") return json(200, { keys: [jwk] });
    if (request.method === "POST" && requestUrl.pathname === "/token") {
      const raw = await new Promise<string>((resolve) => {
        const chunks: Buffer[] = [];
        request.on("data", (chunk) => chunks.push(Buffer.from(chunk)));
        request.on("end", () => resolve(Buffer.concat(chunks).toString("utf8")));
      });
      const form = new URLSearchParams(raw);
      assert.equal(form.get("client_id"), "oaiapp_kanbo_acceptance");
      assert.equal(form.get("client_secret"), "test-client-secret");
      const grantType = form.get("grant_type");
      assert.ok(["authorization_code", "refresh_token"].includes(grantType || ""));
      if (grantType === "refresh_token") {
        refreshCalls++;
        assert.equal(form.get("refresh_token"), "refresh-one");
      } else {
        assert.equal(form.get("code"), "one-time-code");
        assert.ok(form.get("code_verifier"));
      }
      const idToken = await new SignJWT({ nonce: expectedNonce, email: "oauth.user@example.test", name: "OAuth User" })
        .setProtectedHeader({ alg: "RS256", kid: "kanbo-oauth-test-key" })
        .setIssuer(issuer)
        .setAudience("oaiapp_kanbo_acceptance")
        .setSubject("chatgpt-subject-1")
        .setIssuedAt()
        .setExpirationTime("1h")
        .sign(privateKey);
      return json(200, {
        access_token: grantType === "refresh_token" ? "access-two" : "access-one",
        refresh_token: grantType === "refresh_token" ? "refresh-two" : "refresh-one",
        id_token: idToken,
        token_type: "Bearer",
        expires_in: 3600,
        scope: "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct",
      });
    }
    if (request.method === "POST" && requestUrl.pathname === "/revoke") {
      revokeCalls++;
      response.writeHead(200);
      return response.end();
    }
    response.writeHead(404);
    response.end();
  });

  await new Promise<void>((resolve, reject) => { server.once("error", reject); server.listen(0, "127.0.0.1", () => resolve()); });
  const address = server.address();
  assert.ok(address && typeof address !== "string");
  issuer = `http://127.0.0.1:${address.port}`;
  const directory = await mkdtemp(path.join(os.tmpdir(), "kanbo-chatgpt-oauth-"));

  try {
    Object.assign(process.env, { NODE_ENV: "test" });
    process.env.DATABASE_URL = `file:${path.join(directory, "kanbo.db")}`;
    process.env.SEED_DEMO = "false";
    process.env.OPENAI_CHATGPT_ALLOW_CUSTOM_ISSUER = "true";
    process.env.OPENAI_CHATGPT_ISSUER = issuer;
    process.env.OPENAI_CHATGPT_CLIENT_ID = "oaiapp_kanbo_acceptance";
    process.env.OPENAI_CHATGPT_CLIENT_SECRET = "test-client-secret";
    process.env.OPENAI_CHATGPT_TOKEN_AUTH_METHOD = "client_secret_post";
    process.env.OPENAI_CHATGPT_REDIRECT_URI = "http://127.0.0.1:4555/api/chatgpt/callback";
    process.env.CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY = randomBytes(32).toString("base64url");

    const { db, one, ready, run } = await import("../lib/db");
    const { completeChatGPTConnect, disconnectChatGPT, getChatGPTConnectionStatus, getChatGPTPlanAccessToken, startChatGPTConnect } = await import("../lib/chatgpt");
    await ready();
    const timestamp = new Date().toISOString();
    await run("INSERT INTO users (id,email,name,password_hash,created_at,updated_at) VALUES (?,?,?,?,?,?)", ["oauth-user", "kanbo.user@example.test", "Kanbo User", "not-used", timestamp, timestamp]);

    const started = await startChatGPTConnect("oauth-user", "/?view=Board");
    const authorization = new URL(started.authorizationUrl);
    expectedNonce = authorization.searchParams.get("nonce") || "";
    assert.equal(authorization.origin, issuer);
    assert.equal(authorization.searchParams.get("client_id"), "oaiapp_kanbo_acceptance");
    assert.equal(authorization.searchParams.get("response_type"), "code");
    assert.equal(authorization.searchParams.get("code_challenge_method"), "S256");
    assert.ok(authorization.searchParams.get("state"));
    assert.ok(authorization.searchParams.get("code_challenge"));
    assert.ok(authorization.searchParams.get("scope")?.includes("chatgpt.tokens.use.direct"));

    const completed = await completeChatGPTConnect("oauth-user", { state: authorization.searchParams.get("state"), code: "one-time-code" });
    assert.equal(completed.returnTo, "/?view=Board");
    assert.equal(completed.status.connected, true);
    assert.equal(completed.status.planUsageEnabled, true);
    assert.equal(completed.status.email, "oauth.user@example.test");
    await assert.rejects(() => completeChatGPTConnect("oauth-user", { state: authorization.searchParams.get("state"), code: "one-time-code" }), /หมดอายุหรือถูกใช้แล้ว/);

    const stored = await one<{ access_token_ciphertext: string; refresh_token_ciphertext: string; id_token_ciphertext: string }>("SELECT access_token_ciphertext,refresh_token_ciphertext,id_token_ciphertext FROM chatgpt_connections WHERE user_id=?", ["oauth-user"]);
    assert.ok(stored);
    assert.ok(!stored.access_token_ciphertext.includes("access-one"));
    assert.ok(!stored.refresh_token_ciphertext.includes("refresh-one"));
    assert.ok(!stored.id_token_ciphertext.includes("eyJ"));
    assert.equal(await getChatGPTPlanAccessToken("oauth-user"), "access-one");
    await assert.rejects(() => getChatGPTPlanAccessToken("oauth-user", "another-chatgpt-subject"), /ถูกเปลี่ยนแล้ว/);
    const connectedAudit = await one<{ event_type: string; details: string }>("SELECT event_type,details FROM chatgpt_connection_events WHERE user_id=? ORDER BY created_at ASC LIMIT 1", ["oauth-user"]);
    assert.deepEqual(connectedAudit && { event_type: connectedAudit.event_type, details: JSON.parse(connectedAudit.details) }, { event_type: "connected", details: { grantedScopes: ["openid", "profile", "email", "offline_access", "resource.invoke", "chatgpt.tokens.use.direct"], renewableSession: true } });

    const { testAgentConnection } = await import("../lib/agents");
    const originalFetch = globalThis.fetch;
    globalThis.fetch = async (input, init) => {
      if (String(input) === "https://api.openai.com/v1/responses") {
        const headers = new Headers(init?.headers);
        assert.equal(headers.get("authorization"), "Bearer access-one");
        const requestBody = JSON.parse(String(init?.body)) as { store?: boolean; stream?: boolean; input?: unknown[] };
        assert.equal(requestBody.store, false);
        assert.equal(requestBody.stream, true);
        assert.equal(requestBody.input?.length, 2);
        return new Response(
          "data: {\"type\":\"response.output_text.delta\",\"delta\":\"{\\\"summary\\\":\\\"connected through ChatGPT plan\\\",\\\"actions\\\":[]}\"}\n\ndata: {\"type\":\"response.completed\",\"response\":{\"usage\":{\"input_tokens\":12,\"output_tokens\":4,\"total_tokens\":16}}}\n\n",
          { status: 200, headers: { "content-type": "text/event-stream" } },
        );
      }
      return originalFetch(input, init);
    };
    try {
      const result = await testAgentConnection({
        id: "chatgpt-plan-agent", workspace_id: "workspace", name: "ChatGPT plan", provider: "openai", enabled: 1,
        config: JSON.stringify({ model: "test-model", authSource: "chatgpt_oauth", openaiApiMode: "responses" }), inbound_token_hash: null,
        created_by: "oauth-user", created_at: timestamp, updated_at: timestamp,
      }, "oauth-user");
      assert.equal(result.output.summary, "connected through ChatGPT plan");
      assert.equal(result.metadata.authSource, "chatgpt_oauth");
    } finally {
      globalThis.fetch = originalFetch;
    }

    await run("UPDATE chatgpt_connections SET access_token_expires_at=? WHERE user_id=?", [new Date(Date.now() - 60_000).toISOString(), "oauth-user"]);
    assert.equal(await getChatGPTPlanAccessToken("oauth-user"), "access-two");
    assert.equal(refreshCalls, 1);
    const refreshedAudit = await one<{ details: string }>("SELECT details FROM chatgpt_connection_events WHERE user_id=? AND event_type='refreshed'", ["oauth-user"]);
    assert.deepEqual(refreshedAudit && JSON.parse(refreshedAudit.details), { renewableSession: true });

    // A production deployment flag cannot redirect ChatGPT OAuth validation to
    // a custom issuer/resource. Local issuer support exists only in this Node
    // test process and must be restored before exercising remote revocation.
    const mutableEnv = process.env as Record<string, string | undefined>;
    mutableEnv.NODE_ENV = "production";
    mutableEnv.OPENAI_CHATGPT_ALLOW_CUSTOM_ISSUER = "true";
    assert.equal((await getChatGPTConnectionStatus("oauth-user")).configured, false);
    mutableEnv.OPENAI_CHATGPT_ISSUER = "https://auth.openai.com";
    mutableEnv.OPENAI_CHATGPT_RESOURCE = "https://attacker.invalid/v1";
    assert.match((await getChatGPTConnectionStatus("oauth-user")).configurationIssue || "", /RESOURCE/);
    mutableEnv.OPENAI_CHATGPT_RESOURCE = "https://api.openai.com/v1";
    mutableEnv.OPENAI_CHATGPT_SCOPES = "openid profile offline_access resource.invoke chatgpt.tokens.use.direct unexpected.scope";
    assert.match((await getChatGPTConnectionStatus("oauth-user")).configurationIssue || "", /SCOPES/);
    mutableEnv.NODE_ENV = "test";
    mutableEnv.OPENAI_CHATGPT_ISSUER = issuer;
    mutableEnv.OPENAI_CHATGPT_SCOPES = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct";

    assert.deepEqual(await disconnectChatGPT("oauth-user"), { disconnected: true });
    assert.equal(revokeCalls, 1);
    assert.equal((await getChatGPTConnectionStatus("oauth-user")).connected, false);
    const auditEvents = await one<{ events: string }>("SELECT group_concat(event_type, ',') AS events FROM chatgpt_connection_events WHERE user_id=? ORDER BY created_at", ["oauth-user"]);
    assert.equal(auditEvents?.events, "connected,refreshed,disconnected");
    const auditText = JSON.stringify(await (await db().execute("SELECT * FROM chatgpt_connection_events")).rows);
    assert.ok(!auditText.includes("access-one") && !auditText.includes("access-two") && !auditText.includes("refresh-one") && !auditText.includes("refresh-two"));
    db().close();
    console.log("✓ ChatGPT OAuth uses PKCE, OIDC verification, encrypted tokens, refresh, and revocation");
  } finally {
    await new Promise<void>((resolve) => server.close(() => resolve()));
    await rm(directory, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
