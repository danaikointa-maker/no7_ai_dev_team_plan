import { requireMembership } from "@/lib/auth";
import { errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { scanLocalSource } from "@/lib/local-sources";
import { rateLimit } from "@/lib/rate-limit";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const { user, membership } = await requireMembership();
    if (!(await rateLimit(`${membership.workspace_id}:${user.id}:local-source-scan`, 12, 3600))) {
      return fail(429, "สแกน Local Source บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    }
    const { id } = await params;
    return ok({ scan: await scanLocalSource(membership.workspace_id, id, user.id) });
  } catch (error) {
    return errorResponse(error);
  }
}
