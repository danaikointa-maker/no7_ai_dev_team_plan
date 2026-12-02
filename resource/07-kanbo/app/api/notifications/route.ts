import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { many, now, one, run } from "@/lib/db";
import { body, errorResponse, ok, verifyMutation } from "@/lib/http";

export async function GET() {
  try {
    const user = await requireUser();
    const [notifications, unread] = await Promise.all([
      many(`SELECT n.id,n.type,n.title,n.body,n.link,n.read_at AS readAt,n.created_at AS createdAt,u.name AS actorName
            FROM notifications n LEFT JOIN users u ON u.id=n.actor_id WHERE n.user_id=? ORDER BY n.created_at DESC LIMIT 50`, [user.id]),
      one<{ count: number }>("SELECT COUNT(*) AS count FROM notifications WHERE user_id=? AND read_at IS NULL", [user.id]),
    ]);
    return ok({ notifications, unread: Number(unread?.count ?? 0) });
  } catch (error) {
    return errorResponse(error);
  }
}

const schema = z.object({ ids: z.array(z.string()).optional(), all: z.boolean().optional() });

export async function PATCH(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, schema);
    if (input.all) await run("UPDATE notifications SET read_at=? WHERE user_id=? AND read_at IS NULL", [now(), user.id]);
    else if (input.ids?.length) {
      const placeholders = input.ids.map(() => "?").join(",");
      await run(`UPDATE notifications SET read_at=? WHERE user_id=? AND id IN (${placeholders})`, [now(), user.id, ...input.ids]);
    }
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}