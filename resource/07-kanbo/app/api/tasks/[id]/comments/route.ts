import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { id, now, run } from "@/lib/db";
import { body, created, errorResponse, verifyMutation } from "@/lib/http";
import { getTaskAccess, getTaskDetail, logActivity, notify } from "@/lib/tasks";

const schema = z.object({ body: z.string().trim().min(1).max(10_000) });

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id: taskId } = await params;
    const access = await getTaskAccess(user.id, taskId);
    const input = await body(request, schema);
    const commentId = id("cmt");
    await run("INSERT INTO comments (id,task_id,author_id,body,created_at) VALUES (?,?,?,?,?)", [commentId, taskId, user.id, input.body, now()]);
    const task = await getTaskDetail(taskId);
    await logActivity({ workspaceId: access.workspace_id, projectId: access.project_id, taskId, actorId: user.id, type: "comment.created", text: `แสดงความคิดเห็นใน ${task.key}` });
    await Promise.all(task.assignees.map((userId) => notify({ userId, actorId: user.id, type: "comment", title: `${user.name} แสดงความคิดเห็น`, body: input.body.slice(0, 180), link: `/?project=${access.project_id}&task=${taskId}` })));
    return created({ id: commentId });
  } catch (error) {
    return errorResponse(error);
  }
}