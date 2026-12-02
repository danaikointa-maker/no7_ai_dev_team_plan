import { randomBytes } from "node:crypto";
import { z } from "zod";
import { requireMembership, requireUser, tokenHash } from "@/lib/auth";
import { id, many, now, run } from "@/lib/db";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";

const schema = z.object({ email: z.string().trim().email().max(200), role: z.enum(["admin", "member"]).default("member") });

export async function GET() {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role === "member") return fail(403, "ไม่มีสิทธิ์ดูคำเชิญ");
    const invites = await many("SELECT id,email,role,expires_at AS expiresAt,accepted_at AS acceptedAt,created_at AS createdAt FROM invites WHERE workspace_id=? ORDER BY created_at DESC", [membership.workspace_id]);
    return ok({ invites });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role === "member") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่เชิญสมาชิกได้");
    const input = await body(request, schema);
    const token = randomBytes(32).toString("base64url");
    const inviteId = id("inv");
    const expiresAt = new Date(Date.now() + 7 * 86400_000).toISOString();
    await run("INSERT INTO invites (id,workspace_id,email,role,token_hash,invited_by,expires_at,created_at) VALUES (?,?,?,?,?,?,?,?)", [inviteId, membership.workspace_id, input.email.toLowerCase(), input.role, tokenHash(token), user.id, expiresAt, now()]);
    const origin = new URL(request.url).origin;
    return created({ id: inviteId, email: input.email, role: input.role, expiresAt, inviteUrl: `${origin}/invite/${token}` });
  } catch (error) {
    return errorResponse(error);
  }
}