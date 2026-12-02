import { z } from "zod";
import { requireUser } from "@/lib/auth";
import { now, one, run } from "@/lib/db";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { hashPassword, validatePassword, verifyPassword } from "@/lib/password";

const schema = z.object({ currentPassword: z.string().min(1), newPassword: z.string().max(200) });

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const input = await body(request, schema);
    const passwordError = validatePassword(input.newPassword);
    if (passwordError) return fail(422, passwordError);
    const record = await one<{ password_hash: string }>("SELECT password_hash FROM users WHERE id=?", [user.id]);
    if (!record || !verifyPassword(input.currentPassword, record.password_hash)) return fail(401, "รหัสผ่านปัจจุบันไม่ถูกต้อง");
    await run("UPDATE users SET password_hash=?,updated_at=? WHERE id=?", [hashPassword(input.newPassword), now(), user.id]);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}