import syntheticFixture from '../../../examples/trading-office-v1/events.synthetic.json' with { type: 'json' }

/**
 * Read-only frontend projection of Gold Agent task events.
 *
 * This module does not fetch, persist, schedule or execute anything. The caller
 * must supply authorized events for exactly one workspace and an observation time.
 */
export const GOLD_AGENTS = [
  { id: 'gold_market_analyst', name: 'Market Analyst', role: 'Market context' },
  { id: 'gold_technical_analyst', name: 'Technical Analyst', role: 'Trend & structure' },
  { id: 'gold_quant_reviewer', name: 'Quant Reviewer', role: 'Model validation' },
  { id: 'gold_strategy_reviewer', name: 'Strategy Reviewer', role: 'Counter-check' },
  { id: 'gold_risk_observer', name: 'Risk Observer', role: 'Risk observation only' },
  { id: 'gold_team_lead', name: 'Team Lead', role: 'Advisory synthesis' },
] as const

export type AgentId = (typeof GOLD_AGENTS)[number]['id']
export type TaskEventStatus = 'queued' | 'analyzing' | 'review_required' | 'completed' | 'failed' | 'cancelled'
export type TaskEventDetail =
  | 'Task queued'
  | 'Analysis is in progress'
  | 'Review is required'
  | 'Analysis completed'
  | 'Analysis failed'
  | 'Analysis cancelled'
  | 'Source snapshot unavailable'
  | 'Source snapshot invalid'
  | 'Upstream provider unavailable'
  | 'Research budget exhausted'
export type AgentStatus = TaskEventStatus | 'offline'
export type OfficeFreshness = 'recent' | 'stale' | 'no_events'

export type OfficeScope = {
  tenant_id: string
  project_id: string
  trading_workspace_id: string
}

export type TaskStateEvent = OfficeScope & {
  event_id: string
  event_type: 'trading.agent_task.state_changed'
  schema_version: 1
  task_id: string
  run_id: string
  agent_id: AgentId
  seq: number
  occurred_at: string
  status: TaskEventStatus
  symbol?: string
  timeframe?: string
  source_snapshot_id?: string
  detail?: TaskEventDetail
}

export type OfficeCard = {
  id: AgentId
  name: string
  role: string
  status: AgentStatus
  freshness: OfficeFreshness
  event: TaskStateEvent | null
}

const agentIds = new Set<string>(GOLD_AGENTS.map((agent) => agent.id))
const validEventStatuses = new Set<TaskEventStatus>([
  'queued', 'analyzing', 'review_required', 'completed', 'failed', 'cancelled',
])
const validEventDetails = new Set<TaskEventDetail>([
  'Task queued', 'Analysis is in progress', 'Review is required', 'Analysis completed',
  'Analysis failed', 'Analysis cancelled', 'Source snapshot unavailable',
  'Source snapshot invalid', 'Upstream provider unavailable', 'Research budget exhausted',
])
const identifierPattern = /^[A-Za-z0-9._:-]{1,128}$/
const taskStatusTransitions: Record<TaskEventStatus, readonly TaskEventStatus[]> = {
  queued: ['analyzing', 'failed', 'cancelled'],
  analyzing: ['review_required', 'completed', 'failed', 'cancelled'],
  review_required: ['completed', 'failed', 'cancelled'],
  completed: [],
  failed: [],
  cancelled: [],
}
const taskStatusDetails: Record<TaskEventStatus, ReadonlySet<TaskEventDetail>> = {
  queued: new Set(['Task queued']),
  analyzing: new Set(['Analysis is in progress']),
  review_required: new Set(['Review is required']),
  completed: new Set(['Analysis completed']),
  failed: new Set([
    'Analysis failed', 'Source snapshot unavailable', 'Source snapshot invalid',
    'Upstream provider unavailable', 'Research budget exhausted',
  ]),
  cancelled: new Set(['Analysis cancelled']),
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value)
}

function isScope(value: unknown): value is OfficeScope & Record<string, unknown> {
  if (!isRecord(value)) return false
  return ['tenant_id', 'project_id', 'trading_workspace_id'].every((key) => (
    typeof value[key] === 'string' && identifierPattern.test(value[key])
  ))
}

