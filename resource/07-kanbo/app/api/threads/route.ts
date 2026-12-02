import { z } from "zod";
import { requireMembership, requireUser } from "@/lib/auth";
import { batch, id, many, now, one } from "@/lib/db";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { logActivity, notify } from "@/lib/tasks";

const schema = z.object({
  projectId: z.string().nullable().optional(),
  taskId: z.string().nullable().optional(),
  title: z.string().trim().min(1).max(300),
  participantIds: z.array(z.string()).min(1).max(50),
  body: z.string().trim().min(1).max(10_000),
});

export async function GET(request: Request) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const projectId = new URL(request.url).searchParams.get("projectId");
    // Inbox conversations are participant-private. Do not expose titles,
    // participants, or message snippets merely because a user shares a workspace.
    const rows = await many<Record<string, unknown>>(
      `SELECT t.id,t.project_id AS projectId,t.task_id AS taskId,t.title,t.status,t.updated_at AS updatedAt,
        p.name AS projectName,k.title AS taskTitle,k.number AS taskNumber,pr.key_prefix AS keyPrefix,
        (SELECT body FROM messages m WHERE m.thread_id=t.id ORDER BY m.created_at DESC LIMIT 1) AS lastMessage,
        (SELECT u.name FROM messages m JOIN users u ON u.id=m.sender_id WHERE m.thread_id=t.id ORDER BY m.created_at DESC LIMIT 1) AS lastSender,
        (SELECT COUNT(*) FROM messages m
          WHERE m.thread_id=t.id AND m.sender_id<>? AND (viewer.last_read_at IS NULL OR m.created_at>viewer.last_read_at)) AS unread
       FROM threads t
       JOIN thread_participants viewer ON viewer.thread_id=t.id AND viewer.user_id=?
       LEFT JOIN projects p ON p.id=t.project_id
       LEFT JOIN tasks k ON k.id=t.task_id
       LEFT JOIN projects pr ON pr.id=k.project_id
       WHERE t.workspace_id=? ${projectId ? "AND t.project_id=?" : ""}
       ORDER BY t.updated_at DESC`,
      projectId ? [user.id, user.id, membership.workspace_id, projectId] : [user.id, user.id, membership.workspace_id],
    );
    const threadIds = rows.map((thread) => String(thread.id));
    const participants = threadIds.length
      ? await many<{ thread_id: string; user_id: string }>(
        `SELECT thread_id,user_id FROM thread_participants WHERE thread_id IN (${threadIds.map(() => "?").join(",")})`,
        threadIds,
      )
      : [];
    return ok({
      threads: rows.map((thread) => ({
        ...thread,
        unread: Number(thread.unread ?? 0),
        taskKey: thread.taskNumber ? `${thread.keyPrefix}-${thread.taskNumber}` : null,
        participants: participants.filter((participant) => participant.thread_id === thread.id).map((participant) => participant.user_id),
      })),
    });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const input = await body(request, schema);
    const uniqueParticipants = [...new Set([user.id, ...input.participantIds])];
    const placeholders = uniqueParticipants.map(() => "?").join(",");
    const members = await many<{ user_id: string }>(
      `SELECT user_id FROM workspace_members WHERE workspace_id=? AND user_id IN (${placeholders})`,
      [membership.workspace_id, ...uniqueParticipants],
    );
    if (members.length !== uniqueParticipants.length) return fail(422, "ผู้รับบางคนไม่ได้อยู่ในเวิร์กสเปซ");
    let projectId = input.projectId ?? null;
    if (input.taskId) {
      const task = await one<{ project_id: string }>(
        `SELECT t.project_id FROM tasks t JOIN projects p ON p.id=t.project_id WHERE t.id=? AND p.workspace_id=?`,
        [input.taskId, membership.workspace_id],
      );
      if (!task) return fail(404, "ไม่พบงาน");
      projectId = task.project_id;
    }
    if (projectId) {
      const project = await one("SELECT id FROM projects WHERE id=? AND workspace_id=?", [projectId, membership.workspace_id]);
      if (!project) return fail(404, "ไม่พบโปรเจกต์");
    }
    const threadId = id("thd");
    const messageId = id("msg");
    const timestamp = now();
    await batch([
      { sql: "INSERT INTO threads (id,workspace_id,project_id,task_id,title,created_by,created_at,updated_at) VALUES (?,?,?,?,?,?,?,?)", args: [threadId, membership.workspace_id, projectId, input.taskId ?? null, input.title, user.id, timestamp, timestamp] },
      ...uniqueParticipants.map((userId) => ({ sql: "INSERT INTO thread_participants (thread_id,user_id,last_read_at) VALUES (?,?,?)", args: [threadId, userId, userId === user.id ? timestamp : null] })),
      { sql: "INSERT INTO messages (id,thread_id,sender_id,body,created_at) VALUES (?,?,?,?,?)", args: [messageId, threadId, user.id, input.body, timestamp] },
    ]);
    await logActivity({ workspaceId: membership.workspace_id, projectId, taskId: input.taskId, actorId: user.id, type: "thread.created", text: `เริ่มบทสนทนา “${input.title}”` });
    const link = projectId ? `/?project=${encodeURIComponent(projectId)}&view=Inbox&thread=${encodeURIComponent(threadId)}` : `/?view=Inbox&thread=${encodeURIComponent(threadId)}`;
    await Promise.all(uniqueParticipants.filter((userId) => userId !== user.id).map((userId) => notify({ userId, actorId: user.id, type: "message", title: `${user.name} ส่งข้อความ`, body: input.body.slice(0, 180), link })));
    return created({ id: threadId, messageId });
  } catch (error) {
    return errorResponse(error);
  }
}
