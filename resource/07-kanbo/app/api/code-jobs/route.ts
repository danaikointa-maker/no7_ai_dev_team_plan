import { requireMembership, requireUser } from "@/lib/auth";
import { listGitHubCodeJobs, startGitHubCodeJob, startGitHubCodeJobSchema } from "@/lib/github";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { rateLimit } from "@/lib/rate-limit";

export async function GET(request: Request) {
  try {
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const projectId = new URL(request.url).searchParams.get("projectId");
    return ok({ jobs: await listGitHubCodeJobs(membership.workspace_id, user.id, membership.role, projectId) });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const user = await requireUser();
    const { membership } = await requireMembership(user.id);
    const workspaceLimit = Number(process.env.CODEX_JOBS_PER_WORKSPACE_HOUR);
    const userLimit = Number(process.env.CODEX_JOBS_PER_USER_HOUR);
    const maxWorkspace = Number.isFinite(workspaceLimit) && workspaceLimit > 0 ? Math.max(1, Math.min(50, Math.floor(workspaceLimit))) : 6;
    const maxUser = Number.isFinite(userLimit) && userLimit > 0 ? Math.max(1, Math.min(20, Math.floor(userLimit))) : 2;
    if (!(await rateLimit(`${membership.workspace_id}:code-job`, maxWorkspace, 3600))) return fail(429, "workspace เริ่ม Codex code jobs บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    if (!(await rateLimit(`${user.id}:code-job`, maxUser, 3600))) return fail(429, "คุณเริ่ม Codex code jobs บ่อยเกินไป กรุณาลองใหม่ภายหลัง");
    const input = await body(request, startGitHubCodeJobSchema);
    return created({ job: await startGitHubCodeJob(membership.workspace_id, user.id, input) });
  } catch (error) {
    return errorResponse(error);
  }
}
