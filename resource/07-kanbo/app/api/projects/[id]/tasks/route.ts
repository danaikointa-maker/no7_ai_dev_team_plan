import { requireProject, requireUser } from "@/lib/auth";
import { errorResponse, ok } from "@/lib/http";
import { listProjectTasks } from "@/lib/tasks";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  try {
    const user = await requireUser();
    const { id } = await params;
    await requireProject(user.id, id);
    return ok({ tasks: await listProjectTasks(id) });
  } catch (error) {
    return errorResponse(error);
  }
}