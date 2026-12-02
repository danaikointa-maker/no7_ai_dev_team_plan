import { createHash, randomBytes } from "node:crypto";
import { createRemoteJWKSet, jwtVerify, type JWTPayload } from "jose";
import { AuthError } from "./auth";
import { decryptServerSecret, encryptServerSecret, isServerSecretEncryptionConfigured } from "./secret-crypto";
import { id, now, one, run } from "./db";

const DEFAULT_ISSUER = "https://auth.openai.com";
const DEFAULT_RESOURCE = "https://api.openai.com/v1";
const DEFAULT_SCOPES = ["openid", "profile", "email", "offline_access", "resource.invoke", "chatgpt.tokens.use.direct"];
const TRANSACTION_LIFETIME_MS = 10 * 60_000;
const REFRESH_SKEW_MS = 90_000;
const REFRESH_LEASE_MS = 45_000;

type ChatGPTConfig = {
  issuer: string;
  clientId: string;
  clientSecret: string | null;
  redirectUri: string;
  resource: string;
  scopes: string[];
  tokenAuthMethod: "none" | "client_secret_post" | "client_secret_basic";
};

type Discovery = {
  issuer: string;
  authorization_endpoint: string;
  token_endpoint: string;
  jwks_uri: string;
  revocation_endpoint?: string;
};

type OAuthTransactionRow = {
  state_hash: string;
  user_id: string;
  pkce_verifier_ciphertext: string;
  nonce: string;
  return_to: string;
  issuer: string;
  client_id: string;
  redirect_uri: string;
  expires_at: string;
};

type ConnectionRow = {
  user_id: string;
  issuer: string;
  subject: string;
  email: string | null;
  display_name: string | null;
  client_id: string;
  granted_scopes: string;
  access_token_ciphertext: string;
  refresh_token_ciphertext: string | null;
  id_token_ciphertext: string | null;
  access_token_expires_at: string | null;
  refresh_lock_token: string | null;
  refresh_lock_expires_at: string | null;
  last_error: string | null;
  connected_at: string;
  updated_at: string;
};

type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in?: number;
  refresh_token?: string;
  id_token?: string;
  scope?: string;
};

export type ChatGPTConnectionStatus = {
  configured: boolean;
  configurationIssue: string | null;
  connected: boolean;
  planUsageEnabled: boolean;
  requiresReconnect: boolean;
  email: string | null;
  displayName: string | null;
  connectedAt: string | null;
  accessTokenExpiresAt: string | null;
};

const discoveryCache = new Map<string, { value: Discovery; expiresAt: number }>();
const jwksCache = new Map<string, ReturnType<typeof createRemoteJWKSet>>();

function value(name: string) {
  return process.env[name]?.trim() || "";
}

function normalizeIssuer(valueToNormalize: string) {
  const url = new URL(valueToNormalize);
  if (url.pathname !== "/" || url.search || url.hash || url.username || url.password) throw new AuthError(503, "OPENAI_CHATGPT_ISSUER ต้องเป็น origin เท่านั้น");
  return url.origin;
}

function isLocalHttp(url: URL) {
  return url.protocol === "http:" && ["localhost", "127.0.0.1", "::1"].includes(url.hostname);
}

function validateHttpsUrl(raw: string, label: string, allowLocalHttp = false) {
  let url: URL;
  try { url = new URL(raw); } catch { throw new AuthError(503, `${label} ไม่ใช่ URL ที่ถูกต้อง`); }
  if (url.username || url.password || url.hash) throw new AuthError(503, `${label} ไม่ถูกต้อง`);
  if (url.protocol !== "https:" && !(allowLocalHttp && isLocalHttp(url))) throw new AuthError(503, `${label} ต้องใช้ HTTPS`);
  return url;
}

function allowCustomIssuer() {
  // Production ChatGPT-plan credentials must come from OpenAI's fixed issuer.
  // A deployment variable must not silently redirect OIDC/token validation to
  // an arbitrary issuer; local mock issuers exist solely in the Node test run.
  return process.env.NODE_ENV === "test";
}

