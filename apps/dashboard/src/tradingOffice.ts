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
export type AgentStatus = 'queued' | 'analyzing' | 'review_required' | 'completed' | 'failed' | 'offline'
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
  status: AgentStatus
  symbol?: string
  timeframe?: string
  source_snapshot_id?: string
  detail?: string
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
const validStatuses = new Set<AgentStatus>([
  'queued', 'analyzing', 'review_required', 'completed', 'failed', 'offline',
])

function isRecord(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value)
}

function isScope(value: unknown): value is OfficeScope & Record<string, unknown> {
  if (!isRecord(value)) return false
  return ['tenant_id', 'project_id', 'trading_workspace_id'].every((key) => (
    typeof value[key] === 'string' && value[key].trim().length > 0 && value[key].length <= 128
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
    typeof value.event_id !== 'string' || !/^[0-9a-f-]{36}$/i.test(value.event_id) ||
    typeof value.task_id !== 'string' || !value.task_id || value.task_id.length > 128 ||
    typeof value.run_id !== 'string' || !value.run_id || value.run_id.length > 128 ||
    typeof value.agent_id !== 'string' || !agentIds.has(value.agent_id) ||
    typeof value.seq !== 'number' || !Number.isSafeInteger(value.seq) || value.seq < 0 ||
    typeof value.status !== 'string' || !validStatuses.has(value.status as AgentStatus) ||
    typeof value.occurred_at !== 'string' ||
    !/(Z|[+-]\d{2}:\d{2})$/.test(value.occurred_at)
  ) throw new Error('office_event_invalid')
  if (
    (value.symbol !== undefined && (
      typeof value.symbol !== 'string' || !/^[A-Za-z0-9_.-]{1,32}$/.test(value.symbol)
    )) ||
    (value.timeframe !== undefined && !['M1', 'M5', 'M15', 'M30', 'H1', 'H4', 'D1'].includes(String(value.timeframe))) ||
    (value.source_snapshot_id !== undefined && (
      typeof value.source_snapshot_id !== 'string' || value.source_snapshot_id.length > 128 ||
      value.source_snapshot_id.length === 0
    )) ||
    (value.detail !== undefined && (
      typeof value.detail !== 'string' || value.detail.length > 500
    ))
  ) throw new Error('office_event_invalid')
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
  const sequences = new Map<string, Array<{ seq: number; time: number }>>()
  for (const raw of rawEvents) {
    const { event, time } = checkedEvent(raw)
    if (
      event.tenant_id !== scope.tenant_id || event.project_id !== scope.project_id ||
      event.trading_workspace_id !== scope.trading_workspace_id
    ) throw new Error('office_scope_mismatch')
    const serialized = JSON.stringify(event)
    const prior = seen.get(event.event_id)
    if (prior !== undefined) {
      if (prior !== serialized) throw new Error('office_event_conflict')
      continue
    }
    seen.set(event.event_id, serialized)
    if (time > observedTime) throw new Error('office_event_from_future')
    const key = JSON.stringify([event.agent_id, event.run_id])
    const sequence = sequences.get(key) ?? []
    sequence.push({ seq: event.seq, time })
    sequences.set(key, sequence)
    const prev = latest.get(event.agent_id)
    if (!prev || time > prev.time || (time === prev.time && event.seq > prev.event.seq)) {
      latest.set(event.agent_id, { event, time })
    }
  }
  for (const records of sequences.values()) {
    records.sort((a, b) => a.seq - b.seq)
    for (let i = 1; i < records.length; i++) {
      if (records[i].seq === records[i - 1].seq || records[i].time < records[i - 1].time) {
        throw new Error('office_event_sequence_invalid')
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
export const SYNTHETIC_SCOPE: OfficeScope = {
  tenant_id: 'synthetic-tenant',
  project_id: 'synthetic-project',
  trading_workspace_id: 'synthetic-workspace',
}

export const SYNTHETIC_OBSERVED_AT = '2026-11-17T08:30:00Z'

export const SYNTHETIC_OFFICE_EVENTS: readonly TaskStateEvent[] = [
  {
    ...SYNTHETIC_SCOPE,
    event_id: '43d84d71-3e85-45cd-83b5-28b18b8d6e58',
    event_type: 'trading.agent_task.state_changed',
    schema_version: 1,
    task_id: 'sample-gold-001',
    run_id: 'sample-run-001',
    agent_id: 'gold_market_analyst',
    seq: 0,
    occurred_at: '2026-11-17T08:25:00Z',
    status: 'completed',
    symbol: 'XAUUSD',
    timeframe: 'M15',
    detail: 'Synthetic market review (not a real agent result)',
    source_snapshot_id: 'synthetic-snapshot-001',
  },
  {
    ...SYNTHETIC_SCOPE,
    event_id: '53d84d71-3e85-45cd-83b5-28b18b8d6e58',
    event_type: 'trading.agent_task.state_changed',
    schema_version: 1,
    task_id: 'sample-gold-002',
    run_id: 'sample-run-002',
    agent_id: 'gold_technical_analyst',
    seq: 0,
    occurred_at: '2026-11-17T08:28:00Z',
    status: 'analyzing',
    symbol: 'XAUUSD',
    timeframe: 'M15',
    detail: 'Synthetic technical analysis in progress',
    source_snapshot_id: 'synthetic-snapshot-002',
  },
  {
    ...SYNTHETIC_SCOPE,
    event_id: '63d84d71-3e85-45cd-83b5-28b18b8d6e58',
    event_type: 'trading.agent_task.state_changed',
    schema_version: 1,
    task_id: 'sample-gold-003',
    run_id: 'sample-run-003',
    agent_id: 'gold_strategy_reviewer',
    seq: 0,
    occurred_at: '2026-11-17T08:29:00Z',
    status: 'review_required',
    symbol: 'XAUUSD',
    timeframe: 'M15',
    detail: 'Synthetic review awaiting a human (not an actual approval)',
    source_snapshot_id: 'synthetic-snapshot-003',
  },
]
