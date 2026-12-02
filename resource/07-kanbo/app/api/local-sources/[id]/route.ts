import { requireMembership } from "@/lib/auth";
import { errorResponse, ok } from "@/lib/http";
import { getLocalSourceDetail } from "@/lib/local-sources";

export const runtime = "nodejs";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const { user, membership } = await requireMembership();
    const { id } = await params;
    return ok(await getLocalSourceDetail(membership.workspace_id, id, user.id));
  } catch (error) {
    return errorResponse(error);
  }
}
