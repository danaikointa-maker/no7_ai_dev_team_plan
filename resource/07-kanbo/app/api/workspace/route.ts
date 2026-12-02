import { z } from "zod";
import { requireMembership, requireUser } from "@/lib/auth";
import { now, run } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";

const schema = z.object({ name: z.string().trim().min(2).max(100) });

export async function PATCH(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role === "member") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่แก้ไขเวิร์กสเปซได้");
    const input = await body(request, schema);
    await run("UPDATE workspaces SET name=?,updated_at=? WHERE id=?", [input.name, now(), membership.workspace_id]);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}