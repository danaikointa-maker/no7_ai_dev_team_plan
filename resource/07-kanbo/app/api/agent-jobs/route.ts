import { z } from "zod";
import { requireMembership, requireUser } from "@/lib/auth";
import { isAgentManager, listAgentJobs, startAgentJob } from "@/lib/agents";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { rateLimit } from "@/lib/rate-limit";

const createSchema = z.object({
  connectionId: z.string().min(1),
  projectId: z.string().min(1).nullable().optional(),
  taskId: z.string().min(1).nullable().optional(),
  proposalScope: z.enum(["project", "workspace_project"]).optional(),
  prompt: z.string().trim().min(3).max(12_000),
  mcpTool: z.string().trim().min(1).max(200).nullable().optional(),
  mcpArguments: z.unknown().optional(),
});

export async function GET(request: Request) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const projectId = new URL(request.url).searchParams.get("projectId");
    return ok({ jobs: await listAgentJobs(membership.workspace_id, user.id, membership.role, projectId) });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const requestedLimit = Number(process.env.AGENT_JOBS_PER_HOUR);
    const limit = Number.isFinite(requestedLimit) && requestedLimit > 0 ? Math.max(1, Math.min(Math.floor(requestedLimit), 300)) : 30;
    if (!(await rateLimit(`${user.id}:agent-job`, limit, 3600))) return fail(429, "เริ่ม agent jobs บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    const input = await body(request, createSchema);
    if (input.proposalScope === "workspace_project" && !isAgentManager(membership.role)) {
      return fail(403, "เฉพาะ Owner หรือ Admin เท่านั้นที่เริ่มข้อเสนอสร้างโปรเจกต์ผ่าน agent ได้");
    }
    const job = await startAgentJob(membership.workspace_id, user.id, input);
    return created({ job });
  } catch (error) {
    return errorResponse(error);
  }
}
