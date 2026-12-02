import { requireMembership, requireUser } from "@/lib/auth";
import { isAgentManager, rejectAgentJob } from "@/lib/agents";
import { errorResponse, fail, ok, verifyMutation } from "@/lib/http";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (!isAgentManager(membership.role)) return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ปฏิเสธ action ของ agent ได้");
    const { id } = await params;
    return ok({ job: await rejectAgentJob(membership.workspace_id, id, user.id) });
  } catch (error) {
    return errorResponse(error);
  }
}
