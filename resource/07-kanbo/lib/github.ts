import { createHash, randomBytes, timingSafeEqual } from "node:crypto";
import { SignJWT, importPKCS8 } from "jose";
import { z } from "zod";
import { AuthError, requireProject, tokenHash } from "./auth";
import { assertChatGPTPlanConnectionReady, getChatGPTPlanAccessToken } from "./chatgpt";
import { id, many, now, one, run } from "./db";
import { getTaskAccess, getTaskDetail, logActivity } from "./tasks";

/**
 * Phase 2 deliberately keeps GitHub App and Codex execution separate from the
 * browser-facing application. This module owns only server-side GitHub App
 * authentication, durable job state, and the authenticated runner protocol.
 * It never stores an installation access token or returns one to a browser.
 */

const INSTALL_TRANSACTION_LIFETIME_MS = 10 * 60_000;
const APP_JWT_SKEW_SECONDS = 60;
const APP_JWT_LIFETIME_SECONDS = 9 * 60; // GitHub's maximum is 10 minutes.
const MAX_GITHUB_PAGE_COUNT = 10;

const githubIdSchema = z.string().trim().regex(/^\d{1,20}$/);
const safeRunnerIdSchema = z.string().trim().regex(/^[A-Za-z0-9._-]{1,100}$/);
const safeBranchSchema = z.string().trim().min(1).max(200).regex(/^[A-Za-z0-9._/-]+$/);

// Test policy is data, not a shell script. Keep the persisted/UI form as a
// familiar one-line command while parsing it into argv before execution. This
// excludes redirects, expansions, pipes, substitutions, environment prefixes,
// and arbitrary executable names rather than merely attempting to blacklist
// individual shell metacharacters at runtime.
const testCommandToken = /^[A-Za-z0-9_@%+=:,./-]+$/;
const packageScriptName = /^(test|lint|typecheck|check)(?::[A-Za-z0-9_-]+)*$/;
const directTestExecutables = new Set(["pytest", "rspec", "phpunit"]);

export function parseApprovedTestCommand(value: string): string[] | null {
  if (typeof value !== "string" || value.length === 0 || value.length > 500 || /[\u0000\r\n]/.test(value)) return null;
  const argv = value.split(" ");
  if (!argv.length || argv.some((part) => !part || !testCommandToken.test(part) || part.includes(".."))) return null;
  const [executable, ...args] = argv;
  if (directTestExecutables.has(executable)) return argv;
  if (["npm", "pnpm", "yarn", "bun"].includes(executable)) {
    return args[0] === "test" || (args[0] === "run" && Boolean(args[1] && packageScriptName.test(args[1]))) ? argv : null;
  }
  if (executable === "node") return args.includes("--test") && !args.some((arg) => ["-e", "--eval", "-p", "--print", "-r", "--require", "--import"].includes(arg)) ? argv : null;
  if (["python", "python3"].includes(executable)) return args[0] === "-m" && ["pytest", "unittest"].includes(args[1] || "") ? argv : null;
  if (executable === "go") return args[0] === "test" ? argv : null;
  if (executable === "cargo") return args[0] === "test" ? argv : null;
  if (["mvn", "./mvnw"].includes(executable)) return args.includes("test") ? argv : null;
  if (["gradle", "./gradlew"].includes(executable)) return args.some((arg) => arg === "test" || arg.startsWith("test")) ? argv : null;
  if (executable === "bundle") return args[0] === "exec" && args[1] === "rspec" ? argv : null;
  if (executable === "dotnet") return args[0] === "test" ? argv : null;
  if (executable === "swift") return args[0] === "test" ? argv : null;
  if (executable === "make") return args[0] === "test" ? argv : null;
  return null;
}

const approvedTestCommandSchema = z.string().trim().min(1).max(500)
  .refine((value) => Boolean(parseApprovedTestCommand(value)), "คำสั่งทดสอบต้องเป็น argv ของ test runner ที่ Kanbo อนุญาต โดยไม่มี shell syntax");

const repositoryPolicyInputSchema = z.object({
  testCommands: z.array(approvedTestCommandSchema).max(6).optional(),
  requireTests: z.boolean().optional(),
  maxRuntimeMinutes: z.number().int().min(1).max(30).optional(),
  maxTokenBudget: z.number().int().min(1_000).max(200_000).optional(),
  maxPatchFiles: z.number().int().min(1).max(200).optional(),
  maxPatchBytes: z.number().int().min(1_024).max(2_000_000).optional(),
}).strip();

export type GitHubRepositoryPolicy = {
  testCommands: string[];
  requireTests: boolean;
  maxRuntimeMinutes: number;
  maxTokenBudget: number;
  maxPatchFiles: number;
  maxPatchBytes: number;
};

const DEFAULT_REPOSITORY_POLICY: GitHubRepositoryPolicy = {
  testCommands: [],
  requireTests: false,
  maxRuntimeMinutes: 15,
  maxTokenBudget: 40_000,
  maxPatchFiles: 60,
  maxPatchBytes: 500_000,
};

export type GitHubInstallationDto = {
  id: string;
  accountLogin: string;
  accountType: string | null;
  repositorySelection: string | null;
  status: "active" | "disconnected";
  createdAt: string;
  updatedAt: string;
};

export type GitHubRepositoryDto = {
  id: string;
  installationId: string;
  githubRepositoryId: string;
  owner: string;
  name: string;
  fullName: string;
  htmlUrl: string;
  defaultBranch: string;
  isPrivate: boolean;
  enabled: boolean;
  policy: GitHubRepositoryPolicy;
  createdAt: string;
  updatedAt: string;
};

export type GitHubCodeStatus = {
  configured: boolean;
  configurationIssue: string | null;
  runnerConfigured: boolean;
  autonomyEnabled: boolean;
  killSwitch: boolean;
  installations: GitHubInstallationDto[];
  repositories: GitHubRepositoryDto[];
};

export type GitHubCodeJobDto = {
  id: string;
  projectId: string | null;
  taskId: string | null;
  repositoryId: string;
  repositoryFullName: string;
  prompt: string;
  pullRequestTitle: string;
  baseBranch: string;
  headBranch: string;
  status: string;
  attemptCount: number;
  maxAttempts: number;
  progress: number;
  progressMessage: string | null;
  cancellationRequestedAt: string | null;
  policy: GitHubRepositoryPolicy;
  result: GitHubCodeJobResult | null;
  error: string | null;
  usage: { inputTokens: number | null; outputTokens: number | null; totalTokens: number | null };
  createdBy: string | null;
  creatorName: string | null;
  createdAt: string;
  startedAt: string | null;
  completedAt: string | null;
};

export type GitHubCodeJobEvent = {
  id: string;
  eventType: string;
  message: string;
  details: Record<string, unknown>;
  createdAt: string;
};

export type GitHubCodeJobResult = {
  summary: string;
  assistantSummary: string | null;
  branch: string | null;
  commitSha: string | null;
  pullRequest: { number: number; url: string } | null;
  changedFiles: number;
  patchBytes: number;
  tests: { command: string; exitCode: number | null; output: string }[];
  codexThreadId: string | null;
};

export type StartGitHubCodeJobInput = {
  repositoryId: string;
  projectId?: string | null;
  taskId?: string | null;
  prompt: string;
  pullRequestTitle?: string | null;
};

export const startGitHubCodeJobSchema = z.object({
  repositoryId: z.string().trim().min(1).max(200),
  projectId: z.string().trim().min(1).max(200).nullable().optional(),
  taskId: z.string().trim().min(1).max(200).nullable().optional(),
  prompt: z.string().trim().min(3).max(12_000),
  pullRequestTitle: z.string().trim().min(3).max(250).nullable().optional(),
}).strip();

export const selectGitHubRepositorySchema = z.object({
  installationId: z.string().trim().min(1).max(200),
  githubRepositoryId: githubIdSchema,
  policy: repositoryPolicyInputSchema.optional(),
}).strip();

export const updateGitHubRepositorySchema = z.object({
  enabled: z.boolean().optional(),
  policy: repositoryPolicyInputSchema.optional(),
}).strip();

export const codeRunnerHeartbeatSchema = z.object({
  leaseToken: z.string().trim().min(32).max(300),
  progress: z.number().int().min(0).max(100),
  message: z.string().trim().min(1).max(500),
}).strip();

