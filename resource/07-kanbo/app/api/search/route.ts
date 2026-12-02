import { requireMembership, requireUser } from "@/lib/auth";
import { many } from "@/lib/db";
import { errorResponse, ok } from "@/lib/http";

export async function GET(request: Request) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const query = (new URL(request.url).searchParams.get("q") || "").trim().slice(0, 100);
    if (query.length < 2) return ok({ tasks: [], projects: [], messages: [] });
    const like = `%${query.replaceAll("%", "\\%").replaceAll("_", "\\_")}%`;
    const [tasks, projects, messages] = await Promise.all([
      many<{ id: string; title: string; column: string; projectId: string; projectName: string; keyPrefix: string; number: number }>(`SELECT t.id,t.title,t.column_id AS column,p.id AS projectId,p.name AS projectName,p.key_prefix AS keyPrefix,t.number
            FROM tasks t JOIN projects p ON p.id=t.project_id
            WHERE p.workspace_id=? AND (t.title LIKE ? ESCAPE '\\' OR (p.key_prefix || '-' || t.number) LIKE ? ESCAPE '\\')
            ORDER BY t.updated_at DESC LIMIT 12`, [membership.workspace_id, like, like]),
      many<{ id: string; name: string; tone: string }>(`SELECT id,name,tone FROM projects WHERE workspace_id=? AND name LIKE ? ESCAPE '\\' ORDER BY name LIMIT 8`, [membership.workspace_id, like]),
      many<{ id: string; body: string; threadId: string; threadTitle: string; projectId: string | null; senderName: string }>(`SELECT m.id,m.body,m.thread_id AS threadId,t.title AS threadTitle,t.project_id AS projectId,u.name AS senderName
            FROM messages m
            JOIN threads t ON t.id=m.thread_id
            JOIN thread_participants viewer ON viewer.thread_id=t.id AND viewer.user_id=?
            JOIN users u ON u.id=m.sender_id
            WHERE t.workspace_id=? AND m.body LIKE ? ESCAPE '\\' ORDER BY m.created_at DESC LIMIT 8`, [user.id, membership.workspace_id, like]),
    ]);
    return ok({ tasks: tasks.map((task) => ({ ...task, key: `${task.keyPrefix}-${task.number}` })), projects, messages });
  } catch (error) {
    return errorResponse(error);
  }
}