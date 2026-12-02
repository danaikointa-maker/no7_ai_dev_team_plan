import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { batch, id, many, now, one, run } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { getTaskAccess, getTaskDetail, isColumn, logActivity, notify, validateAssignees } from "@/lib/tasks";
import { fileCleanupStatement, processFileCleanupBatch } from "@/lib/file-cleanup";

const schema = z.object({
  title: z.string().trim().min(1).max(300).optional(),
  description: z.string().max(20_000).optional(),
  column: z.enum(["backlog", "progress", "review", "done"]).optional(),
  tags: z.array(z.string().trim().min(1).max(30)).max(8).optional(),
  dueDate: z.string().date().nullable().optional(),
  startDate: z.string().date().nullable().optional(),
  priority: z.enum(["high", "urgent"]).nullable().optional(),
  points: z.number().int().min(0).max(100).nullable().optional(),
  progress: z.number().int().min(0).max(100).optional(),
  position: z.number().finite().optional(),
  assigneeIds: z.array(z.string()).max(30).optional(),
  dependencyIds: z.array(z.string()).max(30).optional(),
});

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { id: taskId } = await params;
    await getTaskAccess(user.id, taskId);
    return ok(await getTaskDetail(taskId));
  } catch (error) {
    return errorResponse(error);
  }
}

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id: taskId } = await params;
    const access = await getTaskAccess(user.id, taskId);
    const input = await body(request, schema);
    const current = await getTaskDetail(taskId);
    if (input.assigneeIds) await validateAssignees(access.workspace_id, input.assigneeIds);
    if (input.dependencyIds) {
      const dependencyIds = [...new Set(input.dependencyIds)];
      if (dependencyIds.includes(taskId)) return fail(422, "งานไม่สามารถขึ้นกับตัวเองได้");
      if (dependencyIds.length) {
        const placeholders = dependencyIds.map(() => "?").join(",");
        const dependencies = await one<{ count: number }>(
          `SELECT COUNT(*) AS count FROM tasks WHERE project_id=? AND id IN (${placeholders})`,
          [access.project_id, ...dependencyIds],
        );
        if (Number(dependencies?.count) !== dependencyIds.length) return fail(422, "Dependency ต้องอยู่ในโปรเจกต์เดียวกันและต้องไม่เกิดวงจร");

        // A new T -> D edge is invalid when D already reaches T. UNION (rather
        // than UNION ALL) keeps this query finite even if a legacy database has
        // a cycle from before this validation existed.
        const cycle = await one<{ count: number }>(
          `WITH RECURSIVE dependency_tree(id) AS (
             SELECT depends_on_id FROM task_dependencies WHERE task_id IN (${placeholders})
             UNION
             SELECT d.depends_on_id FROM task_dependencies d JOIN dependency_tree tree ON d.task_id=tree.id
           )
           SELECT COUNT(*) AS count FROM dependency_tree WHERE id=?`,
          [...dependencyIds, taskId],
        );
        if (Number(cycle?.count)) return fail(422, "Dependency ต้องอยู่ในโปรเจกต์เดียวกันและต้องไม่เกิดวงจร");
      }
    }
    const timestamp = now();
    const fields: string[] = [];
    const values: unknown[] = [];
    const mapping = { title: "title", description: "description", column: "column_id", dueDate: "due_date", startDate: "start_date", priority: "priority", points: "points", progress: "progress", position: "position" } as const;
    for (const [key, column] of Object.entries(mapping)) {
      if (key in input) {
        fields.push(`${column}=?`);
        values.push(input[key as keyof typeof input] ?? null);
      }
    }
    if (input.tags) {
      fields.push("tags=?");
      values.push(JSON.stringify(input.tags));
    }
    if (input.column === "done" && !("progress" in input)) fields.push("progress=100");
    if (fields.length) {
      fields.push("updated_at=?");
      values.push(timestamp, taskId);
      await run(`UPDATE tasks SET ${fields.join(",")} WHERE id=?`, values);
    }
    const statements: { sql: string; args?: unknown[] }[] = [];
    if (input.assigneeIds) {
      statements.push({ sql: "DELETE FROM task_assignees WHERE task_id=?", args: [taskId] });
      statements.push(...input.assigneeIds.map((userId) => ({ sql: "INSERT INTO task_assignees (task_id,user_id) VALUES (?,?)", args: [taskId, userId] })));
    }
    if (input.dependencyIds) {
      statements.push({ sql: "DELETE FROM task_dependencies WHERE task_id=?", args: [taskId] });
      statements.push(...[...new Set(input.dependencyIds)].map((dependencyId) => ({ sql: "INSERT INTO task_dependencies (task_id,depends_on_id) VALUES (?,?)", args: [taskId, dependencyId] })));
    }
    if (input.column && input.column !== current.column && isColumn(input.column)) {
      statements.push({ sql: "INSERT INTO task_status_events (id,task_id,from_column,to_column,points,actor_id,created_at) VALUES (?,?,?,?,?,?,?)", args: [id("evt"), taskId, current.column, input.column, input.points ?? current.points ?? 0, user.id, timestamp] });
    }
    if (statements.length) await batch(statements);
    if (input.column && input.column !== current.column) {
      await logActivity({ workspaceId: access.workspace_id, projectId: access.project_id, taskId, actorId: user.id, type: "task.moved", text: `ย้าย ${current.key} ไป ${columnName(input.column)}`, metadata: { from: current.column, to: input.column } });
    } else {
      await logActivity({ workspaceId: access.workspace_id, projectId: access.project_id, taskId, actorId: user.id, type: "task.updated", text: `แก้ไข ${current.key}` });
    }
    if (input.assigneeIds) {
      const added = input.assigneeIds.filter((userId) => !current.assignees.includes(userId));
      await Promise.all(added.map((userId) => notify({ userId, actorId: user.id, type: "assigned", title: "คุณได้รับมอบหมายงาน", body: current.title, link: `/?project=${access.project_id}&task=${taskId}` })));
    }
    return ok(await getTaskDetail(taskId));
  } catch (error) {
    return errorResponse(error);
  }
}

export async function DELETE(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id: taskId } = await params;
    const access = await getTaskAccess(user.id, taskId);
    const task = await getTaskDetail(taskId);
    const attachments = await many<{ storage_key: string }>("SELECT storage_key FROM attachments WHERE task_id=?", [taskId]);
    await batch([
      ...attachments.map((file) => fileCleanupStatement(file.storage_key, "task_deleted")),
      { sql: "DELETE FROM tasks WHERE id=?", args: [taskId] },
    ]);
    // The DB deletion is the source of truth; physical deletion is queued and
    // retried rather than returning a false error after a successful task delete.
    void processFileCleanupBatch(5).catch((cleanupError) => console.error("Unable to process file cleanup", cleanupError));
    await logActivity({ workspaceId: access.workspace_id, projectId: access.project_id, actorId: user.id, type: "task.deleted", text: `ลบ ${task.key} “${task.title}”` });
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}

function columnName(column: string) {
  return ({ backlog: "Backlog", progress: "In progress", review: "Review", done: "Done" } as Record<string, string>)[column] ?? column;
}