export const codeRunnerEventSchema = z.object({
  leaseToken: z.string().trim().min(32).max(300),
  eventType: z.enum([
    "clone_started",
    "clone_completed",
    "codex_started",
    "codex_completed",
    "test_started",
    "test_completed",
    "branch_prepared",
    "branch_pushed",
    "pull_request_opened",
    "cancelled",
    "runner_warning",
  ]),
  message: z.string().trim().min(1).max(1_200),
  details: z.record(z.string(), z.unknown()).optional(),
}).strip();

const codeJobResultSchema = z.object({
  summary: z.string().trim().min(1).max(2_000),
  assistantSummary: z.string().trim().max(8_000).nullable().optional(),
  branch: z.string().trim().max(200).nullable().optional(),
  commitSha: z.string().trim().regex(/^[0-9a-f]{7,64}$/i).nullable().optional(),
  pullRequest: z.object({
    number: z.number().int().positive(),
    url: z.string().url().max(2_000),
  }).nullable().optional(),
  changedFiles: z.number().int().min(0).max(10_000),
  patchBytes: z.number().int().min(0).max(10_000_000),
  tests: z.array(z.object({
    command: z.string().trim().min(1).max(500),
    exitCode: z.number().int().min(-1).max(255).nullable(),
    output: z.string().max(16_000),
  }).strip()).max(6),
  codexThreadId: z.string().trim().max(500).nullable().optional(),
}).strip();

export const codeRunnerCompletionSchema = z.object({
  leaseToken: z.string().trim().min(32).max(300),
  status: z.enum(["completed", "failed", "cancelled"]),
  error: z.string().trim().max(1_200).nullable().optional(),
  result: codeJobResultSchema.nullable().optional(),
  usage: z.object({
    inputTokens: z.number().int().min(0).max(10_000_000).nullable().optional(),
    outputTokens: z.number().int().min(0).max(10_000_000).nullable().optional(),
    totalTokens: z.number().int().min(0).max(10_000_000).nullable().optional(),
  }).strip().optional(),
}).strip();

type GitHubAppConfig = {
  appId: string;
  privateKey: string;
  apiUrl: string;
  installUrl: string;
};

type InstallationRow = {
  id: string;
  workspace_id: string;
  github_installation_id: string;
  account_login: string;
  account_type: string | null;
  repository_selection: string | null;
  permissions: string;
  status: "active" | "disconnected";
  installed_by: string | null;
  created_at: string;
  updated_at: string;
};

type RepositoryRow = {
  id: string;
  workspace_id: string;
  installation_id: string;
  github_repository_id: string;
  owner_login: string;
  name: string;
  full_name: string;
  html_url: string;
  clone_url: string;
  default_branch: string;
  is_private: number;
  enabled: number;
  policy: string;
  selected_by: string | null;
  created_at: string;
  updated_at: string;
};

type CodeJobRow = {
  id: string;
  workspace_id: string;
  project_id: string | null;
  task_id: string | null;
  repository_id: string;
  requested_by: string | null;
  chatgpt_subject: string;
  prompt: string;
  pull_request_title: string;
  base_branch: string;
  head_branch: string;
  context_snapshot: string;
  policy_snapshot: string;
  status: string;
  attempt_count: number;
  max_attempts: number;
  reserved_tokens: number;
  runner_id: string | null;
  runner_lease_hash: string | null;
  runner_lease_expires_at: string | null;
  cancellation_requested_at: string | null;
  progress: number;
  progress_message: string | null;
  result: string | null;
  error: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  repository_full_name?: string;
  repository_clone_url?: string;
  repository_default_branch?: string;
  repository_owner_login?: string;
  repository_name?: string;
  repository_github_id?: string;
  installation_github_id?: string;
  repository_enabled?: number;
  installation_status?: string;
  creator_name?: string | null;
};

type GitHubInstallationPayload = {
  id: number | string;
  account?: { login?: string; type?: string };
  repository_selection?: string;
  permissions?: Record<string, string>;
  suspended_at?: string | null;
};

type GitHubRepositoryPayload = {
  id: number | string;
  name?: string;
  full_name?: string;
  private?: boolean;
  html_url?: string;
  clone_url?: string;
  default_branch?: string;
  owner?: { login?: string };
};

type GitHubInstallationToken = { token: string; expires_at: string };

let appJwtCache: { key: string; token: string; expiresAt: number } | null = null;

function env(name: string) {
  return process.env[name]?.trim() || "";
}

function truncate(value: string, maximum: number) {
  return value.length > maximum ? `${value.slice(0, maximum)}…` : value;
}

function validation(message: string) {
  return new AuthError(422, message);
}

function safeReturnTo(value: string | undefined) {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.includes("\u0000")) return "/";
  try {
    const parsed = new URL(value, "https://kanbo.invalid");
    return parsed.origin === "https://kanbo.invalid" ? `${parsed.pathname}${parsed.search}${parsed.hash}` : "/";
  } catch {
    return "/";
  }
}

function normalizePrivateKey() {
  const direct = env("GITHUB_APP_PRIVATE_KEY");
  const encoded = env("GITHUB_APP_PRIVATE_KEY_BASE64");
  const raw = encoded ? Buffer.from(encoded, "base64").toString("utf8") : direct;
  return raw.replace(/\\n/g, "\n").trim();
}

function normalizedApiUrl(raw: string) {
  let parsed: URL;
  try { parsed = new URL(raw || "https://api.github.com"); } catch { throw new AuthError(503, "GITHUB_API_URL ไม่ใช่ URL ที่ถูกต้อง"); }
  if (parsed.protocol !== "https:" || (parsed.port && parsed.port !== "443") || parsed.username || parsed.password || parsed.search || parsed.hash) throw new AuthError(503, "GITHUB_API_URL ต้องเป็น HTTPS port 443 ที่ไม่มี credential หรือ query");
  return parsed.toString().replace(/\/$/, "");
}

function normalizedInstallUrl(raw: string, slug: string) {
  const candidate = raw || (slug ? `https://github.com/apps/${encodeURIComponent(slug)}/installations/new` : "");
  let parsed: URL;
  try { parsed = new URL(candidate); } catch { throw new AuthError(503, "GITHUB_APP_INSTALL_URL ไม่ใช่ URL ที่ถูกต้อง"); }
  if (parsed.protocol !== "https:" || parsed.username || parsed.password || parsed.hash) throw new AuthError(503, "GITHUB_APP_INSTALL_URL ต้องเป็น HTTPS URL ที่ไม่มี credential หรือ fragment");
  return parsed.toString();
}

function githubConfigurationProblem(): string | null {
  const appId = env("GITHUB_APP_ID");
  if (!githubIdSchema.safeParse(appId).success) return "ยังไม่ได้ตั้งค่า GITHUB_APP_ID ที่ถูกต้อง";
  const privateKey = normalizePrivateKey();
  if (!privateKey) return "ยังไม่ได้ตั้งค่า GITHUB_APP_PRIVATE_KEY หรือ GITHUB_APP_PRIVATE_KEY_BASE64";
  if (!privateKey.includes("BEGIN") || !privateKey.includes("PRIVATE KEY")) return "GITHUB_APP_PRIVATE_KEY ไม่ใช่ PEM private key";
  try {
    normalizedApiUrl(env("GITHUB_API_URL"));
    normalizedInstallUrl(env("GITHUB_APP_INSTALL_URL"), env("GITHUB_APP_SLUG"));
  } catch (error) {
    return error instanceof Error ? error.message : "การตั้งค่า GitHub App ไม่ถูกต้อง";
  }
  return null;
}

function requireGitHubAppConfig(): GitHubAppConfig {
  const issue = githubConfigurationProblem();
  if (issue) throw new AuthError(503, issue);
  return {
    appId: env("GITHUB_APP_ID"),
    privateKey: normalizePrivateKey(),
    apiUrl: normalizedApiUrl(env("GITHUB_API_URL")),
    installUrl: normalizedInstallUrl(env("GITHUB_APP_INSTALL_URL"), env("GITHUB_APP_SLUG")),
  };
}

function boundedEnvInteger(name: string, fallback: number, minimum: number, maximum: number) {
  const parsed = Number(process.env[name]);
  return Number.isFinite(parsed) ? Math.max(minimum, Math.min(maximum, Math.floor(parsed))) : fallback;
}

