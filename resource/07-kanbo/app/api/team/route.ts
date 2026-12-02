import { z } from "zod";
import { requireProject, requireUser } from "@/lib/auth";
import { id, many, now, one, run } from "@/lib/db";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { getTaskAccess, logActivity } from "@/lib/tasks";

export async function GET(request: Request) {
  try {
    const user = await requireUser();
    const url = new URL(request.url);
    const projectId = url.searchParams.get("projectId") || "";
    const access = await requireProject(user.id, projectId);
    const requestedWeek = url.searchParams.get("weekStart");
    if (requestedWeek && !z.string().date().safeParse(requestedWeek).success) return fail(422, "รูปแบบวันเริ่มสัปดาห์ไม่ถูกต้อง");
    const weekStart = requestedWeek || startOfWeek(new Date());
    const weekEnd = new Date(Date.parse(`${weekStart}T00:00:00Z`) + 7 * 86400_000).toISOString().slice(0, 10);
    const [members, time, taskLoad, burndown] = await Promise.all([
      many<{ id: string; name: string; email: string; title: string; tone: string; capacityHours: number; role: string; presence: string }>(`SELECT u.id,u.name,u.email,u.title,u.tone,u.capacity_hours AS capacityHours,m.role,
              CASE WHEN p.updated_at>? THEN p.state ELSE 'offline' END AS presence
            FROM workspace_members m JOIN users u ON u.id=m.user_id
            LEFT JOIN presence p ON p.workspace_id=m.workspace_id AND p.user_id=u.id
            WHERE m.workspace_id=? ORDER BY u.name`, [new Date(Date.now() - 45_000).toISOString(), access.workspace_id]),
      many<{ userId: string; minutes: number }>(`SELECT user_id AS userId,SUM(minutes) AS minutes FROM time_entries
            WHERE project_id=? AND entry_date>=? AND entry_date<? GROUP BY user_id`, [projectId, weekStart, weekEnd]),
      many<{ userId: string; tasks: number; points: number }>(`SELECT ta.user_id AS userId,COUNT(*) AS tasks,COALESCE(SUM(t.points),0) AS points
            FROM task_assignees ta JOIN tasks t ON t.id=ta.task_id
            WHERE t.project_id=? AND t.column_id<>'done' GROUP BY ta.user_id`, [projectId]),
      getBurndown(projectId, weekStart),
    ]);
    return ok({
      weekStart,
      members: members.map((member) => {
        const logged = time.find((entry) => entry.userId === member.id);
        const load = taskLoad.find((entry) => entry.userId === member.id);
        return { ...member, loggedMinutes: Number(logged?.minutes ?? 0), openTasks: Number(load?.tasks ?? 0), assignedPoints: Number(load?.points ?? 0) };
      }),
      burndown,
    });
  } catch (error) {
    return errorResponse(error);
  }
}

const timeSchema = z.object({
  projectId: z.string().min(1),
  taskId: z.string().nullable().optional(),
  minutes: z.number().int().min(15).max(24 * 60),
  entryDate: z.string().date(),
  note: z.string().trim().max(500).default(""),
});

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, timeSchema);
    const access = await requireProject(user.id, input.projectId);
    if (input.taskId) {
      const task = await getTaskAccess(user.id, input.taskId);
      if (task.project_id !== input.projectId) return fail(422, "งานไม่ได้อยู่ในโปรเจกต์ที่เลือก");
    }
    const entryId = id("tim");
    await run(
      "INSERT INTO time_entries (id,workspace_id,project_id,task_id,user_id,minutes,entry_date,note,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
      [entryId, access.workspace_id, input.projectId, input.taskId ?? null, user.id, input.minutes, input.entryDate, input.note, now()],
    );
    await logActivity({ workspaceId: access.workspace_id, projectId: input.projectId, taskId: input.taskId, actorId: user.id, type: "time.logged", text: `บันทึกเวลา ${Math.round(input.minutes / 6) / 10} ชม.` });
    return created({ id: entryId });
  } catch (error) {
    return errorResponse(error);
  }
}

async function getBurndown(projectId: string, weekStart: string) {
  const project = await one<{ points: number }>("SELECT COALESCE(SUM(points),0) AS points FROM tasks WHERE project_id=?", [projectId]);
  const events = await many<{ created_at: string; to_column: string; from_column: string | null; points: number }>(
    `SELECT e.created_at,e.to_column,e.from_column,COALESCE(e.points,0) AS points FROM task_status_events e
     JOIN tasks t ON t.id=e.task_id WHERE t.project_id=? ORDER BY e.created_at`, [projectId],
  );
  const days = Array.from({ length: 7 }, (_, index) => new Date(Date.parse(`${weekStart}T00:00:00Z`) + index * 86400_000).toISOString().slice(0, 10));
  // Include history before the requested week; otherwise a task completed last
  // week would incorrectly reappear as remaining work on Monday.
  let completed = 0;
  for (const event of events.filter((item) => item.created_at.slice(0, 10) < weekStart)) {
    if (event.to_column === "done") completed += Number(event.points);
    if (event.from_column === "done" && event.to_column !== "done") completed -= Number(event.points);
  }
  return days.map((day) => {
    for (const event of events.filter((item) => item.created_at.slice(0, 10) === day)) {
      if (event.to_column === "done") completed += Number(event.points);
      if (event.from_column === "done" && event.to_column !== "done") completed -= Number(event.points);
    }
    return { date: day, remaining: Math.max(0, Number(project?.points ?? 0) - completed) };
  });
}

function startOfWeek(date: Date) {
  const copy = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const day = copy.getUTCDay() || 7;
  copy.setUTCDate(copy.getUTCDate() - day + 1);
  return copy.toISOString().slice(0, 10);
}