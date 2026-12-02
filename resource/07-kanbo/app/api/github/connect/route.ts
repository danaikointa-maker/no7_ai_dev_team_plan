import { z } from "zod";
import { requireMembership, requireUser } from "@/lib/auth";
import { startGitHubInstallation } from "@/lib/github";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { rateLimit } from "@/lib/rate-limit";

const connectSchema = z.object({ returnTo: z.string().max(2_000).optional() }).strip();

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role !== "owner" && membership.role !== "admin") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่เชื่อมต่อ GitHub App ได้");
    if (!(await rateLimit(`${user.id}:github-install`, 10, 3600))) return fail(429, "เริ่มเชื่อมต่อ GitHub บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    const input = await body(request, connectSchema);
    return ok(await startGitHubInstallation(membership.workspace_id, user.id, input.returnTo));
  } catch (error) {
    return errorResponse(error);
  }
}