const runnerTokenPattern = /^[A-Za-z0-9._~+/=-]{32,512}$/;

function codeRunnerConfigured() {
  return runnerTokenPattern.test(env("CODEX_RUNNER_TOKEN"));
}

function autonomyEnabled() {
  return process.env.CODEX_AUTONOMY_ENABLED === "true" && process.env.CODEX_KILL_SWITCH !== "true";
}

function killSwitchEnabled() {
  return process.env.CODEX_KILL_SWITCH === "true";
}

function runnerLeaseExpiry() {
  return new Date(Date.now() + boundedEnvInteger("CODEX_RUNNER_LEASE_SECONDS", 20 * 60, 60, 60 * 60) * 1_000).toISOString();
}

function configuredMaxCodeAttempts() {
  // Do not automatically rerun a code-change job after a worker lease loss.
  // A human can start a new job after inspecting its audit record.
  return boundedEnvInteger("CODEX_JOB_MAX_ATTEMPTS", 1, 1, 1);
}

function dailyWorkspaceTokenBudget() {
  return boundedEnvInteger("CODEX_WORKSPACE_TOKENS_PER_DAY", 250_000, 1_000, 5_000_000);
}

function dayStartIso() {
  const date = new Date();
  return new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate())).toISOString();
}

function normalizePolicy(raw: unknown): GitHubRepositoryPolicy {
  const parsed = repositoryPolicyInputSchema.safeParse(raw ?? {});
  if (!parsed.success) throw validation("นโยบาย repository ไม่ถูกต้อง");
  const commands = [...new Set((parsed.data.testCommands ?? DEFAULT_REPOSITORY_POLICY.testCommands).map((command) => command.trim()).filter(Boolean))];
  const policy: GitHubRepositoryPolicy = {
    testCommands: commands,
    requireTests: parsed.data.requireTests ?? DEFAULT_REPOSITORY_POLICY.requireTests,
    maxRuntimeMinutes: parsed.data.maxRuntimeMinutes ?? DEFAULT_REPOSITORY_POLICY.maxRuntimeMinutes,
    maxTokenBudget: parsed.data.maxTokenBudget ?? DEFAULT_REPOSITORY_POLICY.maxTokenBudget,
    maxPatchFiles: parsed.data.maxPatchFiles ?? DEFAULT_REPOSITORY_POLICY.maxPatchFiles,
    maxPatchBytes: parsed.data.maxPatchBytes ?? DEFAULT_REPOSITORY_POLICY.maxPatchBytes,
  };
  if (policy.requireTests && !policy.testCommands.length) throw validation("หากบังคับให้ทดสอบ ต้องระบุคำสั่งทดสอบอย่างน้อยหนึ่งคำสั่ง");
  return policy;
}

function policyForDisplay(raw: unknown): GitHubRepositoryPolicy {
  try {
    return normalizePolicy(raw);
  } catch {
    // Never reinterpret a corrupt/historical shell-like policy as executable.
    // Dispatch re-validates the raw snapshot and fails it before credentials;
    // this safe placeholder only keeps status/audit views observable so an
    // administrator can repair or disable the affected repository.
    return { ...DEFAULT_REPOSITORY_POLICY, testCommands: [], requireTests: true };
  }
}

function safeJson<T>(value: string | null | undefined, fallback: T): T {
  if (!value) return fallback;
  try { return JSON.parse(value) as T; } catch { return fallback; }
}

function completeUsageIsEnforceable(usage: { inputTokens?: number | null; outputTokens?: number | null; totalTokens?: number | null }) {
  const input = usage.inputTokens;
  const output = usage.outputTokens;
  const total = usage.totalTokens;
  return typeof input === "number" && Number.isSafeInteger(input) && input >= 0
    && typeof output === "number" && Number.isSafeInteger(output) && output >= 0
    && typeof total === "number" && Number.isSafeInteger(total) && total >= input + output;
}

function isSafeBranch(value: string) {
  if (!safeBranchSchema.safeParse(value).success) return false;
  return !value.startsWith("-") && !value.startsWith("/") && !value.endsWith("/") && !value.endsWith(".") && !value.includes("..") && !value.includes("//") && !value.includes("@{");
}

function requireSafeBranch(value: string, label: string) {
  if (!isSafeBranch(value)) throw new AuthError(422, `${label} ของ repository ไม่ปลอดภัยสำหรับ Git worktree`);
  return value;
}

