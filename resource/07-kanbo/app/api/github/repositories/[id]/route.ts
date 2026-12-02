import { requireMembership, requireUser } from "@/lib/auth";
import { updateGitHubRepository, updateGitHubRepositorySchema } from "@/lib/github";
import { body, errorResponse, fail, ok, verifyMutation } from "@/lib/http";

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role !== "owner" && membership.role !== "admin") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่แก้ไขนโยบาย repository ได้");
    const { id } = await params;
    const input = await body(request, updateGitHubRepositorySchema);
    return ok({ repository: await updateGitHubRepository(membership.workspace_id, user.id, id, input) });
  } catch (error) {
    return errorResponse(error);
  }
}
