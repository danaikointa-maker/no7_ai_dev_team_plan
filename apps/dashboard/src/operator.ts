// Pure helpers for the operator registry panel: no React, no DOM, so `node --test` can pin them.

export type PlatformTenant = {
  id: string
  name: string
  status: string
  created_at: string
  active_member_count: number
  project_count: number
}

// The API answers with a stable detail code (`super_admin_required`, `invalid_identity_token`, ...).
// Showing that code is useful; showing anything the token could leak is not.
export function detailFrom(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail?: unknown }).detail
    if (typeof detail === 'string' && detail.length > 0) return detail
  }
  return `http_${status}`
}

// A token pasted with stray spaces or a pasted "Bearer " prefix must still work, and the result must
// only ever carry the token in the Authorization header — never in the URL or the body.
export function bearerHeaders(rawToken: string): Record<string, string> | null {
  const token = rawToken.trim().replace(/^Bearer\b\s*/i, '').trim()
  if (!token) return null
  return { Accept: 'application/json', Authorization: `Bearer ${token}` }
}

// Anything that is not a JSON array (an HTML proxy page, an object, null) means "no rows", not a guess.
export function registryRows(body: unknown): PlatformTenant[] {
  return Array.isArray(body) ? (body as PlatformTenant[]) : []
}

export type ProjectRow = {
  id: string
  tenant_id: string
  name: string
  status: string
  role: string | null
  created_at: string
}

// `GET /api/v1/projects` is scoped to the caller's memberships, so the panel shows exactly what the
// token is allowed to see. A non-array body means "nothing to show", never invented rows.
export function projectRows(body: unknown): ProjectRow[] {
  return Array.isArray(body) ? (body as ProjectRow[]) : []
}

// Response headers, or anything header-like (the tests pass plain objects).
type HeaderSource = { get(name: string): string | null } | Record<string, string> | null

const REQUEST_ID_PATTERN = /^[A-Za-z0-9._-]{8,64}$/

// The API puts its correlation id on every response. Showing it next to a refusal is what lets an
// operator grep the server log for that one request — so it is read here and validated strictly,
// never rendered as-is if it does not look like one of our ids.
export function requestIdFrom(headers: HeaderSource): string | null {
  if (!headers) return null
  const raw =
    typeof (headers as { get?: unknown }).get === 'function'
      ? (headers as { get(name: string): string | null }).get('x-request-id')
      : (headers as Record<string, string>)['x-request-id'] ??
        (headers as Record<string, string>)['X-Request-ID'] ??
        null
  if (typeof raw !== 'string') return null
  const candidate = raw.trim()
  return REQUEST_ID_PATTERN.test(candidate) ? candidate : null
}

export const TENANT_STATUSES = ['active', 'suspended'] as const
export const REGISTRY_PAGE_SIZE = 100

// The panel asks for one bounded page. The status filter is a value the API documents
// (`active`/`suspended`); anything else is dropped rather than sent to be rejected.
export function registryQuery(
  status: string | null = null,
  page: { limit?: number; offset?: number } = {},
): string {
  const rawLimit = page.limit ?? REGISTRY_PAGE_SIZE
  const safeLimit = Number.isFinite(rawLimit)
    ? Math.min(200, Math.max(1, Math.trunc(rawLimit)))
    : REGISTRY_PAGE_SIZE
  const params = new URLSearchParams({ limit: String(safeLimit) })
  if (status && (TENANT_STATUSES as readonly string[]).includes(status)) {
    params.set('status', status)
  }
  // Same rule as the audit panel: an offset that does not move the page is not written, and a
  // negative or non-finite one can only come from a bug, so it is dropped instead of sent.
  const rawOffset = page.offset
  if (rawOffset !== undefined && Number.isFinite(rawOffset) && Math.trunc(rawOffset) > 0) {
    params.set('offset', String(Math.trunc(rawOffset)))
  }
  return `?${params.toString()}`
}

export const PROJECTS_PAGE_SIZE = 50

// The API's lifecycle enum, in the order the panel offers it. `test_dashboard_endpoints.py` reads the
// enum from the OpenAPI schema, so this copy cannot drift from the route.
export const PROJECT_STATUSES = ['registered', 'active', 'archived'] as const

// The projects panel pages the same way the registry does: `limit` clamped to the API's maximum and an
// `offset` only when it actually moves. Anything unusable is dropped, never sent to be rejected.
export function projectsQuery(
  page: { limit?: number; offset?: number; status?: string } = {},
): string {
  const rawLimit = page.limit ?? PROJECTS_PAGE_SIZE
  const safeLimit = Number.isFinite(rawLimit)
    ? Math.min(200, Math.max(1, Math.trunc(rawLimit)))
    : PROJECTS_PAGE_SIZE
  const params = new URLSearchParams({ limit: String(safeLimit) })
  const rawOffset = page.offset
  if (rawOffset !== undefined && Number.isFinite(rawOffset) && Math.trunc(rawOffset) > 0) {
    params.set('offset', String(Math.trunc(rawOffset)))
  }
  // A status the API does not declare is dropped here instead of earning a 422 there.
  const status = page.status?.trim()
  if (status && (PROJECT_STATUSES as readonly string[]).includes(status)) {
    params.set('status', status)
  }
  return `?${params.toString()}`
}

export type OperatorIdentity = {
  email: string
  role: string
  active: boolean
}

// `GET /api/v1/me` answers five safe fields; the panel shows two of them (who this token is) and
// refuses to guess when the shape is not what the API documents.
export function identityFrom(body: unknown): OperatorIdentity | null {
  if (!body || typeof body !== 'object') return null
  const candidate = body as Record<string, unknown>
  const { email, global_role: role, is_active: active } = candidate
  if (typeof email !== 'string' || email.length === 0) return null
  if (typeof role !== 'string' || role.length === 0) return null
  return { email, role, active: active !== false }
}

// A timestamp cell must never be the thing that breaks the page. `new Date(value).toISOString()`
// throws `RangeError` for anything `Date` cannot parse, and a throw during render unmounts the whole
// panel — so an unreadable value becomes a dash instead.
export const UNREADABLE_DATE = '—'

export function createdDay(value: string): string {
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return UNREADABLE_DATE
  return parsed.toISOString().slice(0, 10)
}
