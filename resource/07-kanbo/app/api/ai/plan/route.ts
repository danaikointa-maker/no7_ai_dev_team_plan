import { z } from "zod";
import { requireProject, requireUser } from "@/lib/auth";
import { batch, id, now } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { generatePlan } from "@/lib/ai";
import { rateLimit } from "@/lib/rate-limit";
import { listProjectTasks, logActivity } from "@/lib/tasks";

const schema = z.object({ projectId: z.string().min(1), prompt: z.string().trim().min(3).max(2000) });

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, schema);
    const access = await requireProject(user.id, input.projectId);
    if (!(await rateLimit(`${user.id}:ai-plan`, 20, 3600))) return fail(429, "ใช้งาน AI เกินขีดจำกัด กรุณาลองใหม่ภายหลัง");
    const tasks = await listProjectTasks(input.projectId);
    const plan = await generatePlan(input.prompt, tasks.map((task) => ({ id: task.id, key: task.key, title: task.title, column: task.column, points: task.points, tags: task.tags })));
    const timestamp = now();
    const statements: { sql: string; args?: unknown[] }[] = [];
    for (const estimate of plan.estimates) {
      statements.push({ sql: "UPDATE tasks SET points=?,updated_at=? WHERE id=? AND project_id=?", args: [estimate.points, timestamp, estimate.taskId, input.projectId] });
    }
    for (const move of plan.moves) {
      const task = tasks.find((item) => item.id === move.taskId);
      if (!task || task.column === move.to) continue;
      statements.push({ sql: "UPDATE tasks SET column_id=?,progress=CASE WHEN ?='done' THEN 100 ELSE progress END,updated_at=? WHERE id=? AND project_id=?", args: [move.to, move.to, timestamp, move.taskId, input.projectId] });
      statements.push({ sql: "INSERT INTO task_status_events (id,task_id,from_column,to_column,points,actor_id,created_at) VALUES (?,?,?,?,?,?,?)", args: [id("evt"), move.taskId, task.column, move.to, task.points ?? 0, user.id, timestamp] });
    }
    if (statements.length) await batch(statements);
    await logActivity({ workspaceId: access.workspace_id, projectId: input.projectId, actorId: user.id, type: "ai.plan", text: plan.summary, metadata: { provider: plan.provider, prompt: input.prompt } });
    return ok({ ...plan, appliedMoves: plan.moves.length, appliedEstimates: plan.estimates.length });
  } catch (error) {
    return errorResponse(error);
  }
}