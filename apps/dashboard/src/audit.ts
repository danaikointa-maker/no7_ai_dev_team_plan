// Pure helpers for the audit panel: no React, no DOM, so `node --test` can pin every rule.
//
// The API answers `GET /api/v1/tenants/{id}/audit` with a list of `AuditLogRead` rows. This module
// decides what may be shown: an action, who did it, when, and the correlation id if the row carries
// one. A row whose shape does not match is skipped — a half-read audit trail is worse than none.

import { pageStep } from './paging.ts'

export const AUDIT_PAGE_SIZE = 20
export const AUDIT_MAX_PAGE_SIZE = 200

const REQUEST_ID_PATTERN = /^[A-Za-z0-9._-]{8,64}$/

export type AuditRow = {
  id: string
  action: string
  resourceType: string
  resourceId: string
  actorUserId: string | null
  createdAt: string
  requestId: string | null
}

// Bounded page: the API caps `limit` at 200, so an out-of-range value is clamped instead of sent.
export function auditQuery(limit: number = AUDIT_PAGE_SIZE): string {
  const safe = Number.isFinite(limit)
    ? Math.min(AUDIT_MAX_PAGE_SIZE, Math.max(1, Math.trunc(limit)))
    : AUDIT_PAGE_SIZE
  return `?limit=${safe}`
}

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

// The same patterns the API applies, so a value is refused in the browser instead of returning a 422.
const ACTION_PATTERN = /^[a-z][a-z0-9_]*\.[a-z0-9_]+$/
const ACTION_PREFIX_PATTERN = /^[a-z][a-z0-9_]{0,63}\.$/
const REQUEST_ID_QUERY_PATTERN = /^[A-Za-z0-9._-]{8,64}$/
const RESOURCE_ID_PATTERN = /^[A-Za-z0-9._:-]{1,255}$/
const TIMEZONE_PATTERN = /^\d{4}-\d{2}-\d{2}T[0-9:.]+(Z|[+-]\d{2}:\d{2})$/
export const RESOURCE_TYPES = ['tenant', 'project', 'account'] as const

export type AuditFilterInput = {
  action?: string
  actionPrefix?: string
  requestId?: string
  resourceType?: string
  resourceId?: string
  actorUserId?: string
  since?: string
  until?: string
  limit?: number
  // Rows to skip. The API accepts any value >= 0; the panel only ever steps by one page.
  offset?: number
}

export type AuditQuery = {
  query: string
  // Query parameter names that were dropped because the value could never be valid.
  rejected: string[]
  // The API's own refusal code for a window that is inverted, mirrored so the panel can show it.
  error: 'invalid_audit_window' | null
}

function timezoneBound(value: string | undefined): string | null {
  if (value === undefined || value.trim() === '') return null
  const candidate = value.trim()
  if (!TIMEZONE_PATTERN.test(candidate) || Number.isNaN(Date.parse(candidate))) return null
  return candidate
}

// Every filter is optional; an unusable value is dropped and named, never sent to be rejected.
export function auditQueryFor(filters: AuditFilterInput = {}): AuditQuery {
  const params = new URLSearchParams()
  const rejected: string[] = []
  const limit = filters.limit ?? AUDIT_PAGE_SIZE
  params.set(
    'limit',
    String(Number.isFinite(limit) ? Math.min(AUDIT_MAX_PAGE_SIZE, Math.max(1, Math.trunc(limit))) : AUDIT_PAGE_SIZE),
  )

  // `offset` is the only filter with a lower bound the API states (ge=0): negative values are named
  // and dropped, zero is the default and is not written into the query.
  const rawOffset = filters.offset
  if (rawOffset !== undefined) {
    if (!Number.isFinite(rawOffset) || rawOffset < 0) rejected.push('offset')
    else if (Math.trunc(rawOffset) > 0) params.set('offset', String(Math.trunc(rawOffset)))
  }

  const action = filters.action?.trim()
  if (action) {
    if (ACTION_PATTERN.test(action)) params.set('action', action)
    else rejected.push('action')
  }

  const actionPrefix = filters.actionPrefix?.trim()
  if (actionPrefix) {
    if (ACTION_PREFIX_PATTERN.test(actionPrefix)) params.set('action_prefix', actionPrefix)
    else rejected.push('action_prefix')
  }

  const requestId = filters.requestId?.trim()
  if (requestId) {
    if (REQUEST_ID_QUERY_PATTERN.test(requestId)) params.set('request_id', requestId)
    else rejected.push('request_id')
  }

  const resourceId = filters.resourceId?.trim()
  if (resourceId) {
    if (RESOURCE_ID_PATTERN.test(resourceId)) params.set('resource_id', resourceId)
    else rejected.push('resource_id')
  }

  const actorUserId = filters.actorUserId?.trim()
  if (actorUserId) {
    if (UUID_PATTERN.test(actorUserId)) params.set('actor_user_id', actorUserId)
    else rejected.push('actor_user_id')
  }

  const resourceType = filters.resourceType?.trim()
  if (resourceType) {
    if ((RESOURCE_TYPES as readonly string[]).includes(resourceType)) params.set('resource_type', resourceType)
    else rejected.push('resource_type')
  }

  const since = timezoneBound(filters.since)
  const until = timezoneBound(filters.until)
  if (filters.since?.trim() && since === null) rejected.push('since')
  if (filters.until?.trim() && until === null) rejected.push('until')

  // An inverted window is a real mistake, and the API names it: refuse it here with the same code.
  if (since !== null && until !== null && Date.parse(since) > Date.parse(until)) {
    return { query: `?${params.toString()}`, rejected, error: 'invalid_audit_window' }
  }
  if (since !== null) params.set('since', since)
  if (until !== null) params.set('until', until)

  return { query: `?${params.toString()}`, rejected, error: null }
}

