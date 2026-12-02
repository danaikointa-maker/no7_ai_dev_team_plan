import { requireMembership, requireUser } from "@/lib/auth";
import { cancelGitHubCodeJob } from "@/lib/github";
import { errorResponse, ok, verifyMutation } from "@/lib/http";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const { id } = await params;
    return ok({ job: await cancelGitHubCodeJob(membership.workspace_id, id, user.id, membership.role) });
  } catch (error) {
    return errorResponse(error);
  }
}
