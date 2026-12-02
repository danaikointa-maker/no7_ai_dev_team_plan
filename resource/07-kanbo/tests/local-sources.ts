import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, rm, symlink, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

async function main() {
  const directory = await mkdtemp(path.join(os.tmpdir(), "kanbo-local-sources-"));
  const source = path.join(directory, "legacy-crm");
  const outside = path.join(directory, "outside-secret.txt");
  const originalEnv = { ...process.env };
  try {
    await mkdir(path.join(source, "src"), { recursive: true });
    await mkdir(path.join(source, "node_modules", "ignored"), { recursive: true });
    await writeFile(path.join(source, "package.json"), JSON.stringify({
      name: "legacy-crm",
      scripts: {
        test: "node -e \"require('node:fs').writeFileSync('must-not-run.txt','unsafe')\"",
        lint: "eslint .",
      },
    }, null, 2));
    await writeFile(path.join(source, "README.md"), "# Legacy CRM\n");
    await writeFile(path.join(source, ".env"), "SUPER_SECRET=do-not-read\n");
    await writeFile(path.join(source, "node_modules", "ignored", "package.json"), "{\"name\":\"ignored\"}");
    await writeFile(path.join(source, "src", "legacy.ts"), "// TODO: validate legacy import\n// FIXME: handling is incomplete\nexport const active = true;\n");
    await writeFile(outside, "OUTSIDE_SECRET=do-not-read\n");
    try { await symlink(outside, path.join(source, "src", "outside-link")); } catch { /* Symlink creation needs elevated privileges on some Windows hosts. */ }

    Object.assign(process.env, {
      DATABASE_URL: `file:${path.join(directory, "kanbo.db")}`,
      SEED_DEMO: "false",
      NODE_ENV: "test",
      KANBO_LOCAL_SOURCE_TEST_MODE: "true",
    });

    const { many, now, one, ready, run } = await import("../lib/db");
    const {
      approveLocalSourcePlan,
      createLocalSourcePlan,
      getLocalSourceDetail,
      localSourceRuntimeStatus,
      registerLocalSource,
      scanLocalSource,
    } = await import("../lib/local-sources");
    await ready();
    assert.equal(localSourceRuntimeStatus().available, true);
    const timestamp = now();

    for (const [id, email, name] of [
      ["usr_owner", "owner@example.test", "Owner"],
      ["usr_admin", "admin@example.test", "Admin"],
      ["usr_member", "member@example.test", "Member"],
    ] as const) {
      await run("INSERT INTO users (id,email,name,password_hash,created_at,updated_at) VALUES (?,?,?,?,?,?)", [id, email, name, "not-used", timestamp, timestamp]);
    }
    await run("INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", ["wsp_local", "Local Source Workspace", timestamp, timestamp]);
    for (const [userId, role] of [["usr_owner", "owner"], ["usr_admin", "admin"], ["usr_member", "member"]] as const) {
      await run("INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)", ["wsp_local", userId, role, timestamp]);
    }
    await run(
      "INSERT INTO projects (id,workspace_id,name,key_prefix,tone,sprint,position,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
      ["prj_legacy", "wsp_local", "Legacy continuation", "LEG", "sky", "Sprint 1", 0, timestamp, timestamp],
    );

    await assert.rejects(
      () => registerLocalSource("wsp_local", "usr_member", { path: source, displayName: "Not allowed" }),
      /Owner|Admin/,
    );

    const registered = await registerLocalSource("wsp_local", "usr_owner", { path: source, displayName: "Legacy CRM" });
    assert.equal(registered.displayName, "Legacy CRM");
    assert.ok(!JSON.stringify(registered).includes(source), "server-side source path must not leak to the DTO");

    const scan = await scanLocalSource("wsp_local", registered.id, "usr_owner");
    assert.ok(scan.summary.manifests.includes("package.json"));
    assert.ok(scan.summary.detectedScripts.includes("npm test"));
    assert.ok(scan.summary.markers.files.some((file) => file.path === "src/legacy.ts" && file.todo === 1 && file.fixme === 1));
    assert.equal(JSON.stringify(scan.summary).includes("SUPER_SECRET"), false, "secret file content must never be stored in a scan");
    await assert.rejects(() => readFile(path.join(source, "must-not-run.txt")), /ENOENT/, "scanner must not execute package scripts");

    const draft = await createLocalSourcePlan("wsp_local", registered.id, "usr_owner", {
      scanId: scan.id,
      destination: { kind: "existing", projectId: "prj_legacy" },
    });
    assert.equal(draft.status, "draft");
    assert.ok(draft.tasks.length >= 2);
    assert.ok(draft.tasks.every((task) => task.assigneeIds.includes("usr_member")), "load-based suggestions should use available members");
    const before = await one<{ count: number }>("SELECT COUNT(*) AS count FROM tasks WHERE project_id=?", ["prj_legacy"]);
    assert.equal(Number(before?.count), 0, "draft planning must not create tasks");

    // Changing a tracked source file invalidates the plan. Approval must fail
    // closed rather than applying a plan built from stale source metadata.
    await writeFile(path.join(source, "src", "legacy.ts"), "// TODO: changed after scan\nexport const active = false;\n");
    await assert.rejects(() => approveLocalSourcePlan("wsp_local", draft.id, "usr_admin"), /Source เปลี่ยนหลังจาก scan/);
    const staleDetail = await getLocalSourceDetail("wsp_local", registered.id, "usr_owner");
    assert.equal(staleDetail.plans.find((plan) => plan.id === draft.id)?.status, "stale");

    const refreshedScan = await scanLocalSource("wsp_local", registered.id, "usr_owner");
    const approvedDraft = await createLocalSourcePlan("wsp_local", registered.id, "usr_owner", {
      scanId: refreshedScan.id,
      destination: { kind: "existing", projectId: "prj_legacy" },
    });
    const approvals = await Promise.allSettled([
      approveLocalSourcePlan("wsp_local", approvedDraft.id, "usr_owner"),
      approveLocalSourcePlan("wsp_local", approvedDraft.id, "usr_admin"),
    ]);
    assert.equal(approvals.filter((result) => result.status === "fulfilled").length, 1, "only one manager may apply a draft plan");
    assert.equal(approvals.filter((result) => result.status === "rejected").length, 1, "the concurrent approval must be rejected rather than replayed");

    const applied = await one<{ project_id: string; task_ids: string }>("SELECT project_id,task_ids FROM local_source_plan_applications WHERE plan_id=?", [approvedDraft.id]);
    assert.ok(applied);
    assert.equal(applied?.project_id, "prj_legacy");
    const createdTasks = await many<{ id: string; title: string; column_id: string }>("SELECT id,title,column_id FROM tasks WHERE project_id=? ORDER BY number", ["prj_legacy"]);
    assert.equal(createdTasks.length, approvedDraft.tasks.length, "approved plan creates each draft task exactly once");
    assert.ok(createdTasks.every((task) => task.column_id === "backlog"), "plans never pretend that work already started");
    const assignments = await many<{ user_id: string }>("SELECT user_id FROM task_assignees ORDER BY user_id", []);
    assert.equal(assignments.length, approvedDraft.tasks.length);
    assert.ok(assignments.every((item) => item.user_id === "usr_member"));

    const repeat = await approveLocalSourcePlan("wsp_local", approvedDraft.id, "usr_admin");
    assert.equal(repeat.applied.taskIds.length, approvedDraft.tasks.length, "post-commit recovery returns the durable application rather than creating duplicates");
    const afterRepeat = await one<{ count: number }>("SELECT COUNT(*) AS count FROM tasks WHERE project_id=?", ["prj_legacy"]);
    assert.equal(Number(afterRepeat?.count), approvedDraft.tasks.length);

    // Choosing a destination is mandatory on every plan. A new-project
    // destination remains a reviewed proposal and creates its project/tasks in
    // the same durable plan-application batch only after approval.
    const newProjectDraft = await createLocalSourcePlan("wsp_local", registered.id, "usr_owner", {
      scanId: refreshedScan.id,
      destination: { kind: "new", project: { name: "Legacy CRM hardening", keyPrefix: "LCH", tone: "mint", sprint: "Repair sprint", startDate: null, endDate: null } },
    });
    const newProjectApplied = await approveLocalSourcePlan("wsp_local", newProjectDraft.id, "usr_owner");
    const newProject = await one<{ name: string; task_seq: number }>("SELECT name,task_seq FROM projects WHERE id=?", [newProjectApplied.applied.projectId]);
    assert.equal(newProject?.name, "Legacy CRM hardening");
    assert.equal(Number(newProject?.task_seq), newProjectDraft.tasks.length);
    const newProjectTasks = await one<{ count: number }>("SELECT COUNT(*) AS count FROM tasks WHERE project_id=?", [newProjectApplied.applied.projectId]);
    assert.equal(Number(newProjectTasks?.count), newProjectDraft.tasks.length);

    console.log("✓ Local Source register/scan is owner-admin-only, read-only, bounded, and does not expose or execute source content");
    console.log("✓ Local Source plans are destination-explicit, stale-safe, reviewed, idempotent, and create backlog tasks only after approval");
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
