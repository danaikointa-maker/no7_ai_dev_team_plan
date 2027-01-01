export type Task = { id: string; title: string; version: number; status: string }
export type TaskDetail = Task & { created_at: string; created_by: string }
export const TASK_PAGE_SIZE = 50
export function taskQuery(offset = 0): string {
  const safe = Number.isFinite(offset) ? Math.max(0, Math.trunc(offset)) : 0
  return `?limit=${TASK_PAGE_SIZE}${safe ? `&offset=${safe}` : ''}`
}
export function taskPath(project: string, task?: string): string | null {
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
  if (!uuid.test(project) || (task !== undefined && !uuid.test(task))) return null
  return `/api/v1/projects/${project}/tasks${task ? `/${task}` : ''}`
}
export function taskTitle(value: string): string | null {
  const title = value.trim()
  return title && [...title].length <= 300 ? title : null
}

export function taskFrom(body: unknown, project: string): Task | null {
  if (!body || typeof body !== 'object') return null
  const task = body as Record<string, unknown>
  if (!taskPath(project) || typeof task.project_id !== 'string'
    || task.project_id.toLowerCase() !== project.toLowerCase()
    || typeof task.id !== 'string' || !taskPath(task.id)
    || typeof task.title !== 'string' || !taskTitle(task.title)
    || typeof task.status !== 'string' || !task.status
    || typeof task.version !== 'number' || !Number.isSafeInteger(task.version) || task.version < 1) return null
  return { id: task.id, title: task.title, status: task.status, version: task.version }
}

export function taskDetailFrom(body: unknown, project: string, expectedTaskId: string): TaskDetail | null {
  const task = taskFrom(body, project)
  if (!task || task.id.toLowerCase() !== expectedTaskId.toLowerCase() || !body || typeof body !== 'object') return null
  const detail = body as Record<string, unknown>
  if (typeof detail.created_at !== 'string' || !Number.isFinite(Date.parse(detail.created_at))
    || typeof detail.created_by !== 'string' || !taskPath(detail.created_by)) return null
  return { ...task, created_at: detail.created_at, created_by: detail.created_by }
}

export function taskRows(body: unknown, project: string): Task[] | null {
  if (!taskPath(project) || !Array.isArray(body)) return null
  const rows: Task[] = []
  for (const item of body) {
    const row = taskFrom(item, project)
    if (!row) return null
    rows.push(row)
  }
  return rows
}