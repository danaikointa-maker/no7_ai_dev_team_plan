import { AuthError } from "./auth";
import { id, many, now, one, run } from "./db";

export type TaskRow = {
  id: string;
  project_id: string;
  number: number;
  title: string;
  description: string;
  column_id: "backlog" | "progress" | "review" | "done";
  tags: string;
  due_date: string | null;
  start_date: string | null;
  priority: "high" | "urgent" | null;
  points: number | null;
  progress: number;
  position: number;
  created_by: string | null;
  created_at: string;
  updated_at: string;
};

export async function getTaskAccess(userId: string, taskId: string) {
  const access = await one<{ task_id: string; project_id: string; workspace_id: string; role: string }>(
    `SELECT t.id AS task_id,t.project_id,p.workspace_id,m.role
     FROM tasks t JOIN projects p ON p.id=t.project_id
     JOIN workspace_members m ON m.workspace_id=p.workspace_id
     WHERE t.id=? AND m.user_id=?`,
    [taskId, userId],
  );
  if (!access) throw new AuthError(404, "ไม่พบงาน หรือคุณไม่มีสิทธิ์เข้าถึง");
  return access;
}

export async function listProjectTasks(projectId: string) {
  const tasks = await many<TaskRow & { key_prefix: string }>(
    `SELECT t.*,p.key_prefix FROM tasks t JOIN projects p ON p.id=t.project_id
     WHERE t.project_id=? ORDER BY t.position,t.created_at`,
    [projectId],
  );
  if (!tasks.length) return [];
  const taskIds = tasks.map((task) => task.id);
  const placeholders = taskIds.map(() => "?").join(",");
  const [assignees, checklists, dependencies, comments, attachments] = await Promise.all([
    many<{ task_id: string; user_id: string }>(`SELECT task_id,user_id FROM task_assignees WHERE task_id IN (${placeholders})`, taskIds),
    many<{ id: string; task_id: string; title: string; done: number; position: number }>(`SELECT * FROM checklist_items WHERE task_id IN (${placeholders}) ORDER BY position`, taskIds),
    many<{ task_id: string; depends_on_id: string }>(`SELECT task_id,depends_on_id FROM task_dependencies WHERE task_id IN (${placeholders})`, taskIds),
    many<{ task_id: string; count: number }>(`SELECT task_id,COUNT(*) AS count FROM comments WHERE task_id IN (${placeholders}) GROUP BY task_id`, taskIds),
    many<{ task_id: string; count: number }>(`SELECT task_id,COUNT(*) AS count FROM attachments WHERE task_id IN (${placeholders}) GROUP BY task_id`, taskIds),
  ]);
  return tasks.map((task) => {
    const items = checklists.filter((item) => item.task_id === task.id);
    return {
      id: task.id,
      key: `${task.key_prefix}-${task.number}`,
      title: task.title,
      description: task.description,
      column: task.column_id,
      tags: safeTags(task.tags),
      dueDate: task.due_date,
      startDate: task.start_date,
      dueTone: dueTone(task.due_date, task.column_id),
      priority: task.priority,
      points: task.points,
      progress: task.progress,
      position: task.position,
      assignees: assignees.filter((item) => item.task_id === task.id).map((item) => item.user_id),
      checklist: [items.filter((item) => Number(item.done)).length, items.length] as [number, number],
      checklistItems: items.map((item) => ({ id: item.id, title: item.title, done: Boolean(Number(item.done)), position: item.position })),
      dependencies: dependencies.filter((item) => item.task_id === task.id).map((item) => item.depends_on_id),
      comments: Number(comments.find((item) => item.task_id === task.id)?.count ?? 0),
      files: Number(attachments.find((item) => item.task_id === task.id)?.count ?? 0),
      createdAt: task.created_at,
      updatedAt: task.updated_at,
    };
  });
}

