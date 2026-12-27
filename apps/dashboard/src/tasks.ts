export type Task = { id: string; title: string; version: number; status: string }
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

export function taskFrom(body: unknown): Task | null {
  if (!body || typeof body !== 'object') return null
  const task = body as Record<string, unknown>
  if (typeof task.id !== 'string' || !taskPath(task.id)
    || typeof task.title !== 'string' || !taskTitle(task.title)
    || typeof task.status !== 'string' || !task.status
    || typeof task.version !== 'number' || !Number.isSafeInteger(task.version) || task.version < 1) return null
  return { id: task.id, title: task.title, status: task.status, version: task.version }
}

export function taskRows(body: unknown): Task[] | null {
  if (!Array.isArray(body)) return null
  const rows: Task[] = []
  for (const item of body) {
    const row = taskFrom(item)
    if (!row) return null
    rows.push(row)
  }
  return rows
}