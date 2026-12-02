import { z } from "zod";
import { requireProject, requireUser } from "@/lib/auth";
import { batch, many, now, run } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { fileCleanupStatement, processFileCleanupBatch } from "@/lib/file-cleanup";

const schema = z.object({
  name: z.string().trim().min(1).max(100).optional(),
  tone: z.enum(["peach", "mint", "sky", "lilac", "butter", "rose"]).optional(),
  sprint: z.string().trim().max(80).optional(),
  startDate: z.string().date().nullable().optional(),
  endDate: z.string().date().nullable().optional(),
});

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id } = await params;
    const access = await requireProject(user.id, id);
    if (access.role === "member") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่แก้ไขโปรเจกต์ได้");
    const input = await body(request, schema);
    const fields: string[] = [];
    const values: unknown[] = [];
    const mapping = { name: "name", tone: "tone", sprint: "sprint", startDate: "start_date", endDate: "end_date" } as const;
    for (const [key, column] of Object.entries(mapping)) {
      if (key in input) {
        fields.push(`${column}=?`);
        values.push(input[key as keyof typeof input] ?? null);
      }
    }
    if (!fields.length) return ok({ success: true });
    fields.push("updated_at=?");
    values.push(now(), id);
    await run(`UPDATE projects SET ${fields.join(",")} WHERE id=?`, values);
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
    const access = await requireProject(user.id, id);
    if (!(["owner", "admin"] as string[]).includes(access.role)) return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ลบโปรเจกต์ได้");
    const attachments = await many<{ storage_key: string }>(
      `SELECT DISTINCT a.storage_key FROM attachments a
       LEFT JOIN tasks task ON task.id=a.task_id
       LEFT JOIN messages message ON message.id=a.message_id
       LEFT JOIN threads thread ON thread.id=message.thread_id
       WHERE task.project_id=? OR thread.project_id=?`,
      [id, id],
    );
    await batch([
      ...attachments.map((file) => fileCleanupStatement(file.storage_key, "project_deleted")),
      { sql: "DELETE FROM projects WHERE id=?", args: [id] },
    ]);
    void processFileCleanupBatch(10).catch((cleanupError) => console.error("Unable to process file cleanup", cleanupError));
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}