function rowToInstallation(row: InstallationRow): GitHubInstallationDto {
  return {
    id: row.id,
    accountLogin: row.account_login,
    accountType: row.account_type,
    repositorySelection: row.repository_selection,
    status: row.status,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

function rowToRepository(row: RepositoryRow): GitHubRepositoryDto {
  return {
    id: row.id,
    installationId: row.installation_id,
    githubRepositoryId: row.github_repository_id,
    owner: row.owner_login,
    name: row.name,
    fullName: row.full_name,
    htmlUrl: row.html_url,
    defaultBranch: row.default_branch,
    isPrivate: Boolean(Number(row.is_private)),
    enabled: Boolean(Number(row.enabled)),
    policy: policyForDisplay(safeJson<unknown>(row.policy, {})),
    createdAt: row.created_at,
    updatedAt: row.updated_at,
  };
}

function rowToCodeJob(row: CodeJobRow): GitHubCodeJobDto {
  const result = codeJobResultSchema.safeParse(safeJson<unknown>(row.result, null));
  return {
    id: row.id,
    projectId: row.project_id,
    taskId: row.task_id,
    repositoryId: row.repository_id,
    repositoryFullName: row.repository_full_name ?? "repository",
    prompt: row.prompt,
    pullRequestTitle: row.pull_request_title,
    baseBranch: row.base_branch,
    headBranch: row.head_branch,
    status: row.status,
    attemptCount: Number(row.attempt_count),
    maxAttempts: Number(row.max_attempts),
    progress: Math.max(0, Math.min(100, Number(row.progress))),
    progressMessage: row.progress_message,
    cancellationRequestedAt: row.cancellation_requested_at,
    policy: policyForDisplay(safeJson<unknown>(row.policy_snapshot, {})),
    result: result.success ? {
      summary: result.data.summary,
      assistantSummary: result.data.assistantSummary ?? null,
      branch: result.data.branch ?? null,
      commitSha: result.data.commitSha ?? null,
      pullRequest: result.data.pullRequest ?? null,
      changedFiles: result.data.changedFiles,
      patchBytes: result.data.patchBytes,
      tests: result.data.tests,
      codexThreadId: result.data.codexThreadId ?? null,
    } : null,
    error: row.error,
    usage: {
      inputTokens: row.input_tokens == null ? null : Number(row.input_tokens),
      outputTokens: row.output_tokens == null ? null : Number(row.output_tokens),
      totalTokens: row.total_tokens == null ? null : Number(row.total_tokens),
    },
    createdBy: row.requested_by,
    creatorName: row.creator_name ?? null,
    createdAt: row.created_at,
    startedAt: row.started_at,
    completedAt: row.completed_at,
  };
}

function githubApiUrl(config: GitHubAppConfig, pathname: string) {
  return `${config.apiUrl}/${pathname.replace(/^\/+/, "")}`;
}

async function appJwt(config: GitHubAppConfig) {
  const key = `${config.appId}:${createHash("sha256").update(config.privateKey).digest("base64url")}`;
  if (appJwtCache && appJwtCache.key === key && appJwtCache.expiresAt > Date.now() + 60_000) return appJwtCache.token;
  try {
    const signingKey = await importPKCS8(config.privateKey, "RS256");
    const issuedAt = Math.floor(Date.now() / 1_000) - APP_JWT_SKEW_SECONDS;
    const token = await new SignJWT({})
      .setProtectedHeader({ alg: "RS256", typ: "JWT" })
      .setIssuer(config.appId)
      .setIssuedAt(issuedAt)
      .setExpirationTime(issuedAt + APP_JWT_LIFETIME_SECONDS)
      .sign(signingKey);
    appJwtCache = { key, token, expiresAt: (issuedAt + APP_JWT_LIFETIME_SECONDS) * 1_000 };
    return token;
  } catch {
    throw new AuthError(503, "ไม่สามารถใช้ GITHUB_APP_PRIVATE_KEY เพื่อออก GitHub App JWT ได้");
  }
}

async function githubRequest<T>(config: GitHubAppConfig, pathname: string, init: RequestInit, authorization: { kind: "app" } | { kind: "installation"; token: string }): Promise<T> {
  const bearer = authorization.kind === "app" ? await appJwt(config) : authorization.token;
  const headers = new Headers(init.headers);
  headers.set("accept", "application/vnd.github+json");
  headers.set("authorization", `Bearer ${bearer}`);
  headers.set("x-github-api-version", "2022-11-28");
  headers.set("user-agent", "kanbo-github-app");
  if (init.body && !headers.has("content-type")) headers.set("content-type", "application/json");
  let response: Response;
  try {
    response = await fetch(githubApiUrl(config, pathname), {
      ...init,
      headers,
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
    });
  } catch {
    throw new AuthError(503, "ไม่สามารถติดต่อ GitHub API ได้");
  }
  const raw = await response.text();
  if (!response.ok) {
    // GitHub's body can contain repository names and operational diagnostics.
    // Do not return it to a browser or place it in the durable audit trail.
    if (response.status === 401 || response.status === 403) throw new AuthError(503, "GitHub App ไม่มีสิทธิ์สำหรับการดำเนินการนี้");
    if (response.status === 404) throw new AuthError(404, "ไม่พบ GitHub installation หรือ repository ที่อนุญาต");
    if (response.status === 429 || response.status >= 500) throw new AuthError(503, "GitHub API ยังไม่พร้อมใช้งาน กรุณาลองใหม่ภายหลัง");
    throw new AuthError(503, `GitHub API ปฏิเสธคำขอ (${response.status})`);
  }
  try { return (raw ? JSON.parse(raw) : {}) as T; } catch { throw new AuthError(503, "GitHub API ส่งข้อมูลที่อ่านไม่ได้"); }
}

async function mintInstallationToken(config: GitHubAppConfig, githubInstallationId: string, githubRepositoryId?: string): Promise<GitHubInstallationToken> {
  if (!githubIdSchema.safeParse(githubInstallationId).success) throw new AuthError(503, "GitHub installation ID ที่บันทึกไว้ไม่ถูกต้อง");
  // Listing repositories uses a metadata-only token. A write-capable token is
  // minted only for one selected repository at runner dispatch time.
  const body: Record<string, unknown> = {
    permissions: githubRepositoryId ? { contents: "write", pull_requests: "write", metadata: "read" } : { metadata: "read" },
  };
  if (githubRepositoryId) {
    if (!githubIdSchema.safeParse(githubRepositoryId).success) throw new AuthError(503, "GitHub repository ID ที่บันทึกไว้ไม่ถูกต้อง");
    const numericId = Number(githubRepositoryId);
    if (!Number.isSafeInteger(numericId)) throw new AuthError(503, "GitHub repository ID เกินขอบเขตที่รองรับ");
    body.repository_ids = [numericId];
  }
  const token = await githubRequest<GitHubInstallationToken>(config, `app/installations/${encodeURIComponent(githubInstallationId)}/access_tokens`, {
    method: "POST",
    body: JSON.stringify(body),
  }, { kind: "app" });
  if (!token.token || !token.expires_at) throw new AuthError(503, "GitHub ไม่ได้ส่ง installation access token ที่สมบูรณ์");
  return token;
}

async function getInstallationForWorkspace(workspaceId: string, installationId: string) {
  const installation = await one<InstallationRow>("SELECT * FROM github_app_installations WHERE id=? AND workspace_id=?", [installationId, workspaceId]);
  if (!installation) throw new AuthError(404, "ไม่พบ GitHub App installation");
  return installation;
}

async function getRepositoryForWorkspace(workspaceId: string, repositoryId: string) {
  const repository = await one<RepositoryRow>("SELECT * FROM github_repositories WHERE id=? AND workspace_id=?", [repositoryId, workspaceId]);
  if (!repository) throw new AuthError(404, "ไม่พบ repository ที่เชื่อมต่อ");
  return repository;
}

function appInstallUrl(config: GitHubAppConfig, state: string) {
  const url = new URL(config.installUrl);
  url.searchParams.set("state", state);
  return url.toString();
}

export function githubCodeConfigurationStatus() {
  const configurationIssue = githubConfigurationProblem();
  return {
    configured: !configurationIssue,
    configurationIssue,
    runnerConfigured: codeRunnerConfigured(),
    autonomyEnabled: !configurationIssue && codeRunnerConfigured() && autonomyEnabled(),
    killSwitch: killSwitchEnabled(),
  };
}

export async function getGitHubCodeStatus(workspaceId: string): Promise<GitHubCodeStatus> {
  const [installations, repositories] = await Promise.all([
    many<InstallationRow>("SELECT * FROM github_app_installations WHERE workspace_id=? ORDER BY created_at DESC", [workspaceId]),
    many<RepositoryRow>("SELECT * FROM github_repositories WHERE workspace_id=? ORDER BY full_name COLLATE NOCASE", [workspaceId]),
  ]);
  return { ...githubCodeConfigurationStatus(), installations: installations.map(rowToInstallation), repositories: repositories.map(rowToRepository) };
}

/** Starts a state-bound GitHub App installation flow for an Owner/Admin. */
export async function startGitHubInstallation(workspaceId: string, userId: string, returnTo?: string) {
  const config = requireGitHubAppConfig();
  const state = randomBytes(32).toString("base64url");
  const timestamp = now();
  await run("DELETE FROM github_installation_transactions WHERE expires_at<=?", [timestamp]);
  await run(
    `INSERT INTO github_installation_transactions (state_hash,workspace_id,user_id,return_to,created_at,expires_at)
     VALUES (?,?,?,?,?,?)`,
    [tokenHash(state), workspaceId, userId, safeReturnTo(returnTo), timestamp, new Date(Date.now() + INSTALL_TRANSACTION_LIFETIME_MS).toISOString()],
  );
  return { installationUrl: appInstallUrl(config, state) };
}

async function claimInstallationTransaction(workspaceId: string, userId: string, state: string) {
  if (!state || state.length > 512) throw new AuthError(400, "GitHub installation state ไม่ถูกต้อง");
  const transaction = await one<{ return_to: string }>(
    `UPDATE github_installation_transactions SET consumed_at=?
     WHERE state_hash=? AND workspace_id=? AND user_id=? AND consumed_at IS NULL AND expires_at>?
     RETURNING return_to`,
    [now(), tokenHash(state), workspaceId, userId, now()],
  );
  if (!transaction) throw new AuthError(400, "GitHub installation state หมดอายุหรือถูกใช้แล้ว");
  return transaction;
}

/** Completes an installation callback only after querying GitHub as the App. */
export async function completeGitHubInstallation(workspaceId: string, userId: string, input: { state?: string | null; installationId?: string | null }) {
  if (!input.state) throw new AuthError(400, "GitHub ไม่ได้ส่ง state กลับมา");
  const transaction = await claimInstallationTransaction(workspaceId, userId, input.state);
  if (!input.installationId || !githubIdSchema.safeParse(input.installationId).success) throw new AuthError(400, "GitHub ไม่ได้ส่ง installation ID ที่ถูกต้อง");
  const config = requireGitHubAppConfig();
  const remote = await githubRequest<GitHubInstallationPayload>(config, `app/installations/${encodeURIComponent(input.installationId)}`, { method: "GET" }, { kind: "app" });
  if (String(remote.id) !== input.installationId) throw new AuthError(409, "GitHub installation callback ไม่ตรงกับข้อมูลที่ยืนยันได้");
  if (remote.suspended_at) throw new AuthError(403, "GitHub App installation นี้ถูกระงับอยู่");
  const accountLogin = remote.account?.login?.trim();
  if (!accountLogin) throw new AuthError(503, "GitHub installation ไม่มี account ที่อ่านได้");
  const existing = await one<{ id: string; workspace_id: string }>("SELECT id,workspace_id FROM github_app_installations WHERE github_installation_id=?", [input.installationId]);
  if (existing && existing.workspace_id !== workspaceId) throw new AuthError(409, "GitHub App installation นี้เชื่อมต่อกับ Kanbo workspace อื่นแล้ว");
  const timestamp = now();
  const installationId = existing?.id ?? id("ghi");
  if (existing) {
    await run(
      `UPDATE github_app_installations
       SET account_login=?,account_type=?,repository_selection=?,permissions=?,status='active',installed_by=?,updated_at=?,disconnected_at=NULL
       WHERE id=? AND workspace_id=?`,
      [accountLogin, remote.account?.type ?? null, remote.repository_selection ?? null, JSON.stringify(remote.permissions ?? {}), userId, timestamp, installationId, workspaceId],
    );
  } else {
    await run(
      `INSERT INTO github_app_installations (id,workspace_id,github_installation_id,account_login,account_type,repository_selection,permissions,status,installed_by,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,'active',?,?,?)`,
      [installationId, workspaceId, input.installationId, accountLogin, remote.account?.type ?? null, remote.repository_selection ?? null, JSON.stringify(remote.permissions ?? {}), userId, timestamp, timestamp],
    );
  }
  await logActivity({ workspaceId, actorId: userId, type: "github.installation.connected", text: `เชื่อมต่อ GitHub App installation สำหรับ ${accountLogin}`, metadata: { installationId } });
  return { returnTo: transaction.return_to, installation: rowToInstallation(await getInstallationForWorkspace(workspaceId, installationId)) };
}

async function listInstallationRepositories(installation: InstallationRow) {
  if (installation.status !== "active") throw new AuthError(409, "GitHub App installation นี้ไม่ได้เชื่อมต่ออยู่");
  const config = requireGitHubAppConfig();
  const accessToken = await mintInstallationToken(config, installation.github_installation_id);
  const results: GitHubRepositoryPayload[] = [];
  for (let page = 1; page <= MAX_GITHUB_PAGE_COUNT; page++) {
    const payload = await githubRequest<{ repositories?: GitHubRepositoryPayload[]; total_count?: number }>(config, `installation/repositories?per_page=100&page=${page}`, { method: "GET" }, { kind: "installation", token: accessToken.token });
    const entries = Array.isArray(payload.repositories) ? payload.repositories : [];
    results.push(...entries);
    if (entries.length < 100 || (payload.total_count != null && results.length >= payload.total_count)) break;
  }
  return results;
}

export async function getAvailableGitHubRepositories(workspaceId: string, installationId: string) {
  const installation = await getInstallationForWorkspace(workspaceId, installationId);
  const repositories = await listInstallationRepositories(installation);
  return repositories.flatMap((repository) => {
    const githubRepositoryId = String(repository.id ?? "");
    const owner = repository.owner?.login?.trim();
    const name = repository.name?.trim();
    const fullName = repository.full_name?.trim();
    const cloneUrl = repository.clone_url?.trim();
    const defaultBranch = repository.default_branch?.trim();
    if (!githubIdSchema.safeParse(githubRepositoryId).success || !owner || !name || !fullName || !cloneUrl || !defaultBranch) return [];
    return [{
      githubRepositoryId,
      owner,
      name,
      fullName,
      htmlUrl: repository.html_url || `https://github.com/${fullName}`,
      cloneUrl,
      defaultBranch,
      isPrivate: Boolean(repository.private),
      selectable: Boolean(repository.private),
    }];
  });
}

/** Selects one private repository after looking it up again through the App. */
export async function selectGitHubRepository(workspaceId: string, userId: string, input: z.infer<typeof selectGitHubRepositorySchema>) {
  const installation = await getInstallationForWorkspace(workspaceId, input.installationId);
  const available = await getAvailableGitHubRepositories(workspaceId, installation.id);
  const remote = available.find((repository) => repository.githubRepositoryId === input.githubRepositoryId);
  if (!remote) throw new AuthError(404, "repository นี้ไม่ได้อยู่ใน GitHub App installation ที่เลือก");
  // The ChatGPT-managed Codex automation flow must not run against public or
  // open-source repositories. This is a hard server-side guard, not just UI.
  if (!remote.isPrivate) throw new AuthError(422, "อนุญาตเฉพาะ private repository สำหรับ Codex ผ่าน ChatGPT OAuth");
  requireSafeBranch(remote.defaultBranch, "Default branch");
  let clone: URL;
  try { clone = new URL(remote.cloneUrl); } catch { throw validation("GitHub clone URL ไม่ถูกต้อง"); }
  if (clone.protocol !== "https:" || (clone.port && clone.port !== "443") || clone.username || clone.password || clone.search || clone.hash) throw validation("GitHub clone URL ต้องเป็น HTTPS port 443 ที่ไม่มี credential");
  const policy = normalizePolicy(input.policy ?? {});
  const existing = await one<RepositoryRow>("SELECT * FROM github_repositories WHERE workspace_id=? AND github_repository_id=?", [workspaceId, remote.githubRepositoryId]);
  const timestamp = now();
  const repositoryId = existing?.id ?? id("ghr");
  // Do not trust URL fields from the browser. This value came from the
  // authenticated GitHub installation API and was validated above.
  const cloneUrl = clone.toString();
  if (existing) {
    await run(
      `UPDATE github_repositories
       SET installation_id=?,owner_login=?,name=?,full_name=?,html_url=?,clone_url=?,default_branch=?,is_private=1,enabled=1,policy=?,selected_by=?,updated_at=?
       WHERE id=? AND workspace_id=?`,
      [installation.id, remote.owner, remote.name, remote.fullName, remote.htmlUrl, cloneUrl, remote.defaultBranch, JSON.stringify(policy), userId, timestamp, repositoryId, workspaceId],
    );
  } else {
    await run(
      `INSERT INTO github_repositories (id,workspace_id,installation_id,github_repository_id,owner_login,name,full_name,html_url,clone_url,default_branch,is_private,enabled,policy,selected_by,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,?,?,1,1,?,?,?,?)`,
      [repositoryId, workspaceId, installation.id, remote.githubRepositoryId, remote.owner, remote.name, remote.fullName, remote.htmlUrl, cloneUrl, remote.defaultBranch, JSON.stringify(policy), userId, timestamp, timestamp],
    );
  }
  await logActivity({ workspaceId, actorId: userId, type: "github.repository.selected", text: `เลือก repository ${remote.fullName} สำหรับ Codex`, metadata: { repositoryId } });
  return rowToRepository(await getRepositoryForWorkspace(workspaceId, repositoryId));
}

export async function updateGitHubRepository(workspaceId: string, userId: string, repositoryId: string, input: z.infer<typeof updateGitHubRepositorySchema>) {
  const current = await getRepositoryForWorkspace(workspaceId, repositoryId);
  const fields: string[] = [];
  const values: unknown[] = [];
  if (input.enabled !== undefined) { fields.push("enabled=?"); values.push(input.enabled ? 1 : 0); }
  if (input.policy !== undefined) { fields.push("policy=?"); values.push(JSON.stringify(normalizePolicy(input.policy))); }
  if (!fields.length) return rowToRepository(current);
  fields.push("updated_at=?");
  values.push(now(), repositoryId, workspaceId);
  await run(`UPDATE github_repositories SET ${fields.join(",")} WHERE id=? AND workspace_id=?`, values);
  const updated = await getRepositoryForWorkspace(workspaceId, repositoryId);
  await logActivity({ workspaceId, actorId: userId, type: "github.repository.updated", text: `อัปเดตนโยบาย repository ${updated.full_name}`, metadata: { repositoryId } });
  return rowToRepository(updated);
}

export async function disconnectGitHubInstallation(workspaceId: string, userId: string, installationId: string) {
  const active = await one<{ id: string }>(
    `SELECT id FROM github_code_jobs j JOIN github_repositories r ON r.id=j.repository_id
     WHERE r.installation_id=? AND j.workspace_id=? AND j.status IN ('queued','running','cancel_requested') LIMIT 1`,
    [installationId, workspaceId],
  );
  if (active) throw new AuthError(409, "ยังมี code job ที่กำลังทำงานกับ installation นี้อยู่ กรุณายกเลิกก่อน");
  const installation = await getInstallationForWorkspace(workspaceId, installationId);
  const timestamp = now();
  await run("UPDATE github_app_installations SET status='disconnected',disconnected_at=?,updated_at=? WHERE id=? AND workspace_id=?", [timestamp, timestamp, installation.id, workspaceId]);
  await run("UPDATE github_repositories SET enabled=0,updated_at=? WHERE installation_id=? AND workspace_id=?", [timestamp, installation.id, workspaceId]);
  await logActivity({ workspaceId, actorId: userId, type: "github.installation.disconnected", text: `ตัดการเชื่อมต่อ GitHub App installation สำหรับ ${installation.account_login}`, metadata: { installationId } });
  return { disconnected: true };
}

async function codeContext(workspaceId: string, projectId: string | null, taskId: string | null) {
  const project = projectId ? await one<{ id: string; name: string; sprint: string; key_prefix: string }>("SELECT id,name,sprint,key_prefix FROM projects WHERE id=? AND workspace_id=?", [projectId, workspaceId]) : null;
  const task = taskId ? await getTaskDetail(taskId) : null;
  return {
    project: project ? { id: project.id, name: project.name, sprint: project.sprint, keyPrefix: project.key_prefix } : null,
    task: task ? {
      id: task.id,
      key: task.key,
      title: task.title,
      description: truncate(task.description, 8_000),
      column: task.column,
      tags: task.tags,
      priority: task.priority,
      points: task.points,
      progress: task.progress,
      checklist: task.checklist.map((item) => ({ title: item.title, done: item.done })),
    } : null,
  };
}

function defaultPullRequestTitle(prompt: string) {
  const first = prompt.split(/\r?\n/, 1)[0]?.trim() || "Implement requested change";
  return truncate(`Kanbo Codex: ${first}`, 250);
}

function generatedHeadBranch(jobId: string) {
  return `kanbo/${jobId.replace(/^cjb_/, "").replace(/_/g, "-")}`;
}

function assertCodeExecutionReady() {
  const status = githubCodeConfigurationStatus();
  if (!status.configured) throw new AuthError(503, status.configurationIssue || "GitHub App ยังไม่พร้อม");
  if (!status.runnerConfigured) throw new AuthError(503, "CODEX_RUNNER_TOKEN สำหรับ isolated runner ไม่มีหรือไม่ผ่านความยาว/รูปแบบที่ปลอดภัย");
  if (status.killSwitch) throw new AuthError(503, "Codex kill switch เปิดอยู่ งาน code automation ถูกระงับ");
  if (!status.autonomyEnabled) throw new AuthError(503, "ยังไม่ได้เปิด CODEX_AUTONOMY_ENABLED สำหรับ code automation");
}

export async function startGitHubCodeJob(workspaceId: string, userId: string, input: StartGitHubCodeJobInput) {
  assertCodeExecutionReady();
  const repository = await getRepositoryForWorkspace(workspaceId, input.repositoryId);
  if (!Number(repository.enabled)) throw new AuthError(409, "repository นี้ถูกปิดใช้งานสำหรับ Codex");
  const installation = await getInstallationForWorkspace(workspaceId, repository.installation_id);
  if (installation.status !== "active") throw new AuthError(409, "GitHub App installation สำหรับ repository นี้ไม่ได้เชื่อมต่ออยู่");
  if (!Number(repository.is_private)) throw new AuthError(422, "อนุญาตเฉพาะ private repository สำหรับ Codex ผ่าน ChatGPT OAuth");

  let projectId = input.projectId ?? null;
  if (input.taskId) {
    const access = await getTaskAccess(userId, input.taskId);
    if (access.workspace_id !== workspaceId) throw new AuthError(404, "ไม่พบงาน");
    if (projectId && projectId !== access.project_id) throw validation("งานไม่ได้อยู่ในโปรเจกต์ที่เลือก");
    projectId = access.project_id;
  }
  if (projectId) await requireProject(userId, projectId);
  const chatGPTConnection = await assertChatGPTPlanConnectionReady(userId);
  const policy = normalizePolicy(safeJson<unknown>(repository.policy, {}));
  const active = await one<{ id: string }>(
    "SELECT id FROM github_code_jobs WHERE repository_id=? AND status IN ('queued','running','cancel_requested') LIMIT 1",
    [repository.id],
  );
  if (active) throw new AuthError(409, "repository นี้มี code job ที่ยังไม่จบอยู่แล้ว เพื่อป้องกัน branch/PR ซ้อนกัน");
  const budget = await one<{ tokens: number }>(
    "SELECT COALESCE(SUM(reserved_tokens),0) AS tokens FROM github_code_jobs WHERE workspace_id=? AND created_at>=?",
    [workspaceId, dayStartIso()],
  );
  if (Number(budget?.tokens ?? 0) + policy.maxTokenBudget > dailyWorkspaceTokenBudget()) {
    throw new AuthError(429, "workspace ใช้ Codex token budget ของวันนี้ครบแล้ว");
  }
  const context = await codeContext(workspaceId, projectId, input.taskId ?? null);
  const jobId = id("cjb");
  const headBranch = generatedHeadBranch(jobId);
  const baseBranch = requireSafeBranch(repository.default_branch, "Default branch");
  const timestamp = now();
  const title = (input.pullRequestTitle?.trim() || defaultPullRequestTitle(input.prompt)).slice(0, 250);
  await run(
    `INSERT INTO github_code_jobs (
       id,workspace_id,project_id,task_id,repository_id,requested_by,chatgpt_subject,prompt,pull_request_title,base_branch,head_branch,context_snapshot,policy_snapshot,
       status,attempt_count,max_attempts,reserved_tokens,progress,progress_message,created_at
     ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'queued',0,?,?,0,?,?)`,
    [jobId, workspaceId, projectId, input.taskId ?? null, repository.id, userId, chatGPTConnection.subject, input.prompt, title, baseBranch, headBranch, JSON.stringify(context), JSON.stringify(policy), configuredMaxCodeAttempts(), policy.maxTokenBudget, "รอ isolated Codex runner เริ่มงาน", timestamp],
  );
  await recordCodeJobEvent(jobId, "queued", "Code job ถูกเพิ่มเข้าคิว", {
    repository: repository.full_name,
    allowedActions: ["create_branch", "commit", "open_pull_request"],
    mergeAllowed: false,
    policy,
  });
  await logActivity({ workspaceId, projectId, taskId: input.taskId ?? null, actorId: userId, type: "github.code_job.queued", text: `เริ่ม Codex code job สำหรับ ${repository.full_name}`, metadata: { jobId, repositoryId: repository.id } });
  return getGitHubCodeJob(workspaceId, jobId);
}

async function recordCodeJobEvent(jobId: string, eventType: string, message: string, details: Record<string, unknown> = {}) {
  await run(
    "INSERT INTO github_code_job_events (id,job_id,event_type,message,details,created_at) VALUES (?,?,?,?,?,?)",
    [id("cje"), jobId, eventType, truncate(message, 1_200), JSON.stringify(redactDetails(details)), now()],
  );
}

function redactString(value: string) {
  return value
    .replace(/(gh[opsu]_[A-Za-z0-9_\-]{20,}|github_pat_[A-Za-z0-9_\-]{20,}|eyJ[a-zA-Z0-9_\-]+\.[a-zA-Z0-9_\-]+\.[a-zA-Z0-9_\-]+)/g, "[redacted]")
    .replace(/(Bearer\s+)[^\s]+/gi, "$1[redacted]")
    .slice(0, 16_000);
}

function redactDetails(value: unknown): unknown {
  if (typeof value === "string") return redactString(value);
  if (Array.isArray(value)) return value.slice(0, 100).map(redactDetails);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value as Record<string, unknown>).slice(0, 100).map(([key, nested]) => {
      const lowered = key.toLowerCase();
      if (lowered.includes("token") || lowered.includes("secret") || lowered.includes("authorization") || lowered.includes("credential")) return [key, "[redacted]"];
      return [key, redactDetails(nested)];
    }));
  }
  return value;
}

