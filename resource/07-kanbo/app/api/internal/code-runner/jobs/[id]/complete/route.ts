import { codeRunnerCompletionSchema, completeGitHubCodeJob, runnerIsAuthorized } from "@/lib/github";
import { body, errorResponse, fail, ok } from "@/lib/http";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    if (!runnerIsAuthorized(request)) return fail(404, "ไม่พบ endpoint");
    const { id } = await params;
    return ok(await completeGitHubCodeJob(id, await body(request, codeRunnerCompletionSchema)));
  } catch (error) {
    return errorResponse(error);
  }
}
