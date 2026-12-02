import { requireUser } from "@/lib/auth";
import { many, now, run } from "@/lib/db";
import { errorResponse, ok } from "@/lib/http";
import { accessThread } from "@/lib/threads";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { id } = await params;
    const { thread } = await accessThread(user.id, id);
    const [messages, participants, attachments] = await Promise.all([
      many(`SELECT m.id,m.body,m.created_at AS createdAt,u.id AS senderId,u.name AS senderName,u.tone AS senderTone
            FROM messages m JOIN users u ON u.id=m.sender_id WHERE m.thread_id=? ORDER BY m.created_at`, [id]),
      many(`SELECT u.id,u.name,u.tone,u.title FROM thread_participants tp JOIN users u ON u.id=tp.user_id WHERE tp.thread_id=? ORDER BY u.name`, [id]),
      many(`SELECT a.id,a.message_id AS messageId,a.name,a.mime_type AS mimeType,a.size FROM attachments a JOIN messages m ON m.id=a.message_id WHERE m.thread_id=?`, [id]),
    ]);
    // accessThread establishes that this row already exists; UPDATE avoids
    // accidentally turning a workspace member into a participant.
    await run("UPDATE thread_participants SET last_read_at=? WHERE thread_id=? AND user_id=?", [now(), id, user.id]);
    return ok({ thread: { ...thread, taskKey: thread.taskNumber ? `${thread.keyPrefix}-${thread.taskNumber}` : null }, messages, participants, attachments });
  } catch (error) {
    return errorResponse(error);
  }
}