function chatGPTResource() {
  const configured = value("OPENAI_CHATGPT_RESOURCE") || DEFAULT_RESOURCE;
  if (configured !== DEFAULT_RESOURCE) throw new AuthError(503, "OPENAI_CHATGPT_RESOURCE ต้องเป็น https://api.openai.com/v1 สำหรับ ChatGPT plan usage");
  return DEFAULT_RESOURCE;
}

function scopes() {
  const configured = value("OPENAI_CHATGPT_SCOPES");
  const result = [...new Set((configured ? configured.split(/[\s,]+/) : DEFAULT_SCOPES).map((item) => item.trim()).filter(Boolean))];
  if (process.env.NODE_ENV !== "test") {
    const approved = new Set(DEFAULT_SCOPES);
    if (configured && (result.length !== approved.size || result.some((scope) => !approved.has(scope)))) {
      throw new AuthError(503, "OPENAI_CHATGPT_SCOPES ต้องเป็นชุดสิทธิ์ ChatGPT ที่ Kanbo อนุมัติเท่านั้น");
    }
    return [...DEFAULT_SCOPES];
  }
  return result;
}

function configurationProblem(): string | null {
  if (!value("OPENAI_CHATGPT_CLIENT_ID")) return "ยังไม่ได้ตั้งค่า OPENAI_CHATGPT_CLIENT_ID";
  if (!value("OPENAI_CHATGPT_REDIRECT_URI")) return "ยังไม่ได้ตั้งค่า OPENAI_CHATGPT_REDIRECT_URI";
  if (!isServerSecretEncryptionConfigured()) return "ยังไม่ได้ตั้งค่า CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY";
  try {
    const issuer = normalizeIssuer(value("OPENAI_CHATGPT_ISSUER") || DEFAULT_ISSUER);
    if (issuer !== DEFAULT_ISSUER && !allowCustomIssuer()) return "Custom ChatGPT issuer ไม่ได้รับอนุญาตใน environment นี้";
    chatGPTResource();
    scopes();
    validateHttpsUrl(value("OPENAI_CHATGPT_REDIRECT_URI"), "OPENAI_CHATGPT_REDIRECT_URI", process.env.NODE_ENV !== "production");
  } catch (error) {
    return error instanceof Error ? error.message : "การตั้งค่า ChatGPT OAuth ไม่ถูกต้อง";
  }
  return null;
}

function requireConfig(): ChatGPTConfig {
  const problem = configurationProblem();
  if (problem) throw new AuthError(503, problem);
  const issuer = normalizeIssuer(value("OPENAI_CHATGPT_ISSUER") || DEFAULT_ISSUER);
  const redirectUri = validateHttpsUrl(value("OPENAI_CHATGPT_REDIRECT_URI"), "OPENAI_CHATGPT_REDIRECT_URI", process.env.NODE_ENV !== "production").toString();
  const configuredMethod = value("OPENAI_CHATGPT_TOKEN_AUTH_METHOD") || (value("OPENAI_CHATGPT_CLIENT_SECRET") ? "client_secret_post" : "none");
  if (!["none", "client_secret_post", "client_secret_basic"].includes(configuredMethod)) throw new AuthError(503, "OPENAI_CHATGPT_TOKEN_AUTH_METHOD ไม่ถูกต้อง");
  const clientSecret = value("OPENAI_CHATGPT_CLIENT_SECRET") || null;
  if (configuredMethod !== "none" && !clientSecret) throw new AuthError(503, "ยังไม่ได้ตั้งค่า OPENAI_CHATGPT_CLIENT_SECRET");
  return {
    issuer,
    clientId: value("OPENAI_CHATGPT_CLIENT_ID"),
    clientSecret,
    redirectUri,
    resource: chatGPTResource(),
    scopes: scopes(),
    tokenAuthMethod: configuredMethod as ChatGPTConfig["tokenAuthMethod"],
  };
}

