import { requireMembership } from "@/lib/auth";
import { created, errorResponse, verifyMutation } from "@/lib/http";
import { approveLocalSourcePlan } from "@/lib/local-sources";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const { user, membership } = await requireMembership();
    const { id } = await params;
    return created(await approveLocalSourcePlan(membership.workspace_id, id, user.id));
  } catch (error) {
    return errorResponse(error);
  }
}
