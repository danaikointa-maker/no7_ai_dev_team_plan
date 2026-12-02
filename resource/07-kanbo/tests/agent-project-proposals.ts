import assert from "node:assert/strict";
import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

async function main() {
  const directory = await mkdtemp(path.join(os.tmpdir(), "kanbo-agent-project-proposals-"));
  const originalEnv = { ...process.env };
  try {
    Object.assign(process.env, {
      DATABASE_URL: `file:${path.join(directory, "kanbo.db")}`,
      SEED_DEMO: "false",
      NODE_ENV: "test",
      TEST_AGENT_CONNECTORS: "true",
    });

    const { now, one, ready, run } = await import("../lib/db");
    const { approveAgentJob, normalizeAgentOutput, receiveAgentWebhook, startAgentJob } = await import("../lib/agents");
    const { tokenHash } = await import("../lib/auth");
    await ready();
    const timestamp = now();

    const users = [
      ["usr_owner", "owner@example.test", "Owner", "owner"],
      ["usr_admin", "admin@example.test", "Admin", "admin"],
      ["usr_member", "member@example.test", "Member", "member"],
      ["usr_outside", "outside@example.test", "Outside", null],
    ] as const;
    for (const [id, email, name] of users) {
      await run("INSERT INTO users (id,email,name,password_hash,created_at,updated_at) VALUES (?,?,?,?,?,?)", [id, email, name, "not-used", timestamp, timestamp]);
    }
    await run("INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", ["wsp_projects", "Project Proposal Workspace", timestamp, timestamp]);
    for (const [userId, , , role] of users) {
      if (role) await run("INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)", ["wsp_projects", userId, role, timestamp]);
    }
    await run(
      "INSERT INTO agent_connections (id,workspace_id,name,provider,enabled,config,created_by,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
      ["agc_project", "wsp_projects", "Test local agent", "local", 1, JSON.stringify({ model: "test-model" }), "usr_owner", timestamp, timestamp],
    );

    const projectAction = {
      type: "create_project" as const,
      name: "Office onboarding pilot",
      keyPrefix: "ONB",
      tone: "mint" as const,
      sprint: "Pilot sprint",
      startDate: "2026-12-01",
      endDate: "2026-12-31",
      initialTasks: [
        { title: "Prepare welcome pack", description: "Draft a small welcome package.", tags: ["People"], assigneeIds: ["usr_member"] },
        { title: "Book kickoff", column: "progress" as const, points: 3, assigneeIds: ["usr_admin"] },
      ],
    };
    const output = normalizeAgentOutput({ summary: "Proposed a reviewed onboarding project", actions: [projectAction] });
    assert.equal(output.actions.length, 1);
    assert.equal(output.actions[0].type, "create_project");

    // A member cannot start the special workspace-level proposal path, even
    // when calling the domain helper directly rather than the protected route.
    await assert.rejects(
      () => startAgentJob("wsp_projects", "usr_member", { connectionId: "agc_project", proposalScope: "workspace_project", prompt: "Create a project" }),
      /Owner|Admin/,
    );
    await assert.rejects(
      () => startAgentJob("wsp_projects", "usr_owner", { connectionId: "agc_project", proposalScope: "workspace_project", projectId: "prj_existing", prompt: "Create a project" }),
      /ต้องไม่มี projectId หรือ taskId/,
    );

    const queued = await startAgentJob("wsp_projects", "usr_owner", {
      connectionId: "agc_project",
      proposalScope: "workspace_project",
      prompt: "Propose an onboarding project and its first tasks",
    });
    assert.equal(queued.type, "agent.project_proposal");
    assert.equal(queued.projectId, null);
    // Storing model output is not a side effect: no project exists until a
    // separate Owner/Admin approval acquires the existing compare-and-set lock.
    await run(
      "UPDATE agent_jobs SET status='awaiting_approval',output=?,proposed_actions=?,progress=100,progress_message=? WHERE id=?",
      [JSON.stringify(output), JSON.stringify(output.actions), "รอตรวจ", queued.id],
    );
    const beforeApproval = await one<{ count: number }>("SELECT COUNT(*) AS count FROM projects WHERE workspace_id=?", ["wsp_projects"]);
    assert.equal(Number(beforeApproval?.count), 0);
    await assert.rejects(() => approveAgentJob("wsp_projects", queued.id, "usr_member"), /Owner|Admin/);

    // Two managers racing to approve the same project can never create it
    // twice: one wins the existing approval lease and the other gets 409/422.
    const approvalResults = await Promise.allSettled([
      approveAgentJob("wsp_projects", queued.id, "usr_owner"),
      approveAgentJob("wsp_projects", queued.id, "usr_admin"),
    ]);
    assert.equal(approvalResults.filter((result) => result.status === "fulfilled").length, 1);
    assert.equal(approvalResults.filter((result) => result.status === "rejected").length, 1);

    const createdProject = await one<{ id: string; name: string; key_prefix: string; task_seq: number; tone: string; sprint: string }>(
      "SELECT id,name,key_prefix,task_seq,tone,sprint FROM projects WHERE workspace_id=?",
      ["wsp_projects"],
    );
    assert.ok(createdProject);
    assert.equal(createdProject.name, projectAction.name);
    assert.equal(createdProject.key_prefix, "ONB");
    assert.equal(Number(createdProject.task_seq), 2);
    assert.equal(createdProject.tone, "mint");
    assert.equal(createdProject.sprint, "Pilot sprint");
    const createdTasks = await (await import("../lib/db")).many<{ id: string; number: number; title: string; column_id: string }>(
      "SELECT id,number,title,column_id FROM tasks WHERE project_id=? ORDER BY number",
      [createdProject.id],
    );
    assert.deepEqual(createdTasks.map((task) => [Number(task.number), task.title, task.column_id]), [
      [1, "Prepare welcome pack", "backlog"],
      [2, "Book kickoff", "progress"],
    ]);
    const assignments = await (await import("../lib/db")).many<{ task_id: string; user_id: string }>(
      "SELECT task_id,user_id FROM task_assignees WHERE task_id IN (?,?) ORDER BY task_id,user_id",
      createdTasks.map((task) => task.id),
    );
    assert.deepEqual(assignments.map((row) => row.user_id).sort(), ["usr_admin", "usr_member"]);
    const audit = await (await import("../lib/db")).many<{ type: string }>(
      "SELECT type FROM activities WHERE project_id=? ORDER BY created_at",
      [createdProject.id],
    );
    assert.ok(audit.some((entry) => entry.type === "agent.action.created_project"));
    assert.equal(audit.filter((entry) => entry.type === "agent.action.created_project_task").length, 2);
    const applied = await one<{ status: string; approved_by: string | null }>("SELECT status,approved_by FROM agent_jobs WHERE id=?", [queued.id]);
    assert.equal(applied?.status, "applied");
    assert.ok(["usr_owner", "usr_admin"].includes(applied?.approved_by ?? ""));

    // A normal project-scoped job cannot upgrade itself into a project creator
    // merely by returning a different action in model output.
    await run(
      "INSERT INTO projects (id,workspace_id,name,key_prefix,tone,sprint,position,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
      ["prj_existing", "wsp_projects", "Existing scoped project", "EXI", "peach", "Sprint 1", 99, timestamp, timestamp],
    );
    const ordinary = await startAgentJob("wsp_projects", "usr_owner", {
      connectionId: "agc_project",
      projectId: "prj_existing",
      prompt: "Work only inside the existing project",
    });
    await run("UPDATE agent_jobs SET status='awaiting_approval',output=?,proposed_actions=? WHERE id=?", [JSON.stringify(output), JSON.stringify(output.actions), ordinary.id]);
    await assert.rejects(() => approveAgentJob("wsp_projects", ordinary.id, "usr_owner"), /ไม่ได้เริ่มในโหมดเสนอสร้างโปรเจกต์/);
    const afterOrdinary = await one<{ count: number }>("SELECT COUNT(*) AS count FROM projects WHERE workspace_id=?", ["wsp_projects"]);
    assert.equal(Number(afterOrdinary?.count), 2);

    // Invalid initial assignments are checked against the workspace before the
    // atomic write batch, so an approved-looking proposal cannot leak a project
    // or task to an outside user.
    const invalidOutput = normalizeAgentOutput({
      summary: "Unsafe assignee should be rejected",
      actions: [{ ...projectAction, name: "Must not exist", initialTasks: [{ title: "Outside assignment", assigneeIds: ["usr_outside"] }] }],
    });
    const invalid = await startAgentJob("wsp_projects", "usr_admin", {
      connectionId: "agc_project",
      proposalScope: "workspace_project",
      prompt: "Propose a project",
    });
    await run("UPDATE agent_jobs SET status='awaiting_approval',output=?,proposed_actions=? WHERE id=?", [JSON.stringify(invalidOutput), JSON.stringify(invalidOutput.actions), invalid.id]);
    await assert.rejects(() => approveAgentJob("wsp_projects", invalid.id, "usr_owner"), /ผู้รับผิดชอบบางคน/);
    const afterInvalid = await one<{ count: number }>("SELECT COUNT(*) AS count FROM projects WHERE workspace_id=?", ["wsp_projects"]);
    assert.equal(Number(afterInvalid?.count), 2);

    // A standalone inbound webhook is never allowed to enqueue a project
    // creation proposal; only a manager-started typed job can reach approval.
    await run(
      "INSERT INTO agent_connections (id,workspace_id,name,provider,enabled,config,inbound_token_hash,created_by,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
      ["agc_webhook", "wsp_projects", "Webhook", "webhook", 1, "{}", tokenHash("webhook-project-token"), "usr_owner", timestamp, timestamp],
    );
    await assert.rejects(
      () => receiveAgentWebhook("agc_webhook", "webhook-project-token", { summary: "Create a project", actions: [projectAction] }),
      /ไม่ได้เริ่มในโหมดเสนอสร้างโปรเจกต์/,
    );
    const afterWebhook = await one<{ count: number }>("SELECT COUNT(*) AS count FROM projects WHERE workspace_id=?", ["wsp_projects"]);
    assert.equal(Number(afterWebhook?.count), 2);

    // Simulate the narrow crash window after the atomic project batch commits
    // but before its HTTP request updates the job state. The next approval
    // lease must adopt the durable marker instead of replaying creation.
    const recovery = await startAgentJob("wsp_projects", "usr_owner", {
      connectionId: "agc_project",
      proposalScope: "workspace_project",
      prompt: "Recover an already committed project proposal",
    });
    await run("UPDATE agent_jobs SET status='awaiting_approval',output=?,proposed_actions=? WHERE id=?", [JSON.stringify(output), JSON.stringify(output.actions), recovery.id]);
    await run(
      "INSERT INTO projects (id,workspace_id,name,key_prefix,tone,sprint,position,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
      ["prj_recovered", "wsp_projects", "Already committed recovery", "REC", "sky", "Sprint 1", 100, timestamp, timestamp],
    );
    await run("INSERT INTO agent_project_applications (job_id,project_id,applied_at) VALUES (?,?,?)", [recovery.id, "prj_recovered", timestamp]);
    const recovered = await approveAgentJob("wsp_projects", recovery.id, "usr_admin");
    assert.equal(recovered.job.status, "applied");
    assert.deepEqual(recovered.applied, [{ type: "create_project", id: "prj_recovered" }]);
    const afterRecovery = await one<{ count: number }>("SELECT COUNT(*) AS count FROM projects WHERE workspace_id=?", ["wsp_projects"]);
    assert.equal(Number(afterRecovery?.count), 3);

    console.log("✓ manager-only, approval-only project proposals create one auditable workspace project with reviewed initial tasks");
    console.log("✓ concurrent approvals, stale-lease recovery, ordinary jobs, outside assignees, and inbound webhooks cannot create extra projects");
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