export async function getTaskDetail(taskId: string) {
  const task = await one<TaskRow & { key_prefix: string; project_name: string; workspace_id: string }>(
    `SELECT t.*,p.key_prefix,p.name AS project_name,p.workspace_id FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.id=?`,
    [taskId],
  );
  if (!task) throw new AuthError(404, "ไม่พบงาน");
  const [assignees, checklist, comments, attachments, activities, dependencies] = await Promise.all([
    many<{ user_id: string }>("SELECT user_id FROM task_assignees WHERE task_id=?", [taskId]),
    many<{ id: string; title: string; done: number; position: number }>("SELECT id,title,done,position FROM checklist_items WHERE task_id=? ORDER BY position", [taskId]),
    many(`SELECT c.id,c.body,c.created_at,u.id AS author_id,u.name AS author_name,u.tone AS author_tone
          FROM comments c JOIN users u ON u.id=c.author_id WHERE c.task_id=? ORDER BY c.created_at`, [taskId]),
    many(`SELECT id,name,mime_type AS mimeType,size,created_at AS createdAt FROM attachments WHERE task_id=? ORDER BY created_at DESC`, [taskId]),
    many(`SELECT a.id,a.type,a.text,a.created_at,u.name AS actor_name FROM activities a LEFT JOIN users u ON u.id=a.actor_id
          WHERE a.task_id=? ORDER BY a.created_at DESC LIMIT 30`, [taskId]),
    many<{ depends_on_id: string }>("SELECT depends_on_id FROM task_dependencies WHERE task_id=?", [taskId]),
  ]);
  return {
    id: task.id,
    key: `${task.key_prefix}-${task.number}`,
    projectId: task.project_id,
    projectName: task.project_name,
    workspaceId: task.workspace_id,
    title: task.title,
    description: task.description,
    column: task.column_id,
    tags: safeTags(task.tags),
    dueDate: task.due_date,
    startDate: task.start_date,
    priority: task.priority,
    points: task.points,
    progress: task.progress,
    assignees: assignees.map((item) => item.user_id),
    checklist: checklist.map((item) => ({ id: item.id, title: item.title, done: Boolean(Number(item.done)), position: item.position })),
    comments,
    attachments,
    activities,
    dependencies: dependencies.map((item) => item.depends_on_id),
    createdAt: task.created_at,
    updatedAt: task.updated_at,
  };
}

export async function logActivity(input: { workspaceId: string; projectId?: string | null; taskId?: string | null; actorId?: string | null; type: string; text: string; metadata?: unknown }) {
  await run(
    `INSERT INTO activities (id,workspace_id,project_id,task_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?,?,?)`,
    [id("act"), input.workspaceId, input.projectId ?? null, input.taskId ?? null, input.actorId ?? null, input.type, input.text, JSON.stringify(input.metadata ?? {}), now()],
  );
}

export async function notify(input: { userId: string; actorId?: string | null; type: string; title: string; body?: string; link?: string }) {
  if (input.userId === input.actorId) return;
  await run(
    `INSERT INTO notifications (id,user_id,actor_id,type,title,body,link,created_at) VALUES (?,?,?,?,?,?,?,?)`,
    [id("ntf"), input.userId, input.actorId ?? null, input.type, input.title, input.body ?? "", input.link ?? null, now()],
  );
}

export async function validateAssignees(workspaceId: string, userIds: string[]) {
  if (!userIds.length) return;
  const unique = [...new Set(userIds)];
  const placeholders = unique.map(() => "?").join(",");
  const rows = await many<{ user_id: string }>(
    `SELECT user_id FROM workspace_members WHERE workspace_id=? AND user_id IN (${placeholders})`,
    [workspaceId, ...unique],
  );
  if (rows.length !== unique.length) throw new AuthError(422, "ผู้รับผิดชอบบางคนไม่ได้อยู่ในเวิร์กสเปซ");
}

export function safeTags(value: string): string[] {
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.filter((tag): tag is string => typeof tag === "string") : [];
  } catch {
    return [];
  }
}

export function dueTone(date: string | null, column: string) {
  if (!date || column === "done") return undefined;
  const today = new Date().toISOString().slice(0, 10);
  if (date < today) return "late";
  if (date === today) return "today";
  const distance = (Date.parse(`${date}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / 86400_000;
  return distance <= 2 ? "soon" : undefined;
}

export function isColumn(value: string): value is TaskRow["column_id"] {
  return ["backlog", "progress", "review", "done"].includes(value);
}