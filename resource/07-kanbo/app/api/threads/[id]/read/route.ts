import { requireUser } from "@/lib/auth";
import { now, run } from "@/lib/db";
import { errorResponse, ok, verifyMutation } from "@/lib/http";
import { accessThread } from "@/lib/threads";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { id } = await params;
    await accessThread(user.id, id);
    await run("UPDATE thread_participants SET last_read_at=? WHERE thread_id=? AND user_id=?", [now(), id, user.id]);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}
