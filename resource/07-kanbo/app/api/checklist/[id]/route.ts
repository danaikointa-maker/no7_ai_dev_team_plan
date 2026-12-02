import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { one, run } from "@/lib/db";
import { AuthError } from "@/lib/auth";
import { body, errorResponse, ok, verifyMutation } from "@/lib/http";
import { getTaskAccess } from "@/lib/tasks";

const schema = z.object({ done: z.boolean().optional(), title: z.string().trim().min(1).max(300).optional() });

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id } = await params;
    const item = await one<{ task_id: string }>("SELECT task_id FROM checklist_items WHERE id=?", [id]);
    if (!item) throw new AuthError(404, "ไม่พบรายการ");
    await getTaskAccess(user.id, item.task_id);
    const input = await body(request, schema);
    if (input.done !== undefined) await run("UPDATE checklist_items SET done=? WHERE id=?", [input.done ? 1 : 0, id]);
    if (input.title !== undefined) await run("UPDATE checklist_items SET title=? WHERE id=?", [input.title, id]);
    await run("UPDATE tasks SET progress=(SELECT CAST(COALESCE(AVG(done)*100,0) AS INTEGER) FROM checklist_items WHERE task_id=?),updated_at=? WHERE id=?", [item.task_id, new Date().toISOString(), item.task_id]);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function DELETE(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id } = await params;
    const item = await one<{ task_id: string }>("SELECT task_id FROM checklist_items WHERE id=?", [id]);
    if (!item) throw new AuthError(404, "ไม่พบรายการ");
    await getTaskAccess(user.id, item.task_id);
    await run("DELETE FROM checklist_items WHERE id=?", [id]);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}