export function chatGPTConfigurationStatus() {
  const issue = configurationProblem();
  return { configured: !issue, configurationIssue: issue };
}

function hash(valueToHash: string) {
  return createHash("sha256").update(valueToHash).digest("base64url");
}

function randomUrlValue(bytes = 32) {
  return randomBytes(bytes).toString("base64url");
}

function pkceChallenge(verifier: string) {
  return createHash("sha256").update(verifier).digest("base64url");
}

function safeReturnTo(valueToValidate: string | undefined) {
  if (!valueToValidate || !valueToValidate.startsWith("/") || valueToValidate.startsWith("//") || valueToValidate.includes("\u0000")) return "/";
  try {
    const parsed = new URL(valueToValidate, "https://kanbo.invalid");
    return parsed.origin === "https://kanbo.invalid" ? `${parsed.pathname}${parsed.search}${parsed.hash}` : "/";
  } catch {
    return "/";
  }
}

function safeScopes(valueToParse: string | undefined) {
  return [...new Set((valueToParse || "").split(/\s+/).map((item) => item.trim()).filter(Boolean))];
}

function endpointFor(config: Pick<ChatGPTConfig, "issuer">) {
  return `${config.issuer}/.well-known/openid-configuration`;
}

function sameOriginEndpoint(url: URL, issuer: string, label: string) {
  const issuerUrl = new URL(issuer);
  const allowLocal = allowCustomIssuer();
  if (url.origin !== issuerUrl.origin || (url.protocol !== "https:" && !(allowLocal && isLocalHttp(url)))) throw new AuthError(503, `${label} จาก OpenID discovery ไม่ได้รับอนุญาต`);
  return url.toString();
}

async function getDiscovery(config: Pick<ChatGPTConfig, "issuer">): Promise<Discovery> {
  const cached = discoveryCache.get(config.issuer);
  if (cached && cached.expiresAt > Date.now()) return cached.value;
  const response = await fetch(endpointFor(config), { redirect: "error", cache: "no-store", signal: AbortSignal.timeout(10_000) });
  if (!response.ok) throw new AuthError(503, "ไม่สามารถอ่าน OpenAI OpenID configuration ได้");
  let payload: Partial<Discovery>;
  try { payload = await response.json() as Partial<Discovery>; } catch { throw new AuthError(503, "OpenAI OpenID configuration ไม่ถูกต้อง"); }
  if (payload.issuer !== config.issuer || !payload.authorization_endpoint || !payload.token_endpoint || !payload.jwks_uri) throw new AuthError(503, "OpenAI OpenID configuration ไม่ครบถ้วน");
  const discovery: Discovery = {
    issuer: payload.issuer,
    authorization_endpoint: sameOriginEndpoint(new URL(payload.authorization_endpoint), config.issuer, "authorization endpoint"),
    token_endpoint: sameOriginEndpoint(new URL(payload.token_endpoint), config.issuer, "token endpoint"),
    jwks_uri: sameOriginEndpoint(new URL(payload.jwks_uri), config.issuer, "JWKS endpoint"),
    revocation_endpoint: payload.revocation_endpoint ? sameOriginEndpoint(new URL(payload.revocation_endpoint), config.issuer, "revocation endpoint") : undefined,
  };
  discoveryCache.set(config.issuer, { value: discovery, expiresAt: Date.now() + 5 * 60_000 });
  return discovery;
}

function tokenHeaders(config: ChatGPTConfig, form: URLSearchParams) {
  const headers: Record<string, string> = { "content-type": "application/x-www-form-urlencoded", accept: "application/json" };
  if (config.tokenAuthMethod === "client_secret_basic") {
    headers.authorization = `Basic ${Buffer.from(`${config.clientId}:${config.clientSecret || ""}`).toString("base64")}`;
  } else {
    form.set("client_id", config.clientId);
    if (config.tokenAuthMethod === "client_secret_post") form.set("client_secret", config.clientSecret || "");
  }
  return headers;
}

