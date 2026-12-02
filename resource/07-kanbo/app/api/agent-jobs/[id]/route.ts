import { requireMembership, requireUser } from "@/lib/auth";
import { getAgentJob, isAgentManager, listAgentJobEvents } from "@/lib/agents";
import { errorResponse, fail, ok } from "@/lib/http";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const { id } = await params;
    const job = await getAgentJob(membership.workspace_id, id);
    if (!isAgentManager(membership.role) && job.createdBy !== user.id) return fail(403, "คุณไม่มีสิทธิ์ดู agent job นี้");
    return ok({ job, events: await listAgentJobEvents(membership.workspace_id, id) });
  } catch (error) {
    return errorResponse(error);
  }
}
