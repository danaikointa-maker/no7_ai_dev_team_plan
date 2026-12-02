import { requireMembership, requireUser } from "@/lib/auth";
import { selectGitHubRepository, selectGitHubRepositorySchema } from "@/lib/github";
import { body, created, errorResponse, fail, verifyMutation } from "@/lib/http";

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role !== "owner" && membership.role !== "admin") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่เลือก repository ได้");
    const input = await body(request, selectGitHubRepositorySchema);
    return created({ repository: await selectGitHubRepository(membership.workspace_id, user.id, input) });
  } catch (error) {
    return errorResponse(error);
  }
}
