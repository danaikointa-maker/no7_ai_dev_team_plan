import { z } from "zod";
import { requireMembership, requireProject, requireUser } from "@/lib/auth";
import { now, run } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { getTaskAccess } from "@/lib/tasks";

const schema = z.object({ projectId: z.string().nullable().optional(), taskId: z.string().nullable().optional(), state: z.enum(["online", "focus", "away"]).default("online") });

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const input = await body(request, schema);
    let projectId = input.projectId ?? null;
    let taskId = input.taskId ?? null;
    if (projectId) {
      const project = await requireProject(user.id, projectId);
      if (project.workspace_id !== membership.workspace_id) return fail(422, "โปรเจกต์ไม่อยู่ในเวิร์กสเปซปัจจุบัน");
    }
    if (taskId) {
      const task = await getTaskAccess(user.id, taskId);
      if (task.workspace_id !== membership.workspace_id) return fail(422, "งานไม่อยู่ในเวิร์กสเปซปัจจุบัน");
      if (projectId && projectId !== task.project_id) return fail(422, "งานไม่ได้อยู่ในโปรเจกต์ที่เลือก");
      projectId = task.project_id;
    }
    await run(
      `INSERT INTO presence (workspace_id,user_id,project_id,task_id,state,updated_at) VALUES (?,?,?,?,?,?)
       ON CONFLICT(workspace_id,user_id) DO UPDATE SET project_id=excluded.project_id,task_id=excluded.task_id,state=excluded.state,updated_at=excluded.updated_at`,
      [membership.workspace_id, user.id, projectId, taskId, input.state, now()],
    );
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}