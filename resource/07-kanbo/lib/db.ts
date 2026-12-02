import { mkdirSync } from "node:fs";
import path from "node:path";
import { createClient, type Client, type InArgs } from "@libsql/client";

let client: Client | undefined;
let initialized: Promise<void> | undefined;

export function db(): Client {
  if (!client) {
    const url = process.env.DATABASE_URL || "file:./data/kanbo.db";
    ensureLocalDatabaseDirectory(url);
    client = createClient({
      url,
      authToken: process.env.DATABASE_AUTH_TOKEN || undefined,
    });
  }
  return client;
}

function ensureLocalDatabaseDirectory(url: string) {
  if (!url.startsWith("file:") || url === "file::memory:") return;
  // libSQL accepts both file:./relative.db and file:/absolute.db. Create only
  // the parent directory; remote libsql:// URLs are intentionally untouched.
  const rawPath = url.slice("file:".length).split("?")[0];
  if (!rawPath) return;
  const databasePath = rawPath.startsWith("/") ? rawPath : path.resolve(/* turbopackIgnore: true */ process.cwd(), rawPath);
  mkdirSync(path.dirname(databasePath), { recursive: true });
}

export async function ready(): Promise<void> {
  if (!initialized) initialized = initialize();
  return initialized;
}

async function initialize() {
  const database = db();
  await database.execute("PRAGMA foreign_keys = ON");
  await database.executeMultiple(SCHEMA);
  await applySchemaUpgrades(database);
  await database.execute("CREATE INDEX IF NOT EXISTS agent_jobs_queue_idx ON agent_jobs(status, next_attempt_at, created_at)");
  if (process.env.SEED_DEMO === "true") {
    const { seedDemo } = await import("./seed");
    await seedDemo();
  }
}

/**
 * CREATE TABLE IF NOT EXISTS deliberately leaves existing installations alone.
 * Keep additive agent-job changes here so an already-running workspace receives
 * queue/observability columns without a destructive migration.
 */
async function applySchemaUpgrades(database: Client) {
  // Older releases created the lifecycle audit table with a cascading user
  // foreign key. Rebuild only that additive audit table so disconnect evidence
  // survives account cleanup; it never stores OAuth credentials.
  const auditForeignKeys = await database.execute("PRAGMA foreign_key_list(chatgpt_connection_events)");
  if (Array.from(auditForeignKeys.rows).some((row) => String(row.table) === "users")) {
    // The libSQL batch API executes this rewrite atomically. A concurrent
    // replica that reaches the old PRAGMA snapshot afterward can safely repeat
    // the same copy/rebuild, but never observes a half-dropped audit table.
    await database.batch([
      { sql: `CREATE TABLE chatgpt_connection_events_rebuilt (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        event_type TEXT NOT NULL CHECK(event_type IN ('connected','reconnected','refreshed','refresh_failed','disconnected')),
        issuer TEXT NOT NULL,
        subject TEXT NOT NULL,
        client_id TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
      )` },
      { sql: "INSERT INTO chatgpt_connection_events_rebuilt (id,user_id,event_type,issuer,subject,client_id,details,created_at) SELECT id,user_id,event_type,issuer,subject,client_id,details,created_at FROM chatgpt_connection_events" },
      { sql: "DROP TABLE chatgpt_connection_events" },
      { sql: "ALTER TABLE chatgpt_connection_events_rebuilt RENAME TO chatgpt_connection_events" },
      { sql: "CREATE INDEX IF NOT EXISTS chatgpt_connection_events_user_idx ON chatgpt_connection_events(user_id, created_at)" },
    ], "write");
  }
  const columns = await database.execute("PRAGMA table_info(agent_jobs)");
  const existing = new Set(Array.from(columns.rows).map((row) => String(row.name)));
  const additions = [
    ["attempt_count", "ALTER TABLE agent_jobs ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0"],
    ["max_attempts", "ALTER TABLE agent_jobs ADD COLUMN max_attempts INTEGER NOT NULL DEFAULT 3"],
    ["next_attempt_at", "ALTER TABLE agent_jobs ADD COLUMN next_attempt_at TEXT"],
    ["lease_expires_at", "ALTER TABLE agent_jobs ADD COLUMN lease_expires_at TEXT"],
    ["callback_deadline_at", "ALTER TABLE agent_jobs ADD COLUMN callback_deadline_at TEXT"],
    ["progress", "ALTER TABLE agent_jobs ADD COLUMN progress INTEGER NOT NULL DEFAULT 0"],
    ["progress_message", "ALTER TABLE agent_jobs ADD COLUMN progress_message TEXT"],
    ["approval_lock", "ALTER TABLE agent_jobs ADD COLUMN approval_lock INTEGER NOT NULL DEFAULT 0"],
    ["approval_lock_token", "ALTER TABLE agent_jobs ADD COLUMN approval_lock_token TEXT"],
    ["approval_lock_expires_at", "ALTER TABLE agent_jobs ADD COLUMN approval_lock_expires_at TEXT"],
    ["input_tokens", "ALTER TABLE agent_jobs ADD COLUMN input_tokens INTEGER"],
    ["output_tokens", "ALTER TABLE agent_jobs ADD COLUMN output_tokens INTEGER"],
    ["total_tokens", "ALTER TABLE agent_jobs ADD COLUMN total_tokens INTEGER"],
    ["estimated_cost_usd", "ALTER TABLE agent_jobs ADD COLUMN estimated_cost_usd REAL"],
  ] as const;
  for (const [name, statement] of additions) {
    if (existing.has(name)) continue;
    try {
      await database.execute(statement);
    } catch (error) {
      // A second replica can win the same additive migration after our PRAGMA
      // snapshot. Treat only that benign duplicate-column race as success.
      const message = error instanceof Error ? error.message.toLowerCase() : "";
      if (!message.includes("duplicate column")) throw error;
    }
  }
}

