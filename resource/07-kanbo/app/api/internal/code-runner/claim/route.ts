import { claimGitHubCodeJob, runnerIsAuthorized } from "@/lib/github";
import { errorResponse, fail, ok } from "@/lib/http";

export const runtime = "nodejs";

/** Private pull endpoint for the hardened Docker Compose Codex runner only. */
export async function POST(request: Request) {
  try {
    if (!runnerIsAuthorized(request)) return fail(404, "ไม่พบ endpoint");
    return ok(await claimGitHubCodeJob(request));
  } catch (error) {
    return errorResponse(error);
  }
}