async function recoverExpiredCodeJobLeases() {
  const expired = await many<{ id: string; status: string }>(
    "SELECT id,status FROM github_code_jobs WHERE status IN ('running','cancel_requested') AND runner_lease_expires_at IS NOT NULL AND runner_lease_expires_at<?",
    [now()],
  );
  for (const job of expired) {
    const wasCancellation = job.status === "cancel_requested";
    const updated = await one<{ id: string }>(
      `UPDATE github_code_jobs
       SET status=?,error=?,completed_at=?,runner_lease_hash=NULL,runner_lease_expires_at=NULL,progress=100,progress_message=?
       WHERE id=? AND status=? AND runner_lease_expires_at<?
       RETURNING id`,
      [
        wasCancellation ? "cancelled" : "failed",
        wasCancellation ? null : "isolated runner lease หมดอายุ; Kanbo ไม่ retry งานเปลี่ยนโค้ดอัตโนมัติเพื่อป้องกัน PR ซ้ำ",
        now(),
        wasCancellation ? "ยกเลิกหลัง runner lease หมดอายุ" : "Runner lease หมดอายุ",
        job.id,
        job.status,
        now(),
      ],
    );
    if (updated) await recordCodeJobEvent(job.id, wasCancellation ? "cancelled" : "failed", wasCancellation ? "ยกเลิกงานหลัง runner lease หมดอายุ" : "Runner lease หมดอายุ งานถูกหยุดโดยไม่ retry อัตโนมัติ");
  }
  return expired.length;
}

