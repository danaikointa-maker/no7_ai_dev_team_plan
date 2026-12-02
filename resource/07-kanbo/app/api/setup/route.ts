import { z } from "zod";
import { createSession, createUser, createWorkspaceWithOwner, usersExist } from "@/lib/auth";
import { id, now, run } from "@/lib/db";
import { body, created, errorResponse, fail, verifyMutation } from "@/lib/http";
import { hashPassword, validatePassword } from "@/lib/password";

const schema = z.object({
  name: z.string().trim().min(2).max(80),
  email: z.string().trim().email().max(200),
  password: z.string().max(200),
  workspaceName: z.string().trim().min(2).max(100),
});

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    if (await usersExist()) return fail(409, "ระบบมีผู้ใช้งานแล้ว กรุณาเข้าสู่ระบบ");
    const input = await body(request, schema);
    const passwordError = validatePassword(input.password);
    if (passwordError) return fail(422, passwordError);
    const user = await createUser({ name: input.name, email: input.email, passwordHash: hashPassword(input.password), title: "Owner" });
    const workspaceId = await createWorkspaceWithOwner(input.workspaceName, user.id);
    const timestamp = now();
    await run(
      `INSERT INTO projects (id,workspace_id,name,key_prefix,tone,sprint,start_date,end_date,position,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,0,?,?)`,
      [id("prj"), workspaceId, "โปรเจกต์แรก", "KAN", "peach", "Sprint 1", timestamp.slice(0, 10), null, timestamp, timestamp],
    );
    await createSession(user.id);
    return created({ user });
  } catch (error) {
    return errorResponse(error);
  }
}