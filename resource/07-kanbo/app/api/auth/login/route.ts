import { z } from "zod";
import { createSession } from "@/lib/auth";
import { one } from "@/lib/db";
import { body, clientKey, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { verifyPassword } from "@/lib/password";
import { rateLimit } from "@/lib/rate-limit";

const schema = z.object({ email: z.string().trim().email().max(200), password: z.string().min(1).max(200) });

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const input = await body(request, schema);
    const key = clientKey(request, `login:${input.email.toLowerCase()}`);
    if (!(await rateLimit(key, 10, 15 * 60))) return fail(429, "พยายามเข้าสู่ระบบบ่อยเกินไป กรุณารอ 15 นาที");
    const user = await one<{ id: string; password_hash: string }>("SELECT id,password_hash FROM users WHERE email=?", [input.email.toLowerCase()]);
    if (!user || !verifyPassword(input.password, user.password_hash)) return fail(401, "อีเมลหรือรหัสผ่านไม่ถูกต้อง");
    await createSession(user.id);
    return ok({ success: true });
  } catch (error) {
    return errorResponse(error);
  }
}