async function joinedCodeJob(jobId: string) {
  return one<CodeJobRow>(
    `SELECT j.*,r.full_name AS repository_full_name,r.clone_url AS repository_clone_url,r.default_branch AS repository_default_branch,
            r.owner_login AS repository_owner_login,r.name AS repository_name,r.github_repository_id AS repository_github_id,r.enabled AS repository_enabled,
            i.github_installation_id AS installation_github_id,i.status AS installation_status,u.name AS creator_name
     FROM github_code_jobs j
     JOIN github_repositories r ON r.id=j.repository_id
     JOIN github_app_installations i ON i.id=r.installation_id
     LEFT JOIN users u ON u.id=j.requested_by
     WHERE j.id=?`,
    [jobId],
  );
}

export async function getGitHubCodeJob(workspaceId: string, jobId: string) {
  const row = await joinedCodeJob(jobId);
  if (!row || row.workspace_id !== workspaceId) throw new AuthError(404, "ไม่พบ code job");
  return rowToCodeJob(row);
}

export async function listGitHubCodeJobs(workspaceId: string, userId: string, role: string, projectId?: string | null) {
  const clauses = ["j.workspace_id=?"];
  const args: unknown[] = [workspaceId];
  if (projectId) { clauses.push("j.project_id=?"); args.push(projectId); }
  if (role !== "owner" && role !== "admin") { clauses.push("j.requested_by=?"); args.push(userId); }
  const rows = await many<CodeJobRow>(
    `SELECT j.*,r.full_name AS repository_full_name,r.clone_url AS repository_clone_url,r.default_branch AS repository_default_branch,
            r.owner_login AS repository_owner_login,r.name AS repository_name,r.github_repository_id AS repository_github_id,r.enabled AS repository_enabled,
            i.github_installation_id AS installation_github_id,i.status AS installation_status,u.name AS creator_name
     FROM github_code_jobs j
     JOIN github_repositories r ON r.id=j.repository_id
     JOIN github_app_installations i ON i.id=r.installation_id
     LEFT JOIN users u ON u.id=j.requested_by
     WHERE ${clauses.join(" AND ")}
     ORDER BY j.created_at DESC LIMIT 60`,
    args,
  );
  return rows.map(rowToCodeJob);
}

