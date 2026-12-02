import { z } from "zod";
import { createSession, createUser } from "@/lib/auth";
import { id, now, one, run } from "@/lib/db";
import { body, created, errorResponse, fail, verifyMutation } from "@/lib/http";
import { hashPassword, validatePassword } from "@/lib/password";
import { tokenHash } from "@/lib/auth";

const schema = z.object({ token: z.string().min(20), name: z.string().trim().min(2).max(80), password: z.string().max(200) });

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const input = await body(request, schema);
    const passwordError = validatePassword(input.password);
    if (passwordError) return fail(422, passwordError);
    const invite = await one<{ id: string; workspace_id: string; email: string; role: string; expires_at: string; accepted_at: string | null }>(
      "SELECT * FROM invites WHERE token_hash=?",
      [tokenHash(input.token)],
    );
    if (!invite || invite.accepted_at || invite.expires_at <= now()) return fail(410, "ลิงก์เชิญไม่ถูกต้องหรือหมดอายุ");
    const existing = await one<{ id: string }>("SELECT id FROM users WHERE email=?", [invite.email]);
    if (existing) return fail(409, "อีเมลนี้มีบัญชีแล้ว กรุณาเข้าสู่ระบบ");
    const user = await createUser({ email: invite.email, name: input.name, passwordHash: hashPassword(input.password), title: "Team member" });
    await run("INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)", [invite.workspace_id, user.id, invite.role, now()]);
    await run("UPDATE invites SET accepted_at=? WHERE id=?", [now(), invite.id]);
    await createSession(user.id);
    return created({ user, workspaceId: invite.workspace_id });
  } catch (error) {
    return errorResponse(error);
  }
}