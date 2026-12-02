import { z } from "zod";
import { requireProject, requireUser } from "@/lib/auth";
import { batch, id, now, one } from "@/lib/db";
import { body, created, errorResponse, verifyMutation } from "@/lib/http";
import { getTaskDetail, logActivity, notify, validateAssignees } from "@/lib/tasks";

const schema = z.object({
  projectId: z.string().min(1),
  title: z.string().trim().min(1).max(300),
  description: z.string().max(20_000).default(""),
  column: z.enum(["backlog", "progress", "review", "done"]).default("backlog"),
  tags: z.array(z.string().trim().min(1).max(30)).max(8).default([]),
  dueDate: z.string().date().nullable().optional(),
  startDate: z.string().date().nullable().optional(),
  priority: z.enum(["high", "urgent"]).nullable().optional(),
  points: z.number().int().min(0).max(100).nullable().optional(),
  assigneeIds: z.array(z.string()).max(30).default([]),
  checklist: z.array(z.string().trim().min(1).max(300)).max(50).default([]),
});

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, schema);
    const access = await requireProject(user.id, input.projectId);
    await validateAssignees(access.workspace_id, input.assigneeIds);
    const sequence = await one<{ task_seq: number }>("UPDATE projects SET task_seq=task_seq+1,updated_at=? WHERE id=? RETURNING task_seq", [now(), input.projectId]);
    if (!sequence) throw new Error("Cannot allocate task number");
    const taskId = id("tsk");
    const timestamp = now();
    const position = Date.now();
    const statements = [
      {
        sql: `INSERT INTO tasks (id,project_id,number,title,description,column_id,tags,due_date,start_date,priority,points,progress,position,created_by,created_at,updated_at)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
        args: [taskId, input.projectId, Number(sequence.task_seq), input.title, input.description, input.column, JSON.stringify(input.tags), input.dueDate ?? null, input.startDate ?? null, input.priority ?? null, input.points ?? null, input.column === "done" ? 100 : 0, position, user.id, timestamp, timestamp],
      },
      ...input.assigneeIds.map((userId) => ({ sql: "INSERT INTO task_assignees (task_id,user_id) VALUES (?,?)", args: [taskId, userId] })),
      ...input.checklist.map((title, index) => ({ sql: "INSERT INTO checklist_items (id,task_id,title,done,position,created_at) VALUES (?,?,?,0,?,?)", args: [id("chk"), taskId, title, index, timestamp] })),
      ...(input.column !== "backlog" ? [{ sql: "INSERT INTO task_status_events (id,task_id,from_column,to_column,points,actor_id,created_at) VALUES (?,?,?,?,?,?,?)", args: [id("evt"), taskId, null, input.column, input.points ?? 0, user.id, timestamp] }] : []),
    ];
    await batch(statements);
    await logActivity({ workspaceId: access.workspace_id, projectId: input.projectId, taskId, actorId: user.id, type: "task.created", text: `สร้างงาน “${input.title}”` });
    await Promise.all(input.assigneeIds.map((userId) => notify({ userId, actorId: user.id, type: "assigned", title: "คุณได้รับมอบหมายงานใหม่", body: input.title, link: `/?project=${input.projectId}&task=${taskId}` })));
    return created(await getTaskDetail(taskId));
  } catch (error) {
    return errorResponse(error);
  }
}