function checkedEvent(value: unknown): { event: TaskStateEvent; time: number } {
  if (!isRecord(value) || !isScope(value)) throw new Error('office_event_invalid')
  const allowed = new Set([
    'event_id', 'event_type', 'schema_version', 'tenant_id', 'project_id',
    'trading_workspace_id', 'task_id', 'run_id', 'agent_id', 'seq',
    'occurred_at', 'status', 'symbol', 'timeframe', 'source_snapshot_id', 'detail',
  ])
  if (Object.keys(value).some((key) => !allowed.has(key))) throw new Error('office_event_invalid')
  if (
    value.event_type !== 'trading.agent_task.state_changed' ||
    value.schema_version !== 1 ||
    typeof value.event_id !== 'string' ||
    !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(value.event_id) ||
    typeof value.task_id !== 'string' || !identifierPattern.test(value.task_id) ||
    typeof value.run_id !== 'string' || !identifierPattern.test(value.run_id) ||
    typeof value.agent_id !== 'string' || !agentIds.has(value.agent_id) ||
    typeof value.seq !== 'number' || !Number.isSafeInteger(value.seq) || value.seq < 0 ||
    typeof value.status !== 'string' || !validEventStatuses.has(value.status as TaskEventStatus) ||
    typeof value.occurred_at !== 'string' ||
    !/(Z|[+-]\d{2}:\d{2})$/.test(value.occurred_at)
  ) throw new Error('office_event_invalid')
  if (
    (value.symbol !== undefined && (
      typeof value.symbol !== 'string' || !/^[A-Za-z0-9_.-]{1,32}$/.test(value.symbol)
    )) ||
    (value.timeframe !== undefined && !['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1'].includes(String(value.timeframe))) ||
    (value.source_snapshot_id !== undefined && (
      typeof value.source_snapshot_id !== 'string' || !identifierPattern.test(value.source_snapshot_id)
    )) ||
    (value.detail !== undefined && (
      typeof value.detail !== 'string' || !validEventDetails.has(value.detail as TaskEventDetail)
    ))
  ) throw new Error('office_event_invalid')
  if (
    value.detail !== undefined &&
    !taskStatusDetails[value.status as TaskEventStatus].has(value.detail as TaskEventDetail)
  ) throw new Error('office_event_detail_mismatch')
  const time = Date.parse(value.occurred_at)
  if (!Number.isFinite(time)) throw new Error('office_event_invalid')
  return { event: value as TaskStateEvent, time }
}

export function projectOffice(
  rawEvents: readonly unknown[],
  scope: OfficeScope,
  observedAt: string,
  staleAfterSeconds = 900,
): OfficeCard[] {
  if (!isScope(scope)) throw new Error('office_scope_missing')
  const observedTime = Date.parse(observedAt)
  if (
    !Number.isFinite(observedTime) || !/(Z|[+-]\d{2}:\d{2})$/.test(observedAt) ||
    !Number.isSafeInteger(staleAfterSeconds) || staleAfterSeconds < 1 ||
    staleAfterSeconds > 86400 || !Array.isArray(rawEvents) || rawEvents.length > 10000
  ) throw new Error('office_projection_invalid')

  const latest = new Map<AgentId, { event: TaskStateEvent; time: number }>()
  const seen = new Map<string, string>()
  const runIdentity = new Map<string, string>()
  const sequences = new Map<string, Array<{ seq: number; time: number; status: TaskEventStatus }>>()
  for (const raw of rawEvents) {
    const { event, time } = checkedEvent(raw)
    if (
      event.tenant_id !== scope.tenant_id || event.project_id !== scope.project_id ||
      event.trading_workspace_id !== scope.trading_workspace_id
    ) throw new Error('office_scope_mismatch')
    const serialized = JSON.stringify(event, Object.keys(event).sort())
    const prior = seen.get(event.event_id)
    if (prior !== undefined) {
      if (prior !== serialized) throw new Error('office_event_conflict')
      continue
    }
    seen.set(event.event_id, serialized)
    if (time > observedTime) throw new Error('office_event_from_future')
    const identity = JSON.stringify([
      event.tenant_id, event.project_id, event.trading_workspace_id,
      event.task_id, event.agent_id,
    ])
    const priorIdentity = runIdentity.get(event.run_id)
    if (priorIdentity !== undefined && priorIdentity !== identity) {
      throw new Error('office_run_identity_conflict')
    }
    runIdentity.set(event.run_id, identity)
    const key = event.run_id
    const sequence = sequences.get(key) ?? []
    sequence.push({ seq: event.seq, time, status: event.status })
    sequences.set(key, sequence)
    const prev = latest.get(event.agent_id)
    if (
      !prev || time > prev.time ||
      (time === prev.time && (
        event.seq > prev.event.seq ||
        (event.seq === prev.event.seq && event.event_id > prev.event.event_id)
      ))
    ) {
      latest.set(event.agent_id, { event, time })
    }
  }
  for (const records of sequences.values()) {
    records.sort((a, b) => a.seq - b.seq)
    for (let i = 1; i < records.length; i++) {
      if (records[i].seq === records[i - 1].seq || records[i].time < records[i - 1].time) {
        throw new Error('office_event_sequence_invalid')
      }
      if (!taskStatusTransitions[records[i - 1].status].includes(records[i].status)) {
        throw new Error('office_event_transition_invalid')
      }
    }
  }
  return GOLD_AGENTS.map((agent) => {
    const record = latest.get(agent.id)
    return {
      ...agent,
      status: record?.event.status ?? 'offline',
      freshness: !record ? 'no_events'
        : observedTime - record.time > staleAfterSeconds * 1000 ? 'stale' : 'recent',
      event: record?.event ?? null,
    }
  })
}

// Synthetic fixtures are explicitly authored and never fetched from Trading Pro.
export const SYNTHETIC_SCOPE = syntheticFixture.scope as OfficeScope
export const SYNTHETIC_OBSERVED_AT = syntheticFixture.observed_at
export const SYNTHETIC_OFFICE_EVENTS = syntheticFixture.events as unknown as readonly TaskStateEvent[]
