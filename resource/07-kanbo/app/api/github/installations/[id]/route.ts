import { requireMembership, requireUser } from "@/lib/auth";
import { disconnectGitHubInstallation } from "@/lib/github";
import { errorResponse, fail, ok, verifyMutation } from "@/lib/http";

/** Disconnects Kanbo's record; GitHub App uninstalling remains a GitHub-side action. */
export async function DELETE(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (membership.role !== "owner" && membership.role !== "admin") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ตัดการเชื่อมต่อ GitHub App ได้");
    const { id } = await params;
    return ok(await disconnectGitHubInstallation(membership.workspace_id, user.id, id));
  } catch (error) {
    return errorResponse(error);
  }
}
