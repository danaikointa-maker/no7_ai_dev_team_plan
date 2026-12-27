export type Task = { id: string; title: string; version: number; status: string }
export function taskPath(project: string, task?: string): string | null {
  const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
  if (!uuid.test(project) || (task !== undefined && !uuid.test(task))) return null
  return `/api/v1/projects/${project}/tasks${task ? `/${task}` : ''}`
}
export function taskTitle(value: string): string | null {
  const title = value.trim()
  return title && [...title].length <= 300 ? title : null
}