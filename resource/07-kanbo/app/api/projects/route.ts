import { requireMembership } from "@/lib/auth";
import { id, now, run } from "@/lib/db";
import { body, created, errorResponse, fail, verifyMutation } from "@/lib/http";
import { projectCreateSchema } from "@/lib/project-schema";

export async function POST(request: Request) {
  try {
    verifyMutation(request);
    const { user, membership } = await requireMembership();
    if (membership.role === "member") return fail(403, "เฉพาะผู้ดูแลเท่านั้นที่สร้างโปรเจกต์ได้");
    const input = await body(request, projectCreateSchema);
    const projectId = id("prj");
    const timestamp = now();
    await run(
      `INSERT INTO projects (id,workspace_id,name,key_prefix,tone,sprint,start_date,end_date,position,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,(SELECT COUNT(*) FROM projects WHERE workspace_id=?),?,?)`,
      [projectId, membership.workspace_id, input.name, input.keyPrefix, input.tone, input.sprint, input.startDate ?? null, input.endDate ?? null, membership.workspace_id, timestamp, timestamp],
    );
    return created({ id: projectId, actorId: user.id });
  } catch (error) {
    return errorResponse(error);
  }
}