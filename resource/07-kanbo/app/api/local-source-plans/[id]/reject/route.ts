import { requireMembership } from "@/lib/auth";
import { errorResponse, ok, verifyMutation } from "@/lib/http";
import { rejectLocalSourcePlan } from "@/lib/local-sources";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const { user, membership } = await requireMembership();
    const { id } = await params;
    return ok({ plan: await rejectLocalSourcePlan(membership.workspace_id, id, user.id) });
  } catch (error) {
    return errorResponse(error);
  }
}
