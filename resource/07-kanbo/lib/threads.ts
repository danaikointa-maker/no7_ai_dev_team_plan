import { AuthError, requireMembership } from "./auth";
import { one } from "./db";

/**
 * Returns a thread only when the caller is an explicit participant. Workspace
 * membership alone intentionally does not grant access to private inbox data.
 */
export async function accessThread(userId: string, threadId: string) {
  const { membership } = await requireMembership(userId);
  const thread = await one<Record<string, unknown>>(
    `SELECT t.*,p.name AS projectName,k.title AS taskTitle,k.number AS taskNumber,pr.key_prefix AS keyPrefix
     FROM threads t
     JOIN thread_participants viewer ON viewer.thread_id=t.id AND viewer.user_id=?
     LEFT JOIN projects p ON p.id=t.project_id
     LEFT JOIN tasks k ON k.id=t.task_id
     LEFT JOIN projects pr ON pr.id=k.project_id
     WHERE t.id=? AND t.workspace_id=?`,
    [userId, threadId, membership.workspace_id],
  );
  // Return the same response for a missing thread and a thread that the caller
  // has not been invited to, so a workspace member cannot enumerate inboxes.
  if (!thread) throw new AuthError(404, "ไม่พบบทสนทนา");
  return { thread, membership };
}