export async function listGitHubCodeJobEvents(workspaceId: string, jobId: string) {
  const rows = await many<{ id: string; event_type: string; message: string; details: string; created_at: string }>(
    `SELECT e.id,e.event_type,e.message,e.details,e.created_at
     FROM github_code_job_events e JOIN github_code_jobs j ON j.id=e.job_id
     WHERE e.job_id=? AND j.workspace_id=? ORDER BY e.created_at ASC LIMIT 160`,
    [jobId, workspaceId],
  );
  return rows.map((row): GitHubCodeJobEvent => {
    const details = safeJson<unknown>(row.details, {});
    return {
      id: row.id,
      eventType: row.event_type,
      message: row.message,
      details: details && typeof details === "object" && !Array.isArray(details) ? details as Record<string, unknown> : {},
      createdAt: row.created_at,
    };
  });
}

export async function cancelGitHubCodeJob(workspaceId: string, jobId: string, userId: string, role: string) {
  const job = await getGitHubCodeJob(workspaceId, jobId);
  if (role !== "owner" && role !== "admin" && job.createdBy !== userId) throw new AuthError(403, "คุณไม่มีสิทธิ์ยกเลิก code job นี้");
  if (!["queued", "running", "cancel_requested"].includes(job.status)) throw new AuthError(409, "code job นี้อยู่ในสถานะที่ยกเลิกไม่ได้");
  const timestamp = now();
  if (job.status === "queued") {
    const cancelled = await one<{ id: string }>(
      `UPDATE github_code_jobs SET status='cancelled',cancellation_requested_at=?,completed_at=?,progress=100,progress_message=?,error=NULL
       WHERE id=? AND workspace_id=? AND status='queued' RETURNING id`,
      [timestamp, timestamp, "ยกเลิกก่อน runner เริ่มงาน", jobId, workspaceId],
    );
    if (!cancelled) throw new AuthError(409, "สถานะ code job เปลี่ยนระหว่างยกเลิก");
  } else if (job.status === "running") {
    const requested = await one<{ id: string }>(
      `UPDATE github_code_jobs SET status='cancel_requested',cancellation_requested_at=?,progress_message=?
       WHERE id=? AND workspace_id=? AND status='running' RETURNING id`,
      [timestamp, "กำลังส่งสัญญาณยกเลิกไปยัง runner", jobId, workspaceId],
    );
    if (!requested) throw new AuthError(409, "สถานะ code job เปลี่ยนระหว่างยกเลิก");
  }
  await recordCodeJobEvent(jobId, "cancel_requested", "ผู้ใช้ขอยกเลิก code job", { actorId: userId });
  await logActivity({ workspaceId, projectId: job.projectId, taskId: job.taskId, actorId: userId, type: "github.code_job.cancel_requested", text: "ขอยกเลิก Codex code job", metadata: { jobId } });
  return getGitHubCodeJob(workspaceId, jobId);
}

export function runnerIsAuthorized(request: Request) {
  const secret = env("CODEX_RUNNER_TOKEN");
  const authorization = request.headers.get("authorization") || "";
  const candidate = authorization.startsWith("Bearer ") ? authorization.slice("Bearer ".length) : "";
  const runnerId = request.headers.get("x-kanbo-runner-id") || "";
  const hardening = request.headers.get("x-kanbo-runner-hardening") || "";
  if (!runnerTokenPattern.test(secret) || !candidate || !safeRunnerIdSchema.safeParse(runnerId).success || hardening !== "kanbo-codex-runner-v1") return false;
  const expected = Buffer.from(secret);
  const received = Buffer.from(candidate);
  return expected.length === received.length && timingSafeEqual(expected, received);
}

function runnerIdFromRequest(request: Request) {
  const runnerId = request.headers.get("x-kanbo-runner-id") || "";
  if (!safeRunnerIdSchema.safeParse(runnerId).success) throw new AuthError(400, "Runner identity ไม่ถูกต้อง");
  const hardening = request.headers.get("x-kanbo-runner-hardening") || "";
  if (hardening !== "kanbo-codex-runner-v1") throw new AuthError(403, "Runner hardening profile ไม่ตรงกับที่ Kanbo ต้องการ");
  return runnerId;
}

async function failClaimedCodeJob(job: CodeJobRow, leaseToken: string, message: string) {
  const changed = await one<{ id: string }>(
    `UPDATE github_code_jobs SET status='failed',error=?,completed_at=?,runner_lease_hash=NULL,runner_lease_expires_at=NULL,progress=100,progress_message=?
     WHERE id=? AND status='running' AND runner_lease_hash=? RETURNING id`,
    [truncate(message, 1_200), now(), "ไม่สามารถเตรียม credential สำหรับ isolated runner", job.id, tokenHash(leaseToken)],
  );
  if (changed) await recordCodeJobEvent(job.id, "failed", "ไม่สามารถเตรียม isolated runner", { reason: truncate(message, 800) });
}

/**
 * Claims one code job for a hardened isolated runner. The returned OAuth and
 * installation tokens exist only in this response and runner process memory.
 */
