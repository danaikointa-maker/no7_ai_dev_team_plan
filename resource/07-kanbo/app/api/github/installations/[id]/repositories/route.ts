import { requireMembership, requireUser } from "@/lib/auth";
import { getAvailableGitHubRepositories } from "@/lib/github";
import { errorResponse, fail, ok } from "@/lib/http";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role !== "owner" && membership.role !== "admin") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ดู repository ของ GitHub App ได้");
    const { id } = await params;
    return ok({ repositories: await getAvailableGitHubRepositories(membership.workspace_id, id) });
  } catch (error) {
    return errorResponse(error);
  }
}
