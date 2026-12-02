import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { createClient } from "@libsql/client";

async function main() {
  const directory = await mkdtemp(path.join(os.tmpdir(), "kanbo-legacy-migration-"));
  const databaseUrl = `file:${path.join(directory, "legacy.db")}`;
  const legacy = createClient({ url: databaseUrl });

  try {
    // This represents the durable-agent schema before queue observability and
    // approval leases were introduced. It intentionally has no additive fields.
    await legacy.executeMultiple(`
      -- This minimal historical users table lets SQLite validate the old audit
      -- foreign key before the current schema is applied.
      CREATE TABLE users (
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
      -- A development-era audit table used a cascading user FK. The current
      -- lifecycle-only audit log must retain non-secret disconnect evidence.
      CREATE TABLE chatgpt_connection_events (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        event_type TEXT NOT NULL,
        issuer TEXT NOT NULL,
        subject TEXT NOT NULL,
        client_id TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
      );
      INSERT INTO users (id,email,name,password_hash,created_at,updated_at)
        VALUES ('deleted-user','deleted@example.test','Deleted User','not-used','2026-01-01T00:00:00.000Z','2026-01-01T00:00:00.000Z');
      INSERT INTO chatgpt_connection_events (id,user_id,event_type,issuer,subject,client_id,details,created_at)
        VALUES ('legacy-audit','deleted-user','disconnected','https://auth.openai.com','subject','client','{}','2026-01-01T00:00:00.000Z');
      CREATE TABLE agent_jobs (
        id TEXT PRIMARY KEY,
        workspace_id TEXT NOT NULL,
        project_id TEXT,
        task_id TEXT,
        connection_id TEXT NOT NULL,
        type TEXT NOT NULL,
        status TEXT NOT NULL,
        prompt TEXT NOT NULL DEFAULT '',
        input TEXT NOT NULL DEFAULT '{}',
        output TEXT,
        proposed_actions TEXT,
        error TEXT,
        created_by TEXT,
        approved_by TEXT,
        approved_at TEXT,
        created_at TEXT NOT NULL,
        started_at TEXT,
        completed_at TEXT
      );
    `);
    legacy.close();

    process.env.DATABASE_URL = databaseUrl;
    process.env.SEED_DEMO = "false";
    const { many, one, ready, run } = await import("../lib/db");
    await ready();

    const columns = new Set((await many<{ name: string }>("PRAGMA table_info(agent_jobs)")).map((column) => column.name));
    for (const column of [
      "attempt_count",
      "max_attempts",
      "next_attempt_at",
      "lease_expires_at",
      "callback_deadline_at",
      "progress",
      "progress_message",
      "approval_lock",
      "approval_lock_token",
      "approval_lock_expires_at",
      "input_tokens",
      "output_tokens",
      "total_tokens",
      "estimated_cost_usd",
    ]) {
      assert.ok(columns.has(column), `missing additive agent_jobs column: ${column}`);
    }

    await run(
      "INSERT INTO agent_jobs (id,workspace_id,connection_id,type,status,prompt,input,created_at) VALUES (?,?,?,?,?,?,?,?)",
      ["legacy-job", "workspace", "connection", "test", "awaiting_approval", "legacy prompt", "{}", new Date().toISOString()],
    );
    const migrated = await one<{ approval_lock: number; approval_lock_token: string | null; approval_lock_expires_at: string | null }>(
      "SELECT approval_lock,approval_lock_token,approval_lock_expires_at FROM agent_jobs WHERE id=?",
      ["legacy-job"],
    );
    assert.deepEqual(migrated, { approval_lock: 0, approval_lock_token: null, approval_lock_expires_at: null });

    const auditForeignKeys = await many<{ table: string }>("PRAGMA foreign_key_list(chatgpt_connection_events)");
    assert.ok(!auditForeignKeys.some((foreignKey) => foreignKey.table === "users"), "lifecycle audit must survive user/connection removal");
    await run("DELETE FROM users WHERE id='deleted-user'");
    const audit = await one<{ user_id: string; event_type: string }>("SELECT user_id,event_type FROM chatgpt_connection_events WHERE id='legacy-audit'");
    assert.deepEqual(audit, { user_id: "deleted-user", event_type: "disconnected" });
    console.log("✓ legacy agent-job schema and ChatGPT lifecycle-audit migrations are non-destructive");
  } finally {
    try { legacy.close(); } catch { /* already closed */ }
    await rm(directory, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