async function postToken(config: ChatGPTConfig, discovery: Discovery, form: URLSearchParams): Promise<TokenResponse> {
  const response = await fetch(discovery.token_endpoint, {
    method: "POST",
    headers: tokenHeaders(config, form),
    body: form.toString(),
    redirect: "error",
    cache: "no-store",
    signal: AbortSignal.timeout(15_000),
  });
  const raw = await response.text();
  let payload: Partial<TokenResponse> = {};
  try { payload = raw ? JSON.parse(raw) as Partial<TokenResponse> : {}; } catch { /* use generic error below */ }
  if (!response.ok || typeof payload.access_token !== "string" || !payload.access_token) throw new AuthError(401, "OpenAI ไม่สามารถออก credential สำหรับ ChatGPT ได้");
  return {
    access_token: payload.access_token,
    token_type: typeof payload.token_type === "string" ? payload.token_type : "Bearer",
    expires_in: typeof payload.expires_in === "number" && Number.isFinite(payload.expires_in) ? payload.expires_in : undefined,
    refresh_token: typeof payload.refresh_token === "string" ? payload.refresh_token : undefined,
    id_token: typeof payload.id_token === "string" ? payload.id_token : undefined,
    scope: typeof payload.scope === "string" ? payload.scope : undefined,
  };
}

function accessExpiry(expiresIn: number | undefined) {
  const seconds = Math.max(30, Math.min(Math.floor(expiresIn ?? 300), 24 * 60 * 60));
  return new Date(Date.now() + seconds * 1_000).toISOString();
}

function scopesFromConnection(row: ConnectionRow) {
  try {
    const parsed = JSON.parse(row.granted_scopes) as unknown;
    return Array.isArray(parsed) ? parsed.filter((scope): scope is string => typeof scope === "string") : [];
  } catch {
    return [];
  }
}

function planScopesGranted(scopeValues: string[]) {
  return scopeValues.includes("resource.invoke") && scopeValues.includes("chatgpt.tokens.use.direct");
}

function assertConnectionMatchesConfig(row: ConnectionRow, config: ChatGPTConfig) {
  if (row.issuer !== config.issuer || row.client_id !== config.clientId) throw new AuthError(409, "การตั้งค่า ChatGPT OAuth เปลี่ยนไป กรุณาเชื่อมต่อใหม่");
}

async function getConnectionRow(userId: string) {
  return one<ConnectionRow>("SELECT * FROM chatgpt_connections WHERE user_id=?", [userId]);
}

type ConnectionAuditIdentity = Pick<ConnectionRow, "issuer" | "subject" | "client_id">;

async function recordConnectionAudit(userId: string, eventType: "connected" | "reconnected" | "refreshed" | "refresh_failed" | "disconnected", identity: ConnectionAuditIdentity, details: Record<string, unknown> = {}) {
  // This table is intentionally lifecycle-only. Never place OAuth token
  // material, authorization codes, verifier values, or provider responses here.
  await run(
    "INSERT INTO chatgpt_connection_events (id,user_id,event_type,issuer,subject,client_id,details,created_at) VALUES (?,?,?,?,?,?,?,?)",
    [id("cge"), userId, eventType, identity.issuer, identity.subject, identity.client_id, JSON.stringify(details), now()],
  );
}

async function safelyRecordConnectionAudit(...args: Parameters<typeof recordConnectionAudit>) {
  // Credential issuance, refresh, and especially local disconnect must remain
  // available if an observability write fails. Keep auditing best-effort rather
  // than turning an audit-storage outage into a token-retention failure.
  await recordConnectionAudit(...args).catch(() => console.error("Unable to record ChatGPT connection lifecycle event"));
}

