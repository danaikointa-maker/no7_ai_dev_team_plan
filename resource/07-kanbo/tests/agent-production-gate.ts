import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

/**
 * A persisted pre-hardening connection must not bypass the production connector
 * gate merely because an operator left a legacy test flag in the environment.
 */
async function main() {
  const directory = await mkdtemp(path.join(os.tmpdir(), "kanbo-agent-production-gate-"));
  const originalEnv = { ...process.env };
  try {
    Object.assign(process.env, {
      DATABASE_URL: `file:${path.join(directory, "kanbo.db")}`,
      SEED_DEMO: "false",
      NODE_ENV: "production",
      TEST_AGENT_CONNECTORS: "true",
    });
    const { now, one, ready, run } = await import("../lib/db");
    const { startAgentJob } = await import("../lib/agents");
    await ready();
    const timestamp = now();
    await run("INSERT INTO users (id,email,name,password_hash,created_at,updated_at) VALUES (?,?,?,?,?,?)", ["usr_gate", "gate@example.test", "Gate Test", "not-used", timestamp, timestamp]);
    await run("INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", ["wsp_gate", "Gate Workspace", timestamp, timestamp]);
    await run("INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)", ["wsp_gate", "usr_gate", "owner", timestamp]);
    // Deliberately bypass the current create/update API, as a migration would:
    // this row represents a legacy API-key connector stored before the gate.
    await run(
      "INSERT INTO agent_connections (id,workspace_id,name,provider,enabled,config,created_by,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
      ["agc_legacy", "wsp_gate", "Legacy API key", "openai", 1, JSON.stringify({ model: "legacy-model", authSource: "api_key", apiKeyEnv: "LEGACY_PROVIDER_KEY" }), "usr_gate", timestamp, timestamp],
    );

    await assert.rejects(
      () => startAgentJob("wsp_gate", "usr_gate", { connectionId: "agc_legacy", prompt: "This legacy connector must never reach the queue" }),
      /ไม่มี API-key หรือ local-model fallback/,
    );
    const queued = await one<{ count: number }>("SELECT COUNT(*) AS count FROM agent_jobs WHERE connection_id=?", ["agc_legacy"]);
    assert.equal(Number(queued?.count), 0);
    console.log("✓ persisted legacy agent connections cannot enter a production job queue");
  } finally {
    for (const key of Object.keys(process.env)) if (!(key in originalEnv)) delete process.env[key];
    Object.assign(process.env, originalEnv);
    await rm(directory, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
