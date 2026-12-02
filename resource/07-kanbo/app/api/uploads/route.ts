import { randomUUID } from "node:crypto";
import { mkdir, unlink, writeFile } from "node:fs/promises";
import path from "node:path";
import { requireMembership, requireUser } from "@/lib/auth";
import { id, now, one, run } from "@/lib/db";
import { errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { getTaskAccess } from "@/lib/tasks";
import { accessThread } from "@/lib/threads";
import { processFileCleanupBatch, scheduleExpiredDraftUploadCleanup } from "@/lib/file-cleanup";

export const runtime = "nodejs";
const MAX_BYTES = 10 * 1024 * 1024;
const ALLOWED = new Set([
  "image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf", "text/plain", "text/csv",
  "application/json", "application/zip", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
]);

export async function POST(request: Request) {
  let destination: string | null = null;
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const form = await request.formData();
    const file = form.get("file");
    const taskId = stringValue(form.get("taskId"));
    const messageId = stringValue(form.get("messageId"));
    if (!(file instanceof File)) return fail(422, "กรุณาเลือกไฟล์");
    if (taskId && messageId) return fail(422, "ไฟล์หนึ่งรายการเชื่อมกับงานหรือข้อความได้อย่างใดอย่างหนึ่ง");
    if (file.size <= 0 || file.size > MAX_BYTES) return fail(413, "ไฟล์ต้องมีขนาดไม่เกิน 10 MB");
    if (!ALLOWED.has(file.type)) return fail(415, "ชนิดไฟล์นี้ยังไม่รองรับ");

    let workspaceId = membership.workspace_id;
    if (taskId) {
      const access = await getTaskAccess(user.id, taskId);
      if (access.workspace_id !== workspaceId) return fail(422, "งานไม่อยู่ในเวิร์กสเปซปัจจุบัน");
      workspaceId = access.workspace_id;
    }
    if (messageId) {
      const message = await one<{ workspace_id: string; thread_id: string; sender_id: string }>(
        `SELECT t.workspace_id,m.thread_id,m.sender_id FROM messages m JOIN threads t ON t.id=m.thread_id WHERE m.id=?`,
        [messageId],
      );
      if (!message || message.workspace_id !== workspaceId) return fail(404, "ไม่พบข้อความ");
      // A thread attachment is private to participants, and a participant may
      // not retroactively add a file to someone else's message.
      await accessThread(user.id, message.thread_id);
      if (message.sender_id !== user.id) return fail(403, "คุณแนบไฟล์กับข้อความของผู้อื่นไม่ได้");
    }

    const attachmentId = id("att");
    const safeName = file.name.replaceAll(/[\\/\r\n"]/g, "_").slice(0, 240) || "attachment";
    const storageKey = path.join(workspaceId, `${randomUUID()}-${safeName}`);
    const root = path.resolve(/* turbopackIgnore: true */ process.env.UPLOAD_DIR || path.join(process.cwd(), "storage", "uploads"));
    destination = path.resolve(root, storageKey);
    if (!destination.startsWith(`${root}${path.sep}`)) throw new Error("Invalid storage path");
    await mkdir(/* turbopackIgnore: true */ path.dirname(destination), { recursive: true });
    await writeFile(/* turbopackIgnore: true */ destination, Buffer.from(await file.arrayBuffer()), { flag: "wx", mode: 0o600 });
    await run(
      `INSERT INTO attachments (id,workspace_id,task_id,message_id,uploader_id,name,mime_type,size,storage_key,created_at)
       VALUES (?,?,?,?,?,?,?,?,?,?)`,
      [attachmentId, workspaceId, taskId, messageId, user.id, safeName, file.type, file.size, storageKey, now()],
    );
    destination = null; // The database now owns this file and deletion is handled by its lifecycle endpoints.
    // Opportunistically expire abandoned drafts. The cleanup queue makes a
    // failed filesystem delete retryable instead of leaking files forever.
    await scheduleExpiredDraftUploadCleanup(workspaceId).catch((cleanupError) => console.error("Unable to schedule expired draft cleanup", cleanupError));
    void processFileCleanupBatch(3).catch((cleanupError) => console.error("Unable to process file cleanup", cleanupError));
    return ok({ id: attachmentId, name: safeName, mimeType: file.type, size: file.size, url: `/api/files/${attachmentId}` });
  } catch (error) {
    // Do not leave an unreferenced file when a database write or validation step fails.
    if (destination) await unlink(/* turbopackIgnore: true */ destination).catch(() => {});
    return errorResponse(error);
  }
}

function stringValue(value: FormDataEntryValue | null) {
  return typeof value === "string" && value ? value : null;
}