// The tenant id travels in the path, so it is validated before it is used: an id that is not a UUID
// cannot become a request at all.
export function auditPath(tenantId: string, filters: AuditFilterInput = {}): string | null {
  if (!UUID_PATTERN.test(tenantId)) return null
  return `/api/v1/tenants/${tenantId}/audit${auditQueryFor(filters).query}`
}

function text(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null
}

// The audit writer attaches the producing request id into `details`; only a well-formed one is shown,
// because it is meant to be pasted into a log search.
export function requestIdFromDetails(details: unknown): string | null {
  if (!details || typeof details !== 'object') return null
  const candidate = text((details as { request_id?: unknown }).request_id)
  return candidate !== null && REQUEST_ID_PATTERN.test(candidate) ? candidate : null
}

export function auditRows(body: unknown): AuditRow[] {
  if (!Array.isArray(body)) return []
  const rows: AuditRow[] = []
  for (const item of body) {
    if (!item || typeof item !== 'object') continue
    const candidate = item as Record<string, unknown>
    const id = text(candidate.id)
    const action = text(candidate.action)
    const createdAt = text(candidate.created_at)
    // A row without an id, an action or a timestamp cannot be trusted to mean anything.
    if (id === null || action === null || createdAt === null) continue
    rows.push({
      id,
      action,
      resourceType: text(candidate.resource_type) ?? 'unknown',
      resourceId: text(candidate.resource_id) ?? '—',
      actorUserId: text(candidate.actor_user_id),
      createdAt,
      requestId: requestIdFromDetails(candidate.details),
    })
  }
  return rows
}

// A page keeps the rows it can read and reports how many it could not, so the panel can say so
// instead of quietly showing fewer rows than the API returned.
export function auditPage(body: unknown): { rows: AuditRow[]; skipped: number } {
  const rows = auditRows(body)
  const received = Array.isArray(body) ? body.length : 0
  return { rows, skipped: Math.max(0, received - rows.length) }
}

// Paging is arithmetic, not UI: a short page is the last page, and asking for "before the first
// page" is not a request at all. Both directions return null when there is nowhere to go.
export function auditStep(
  offset: number,
  returned: number,
  direction: 'next' | 'prev',
): number | null {
  // The arithmetic is shared with every other table; only the page size is the audit panel's.
  return pageStep(offset, returned, AUDIT_PAGE_SIZE, direction)
}

export const AUDIT_CSV_COLUMNS = [
  'created_at',
  'action',
  'domain',
  'resource_type',
  'resource_id',
  'actor_user_id',
  'request_id',
  'id',
] as const

// A spreadsheet evaluates a cell that starts with one of these, so a value from the API is never the
// first thing in the cell: a leading apostrophe keeps it text. `-` is excluded on purpose because a
// negative number in a numeric column is not an attack — the columns here are text only.
const CSV_FORMULA_PREFIXES = ['=', '+', '@', '\t', '\r']

function csvCell(value: string | null): string {
  const raw = value === null ? '' : value
  const neutralised = CSV_FORMULA_PREFIXES.some((prefix) => raw.startsWith(prefix))
    ? `'${raw}`
    : raw
  // RFC 4180: double the quotes, wrap when the value holds a separator, a quote or a newline.
  if (/[",\n\r]/.test(neutralised)) return `"${neutralised.replace(/"/g, '""')}"`
  return neutralised
}

// The page the operator is looking at, as CSV: the exact rows on screen, one header line, no totals
// and no hidden columns. Read-only — it serialises what was already fetched.
export function auditCsv(rows: AuditRow[]): string {
  const lines = [AUDIT_CSV_COLUMNS.join(',')]
  for (const row of rows) {
    lines.push(
      [
        csvCell(row.createdAt),
        csvCell(row.action),
        csvCell(actionDomain(row.action)),
        csvCell(row.resourceType),
        csvCell(row.resourceId),
        csvCell(row.actorUserId),
        csvCell(row.requestId),
        csvCell(row.id),
      ].join(','),
    )
  }
  return lines.join('\n') + '\n'
}

// A file name that says which tenant, which page and when — so two downloads cannot be confused and a
// file pasted into a ticket still carries its context.
export function auditExportName(tenantName: string, offset: number, now: Date = new Date()): string {
  // Keep the name readable but never let it start or end with a dot or a dash: a value like
  // `../../etc/passwd` must not become a name that looks like a path.
  const safeTenant =
    tenantName
      .replace(/[^A-Za-z0-9._-]+/g, '-')
      .replace(/^[.-]+|[.-]+$/g, '') || 'tenant'
  const stamp = now.toISOString().replace(/[:.]/g, '-').slice(0, 19)
  return `audit-${safeTenant}-offset${Math.max(0, Math.trunc(offset))}-${stamp}.csv`
}

// `2026-11-12T06:35:25.123456+00:00` is unreadable in a table; keep the date and the minute.
export function auditTime(createdAt: string): string {
  const parsed = new Date(createdAt)
  if (Number.isNaN(parsed.getTime())) return createdAt
  const iso = parsed.toISOString()
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)}`
}

// An actor id is a UUID; eight characters are enough to follow one account through a trail.
export function actorLabel(actorUserId: string | null): string {
  if (actorUserId === null) return 'system'
  return actorUserId.slice(0, 8)
}

// The action is a stable `domain.event` code (`tenant.updated`, `project.status_changed`, ...).
export function actionDomain(action: string): string {
  const dot = action.indexOf('.')
  return dot === -1 ? action : action.slice(0, dot)
}