export async function getChatGPTConnectionStatus(userId: string): Promise<ChatGPTConnectionStatus> {
  const configStatus = chatGPTConfigurationStatus();
  const row = await getConnectionRow(userId);
  const scopesForConnection = row ? scopesFromConnection(row) : [];
  const expired = !row?.access_token_expires_at || Date.parse(row.access_token_expires_at) <= Date.now() + REFRESH_SKEW_MS;
  let credentialReadable = true;
  if (row && configStatus.configured) {
    try { decryptServerSecret(row.access_token_ciphertext); } catch { credentialReadable = false; }
  }
  return {
    configured: configStatus.configured,
    configurationIssue: configStatus.configurationIssue,
    connected: Boolean(row),
    planUsageEnabled: Boolean(row) && planScopesGranted(scopesForConnection),
    requiresReconnect: Boolean(row?.last_error) || (Boolean(row) && expired && !row?.refresh_token_ciphertext) || (Boolean(row) && !credentialReadable),
    email: row?.email ?? null,
    displayName: row?.display_name ?? null,
    connectedAt: row?.connected_at ?? null,
    accessTokenExpiresAt: row?.access_token_expires_at ?? null,
  };
}

export async function startChatGPTConnect(userId: string, requestedReturnTo?: string) {
  const config = requireConfig();
  const discovery = await getDiscovery(config);
  const state = randomUrlValue();
  const verifier = randomUrlValue(64);
  const nonce = randomUrlValue();
  const timestamp = now();
  const expiresAt = new Date(Date.now() + TRANSACTION_LIFETIME_MS).toISOString();
  await run("DELETE FROM chatgpt_oauth_transactions WHERE expires_at<=? OR consumed_at IS NOT NULL", [timestamp]);
  await run(
    `INSERT INTO chatgpt_oauth_transactions (state_hash,user_id,pkce_verifier_ciphertext,nonce,return_to,issuer,client_id,redirect_uri,created_at,expires_at,consumed_at)
     VALUES (?,?,?,?,?,?,?,?,?,?,NULL)`,
    [hash(state), userId, encryptServerSecret(verifier), nonce, safeReturnTo(requestedReturnTo), config.issuer, config.clientId, config.redirectUri, timestamp, expiresAt],
  );
  const authorization = new URL(discovery.authorization_endpoint);
  authorization.searchParams.set("client_id", config.clientId);
  authorization.searchParams.set("response_type", "code");
  authorization.searchParams.set("redirect_uri", config.redirectUri);
  authorization.searchParams.set("scope", config.scopes.join(" "));
  authorization.searchParams.set("resource", config.resource);
  authorization.searchParams.set("state", state);
  authorization.searchParams.set("nonce", nonce);
  authorization.searchParams.set("code_challenge_method", "S256");
  authorization.searchParams.set("code_challenge", pkceChallenge(verifier));
  return { authorizationUrl: authorization.toString(), expiresAt };
}

async function claimTransaction(userId: string, state: string) {
  const timestamp = now();
  const transaction = await one<OAuthTransactionRow>(
    `UPDATE chatgpt_oauth_transactions SET consumed_at=?
     WHERE state_hash=? AND user_id=? AND consumed_at IS NULL AND expires_at>?
     RETURNING state_hash,user_id,pkce_verifier_ciphertext,nonce,return_to,issuer,client_id,redirect_uri,expires_at`,
    [timestamp, hash(state), userId, timestamp],
  );
  if (!transaction) throw new AuthError(400, "คำขอเชื่อมต่อ ChatGPT หมดอายุหรือถูกใช้แล้ว");
  return transaction;
}

