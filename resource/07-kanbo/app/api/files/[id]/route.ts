import { readFile } from "node:fs/promises";
import { requireMembership, requireUser } from "@/lib/auth";
import { batch, one } from "@/lib/db";
import { AuthError } from "@/lib/auth";
import { errorResponse, verifyMutation } from "@/lib/http";
import { storagePath } from "@/lib/storage";
import { accessThread } from "@/lib/threads";
import { fileCleanupStatement, processFileCleanupBatch } from "@/lib/file-cleanup";

export const runtime = "nodejs";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const { id } = await params;
    const file = await one<{ name: string; mime_type: string; storage_key: string; thread_id: string | null; task_id: string | null; uploader_id: string | null }>(
      `SELECT a.name,a.mime_type,a.storage_key,a.task_id,a.uploader_id,m.thread_id
       FROM attachments a LEFT JOIN messages m ON m.id=a.message_id
       WHERE a.id=? AND a.workspace_id=?`,
      [id, membership.workspace_id],
    );
    if (!file) throw new AuthError(404, "ไม่พบไฟล์");
    if (file.thread_id) await accessThread(user.id, file.thread_id);
    // Files uploaded before a message is sent are private drafts. Do not turn
    // an opaque attachment ID into workspace-wide access during that window.
    if (!file.thread_id && !file.task_id && file.uploader_id !== user.id) throw new AuthError(404, "ไม่พบไฟล์");
    const bytes = await readFile(/* turbopackIgnore: true */ storagePath(file.storage_key));
    return new Response(bytes, {
      headers: {
        "Content-Type": file.mime_type,
        "Content-Length": String(bytes.length),
        "Content-Disposition": `attachment; filename*=UTF-8''${encodeURIComponent(file.name)}`,
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, max-age=3600",
      },
    });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function DELETE(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const { id } = await params;
    const file = await one<{ uploader_id: string | null; storage_key: string; thread_id: string | null; task_id: string | null }>(
      `SELECT a.uploader_id,a.storage_key,a.task_id,m.thread_id
       FROM attachments a LEFT JOIN messages m ON m.id=a.message_id
       WHERE a.id=? AND a.workspace_id=?`,
      [id, membership.workspace_id],
    );
    if (!file) throw new AuthError(404, "ไม่พบไฟล์");
    if (file.thread_id) await accessThread(user.id, file.thread_id);
    if (!file.thread_id && !file.task_id && file.uploader_id !== user.id) throw new AuthError(404, "ไม่พบไฟล์");
    if (file.uploader_id !== user.id && membership.role === "member") throw new AuthError(403, "คุณลบไฟล์นี้ไม่ได้");
    await batch([
      fileCleanupStatement(file.storage_key, "user_deleted_attachment"),
      { sql: "DELETE FROM attachments WHERE id=?", args: [id] },
    ]);
    void processFileCleanupBatch(3).catch((cleanupError) => console.error("Unable to process file cleanup", cleanupError));
    return Response.json({ data: { success: true } });
  } catch (error) {
    return errorResponse(error);
  }
}