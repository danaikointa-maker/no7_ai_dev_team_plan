import { requireMembership, requireUser } from "@/lib/auth";
import { getGitHubCodeStatus } from "@/lib/github";
import { errorResponse, ok } from "@/lib/http";

/** Safe browser DTO: it contains status and selected repository metadata only. */
export async function GET() {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    return ok({ canManage: membership.role === "owner" || membership.role === "admin", ...(await getGitHubCodeStatus(membership.workspace_id)) });
  } catch (error) {
    return errorResponse(error);
  }
}