function stringClaim(claims: JWTPayload, key: "sub" | "email" | "name") {
  const value = claims[key];
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

async function verifyIdentityToken(idToken: string, transaction: OAuthTransactionRow, discovery: Discovery) {
  let jwks = jwksCache.get(discovery.jwks_uri);
  if (!jwks) {
    jwks = createRemoteJWKSet(new URL(discovery.jwks_uri));
    jwksCache.set(discovery.jwks_uri, jwks);
  }
  try {
    const result = await jwtVerify(idToken, jwks, {
      issuer: transaction.issuer,
      audience: transaction.client_id,
    });
    if (result.payload.nonce !== transaction.nonce) throw new AuthError(401, "OpenAI identity token nonce ไม่ตรงกัน");
    const subject = stringClaim(result.payload, "sub");
    if (!subject) throw new AuthError(401, "OpenAI identity token ไม่มี subject");
    return { subject, email: stringClaim(result.payload, "email"), displayName: stringClaim(result.payload, "name") };
  } catch (error) {
    if (error instanceof AuthError) throw error;
    throw new AuthError(401, "ไม่สามารถยืนยัน OpenAI identity token ได้");
  }
}

export async function completeChatGPTConnect(userId: string, input: { state?: string | null; code?: string | null; error?: string | null }) {
  if (!input.state || input.state.length > 512) throw new AuthError(400, "OAuth state ไม่ถูกต้อง");
  const transaction = await claimTransaction(userId, input.state);
  if (input.error) throw new AuthError(403, "ผู้ใช้ไม่ได้อนุญาตการเชื่อมต่อ ChatGPT");
  if (!input.code || input.code.length > 8_000) throw new AuthError(400, "OpenAI ไม่ได้ส่ง authorization code กลับมา");
  const config = requireConfig();
  if (config.issuer !== transaction.issuer || config.clientId !== transaction.client_id || config.redirectUri !== transaction.redirect_uri) {
    throw new AuthError(409, "การตั้งค่า ChatGPT OAuth เปลี่ยนระหว่างการเชื่อมต่อ กรุณาเริ่มใหม่");
  }
  const discovery = await getDiscovery(config);
  const form = new URLSearchParams({
    grant_type: "authorization_code",
    code: input.code,
    redirect_uri: transaction.redirect_uri,
    code_verifier: decryptServerSecret(transaction.pkce_verifier_ciphertext),
    resource: config.resource,
  });
  const token = await postToken(config, discovery, form);
  if (!token.id_token) throw new AuthError(401, "OpenAI ไม่ได้ส่ง identity token กลับมา");
  const identity = await verifyIdentityToken(token.id_token, transaction, discovery);
  const existingForIdentity = await one<{ user_id: string }>("SELECT user_id FROM chatgpt_connections WHERE issuer=? AND subject=?", [transaction.issuer, identity.subject]);
  if (existingForIdentity && existingForIdentity.user_id !== userId) throw new AuthError(409, "บัญชี ChatGPT นี้เชื่อมต่อกับผู้ใช้ Kanbo คนอื่นแล้ว");
  const current = await getConnectionRow(userId);
  const inheritedRefresh = current && current.issuer === transaction.issuer && current.subject === identity.subject && current.refresh_token_ciphertext
    ? decryptServerSecret(current.refresh_token_ciphertext)
    : null;
  const refreshToken = token.refresh_token || inheritedRefresh;
  if (!refreshToken) throw new AuthError(422, "OpenAI ไม่ได้ให้ renewable session กรุณาอนุญาต offline access แล้วลองใหม่");
  const grantedScopes = safeScopes(token.scope || config.scopes.join(" "));
  const timestamp = now();
  await run(
    `INSERT INTO chatgpt_connections (
       user_id,issuer,subject,email,display_name,client_id,granted_scopes,access_token_ciphertext,refresh_token_ciphertext,id_token_ciphertext,
       access_token_expires_at,refresh_lock_token,refresh_lock_expires_at,last_error,connected_at,updated_at
     ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
     ON CONFLICT(user_id) DO UPDATE SET
       issuer=excluded.issuer,subject=excluded.subject,email=excluded.email,display_name=excluded.display_name,client_id=excluded.client_id,
       granted_scopes=excluded.granted_scopes,access_token_ciphertext=excluded.access_token_ciphertext,refresh_token_ciphertext=excluded.refresh_token_ciphertext,
       id_token_ciphertext=excluded.id_token_ciphertext,access_token_expires_at=excluded.access_token_expires_at,refresh_lock_token=NULL,
       refresh_lock_expires_at=NULL,last_error=NULL,connected_at=excluded.connected_at,updated_at=excluded.updated_at`,
    [
      userId, transaction.issuer, identity.subject, identity.email, identity.displayName, transaction.client_id, JSON.stringify(grantedScopes),
      encryptServerSecret(token.access_token), encryptServerSecret(refreshToken), encryptServerSecret(token.id_token), accessExpiry(token.expires_in),
      null, null, null, timestamp, timestamp,
    ],
  );
  await safelyRecordConnectionAudit(userId, current ? "reconnected" : "connected", {
    issuer: transaction.issuer,
    subject: identity.subject,
    client_id: transaction.client_id,
  }, {
    grantedScopes,
    renewableSession: true,
  });
  return { returnTo: transaction.return_to, status: await getChatGPTConnectionStatus(userId) };
}

function accessIsUsable(row: ConnectionRow) {
  return Boolean(row.access_token_expires_at) && Date.parse(row.access_token_expires_at!) > Date.now() + REFRESH_SKEW_MS;
}

async function waitForOtherRefresh(userId: string) {
  for (let attempt = 0; attempt < 10; attempt++) {
    await new Promise((resolve) => setTimeout(resolve, 200 + attempt * 75));
    const row = await getConnectionRow(userId);
    if (!row) throw new AuthError(401, "ยังไม่ได้เชื่อมต่อ ChatGPT");
    if (accessIsUsable(row)) return decryptServerSecret(row.access_token_ciphertext);
  }
  throw new AuthError(409, "กำลังต่ออายุ ChatGPT credential กรุณาลองใหม่อีกครั้ง");
}

async function refreshAccessToken(userId: string, original: ConnectionRow, config: ChatGPTConfig) {
  const timestamp = now();
  const refreshLock = randomUrlValue(18);
  const refreshLease = new Date(Date.now() + REFRESH_LEASE_MS).toISOString();
  const claimed = await one<ConnectionRow>(
    `UPDATE chatgpt_connections SET refresh_lock_token=?,refresh_lock_expires_at=?
     WHERE user_id=? AND (refresh_lock_expires_at IS NULL OR refresh_lock_expires_at<=?)
     RETURNING *`,
    [refreshLock, refreshLease, userId, timestamp],
  );
  if (!claimed) return waitForOtherRefresh(userId);
  try {
    assertConnectionMatchesConfig(claimed, config);
    if (accessIsUsable(claimed)) return decryptServerSecret(claimed.access_token_ciphertext);
    if (!claimed.refresh_token_ciphertext) throw new AuthError(401, "การเชื่อมต่อ ChatGPT หมดอายุ กรุณาเชื่อมต่อใหม่");
    const discovery = await getDiscovery(config);
    const form = new URLSearchParams({
      grant_type: "refresh_token",
      refresh_token: decryptServerSecret(claimed.refresh_token_ciphertext),
      resource: config.resource,
    });
    const token = await postToken(config, discovery, form);
    const scopesForToken = safeScopes(token.scope || scopesFromConnection(claimed).join(" "));
    const refreshed = await one<{ user_id: string }>(
      `UPDATE chatgpt_connections
       SET access_token_ciphertext=?,refresh_token_ciphertext=?,id_token_ciphertext=COALESCE(?,id_token_ciphertext),granted_scopes=?,
           access_token_expires_at=?,refresh_lock_token=NULL,refresh_lock_expires_at=NULL,last_error=NULL,updated_at=?
       WHERE user_id=? AND refresh_lock_token=?
       RETURNING user_id`,
      [
        encryptServerSecret(token.access_token), encryptServerSecret(token.refresh_token || decryptServerSecret(claimed.refresh_token_ciphertext)),
        token.id_token ? encryptServerSecret(token.id_token) : null, JSON.stringify(scopesForToken), accessExpiry(token.expires_in), now(), userId, refreshLock,
      ],
    );
    if (!refreshed) throw new AuthError(409, "ChatGPT credential ถูกแทนที่ระหว่างต่ออายุ");
    await safelyRecordConnectionAudit(userId, "refreshed", claimed, { renewableSession: true });
    return token.access_token;
  } catch (error) {
    const message = error instanceof AuthError && error.status === 401 ? "ต้องเชื่อมต่อ ChatGPT ใหม่" : "ต่ออายุ ChatGPT credential ไม่สำเร็จ";
    await safelyRecordConnectionAudit(userId, "refresh_failed", claimed, { code: error instanceof AuthError ? error.status : null });
    await run(
      "UPDATE chatgpt_connections SET refresh_lock_token=NULL,refresh_lock_expires_at=NULL,last_error=?,updated_at=? WHERE user_id=? AND refresh_lock_token=?",
      [message, now(), userId, refreshLock],
    ).catch(() => {});
    throw error;
  }
}

export async function assertChatGPTPlanConnectionReady(userId: string, expectedSubject?: string | null) {
  const config = requireConfig();
  const connection = await getConnectionRow(userId);
  if (!connection) throw new AuthError(401, "กรุณาเชื่อมต่อ ChatGPT ของคุณก่อนใช้งาน agent นี้");
  assertConnectionMatchesConfig(connection, config);
  if (expectedSubject && connection.subject !== expectedSubject) throw new AuthError(409, "บัญชี ChatGPT ที่เริ่ม agent job นี้ถูกเปลี่ยนแล้ว กรุณาเริ่มงานใหม่");
  if (!planScopesGranted(scopesFromConnection(connection))) throw new AuthError(403, "บัญชี ChatGPT นี้ยังไม่ได้อนุญาต ChatGPT plan usage");
  return connection;
}

/** Returns a fresh user-authorized ChatGPT-plan token without exposing it to browser clients. */
export async function getChatGPTPlanAccessToken(userId: string, expectedSubject?: string | null) {
  const connection = await assertChatGPTPlanConnectionReady(userId, expectedSubject);
  if (accessIsUsable(connection)) return decryptServerSecret(connection.access_token_ciphertext);
  return refreshAccessToken(userId, connection, requireConfig());
}

export async function disconnectChatGPT(userId: string) {
  const connection = await getConnectionRow(userId);
  if (!connection) return { disconnected: false };
  try {
    const config = requireConfig();
    if (connection.issuer === config.issuer && connection.client_id === config.clientId && connection.refresh_token_ciphertext) {
      const discovery = await getDiscovery(config);
      if (discovery.revocation_endpoint) {
        const form = new URLSearchParams({ token: decryptServerSecret(connection.refresh_token_ciphertext), token_type_hint: "refresh_token" });
        await fetch(discovery.revocation_endpoint, {
          method: "POST",
          headers: tokenHeaders(config, form),
          body: form.toString(),
          redirect: "error",
          cache: "no-store",
          signal: AbortSignal.timeout(10_000),
        }).catch(() => undefined);
      }
    }
  } finally {
    // Local revocation must not depend on remote availability. The user can
    // always stop Kanbo from using their token immediately. Record the event
    // first because the connection row (and its foreign-key identity) is next.
    await safelyRecordConnectionAudit(userId, "disconnected", connection);
    await run("DELETE FROM chatgpt_connections WHERE user_id=?", [userId]);
  }
  return { disconnected: true };
}

export function chatGPTReturnPath(valueToValidate: string | undefined) {
  return safeReturnTo(valueToValidate);
}

// Deliberately exported for deterministic unit tests of the OAuth request
// contract; it contains no credentials or mutable global state.
export function chatGPTPlanScopes() {
  return scopes();
}
