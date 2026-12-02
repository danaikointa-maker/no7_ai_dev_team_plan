import { requireMembership } from "@/lib/auth";
import { body, created, errorResponse, fail, ok, verifyMutation } from "@/lib/http";
import { listLocalSources, registerLocalSource, registerLocalSourceSchema } from "@/lib/local-sources";

export const runtime = "nodejs";

export async function GET() {
  try {
    const { user, membership } = await requireMembership();
    return ok(await listLocalSources(membership.workspace_id, user.id));
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const { user, membership } = await requireMembership();
    const input = await body(request, registerLocalSourceSchema);
    const source = await registerLocalSource(membership.workspace_id, user.id, input);
    return created({ source });
  } catch (error) {
    return errorResponse(error);
  }
}
