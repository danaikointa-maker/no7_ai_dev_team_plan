import { codeRunnerHeartbeatSchema, heartbeatGitHubCodeJob, runnerIsAuthorized } from "@/lib/github";
import { body, errorResponse, fail, ok } from "@/lib/http";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    if (!runnerIsAuthorized(request)) return fail(404, "ไม่พบ endpoint");
    const { id } = await params;
    return ok(await heartbeatGitHubCodeJob(id, await body(request, codeRunnerHeartbeatSchema)));
  } catch (error) {
    return errorResponse(error);
  }
}
