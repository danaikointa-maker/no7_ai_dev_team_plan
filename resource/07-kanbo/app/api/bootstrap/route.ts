import { getMembership, publicUser, requireUser } from "@/lib/auth";
import { many, one } from "@/lib/db";
import { errorResponse, ok } from "@/lib/http";
import { listProjectTasks } from "@/lib/tasks";

export async function GET(request: Request) {
  try {
    const user = await requireUser();
    const membership = await getMembership(user.id);
    if (!membership) return errorResponse(new Error("No workspace"));
    const workspaceId = membership.workspace_id;
    const projects = await many<Record<string, unknown>>(
      `SELECT p.*,COUNT(t.id) AS task_count,
        SUM(CASE WHEN t.column_id='done' THEN 1 ELSE 0 END) AS done_count,
        COALESCE(SUM(t.points),0) AS points_total,
        COALESCE(SUM(CASE WHEN t.column_id='done' THEN t.points ELSE 0 END),0) AS points_done
       FROM projects p LEFT JOIN tasks t ON t.project_id=p.id
       WHERE p.workspace_id=? GROUP BY p.id ORDER BY p.position,p.created_at`,
      [workspaceId],
    );
    const requested = new URL(request.url).searchParams.get("projectId");
    const selectedId = projects.some((project) => project.id === requested) ? requested : String(projects[0]?.id ?? "");
    const tasks = selectedId ? await listProjectTasks(selectedId) : [];
    const [users, activities, presence] = await Promise.all([
      many(`SELECT u.id,u.email,u.name,u.title,u.tone,u.avatar_url AS avatarUrl,u.capacity_hours AS capacityHours,m.role
            FROM workspace_members m JOIN users u ON u.id=m.user_id WHERE m.workspace_id=? ORDER BY u.name`, [workspaceId]),
      selectedId
        ? many(`SELECT a.id,a.type,a.text,a.created_at AS createdAt,u.name AS actorName FROM activities a LEFT JOIN users u ON u.id=a.actor_id
                WHERE a.project_id=? ORDER BY a.created_at DESC LIMIT 30`, [selectedId])
        : [],
      many(`SELECT p.user_id AS userId,p.project_id AS projectId,p.task_id AS taskId,p.state,p.updated_at AS updatedAt,u.name
            FROM presence p JOIN users u ON u.id=p.user_id WHERE p.workspace_id=? AND p.updated_at>?`, [workspaceId, new Date(Date.now() - 45_000).toISOString()]),
    ]);
    const projectDtos = projects.map((project) => {
      const taskCount = Number(project.task_count ?? 0);
      const doneCount = Number(project.done_count ?? 0);
      const pointsTotal = Number(project.points_total ?? 0);
      const pointsDone = Number(project.points_done ?? 0);
      return {
        id: project.id,
        name: project.name,
        keyPrefix: project.key_prefix,
        tone: project.tone,
        sprint: project.sprint,
        startDate: project.start_date,
        endDate: project.end_date,
        progress: taskCount ? Math.round((doneCount / taskCount) * 100) : 0,
        openTasks: taskCount - doneCount,
        taskCount,
        pointsDone,
        pointsTotal,
        daysLeft: project.end_date ? Math.max(0, Math.ceil((Date.parse(`${project.end_date}T23:59:59Z`) - Date.now()) / 86400_000)) : 0,
      };
    });
    return ok({
      user: publicUser(user),
      membership: { workspaceId, name: membership.workspace_name, role: membership.role },
      users,
      projects: projectDtos,
      project: projectDtos.find((project) => project.id === selectedId) ?? null,
      tasks,
      activities,
      presence,
    });
  } catch (error) {
    return errorResponse(error);
  }
}