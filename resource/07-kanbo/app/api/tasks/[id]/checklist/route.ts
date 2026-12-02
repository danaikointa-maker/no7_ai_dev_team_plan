import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { id, now, run } from "@/lib/db";
import { body, created, errorResponse, verifyMutation } from "@/lib/http";
import { getTaskAccess } from "@/lib/tasks";

const schema = z.object({ title: z.string().trim().min(1).max(300) });

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id: taskId } = await params;
    await getTaskAccess(user.id, taskId);
    const input = await body(request, schema);
    const itemId = id("chk");
    await run("INSERT INTO checklist_items (id,task_id,title,done,position,created_at) VALUES (?,?,?,0,(SELECT COUNT(*) FROM checklist_items WHERE task_id=?),?)", [itemId, taskId, input.title, taskId, now()]);
    return created({ id: itemId, title: input.title, done: false });
  } catch (error) {
    return errorResponse(error);
  }
}