export async function many<T>(sql: string, args: unknown[] = []): Promise<T[]> {
  await ready();
  const result = await db().execute({ sql, args: args as InArgs });
  return Array.from(result.rows) as T[];
}

export async function one<T>(sql: string, args: unknown[] = []): Promise<T | null> {
  const rows = await many<T>(sql, args);
  return rows[0] ?? null;
}

export async function run(sql: string, args: unknown[] = []) {
  await ready();
  return db().execute({ sql, args: args as InArgs });
}

export async function batch(statements: { sql: string; args?: unknown[] }[]) {
  await ready();
  return db().batch(
    statements.map((statement) => ({ sql: statement.sql, args: (statement.args ?? []) as InArgs })),
    "write",
  );
}

export function id(prefix: string): string {
  return `${prefix}_${crypto.randomUUID()}`;
}

export const now = () => new Date().toISOString();

const SCHEMA = `
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  name TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  tone TEXT NOT NULL DEFAULT 'lilac',
  avatar_url TEXT,
  capacity_hours INTEGER NOT NULL DEFAULT 40,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user_idx ON sessions(user_id);
-- Per-user Sign in with ChatGPT credentials are encrypted before they reach
-- these tables. Browser clients never receive access or refresh tokens.
CREATE TABLE IF NOT EXISTS chatgpt_oauth_transactions (
  state_hash TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  pkce_verifier_ciphertext TEXT NOT NULL,
  nonce TEXT NOT NULL,
  return_to TEXT NOT NULL DEFAULT '/',
  issuer TEXT NOT NULL,
  client_id TEXT NOT NULL,
  redirect_uri TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  consumed_at TEXT
);
CREATE INDEX IF NOT EXISTS chatgpt_oauth_transactions_user_idx ON chatgpt_oauth_transactions(user_id, expires_at);
CREATE TABLE IF NOT EXISTS chatgpt_connections (
  user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  issuer TEXT NOT NULL,
  subject TEXT NOT NULL,
  email TEXT,
  display_name TEXT,
  client_id TEXT NOT NULL,
  granted_scopes TEXT NOT NULL DEFAULT '[]',
  access_token_ciphertext TEXT NOT NULL,
  refresh_token_ciphertext TEXT,
  id_token_ciphertext TEXT,
  access_token_expires_at TEXT,
  refresh_lock_token TEXT,
  refresh_lock_expires_at TEXT,
  last_error TEXT,
  connected_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(issuer, subject)
);
CREATE INDEX IF NOT EXISTS chatgpt_connections_refresh_idx ON chatgpt_connections(refresh_lock_expires_at);
-- Lifecycle-only audit trail. It deliberately contains no access token, refresh
-- token, ID token, verifier, or client secret material.
CREATE TABLE IF NOT EXISTS chatgpt_connection_events (
  id TEXT PRIMARY KEY,
  -- Retain lifecycle evidence after a user disconnects or is deleted; it has
  -- no token material and deliberately is not cascaded by chatgpt_connections.
  user_id TEXT NOT NULL,
  event_type TEXT NOT NULL CHECK(event_type IN ('connected','reconnected','refreshed','refresh_failed','disconnected')),
  issuer TEXT NOT NULL,
  subject TEXT NOT NULL,
  client_id TEXT NOT NULL,
  details TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chatgpt_connection_events_user_idx ON chatgpt_connection_events(user_id, created_at);
CREATE TABLE IF NOT EXISTS workspaces (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS workspace_members (
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK(role IN ('owner','admin','member')),
  created_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, user_id)
);
-- Phase 2 GitHub App records deliberately retain only installation metadata.
-- GitHub installation access tokens are minted per runner dispatch and never
-- written to this database or returned to browser code.
CREATE TABLE IF NOT EXISTS github_installation_transactions (
  state_hash TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  return_to TEXT NOT NULL DEFAULT '/',
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  consumed_at TEXT
);
CREATE INDEX IF NOT EXISTS github_installation_transactions_expiry_idx ON github_installation_transactions(expires_at);
CREATE TABLE IF NOT EXISTS github_app_installations (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  github_installation_id TEXT NOT NULL UNIQUE,
  account_login TEXT NOT NULL,
  account_type TEXT,
  repository_selection TEXT,
  permissions TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','disconnected')),
  installed_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  disconnected_at TEXT
);
CREATE INDEX IF NOT EXISTS github_app_installations_workspace_idx ON github_app_installations(workspace_id, status);
CREATE TABLE IF NOT EXISTS github_repositories (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  installation_id TEXT NOT NULL REFERENCES github_app_installations(id) ON DELETE RESTRICT,
  github_repository_id TEXT NOT NULL,
  owner_login TEXT NOT NULL,
  name TEXT NOT NULL,
  full_name TEXT NOT NULL,
  html_url TEXT NOT NULL,
  clone_url TEXT NOT NULL,
  default_branch TEXT NOT NULL,
  is_private INTEGER NOT NULL CHECK(is_private IN (0,1)),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
  policy TEXT NOT NULL DEFAULT '{}',
  selected_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(workspace_id, github_repository_id)
);
CREATE INDEX IF NOT EXISTS github_repositories_workspace_idx ON github_repositories(workspace_id, enabled);
CREATE TABLE IF NOT EXISTS github_code_jobs (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  repository_id TEXT NOT NULL REFERENCES github_repositories(id) ON DELETE RESTRICT,
  requested_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  chatgpt_subject TEXT NOT NULL,
  prompt TEXT NOT NULL,
  pull_request_title TEXT NOT NULL,
  base_branch TEXT NOT NULL,
  head_branch TEXT NOT NULL,
  context_snapshot TEXT NOT NULL DEFAULT '{}',
  policy_snapshot TEXT NOT NULL DEFAULT '{}',
  status TEXT NOT NULL CHECK(status IN ('queued','running','cancel_requested','cancelled','completed','failed')),
  attempt_count INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 1,
  reserved_tokens INTEGER NOT NULL DEFAULT 0,
  runner_id TEXT,
  runner_lease_hash TEXT,
  runner_lease_expires_at TEXT,
  cancellation_requested_at TEXT,
  progress INTEGER NOT NULL DEFAULT 0,
  progress_message TEXT,
  result TEXT,
  error TEXT,
  input_tokens INTEGER,
  output_tokens INTEGER,
  total_tokens INTEGER,
  created_at TEXT NOT NULL,
  started_at TEXT,
  completed_at TEXT
);
CREATE INDEX IF NOT EXISTS github_code_jobs_queue_idx ON github_code_jobs(status, created_at);
CREATE INDEX IF NOT EXISTS github_code_jobs_workspace_idx ON github_code_jobs(workspace_id, created_at);
CREATE INDEX IF NOT EXISTS github_code_jobs_repository_active_idx ON github_code_jobs(repository_id, status, created_at);
CREATE TABLE IF NOT EXISTS github_code_job_events (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES github_code_jobs(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '',
  details TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS github_code_job_events_job_idx ON github_code_job_events(job_id, created_at);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  key_prefix TEXT NOT NULL DEFAULT 'KAN',
  task_seq INTEGER NOT NULL DEFAULT 0,
  tone TEXT NOT NULL DEFAULT 'peach',
  sprint TEXT NOT NULL DEFAULT 'Sprint 1',
  start_date TEXT,
  end_date TEXT,
  position INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS projects_workspace_idx ON projects(workspace_id, position);
-- Local Source Mode remains strictly local/read-only until an Owner/Admin
-- reviews a draft plan. The canonical filesystem path is server-only and is
-- never included in browser DTOs.
CREATE TABLE IF NOT EXISTS local_sources (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  display_name TEXT NOT NULL,
  source_path TEXT NOT NULL,
  path_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'registered' CHECK(status IN ('registered','available','unavailable')),
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(workspace_id, path_hash)
);
CREATE INDEX IF NOT EXISTS local_sources_workspace_idx ON local_sources(workspace_id, updated_at);
CREATE TABLE IF NOT EXISTS local_source_scans (
  id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES local_sources(id) ON DELETE CASCADE,
  fingerprint TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '{}',
  file_count INTEGER NOT NULL DEFAULT 0,
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS local_source_scans_source_idx ON local_source_scans(source_id, created_at);
CREATE TABLE IF NOT EXISTS local_source_plans (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  source_id TEXT NOT NULL REFERENCES local_sources(id) ON DELETE CASCADE,
  scan_id TEXT NOT NULL REFERENCES local_source_scans(id) ON DELETE RESTRICT,
  destination_kind TEXT NOT NULL CHECK(destination_kind IN ('existing','new')),
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  project_proposal TEXT,
  summary TEXT NOT NULL DEFAULT '',
  proposed_tasks TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','approved','rejected','stale')),
  status_message TEXT,
  approval_lock INTEGER NOT NULL DEFAULT 0 CHECK(approval_lock IN (0,1)),
  approval_lock_token TEXT,
  approval_lock_expires_at TEXT,
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  approved_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  approved_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS local_source_plans_source_idx ON local_source_plans(source_id, created_at);
CREATE INDEX IF NOT EXISTS local_source_plans_workspace_idx ON local_source_plans(workspace_id, status, created_at);
CREATE TABLE IF NOT EXISTS local_source_plan_applications (
  plan_id TEXT PRIMARY KEY REFERENCES local_source_plans(id) ON DELETE CASCADE,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
  task_ids TEXT NOT NULL DEFAULT '[]',
  applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  number INTEGER NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  column_id TEXT NOT NULL DEFAULT 'backlog' CHECK(column_id IN ('backlog','progress','review','done')),
  tags TEXT NOT NULL DEFAULT '[]',
  due_date TEXT,
  start_date TEXT,
  priority TEXT CHECK(priority IN ('high','urgent')),
  points INTEGER,
  progress INTEGER NOT NULL DEFAULT 0,
  position REAL NOT NULL DEFAULT 0,
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, number)
);
CREATE INDEX IF NOT EXISTS tasks_project_idx ON tasks(project_id, column_id, position);
CREATE TABLE IF NOT EXISTS task_assignees (
  task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, user_id)
);
CREATE TABLE IF NOT EXISTS checklist_items (
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  done INTEGER NOT NULL DEFAULT 0,
  position INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS task_dependencies (
  task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  depends_on_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, depends_on_id),
  CHECK(task_id <> depends_on_id)
);
CREATE TABLE IF NOT EXISTS task_status_events (
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  from_column TEXT,
  to_column TEXT NOT NULL,
  points INTEGER,
  actor_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS status_events_task_idx ON task_status_events(task_id, created_at);
CREATE TABLE IF NOT EXISTS comments (
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  author_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS comments_task_idx ON comments(task_id, created_at);
CREATE TABLE IF NOT EXISTS threads (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'progress',
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS threads_workspace_idx ON threads(workspace_id, updated_at);
CREATE TABLE IF NOT EXISTS thread_participants (
  thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  last_read_at TEXT,
  PRIMARY KEY (thread_id, user_id)
);
CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY,
  thread_id TEXT NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
  sender_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS messages_thread_idx ON messages(thread_id, created_at);
CREATE TABLE IF NOT EXISTS attachments (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE CASCADE,
  message_id TEXT REFERENCES messages(id) ON DELETE CASCADE,
  uploader_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  size INTEGER NOT NULL,
  storage_key TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  actor_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  type TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  link TEXT,
  read_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS notifications_user_idx ON notifications(user_id, read_at, created_at);
CREATE TABLE IF NOT EXISTS activities (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE CASCADE,
  actor_id TEXT REFERENCES users(id) ON DELETE SET NULL,
  type TEXT NOT NULL,
  text TEXT NOT NULL,
  metadata TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS activities_project_idx ON activities(project_id, created_at);
CREATE TABLE IF NOT EXISTS invites (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  email TEXT NOT NULL COLLATE NOCASE,
  role TEXT NOT NULL CHECK(role IN ('admin','member')),
  token_hash TEXT NOT NULL UNIQUE,
  invited_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  expires_at TEXT NOT NULL,
  accepted_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS presence (
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE CASCADE,
  state TEXT NOT NULL DEFAULT 'online',
  updated_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, user_id)
);
CREATE TABLE IF NOT EXISTS time_entries (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  minutes INTEGER NOT NULL CHECK(minutes > 0),
  entry_date TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS time_entries_user_idx ON time_entries(user_id, entry_date);
CREATE TABLE IF NOT EXISTS rate_limits (
  key TEXT PRIMARY KEY,
  count INTEGER NOT NULL,
  reset_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_connections (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  provider TEXT NOT NULL CHECK(provider IN ('openai','anthropic','gemini','openai-compatible','local','mcp','n8n','webhook')),
  enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
  config TEXT NOT NULL DEFAULT '{}',
  inbound_token_hash TEXT,
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS agent_connections_workspace_idx ON agent_connections(workspace_id, created_at);
CREATE TABLE IF NOT EXISTS agent_jobs (
  id TEXT PRIMARY KEY,
  workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  task_id TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  connection_id TEXT NOT NULL REFERENCES agent_connections(id) ON DELETE CASCADE,
  type TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('queued','running','waiting_callback','awaiting_approval','completed','applied','rejected','failed')),
  attempt_count INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  next_attempt_at TEXT,
  lease_expires_at TEXT,
  callback_deadline_at TEXT,
  progress INTEGER NOT NULL DEFAULT 0,
  progress_message TEXT,
  approval_lock INTEGER NOT NULL DEFAULT 0,
  approval_lock_token TEXT,
  approval_lock_expires_at TEXT,
  prompt TEXT NOT NULL DEFAULT '',
  input TEXT NOT NULL DEFAULT '{}',
  output TEXT,
  proposed_actions TEXT,
  error TEXT,
  input_tokens INTEGER,
  output_tokens INTEGER,
  total_tokens INTEGER,
  estimated_cost_usd REAL,
  created_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  approved_by TEXT REFERENCES users(id) ON DELETE SET NULL,
  approved_at TEXT,
  created_at TEXT NOT NULL,
  started_at TEXT,
  completed_at TEXT
);
CREATE INDEX IF NOT EXISTS agent_jobs_workspace_idx ON agent_jobs(workspace_id, created_at);
CREATE INDEX IF NOT EXISTS agent_jobs_connection_idx ON agent_jobs(connection_id, created_at);
-- An idempotency record for the one explicitly-approved workspace-project
-- proposal type. It intentionally keeps no foreign key to projects so a later
-- legitimate project deletion cannot be blocked by an old agent audit row.
CREATE TABLE IF NOT EXISTS agent_project_applications (
  job_id TEXT PRIMARY KEY REFERENCES agent_jobs(id) ON DELETE CASCADE,
  project_id TEXT NOT NULL UNIQUE,
  applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS agent_job_events (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES agent_jobs(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '',
  details TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS agent_job_events_job_idx ON agent_job_events(job_id, created_at);
CREATE TABLE IF NOT EXISTS agent_webhook_events (
  id TEXT PRIMARY KEY,
  connection_id TEXT NOT NULL REFERENCES agent_connections(id) ON DELETE CASCADE,
  job_id TEXT REFERENCES agent_jobs(id) ON DELETE SET NULL,
  payload TEXT NOT NULL,
  received_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS agent_webhook_events_connection_idx ON agent_webhook_events(connection_id, received_at);
CREATE TABLE IF NOT EXISTS file_cleanup_jobs (
  id TEXT PRIMARY KEY,
  storage_key TEXT NOT NULL UNIQUE,
  reason TEXT NOT NULL,
  attempt_count INTEGER NOT NULL DEFAULT 0,
  next_attempt_at TEXT NOT NULL,
  lease_expires_at TEXT,
  last_error TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS file_cleanup_jobs_due_idx ON file_cleanup_jobs(next_attempt_at, lease_expires_at, created_at);
`;