export async function claimGitHubCodeJob(request: Request) {
  const runnerId = runnerIdFromRequest(request);
  const status = githubCodeConfigurationStatus();
  if (!status.autonomyEnabled) return { job: null, recovered: await recoverExpiredCodeJobLeases() };
  const recovered = await recoverExpiredCodeJobLeases();
  const leaseToken = randomBytes(32).toString("base64url");
  const timestamp = now();
  const leaseExpiresAt = runnerLeaseExpiry();
  const claimed = await one<CodeJobRow>(
    `UPDATE github_code_jobs
     SET status='running',attempt_count=attempt_count+1,runner_id=?,runner_lease_hash=?,runner_lease_expires_at=?,started_at=COALESCE(started_at,?),
         progress=5,progress_message='isolated runner กำลังเตรียม repository',error=NULL
     WHERE id=(
       SELECT id FROM github_code_jobs WHERE status='queued' ORDER BY created_at LIMIT 1
     ) AND status='queued'
     RETURNING *`,
    [runnerId, tokenHash(leaseToken), leaseExpiresAt, timestamp],
  );
  if (!claimed) return { job: null, recovered };
  const job = await joinedCodeJob(claimed.id);
  if (!job) {
    await failClaimedCodeJob(claimed, leaseToken, "ไม่พบข้อมูล repository สำหรับ code job");
    return { job: null, recovered };
  }
  try {
    if (!Number(job.repository_enabled) || job.installation_status !== "active") throw new AuthError(409, "repository หรือ GitHub installation ถูกปิดใช้งานแล้ว");
    if (!job.repository_clone_url || !job.repository_full_name || !job.repository_github_id || !job.installation_github_id || !job.requested_by) throw new AuthError(409, "ข้อมูล code job ไม่ครบถ้วน");
    // Validate every persisted policy field before minting either short-lived
    // credential. Historical/corrupt shell-like test policies fail as jobs,
    // not as credential-bearing runner payloads.
    const policy = normalizePolicy(safeJson<unknown>(job.policy_snapshot, {}));
    const context = safeJson<unknown>(job.context_snapshot, {});
    const config = requireGitHubAppConfig();
    const [githubToken, chatGPTToken] = await Promise.all([
      mintInstallationToken(config, job.installation_github_id, job.repository_github_id),
      getChatGPTPlanAccessToken(job.requested_by, job.chatgpt_subject),
    ]);
    await recordCodeJobEvent(job.id, "dispatched", "ส่ง code job ให้ isolated runner", { runnerId, repository: job.repository_full_name, mergeAllowed: false });
    return {
      recovered,
      job: {
        protocolVersion: 1,
        id: job.id,
        leaseToken,
        prompt: job.prompt,
        pullRequestTitle: job.pull_request_title,
        baseBranch: requireSafeBranch(job.base_branch, "Base branch"),
        headBranch: requireSafeBranch(job.head_branch, "Head branch"),
        context,
        policy,
        repository: {
          fullName: job.repository_full_name,
          owner: job.repository_owner_login,
          name: job.repository_name,
          cloneUrl: job.repository_clone_url,
          githubRepositoryId: job.repository_github_id,
        },
        github: { installationToken: githubToken.token, expiresAt: githubToken.expires_at, apiUrl: config.apiUrl },
        chatgpt: { accessToken: chatGPTToken },
      },
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : "ไม่สามารถเตรียม code job ได้";
    await failClaimedCodeJob(job, leaseToken, message);
    return { job: null, recovered };
  }
}

async function assertRunnerLease(jobId: string, leaseToken: string) {
  const job = await one<CodeJobRow>(
    "SELECT * FROM github_code_jobs WHERE id=? AND runner_lease_hash=? AND runner_lease_expires_at>?",
    [jobId, tokenHash(leaseToken), now()],
  );
  if (!job) throw new AuthError(409, "Runner lease ไม่ถูกต้องหรือหมดอายุแล้ว");
  return job;
}

export async function heartbeatGitHubCodeJob(jobId: string, input: z.infer<typeof codeRunnerHeartbeatSchema>) {
  const job = await assertRunnerLease(jobId, input.leaseToken);
  const stopNow = killSwitchEnabled() || job.status === "cancel_requested";
  if (job.status === "running" && !stopNow) {
    await run(
      `UPDATE github_code_jobs SET progress=?,progress_message=?,runner_lease_expires_at=?
       WHERE id=? AND status='running' AND runner_lease_hash=?`,
      [input.progress, truncate(input.message, 500), runnerLeaseExpiry(), jobId, tokenHash(input.leaseToken)],
    );
  }
  return { cancelRequested: stopNow, killSwitch: killSwitchEnabled() };
}

export async function recordGitHubCodeRunnerEvent(jobId: string, input: z.infer<typeof codeRunnerEventSchema>) {
  const job = await assertRunnerLease(jobId, input.leaseToken);
  if (!["running", "cancel_requested"].includes(job.status)) throw new AuthError(409, "code job นี้ไม่รับ runner event แล้ว");
  await recordCodeJobEvent(jobId, input.eventType, input.message, input.details ?? {});
  return { accepted: true, cancelRequested: killSwitchEnabled() || job.status === "cancel_requested" };
}

export async function completeGitHubCodeJob(jobId: string, input: z.infer<typeof codeRunnerCompletionSchema>) {
  const job = await assertRunnerLease(jobId, input.leaseToken);
  const usage = input.usage ?? {};
  const policy = normalizePolicy(safeJson<unknown>(job.policy_snapshot, {}));
  const budgetExceeded = usage.totalTokens != null && usage.totalTokens > policy.maxTokenBudget;
  const usageUnavailable = input.status === "completed" && !completeUsageIsEnforceable(usage);
  const mustCancel = killSwitchEnabled() || job.status === "cancel_requested" || input.status === "cancelled";
  // Do not rely solely on the runner's post-turn check. The durable service
  // refuses a successful result unless it can independently persist and check
  // complete usage against the job snapshot before recording publication.
  const finalStatus = mustCancel ? "cancelled" : usageUnavailable || budgetExceeded ? "failed" : input.status;
  const result = finalStatus === "completed" && input.result ? codeJobResultSchema.parse({
    ...input.result,
    assistantSummary: input.result.assistantSummary ? redactString(input.result.assistantSummary) : null,
    tests: input.result.tests.map((test) => ({ ...test, output: redactString(test.output) })),
  }) : null;
  const message = finalStatus === "completed" ? "สร้าง branch/commit/Pull Request เสร็จแล้ว" : finalStatus === "cancelled" ? "หยุด code job แล้ว" : usageUnavailable ? "Codex ไม่รายงาน token usage ที่ตรวจบังคับได้" : budgetExceeded ? "Codex ใช้ token เกินนโยบาย repository" : (input.error || "isolated runner ทำงานไม่สำเร็จ");
  const updated = await one<CodeJobRow>(
    `UPDATE github_code_jobs
     SET status=?,result=?,error=?,input_tokens=?,output_tokens=?,total_tokens=?,completed_at=?,runner_lease_hash=NULL,runner_lease_expires_at=NULL,
         progress=100,progress_message=?
     WHERE id=? AND runner_lease_hash=? AND status IN ('running','cancel_requested')
     RETURNING *`,
    [
      finalStatus,
      result ? JSON.stringify(result) : null,
      finalStatus === "failed" ? truncate(usageUnavailable ? "Codex completed without complete enforceable token usage; publication was refused" : budgetExceeded ? `Codex reported ${usage.totalTokens} tokens, exceeding repository policy (${policy.maxTokenBudget})` : (input.error || "isolated runner ทำงานไม่สำเร็จ"), 1_200) : null,
      usage.inputTokens ?? null,
      usage.outputTokens ?? null,
      usage.totalTokens ?? null,
      now(),
      message,
      jobId,
      tokenHash(input.leaseToken),
    ],
  );
  if (!updated) throw new AuthError(409, "code job เปลี่ยนสถานะระหว่าง runner completion");
  await recordCodeJobEvent(jobId, finalStatus, message, {
    changedFiles: result?.changedFiles ?? null,
    pullRequest: result?.pullRequest ?? null,
    usage: { inputTokens: usage.inputTokens ?? null, outputTokens: usage.outputTokens ?? null, totalTokens: usage.totalTokens ?? null },
    mergeAllowed: false,
  });
  await logActivity({
    workspaceId: job.workspace_id,
    projectId: job.project_id,
    taskId: job.task_id,
    actorId: job.requested_by,
    type: `github.code_job.${finalStatus}`,
    text: finalStatus === "completed" ? "Codex สร้าง Pull Request เพื่อรอตรวจ" : finalStatus === "cancelled" ? "Codex code job ถูกยกเลิก" : "Codex code job ล้มเหลว",
    metadata: { jobId, pullRequest: result?.pullRequest ?? null, mergeAllowed: false },
  }).catch(() => {});
  return { accepted: true };
}
