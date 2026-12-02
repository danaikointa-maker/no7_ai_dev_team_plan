import { codeRunnerEventSchema, recordGitHubCodeRunnerEvent, runnerIsAuthorized } from "@/lib/github";
import { body, errorResponse, fail, ok } from "@/lib/http";

export const runtime = "nodejs";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    if (!runnerIsAuthorized(request)) return fail(404, "ไม่พบ endpoint");
    const { id } = await params;
    return ok(await recordGitHubCodeRunnerEvent(id, await body(request, codeRunnerEventSchema)));
  } catch (error) {
    return errorResponse(error);
  }
}
