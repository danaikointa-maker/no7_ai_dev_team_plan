import { requireMembership, requireUser } from "@/lib/auth";
import { getAgentConnection, isAgentManager, testAgentConnection } from "@/lib/agents";
import { errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { rateLimit } from "@/lib/rate-limit";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    if (!isAgentManager(membership.role)) return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่ทดสอบ agent integration ได้");
    if (!(await rateLimit(`${user.id}:agent-test`, 30, 3600))) return fail(429, "ทดสอบ agent บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    const { id } = await params;
    const connection = await getAgentConnection(membership.workspace_id, id);
    return ok(await testAgentConnection(connection, user.id));
  } catch (error) {
    return errorResponse(error);
  }
}
