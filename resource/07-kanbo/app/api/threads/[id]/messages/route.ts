import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { batch, id, many, now, run } from "@/lib/db";
import { body, created, errorResponse, fail, verifyMutation } from "@/lib/http";
import { notify } from "@/lib/tasks";
import { accessThread } from "@/lib/threads";

const schema = z.object({ body: z.string().trim().min(1).max(10_000), attachmentIds: z.array(z.string()).max(10).default([]) });

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id: threadId } = await params;
    const { membership, thread } = await accessThread(user.id, threadId);
    const input = await body(request, schema);
    const attachmentIds = [...new Set(input.attachmentIds)];
    if (attachmentIds.length) {
      const placeholders = attachmentIds.map(() => "?").join(",");
      const eligible = await many<{ id: string }>(
        `SELECT id FROM attachments WHERE id IN (${placeholders}) AND uploader_id=? AND workspace_id=? AND message_id IS NULL`,
        [...attachmentIds, user.id, membership.workspace_id],
      );
      if (eligible.length !== attachmentIds.length) return fail(422, "ไฟล์แนบบางรายการใช้ไม่ได้หรือไม่มีสิทธิ์เข้าถึง");
    }
    const messageId = id("msg");
    const timestamp = now();
    const statements = [
      { sql: "INSERT INTO messages (id,thread_id,sender_id,body,created_at) VALUES (?,?,?,?,?)", args: [messageId, threadId, user.id, input.body, timestamp] },
      { sql: "UPDATE threads SET updated_at=? WHERE id=?", args: [timestamp, threadId] },
      { sql: "UPDATE thread_participants SET last_read_at=? WHERE thread_id=? AND user_id=?", args: [timestamp, threadId, user.id] },
    ];
    await batch(statements);
    if (attachmentIds.length) {
      const placeholders = attachmentIds.map(() => "?").join(",");
      await run(`UPDATE attachments SET message_id=? WHERE id IN (${placeholders}) AND uploader_id=? AND workspace_id=? AND message_id IS NULL`, [messageId, ...attachmentIds, user.id, membership.workspace_id]);
    }
    const participants = await many<{ user_id: string }>("SELECT user_id FROM thread_participants WHERE thread_id=? AND user_id<>?", [threadId, user.id]);
    const projectId = typeof thread.project_id === "string" ? thread.project_id : null;
    const link = projectId ? `/?project=${encodeURIComponent(projectId)}&view=Inbox&thread=${encodeURIComponent(threadId)}` : `/?view=Inbox&thread=${encodeURIComponent(threadId)}`;
    await Promise.all(participants.map((participant) => notify({ userId: participant.user_id, actorId: user.id, type: "message", title: `${user.name} ตอบกลับ`, body: input.body.slice(0, 180), link })));
    return created({ id: messageId, createdAt: timestamp });
  } catch (error) {
    return errorResponse(error);
  }
}