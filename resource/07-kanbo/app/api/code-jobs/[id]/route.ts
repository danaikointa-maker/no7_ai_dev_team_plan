import { requireMembership, requireUser } from "@/lib/auth";
import { getGitHubCodeJob, listGitHubCodeJobEvents } from "@/lib/github";
import { errorResponse, fail, ok } from "@/lib/http";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const { id } = await params;
    const job = await getGitHubCodeJob(membership.workspace_id, id);
    if (membership.role !== "owner" && membership.role !== "admin" && job.createdBy !== user.id) return fail(403, "คุณไม่มีสิทธิ์ดู code job นี้");
    return ok({ job, events: await listGitHubCodeJobEvents(membership.workspace_id, id) });
  } catch (error) {
    return errorResponse(error);
  }
}
