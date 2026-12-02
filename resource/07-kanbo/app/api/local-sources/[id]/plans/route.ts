import { requireMembership } from "@/lib/auth";
import { body, created, errorResponse, fail, verifyMutation } from "@/lib/http";
import { createLocalSourcePlan, createLocalSourcePlanSchema } from "@/lib/local-sources";
import { rateLimit } from "@/lib/rate-limit";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const { user, membership } = await requireMembership();
    if (!(await rateLimit(`${membership.workspace_id}:${user.id}:local-source-plan`, 30, 3600))) {
      return fail(429, "สร้างแผน Local Source บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    }
    const input = await body(request, createLocalSourcePlanSchema);
    const { id } = await params;
    return created({ plan: await createLocalSourcePlan(membership.workspace_id, id, user.id, input) });
  } catch (error) {
    return errorResponse(error);
  }
}
