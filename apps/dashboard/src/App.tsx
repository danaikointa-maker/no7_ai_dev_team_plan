import { useCallback, useEffect, useRef, useState } from 'react'
import TradingDeskPreview from './TradingDeskPreview'
import GoldOfficePreview from './GoldOfficePreview'

import { pageStep } from './paging.ts'
import {
  bearerHeaders,
  createdDay,
  detailFrom,
  identityFrom,
  PROJECT_STATUSES,
  PROJECTS_PAGE_SIZE,
  projectRows,
  projectsQuery,
  REGISTRY_PAGE_SIZE,
  registryQuery,
  registryRows,
  requestIdFrom,
  TENANT_STATUSES,
  type PlatformTenant,
  type OperatorIdentity,
  type ProjectRow,
} from './operator.ts'
import {
  formatMean,
  parseMetrics,
  slowestMeasuredBucket,
  type MetricsSnapshot,
} from './metrics.ts'
import {
  actionDomain,
  actorLabel,
  AUDIT_PAGE_SIZE,
  auditCsv,
  auditExportName,
  auditPage,
  auditPath,
  auditQueryFor,
  auditStep,
  auditTime,
  RESOURCE_TYPES,
  type AuditFilterInput,
  type AuditRow,
} from './audit.ts'

type RuntimeStatus = {
  service: string
  version: string
  environment: string
  identity_provider: 'oidc_configured' | 'not_configured' | string
  agent_execution: 'disabled' | string
  production_deployment: 'disabled' | string
}

type Connection = 'connecting' | 'connected' | 'disconnected'

type ReadinessSnapshot = {
  liveness: 'alive' | 'unknown'
  readiness: 'ready' | 'not_ready' | 'unknown'
  // The raw value reported by the API: `available`, `not_configured`, `unavailable`, ... Showing it
  // verbatim keeps "not configured yet" distinguishable from "configured but broken".
  dependencies: { name: string; state: string }[]
}

// Matches the smoke check cadence closely enough that an operator sees a dependency recover.
const REFRESH_INTERVAL_MS = 30_000

type RegistryState = 'idle' | 'loading' | 'ok' | 'error'

// A bearer token lives in this component's memory only: not localStorage, not sessionStorage, not a
// cookie, never in a URL and never in the rendered output. A reload or "ล้าง token" drops it.
type OperatorSession = { token: string } | null

const EMPTY_READINESS: ReadinessSnapshot = {
  liveness: 'unknown',
  readiness: 'unknown',
  dependencies: [],
}

type JsonResult<T> = { ok: boolean; data: T | null }

// A readiness response can be a 503 that still carries the dependency map, so the body is parsed
// before the status code is judged. Anything unparseable becomes "no data", never a guess.
async function readJson<T>(path: string): Promise<JsonResult<T>> {
  try {
    const response = await fetch(path, { headers: { Accept: 'application/json' } })
    const text = await response.text()
    return { ok: response.ok, data: text ? (JSON.parse(text) as T) : null }
  } catch {
    return { ok: false, data: null }
  }
}

// `/metrics` is Prometheus text, not JSON, and its 404 in production is a state to show, not an error.
type TextResult = { status: number; text: string | null }

async function readText(path: string): Promise<TextResult> {
  try {
    const response = await fetch(path, { headers: { Accept: 'text/plain' } })
    return { status: response.status, text: await response.text() }
  } catch {
    return { status: 0, text: null }
  }
}

type MetricsState = 'idle' | 'ok' | 'disabled' | 'unavailable'

const navigation = [
  { icon: '◫', label: 'Overview', active: true },
  { icon: '◇', label: 'Gold Trading Desk', active: false },
  { icon: '▤', label: 'Projects', active: false },
  { icon: '⌘', label: 'Task board', active: false },
  { icon: '◉', label: 'Gold Virtual Office', active: false },
  { icon: '⌁', label: 'Activity & logs', active: false },
]

export default function App() {
  const [activePage, setActivePage] = useState<'overview' | 'trading-desk' | 'gold-office'>('overview')
  const [connection, setConnection] = useState<Connection>('connecting')
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null)
  const [readiness, setReadiness] = useState<ReadinessSnapshot>(EMPTY_READINESS)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)
  const inFlight = useRef(false)
  const [tokenDraft, setTokenDraft] = useState('')
  const [session, setSession] = useState<OperatorSession>(null)
  const [tenants, setTenants] = useState<PlatformTenant[] | null>(null)
  const [registryState, setRegistryState] = useState<RegistryState>('idle')
  const [registryError, setRegistryError] = useState<string | null>(null)
  const [projects, setProjects] = useState<ProjectRow[] | null>(null)
  const [projectsError, setProjectsError] = useState<string | null>(null)
  const [registryRequestId, setRegistryRequestId] = useState<string | null>(null)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [registryOffset, setRegistryOffset] = useState(0)
  const [projectsOffset, setProjectsOffset] = useState(0)
  const [projectStatus, setProjectStatus] = useState<string>('')
  const [identity, setIdentity] = useState<OperatorIdentity | null>(null)
  const [metricsSnapshot, setMetricsSnapshot] = useState<MetricsSnapshot | null>(null)
  const [metricsState, setMetricsState] = useState<MetricsState>('idle')
  const [auditTenant, setAuditTenant] = useState<{ id: string; name: string } | null>(null)
  const [auditList, setAuditList] = useState<AuditRow[] | null>(null)
  const [auditState, setAuditState] = useState<'idle' | 'loading' | 'ok' | 'error'>('idle')
  const [auditError, setAuditError] = useState<string | null>(null)
  const [auditRequestId, setAuditRequestId] = useState<string | null>(null)
  const [auditDraft, setAuditDraft] = useState<AuditFilterInput>({})
  const [auditRejected, setAuditRejected] = useState<string[]>([])
  const [auditOffset, setAuditOffset] = useState(0)
  const [auditSkipped, setAuditSkipped] = useState(0)

  const loadSnapshot = useCallback(async () => {
    const [statusResult, liveResult, readyResult, metricsResult] = await Promise.all([
      readJson<RuntimeStatus>('/api/v1/status'),
      readJson<{ status?: string }>('/health/live'),
      readJson<{ status?: string; dependencies?: Record<string, string> }>('/health/ready'),
      readText('/metrics'),
    ])

    if (statusResult.ok && statusResult.data) {
      setRuntime(statusResult.data)
      setConnection('connected')
    } else {
      setRuntime(null)
      setConnection('disconnected')
    }

    const dependencies = Object.entries(readyResult.data?.dependencies ?? {})
      .map(([name, value]) => ({ name, state: String(value) }))
      .sort((left, right) => left.name.localeCompare(right.name))

    const readyStatus = readyResult.data?.status
    setReadiness({
      liveness: liveResult.ok && liveResult.data?.status === 'alive' ? 'alive' : 'unknown',
      readiness: readyStatus === 'ready' ? 'ready' : readyStatus === 'not_ready' ? 'not_ready' : 'unknown',
      dependencies,
    })
    if (metricsResult.status === 200 && metricsResult.text !== null) {
      setMetricsSnapshot(parseMetrics(metricsResult.text))
      setMetricsState('ok')
    } else if (metricsResult.status === 404) {
      // Production closes the scrape unless NO7_METRICS_ENABLED is set: say so instead of showing zeros.
      setMetricsSnapshot(null)
      setMetricsState('disabled')
    } else {
      setMetricsSnapshot(null)
      setMetricsState('unavailable')
    }
    setCheckedAt(new Date())
  }, [])

  // Saving the page that is on screen: no request, no new data, just what the operator already sees.
  const downloadAudit = useCallback((rows: AuditRow[], tenant: { id: string; name: string }) => {
    const blob = new Blob([auditCsv(rows)], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = auditExportName(tenant.name, auditOffset)
    link.click()
    URL.revokeObjectURL(url)
  }, [auditOffset])

  // Read-only: one bounded page of a tenant's audit trail, with the same token as the registry.
  const loadAudit = useCallback(
    async (
      tenant: { id: string; name: string },
      active: OperatorSession,
      filters: AuditFilterInput = {},
    ) => {
      const built = auditQueryFor(filters)
      const path = auditPath(tenant.id, filters)
      setAuditTenant(tenant)
      setAuditError(null)
      setAuditRequestId(null)
      // Values the API would refuse are named here instead of being sent to earn a 422.
      setAuditRejected(built.rejected)
      setAuditOffset(Number.isFinite(filters.offset) ? Math.max(0, Math.trunc(filters.offset ?? 0)) : 0)
      if (built.error) {
        setAuditList(null)
        setAuditState('error')
        setAuditError(built.error)
        return
      }
      if (!path || !active) {
        setAuditList(null)
        setAuditState('error')
        setAuditError(path ? 'token_required' : 'invalid_tenant_id')
        return
      }
      const headers = bearerHeaders(active.token)
      if (!headers) {
        setAuditList(null)
        setAuditState('error')
        setAuditError('token_required')
        return
      }
      setAuditState('loading')
      try {
        const response = await fetch(path, { headers })
        const text = await response.text()
        const body: unknown = text ? JSON.parse(text) : null
        if (!response.ok) {
          setAuditList(null)
          setAuditState('error')
          setAuditError(detailFrom(body, response.status))
          setAuditRequestId(requestIdFrom(response.headers))
          return
        }
        const page = auditPage(body)
        setAuditList(page.rows)
        setAuditSkipped(page.skipped)
        setAuditState('ok')
      } catch {
        setAuditList(null)
        setAuditState('error')
        setAuditError('network_error')
      }
    },
    [],
  )

  const refresh = useCallback(async () => {
    // A manual click while the interval is already fetching must not start a second request pair.
    if (inFlight.current) return
    inFlight.current = true
    setConnection('connecting')
    try {
      await loadSnapshot()
    } finally {
      inFlight.current = false
    }
  }, [loadSnapshot])

  const loadRegistry = useCallback(async (active: OperatorSession, offset: number = 0) => {
    if (!active) return
    const page = Number.isFinite(offset) ? Math.max(0, Math.trunc(offset)) : 0
    setRegistryOffset(page)
    setRegistryState('loading')
    setRegistryError(null)
    setRegistryRequestId(null)
    const headers = bearerHeaders(active.token)
    if (!headers) {
      setSession(null)
      setRegistryState('error')
      setRegistryError('token_required')
      return
    }
    try {
      const response = await fetch(
        `/api/v1/platform/tenants${registryQuery(statusFilter, { offset: page })}`,
        {
          headers,
        },
      )
      const text = await response.text()
      const body: unknown = text ? JSON.parse(text) : null
      if (!response.ok) {
        setTenants(null)
        setRegistryState('error')
        setRegistryError(detailFrom(body, response.status))
        // The correlation id from the refusal itself: grepping it in the API log finds the reason line.
        setRegistryRequestId(requestIdFrom(response.headers))
        return
      }
      setTenants(registryRows(body))
      setRegistryState('ok')
      // Which token is loaded matters when an operator swaps between two of them: ask the API, do not guess.
      try {
        const meResponse = await fetch('/api/v1/me', { headers })
        const meText = await meResponse.text()
        setIdentity(meResponse.ok ? identityFrom(meText ? JSON.parse(meText) : null) : null)
      } catch {
        setIdentity(null)
      }
    } catch {
      // A network failure or an unparseable body: report it, never render a guess.
      setTenants(null)
      setRegistryState('error')
      setRegistryError('network_error')
    }
  }, [statusFilter])

  // Projects page independently of the registry: one panel's paging must not move the other's.
  const loadProjects = useCallback(async (active: OperatorSession, offset: number = 0) => {
    if (!active) return
    const page = Number.isFinite(offset) ? Math.max(0, Math.trunc(offset)) : 0
    setProjectsOffset(page)
    const headers = bearerHeaders(active.token)
    if (!headers) {
      setProjects(null)
      setProjectsError('token_required')
      return
    }
    setProjectsError(null)
    try {
      const response = await fetch(
        `/api/v1/projects${projectsQuery({ offset: page, status: projectStatus })}`,
        { headers },
      )
      const text = await response.text()
      const body: unknown = text ? JSON.parse(text) : null
      if (!response.ok) {
        setProjects(null)
        setProjectsError(detailFrom(body, response.status))
        return
      }
      setProjects(projectRows(body))
    } catch {
      setProjects(null)
      setProjectsError('network_error')
    }
  }, [projectStatus])

  const applyToken = useCallback(async () => {
    const headers = bearerHeaders(tokenDraft)
    if (!headers) {
      setRegistryError('token_required')
      setRegistryState('error')
      return
    }
    // Keep the normalised token (no "Bearer " prefix, no stray spaces) and clear the input at once.
    const next = { token: headers.Authorization.replace(/^Bearer\s+/, '') }
    setTokenDraft('')
    setSession(next)
    // A new token or a new status filter starts at the first page: keeping an old offset would show
    // an empty table for a filter that has data on page one.
    setRegistryOffset(0)
    setProjectsOffset(0)
    await loadRegistry(next, 0)
    await loadProjects(next, 0)
  }, [loadRegistry, tokenDraft])

  const clearToken = useCallback(() => {
    setTokenDraft('')
    setSession(null)
    setTenants(null)
    setProjects(null)
    setRegistryOffset(0)
    setProjectsOffset(0)
    setRegistryState('idle')
    setRegistryError(null)
    setProjects(null)
    setProjectsError(null)
    setRegistryRequestId(null)
    setIdentity(null)
  }, [])

  useEffect(() => {
    void refresh()
    // Readiness drifts as dependencies come and go; a panel that only updates on reload goes stale.
    const timer = window.setInterval(() => void refresh(), REFRESH_INTERVAL_MS)
    return () => window.clearInterval(timer)
  }, [refresh])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#overview" aria-label="No7 home">
          <span className="brand-mark">N7</span>
          <span className="brand-copy"><strong>NO7</strong><small>AI DEV TEAM</small></span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <button className="workspace-switch" type="button">
          <span className="workspace-avatar">N</span>
          <span><strong>Workspace preview</strong><small>Hybrid · Proxmox target</small></span>
          <span className="chevron">⌄</span>
        </button>
        <nav className="nav-list" aria-label="Main navigation">
          {navigation.map((item) => (
            <button
              className={`nav-item ${
                (item.label === 'Overview' && activePage === 'overview') ||
                (item.label === 'Gold Trading Desk' && activePage === 'trading-desk') ||
                (item.label === 'Gold Virtual Office' && activePage === 'gold-office')
                  ? 'active'
                  : ''
              }`}
              key={item.label}
              type="button"
              aria-current={
                (item.label === 'Overview' && activePage === 'overview') ||
                (item.label === 'Gold Trading Desk' && activePage === 'trading-desk') ||
                (item.label === 'Gold Virtual Office' && activePage === 'gold-office')
                  ? 'page'
                  : undefined
              }
              onClick={() => {
                if (item.label === 'Overview') setActivePage('overview')
                if (item.label === 'Gold Trading Desk') setActivePage('trading-desk')
                if (item.label === 'Gold Virtual Office') setActivePage('gold-office')
              }}
            >
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>{item.label}
              {item.label === 'Task board' && <span className="nav-soon">PHASE 3+</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note"><span className="note-dot" />Execution is disabled by default</div>
          <button className="profile" type="button">
            <span className="profile-avatar">7</span><span><strong>Not signed in</strong><small>Phase 1 foundation</small></span><span className="more">···</span>
          </button>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><b>/</b><strong>{activePage === 'overview' ? 'Overview' : activePage === 'gold-office' ? 'Gold Virtual Office' : 'Gold Trading Desk'}</strong></div>
          <div className="topbar-actions">
            <span className={`connection ${connection}`}><i />{connection === 'connected' ? 'DEV API connected' : connection === 'connecting' ? 'DEV API connecting…' : 'DEV API unavailable'}</span>
            <button className="icon-button" type="button" onClick={() => void refresh()} aria-label="Refresh status" title="Refresh status">↻</button>
            <button className="avatar-button" type="button" aria-label="Operator profile">7</button>
          </div>
        </header>

        {activePage === 'trading-desk' ? <TradingDeskPreview /> : activePage === 'gold-office' ? <GoldOfficePreview /> : <>
        <section className="page-heading">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> OPERATIONS CONSOLE</div>
            <h1>Command center<span className="period">.</span></h1>
            <p>ภาพรวมสถานะจากระบบจริงของ No7 AI Dev Team</p>
          </div>
          <div className="environment-pill"><span className="pulse" /> HYBRID / PROXMOX</div>
        </section>

        {connection === 'disconnected' && (
          <section className="notice notice-warning" role="status">
            <span className="notice-icon">!</span>
            <div><strong>ยังเชื่อมต่อ API ไม่ได้</strong><p>ไม่มีการแสดงสถานะ worker หรือ project จำลอง ตรวจสอบการตั้งค่า API แล้วลองใหม่</p></div>
            <button type="button" onClick={() => void refresh()}>ลองอีกครั้ง</button>
          </section>
        )}
        {connection === 'connecting' && (
          <section className="notice notice-neutral" role="status"><span className="spinner" /><div><strong>กำลังตรวจสอบ backend</strong><p>รอผลตอบกลับจาก API โดยไม่แสดงข้อมูลจำลอง</p></div></section>
        )}

        <section className="section-heading"><div><h2>Runtime status</h2><p>ค่าที่อ่านจาก API ปัจจุบัน · ไม่มีข้อมูล demo</p></div><span className="section-tag">LIVE SOURCE</span></section>
        <div className="status-grid">
          <article className="status-card service-card">
            <div className="card-top"><span className="card-icon cyan">⌁</span><span className={`status-chip ${connection}`}>{connection === 'connected' ? 'ONLINE' : connection === 'connecting' ? 'CHECKING' : 'OFFLINE'}</span></div>
            <div className="card-label">API SERVICE</div>
            <div className="card-value">{runtime?.service ?? '—'}</div>
            <div className="card-foot">{runtime ? `Version ${runtime.version} · ${runtime.environment}` : 'รอข้อมูลจาก backend'}</div>
          </article>
          <article className="status-card">
            <div className="card-top"><span className="card-icon violet">◈</span><span className="status-chip locked">POLICY</span></div>
            <div className="card-label">AGENT EXECUTION</div>
            <div className="card-value">{runtime?.agent_execution ?? '—'}</div>
            <div className="card-foot">No shell execution is enabled</div>
          </article>
          <article className="status-card">
            <div className="card-top"><span className="card-icon amber">⬡</span><span className="status-chip locked">POLICY</span></div>
            <div className="card-label">PRODUCTION DEPLOY</div>
            <div className="card-value">{runtime?.production_deployment ?? '—'}</div>
            <div className="card-foot">Approval gate not configured</div>
          </article>
        </div>

        <section className="section-heading"><div><h2>Readiness</h2><p>ผลจาก /health/live และ /health/ready ของ backend ปัจจุบัน</p></div><span className="section-tag">LIVE SOURCE</span></section>
        <article className="panel readiness-panel">
          <div className="readiness-row">
            <span className={`dep-chip liveness-${readiness.liveness}`}>LIVENESS · {readiness.liveness === 'alive' ? 'ALIVE' : 'UNKNOWN'}</span>
            <span className={`dep-chip readiness-${readiness.readiness}`}>READINESS · {readiness.readiness === 'ready' ? 'READY' : readiness.readiness === 'not_ready' ? 'NOT READY' : 'UNKNOWN'}</span>
          </div>
          <p className="readiness-checked">
            ตรวจล่าสุด {checkedAt ? checkedAt.toLocaleTimeString('th-TH') : '—'} · ตรวจซ้ำอัตโนมัติทุก 30 วินาที
          </p>
          {readiness.dependencies.length === 0 ? (
            <p className="readiness-empty">ยังไม่มีข้อมูล dependency — ไม่แสดงสถานะสมมุติ</p>
          ) : (
            <div className="readiness-row">
              {readiness.dependencies.map((dependency) => (
                <span
                  className={`dep-chip ${dependency.state === 'available' ? 'dep-available' : 'dep-blocked'}`}
                  key={dependency.name}
                >
                  {dependency.name} · {dependency.state.toUpperCase()}
                </span>
              ))}
            </div>
          )}
          <p className="readiness-note">แสดงค่า dependency ตามที่ API รายงาน (available = พร้อม, ค่าอื่น = ยังใช้งานไม่ได้) · ค่าที่ไม่ทราบแสดงเป็น UNKNOWN ไม่ใช่ OK</p>
        </article>

        <section className="section-heading"><div><h2>Metrics</h2><p>ผลจาก /metrics ของ API เดียวกัน · ไม่ต้องใช้ token</p></div><span className="section-tag">SCRAPE</span></section>
        <article className="panel readiness-panel">
          {metricsState === 'idle' && (
            <p className="registry-empty">ยังไม่ได้ scrape — ตัวเลขจะมาหลังรอบแรก</p>
          )}
          {metricsState === 'disabled' && (
            <p className="registry-empty">
              /metrics ปิดอยู่ (404) — production ปิด scrape ตามค่าเริ่มต้น ต้องตั้ง NO7_METRICS_ENABLED=true
              และตัดสินใจว่าใคร scrape ได้ · หน้านี้ไม่แสดงเลขศูนย์แทนข้อมูลที่ไม่มี
            </p>
          )}
          {metricsState === 'unavailable' && (
            <p className="registry-error" role="alert">
              อ่าน /metrics ไม่ได้ — ตรวจว่า API ยังอยู่และ reverse proxy ส่ง path นี้ผ่าน (แดชบอร์ด proxied /metrics แบบเดียวกับ /api และ /health)
            </p>
          )}
          {metricsState === 'ok' && metricsSnapshot && (
            <>
              <div className="readiness-row">
                <span className="dep-chip dep-available">LIMITER · {(metricsSnapshot.limiterBackend ?? 'unknown').toUpperCase()}</span>
                {metricsSnapshot.requests.map((entry) => (
                  <span className="dep-chip" key={entry.className}>
                    {entry.className.toUpperCase()} · {entry.count}
                  </span>
                ))}
              </div>
              {metricsSnapshot.latency.length === 0 ? (
                <p className="readiness-empty">ยังไม่มี sample ของ histogram ในกระบวนการนี้</p>
              ) : (
                <table className="registry-table">
                  <thead>
                    <tr><th scope="col">Class</th><th scope="col">Requests</th><th scope="col">Mean</th><th scope="col">Slowest measured</th></tr>
                  </thead>
                  <tbody>
                    {metricsSnapshot.latency.map((summary) => (
                      <tr key={summary.className}>
                        <td>{summary.className}</td>
                        <td>{summary.count}</td>
                        <td>{formatMean(summary.meanMs)}</td>
                        <td>{slowestMeasuredBucket(summary) ?? '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              {metricsSnapshot.refusals.length > 0 && (
                <p className="registry-note">
                  การปฏิเสธ: {metricsSnapshot.refusals.map((entry) => `${entry.code} × ${entry.count}`).join(' · ')}
                </p>
              )}
              <p className="readiness-note">
                อ่านจาก scrape จริงเท่านั้น: ค่า mean คือ _sum / _count ของ class นั้น และ “slowest measured” คือ bucket สูงสุดที่มี sample —
                บิลด์นี้ยังไม่มี p95/p99 จึงไม่แสดง percentile ที่ไม่ได้คำนวณ
              </p>
            </>
          )}
        </article>

        <section className="section-heading"><div><h2>Operator registry</h2><p>GET /api/v1/platform/tenants · ต้องเป็น super admin</p></div><span className="section-tag">TOKEN IN MEMORY</span></section>
        <article className="panel registry-panel">
          <form
            className="registry-form"
            onSubmit={(event) => {
              event.preventDefault()
              void applyToken()
            }}
          >
            <label className="registry-label" htmlFor="operator-token">Bearer token</label>
            <input
              id="operator-token"
              className="registry-input"
              type="password"
              value={tokenDraft}
              onChange={(event) => setTokenDraft(event.target.value)}
              placeholder={session ? 'ใส่ token ใหม่เพื่อแทนที่อันเดิม' : 'วาง token ที่ได้จาก IdP'}
              autoComplete="off"
              autoCorrect="off"
              autoCapitalize="off"
              spellCheck={false}
              aria-describedby="operator-token-note"
            />
            <label className="registry-label" htmlFor="operator-status">สถานะ tenant</label>
            <select
              id="operator-status"
              className="registry-input"
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
            >
              <option value="">ทั้งหมด</option>
              {TENANT_STATUSES.map((status) => (
                <option value={status} key={status}>{status}</option>
              ))}
            </select>
            <p className="registry-note">ตัวกรองมีผลเมื่อกด “ใช้ token นี้” หรือ “โหลดใหม่” — ไม่ยิง request เองเมื่อเปลี่ยนค่า</p>
            <div className="registry-actions">
              <button className="registry-button" type="submit" disabled={registryState === 'loading'}>
                {registryState === 'loading' ? 'กำลังโหลด…' : session ? 'แทนที่ token' : 'ใช้ token นี้'}
              </button>
              <button className="registry-button ghost" type="button" onClick={clearToken} disabled={!session && !tokenDraft}>
                ล้าง token
              </button>
              <button
                className="registry-button ghost"
                type="button"
                onClick={() => {
                  void loadRegistry(session, registryOffset)
                  void loadProjects(session, projectsOffset)
                }}
                disabled={!session || registryState === 'loading'}
              >
                โหลดใหม่
              </button>
            </div>
          </form>
          {identity && (
            <p className="registry-identity">
              token นี้คือ <strong>{identity.email}</strong> · role <code>{identity.role}</code>
              {identity.active ? '' : ' · บัญชีถูกปิดใช้งาน'}
            </p>
          )}
          <p className="registry-note" id="operator-token-note">
            token ถูกเก็บในหน่วยความจำของหน้านี้เท่านั้น: ไม่เขียนลง localStorage/cookie, ไม่ขึ้นใน URL และไม่แสดงบนจอ · รีเฟรชหน้าหรือกด “ล้าง token” คือล้างทิ้ง · ยังไม่มีระบบ login/session ของจริง
          </p>

          {registryState === 'idle' && (
            <p className="registry-empty">ยังไม่ได้ส่ง token — ไม่มีการแสดงข้อมูล tenant สมมุติ</p>
          )}
          {registryState === 'error' && (
            <p className="registry-error" role="alert">
              API ปฏิเสธคำขอนี้: <code>{registryError}</code>
              {registryError === 'super_admin_required' && ' — token นี้ไม่ใช่ super admin'}
              {registryError === 'user_not_provisioned' && ' — บัญชีนี้ยังไม่ถูก provision หรือถูกปิดใช้งาน'}
              {registryError === 'identity_provider_not_configured' && ' — backend ยังไม่ได้ตั้ง OIDC จึงตรวจ token ไม่ได้'}
              {registryError === 'database_not_configured' && ' — backend ยังไม่ได้ตั้งค่าฐานข้อมูล จึงอ่าน registry ไม่ได้'}
              {registryError === 'invalid_identity_token' && ' — token ไม่ผ่านการตรวจ (ลายเซ็น/ผู้ออก/วันหมดอายุ)'}
              {registryRequestId && (
                <span className="registry-id"> · request {registryRequestId}</span>
              )}
            </p>
          )}
          {registryState === 'ok' && tenants && (
            tenants.length === 0 ? (
              <p className="registry-empty">ยังไม่มี tenant ในระบบ</p>
            ) : (
              <table className="registry-table">
                <thead>
                  <tr><th scope="col">Tenant</th><th scope="col">Status</th><th scope="col">Members</th><th scope="col">Projects</th><th scope="col">Created</th><th scope="col">Audit</th></tr>
                </thead>
                <tbody>
                  {tenants.map((tenant) => (
                    <tr key={tenant.id}>
                      <td>{tenant.name}<span className="registry-id">{tenant.id.slice(0, 8)}</span></td>
                      <td>{tenant.status}</td>
                      <td>{tenant.active_member_count}</td>
                      <td>{tenant.project_count}</td>
                      <td>{createdDay(tenant.created_at)}</td>
                      <td>
                        <button
                          className="registry-button ghost"
                          type="button"
                          onClick={() => void loadAudit({ id: tenant.id, name: tenant.name }, session, { offset: 0 })}
                          disabled={auditState === 'loading'}
                        >
                          กิจกรรม
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )
          )}
          {registryState === 'ok' && tenants && tenants.length > 0 && (
            <>
              <p className="registry-note">
                tenant ที่ {registryOffset + 1}–{registryOffset + tenants.length} (ทีละ 100{statusFilter ? `, status=${statusFilter}` : ''}) · ตัวเลข members นับเฉพาะ membership ที่ยัง active
                {tenants.length < REGISTRY_PAGE_SIZE && ' · หน้านี้ไม่เต็ม 100 รายการ จึงเป็นหน้าสุดท้าย'}
              </p>
              <div className="registry-actions">
                <button
                  className="registry-button ghost"
                  type="button"
                  onClick={() => void loadRegistry(session, registryOffset - REGISTRY_PAGE_SIZE)}
                  disabled={pageStep(registryOffset, tenants.length, REGISTRY_PAGE_SIZE, 'prev') === null}
                >
                  ← 100 ก่อนหน้า
                </button>
                <button
                  className="registry-button ghost"
                  type="button"
                  onClick={() => void loadRegistry(session, registryOffset + REGISTRY_PAGE_SIZE)}
                  disabled={pageStep(registryOffset, tenants.length, REGISTRY_PAGE_SIZE, 'next') === null}
                >
                  100 ถัดไป →
                </button>
              </div>
            </>
          )}
        </article>

        {auditTenant && (
          <>
            <section className="section-heading"><div><h2>Audit — {auditTenant.name}</h2><p>GET /api/v1/tenants/{auditTenant.id.slice(0, 8)}…/audit · หน้าเดียว 20 รายการ</p></div><span className="section-tag">READ ONLY</span></section>
            <article className="panel registry-panel">
              <form
                className="registry-form"
                onSubmit={(event) => {
                  event.preventDefault()
                  void loadAudit(auditTenant, session, { ...auditDraft, offset: 0 })
                }}
              >
                <label className="registry-label" htmlFor="audit-action">Action (ตรงตัว)</label>
                <input
                  id="audit-action"
                  className="registry-input"
                  value={auditDraft.action ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, action: event.target.value })}
                  placeholder="project.member_added"
                  autoComplete="off"
                />
                <label className="registry-label" htmlFor="audit-prefix">Action prefix</label>
                <input
                  id="audit-prefix"
                  className="registry-input"
                  value={auditDraft.actionPrefix ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, actionPrefix: event.target.value })}
                  placeholder="project."
                  autoComplete="off"
                />
                <label className="registry-label" htmlFor="audit-request">Request id</label>
                <input
                  id="audit-request"
                  className="registry-input"
                  value={auditDraft.requestId ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, requestId: event.target.value })}
                  placeholder="ค่า x-request-id ของ response"
                  autoComplete="off"
                />
                <label className="registry-label" htmlFor="audit-resource">Resource type</label>
                <select
                  id="audit-resource"
                  className="registry-input"
                  value={auditDraft.resourceType ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, resourceType: event.target.value })}
                >
                  <option value="">ทั้งหมด</option>
                  {RESOURCE_TYPES.map((value) => (
                    <option value={value} key={value}>{value}</option>
                  ))}
                </select>
                <label className="registry-label" htmlFor="audit-resource-id">Resource id</label>
                <input
                  id="audit-resource-id"
                  className="registry-input"
                  value={auditDraft.resourceId ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, resourceId: event.target.value })}
                  placeholder="uuid ของ tenant/project/account"
                  autoComplete="off"
                />
                <label className="registry-label" htmlFor="audit-actor">Actor user id (UUID)</label>
                <input
                  id="audit-actor"
                  className="registry-input"
                  value={auditDraft.actorUserId ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, actorUserId: event.target.value })}
                  placeholder="9b2c3d4e-5f60-4172-8394-a5b6c7d8e9f0"
                  autoComplete="off"
                />
                <label className="registry-label" htmlFor="audit-since">Since (ต้องมี timezone)</label>
                <input
                  id="audit-since"
                  className="registry-input"
                  value={auditDraft.since ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, since: event.target.value })}
                  placeholder="2026-11-01T00:00:00Z"
                  autoComplete="off"
                />
                <label className="registry-label" htmlFor="audit-until">Until (ต้องมี timezone)</label>
                <input
                  id="audit-until"
                  className="registry-input"
                  value={auditDraft.until ?? ''}
                  onChange={(event) => setAuditDraft({ ...auditDraft, until: event.target.value })}
                  placeholder="2026-11-30T23:59:59+07:00"
                  autoComplete="off"
                />
                <div className="registry-actions">
                  <button className="registry-button" type="submit" disabled={auditState === 'loading'}>
                    กรอง
                  </button>
                  <button
                    className="registry-button ghost"
                    type="button"
                    onClick={() => {
                      setAuditDraft({})
                      void loadAudit(auditTenant, session, {})
                    }}
                    disabled={auditState === 'loading'}
                  >
                    ล้างตัวกรอง
                  </button>
                </div>
                <p className="registry-note">
                  ค่าที่ API จะปฏิเสธไม่ถูกส่ง: action ต้องเป็น <code>domain.event</code> ตัวพิมพ์เล็ก,
                  prefix ต้องลงท้ายด้วยจุด (เช่น project.), request id ยาว 8–64, resource id ใช้ [A-Za-z0-9._:-],
                  actor ต้องเป็น UUID, เวลาต้องมี timezone และ since ต้องไม่มากกว่า until · หน้าเดียว 20 รายการ
                </p>
                {auditRejected.length > 0 && (
                  <p className="registry-error" role="alert">
                    ไม่ได้ส่งตัวกรองเหล่านี้เพราะรูปแบบไม่ถูกต้อง: <code>{auditRejected.join(', ')}</code>
                  </p>
                )}
              </form>
              {auditState === 'loading' && <p className="registry-empty">กำลังอ่าน audit…</p>}
              {auditState === 'error' && (
                <p className="registry-error" role="alert">
                  อ่าน audit ไม่ได้: <code>{auditError}</code>
                  {auditError === 'super_admin_required' && ' — ต้องเป็น super admin หรือ owner/admin ของ tenant นี้'}
                  {auditError === 'invalid_audit_window' && ' — since ต้องไม่มากกว่า until (ตรวจในเบราว์เซอร์ก่อนส่ง ไม่ได้ยิง request)'}
                  {auditError === 'token_required' && ' — ต้องใส่ token ก่อน'}
                  {auditError === 'invalid_tenant_id' && ' — id ของ tenant ไม่ใช่ UUID จึงไม่ถูกใช้เป็น path'}
                  {auditRequestId && <span className="registry-id"> · request {auditRequestId}</span>}
                </p>
              )}
              {auditState === 'ok' && auditList && (
                auditList.length === 0 ? (
                  <p className="registry-empty">ยังไม่มีรายการ audit สำหรับ tenant นี้</p>
                ) : (
                  <>
                    <table className="registry-table">
                      <thead>
                        <tr><th scope="col">เวลา (UTC)</th><th scope="col">Action</th><th scope="col">Domain</th><th scope="col">Actor</th><th scope="col">Resource</th><th scope="col">Request</th></tr>
                      </thead>
                      <tbody>
                        {auditList.map((entry) => (
                          <tr key={entry.id}>
                            <td>{auditTime(entry.createdAt)}</td>
                            <td><code>{entry.action}</code></td>
                            <td>{actionDomain(entry.action)}</td>
                            <td>{actorLabel(entry.actorUserId)}</td>
                            <td>{entry.resourceType}<span className="registry-id">{entry.resourceId.slice(0, 8)}</span></td>
                            <td>{entry.requestId ?? '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    <p className="registry-note">
                      รายการที่ {auditOffset + 1}–{auditOffset + auditList.length} · request id ใช้ grep ใน log ของ API ได้ · อ่านอย่างเดียว ไม่มีการเขียนหรือลบ
                      {auditSkipped > 0 && ` · ข้าม ${auditSkipped} รายการที่อ่านไม่ได้ (ไม่มี id/action/เวลา)`}
                      {' · CSV มีเฉพาะแถวในหน้านี้ และเซลล์ที่ขึ้นต้นด้วย = + @ ถูกทำให้เป็นข้อความ'}

                    </p>
                    <div className="registry-actions">
                      <button
                        className="registry-button ghost"
                        type="button"
                        onClick={() => {
                          const next = auditStep(auditOffset, auditList.length, 'prev')
                          if (next !== null) void loadAudit(auditTenant, session, { ...auditDraft, offset: next })
                        }}
                        disabled={auditStep(auditOffset, auditList.length, 'prev') === null}
                      >
                        ← {AUDIT_PAGE_SIZE} ก่อนหน้า
                      </button>
                      <button
                        className="registry-button"
                        type="button"
                        onClick={() => downloadAudit(auditList, auditTenant)}
                        title="บันทึกเฉพาะหน้านี้เป็น CSV (ไม่มีการยิง request)"
                      >
                        ดาวน์โหลดหน้านี้ (CSV)
                      </button>
                      <button
                        className="registry-button ghost"
                        type="button"
                        onClick={() => {
                          const next = auditStep(auditOffset, auditList.length, 'next')
                          if (next !== null) void loadAudit(auditTenant, session, { ...auditDraft, offset: next })
                        }}
                        disabled={auditStep(auditOffset, auditList.length, 'next') === null}
                      >
                        {AUDIT_PAGE_SIZE} ถัดไป →
                      </button>
                    </div>
                    {auditList.length < AUDIT_PAGE_SIZE && (
                      <p className="registry-note">หน้านี้ไม่เต็ม {AUDIT_PAGE_SIZE} รายการ จึงเป็นหน้าสุดท้ายของตัวกรองนี้</p>
                    )}
                  </>
                )
              )}
            </article>
          </>
        )}

        <section className="lower-grid">
          <article className="panel project-panel">
            <div className="panel-heading"><div><h2>Projects</h2><p>GET /api/v1/projects · เฉพาะที่ token นี้มองเห็น</p></div><span className="count-pill">{projects ? projects.length : '—'}</span></div>
            <div className="registry-actions">
              <label className="registry-label" htmlFor="project-status">สถานะโปรเจกต์</label>
              <select
                id="project-status"
                className="registry-input"
                value={projectStatus}
                onChange={(event) => {
                  // A new filter starts at the first page: keeping an old offset can look empty.
                  setProjectStatus(event.target.value)
                  void loadProjects(session, 0)
                }}
              >
                <option value="">ทั้งหมด</option>
                {PROJECT_STATUSES.map((value) => (
                  <option value={value} key={value}>{value}</option>
                ))}
              </select>
            </div>
            {projectsError ? (
              <p className="registry-error" role="alert">API ปฏิเสธรายการโปรเจกต์: <code>{projectsError}</code></p>
            ) : projects === null ? (
              <div className="empty-state"><span className="empty-orbit">⌂</span><strong>ยังไม่ได้โหลดรายการโปรเจกต์</strong><p>ใส่ token ในแผง Operator registry ด้านบน<br />หน้านี้ไม่สร้างข้อมูลโปรเจกต์ขึ้นเอง</p><span className="phase-label">ต้องมี token</span></div>
            ) : projects.length === 0 ? (
              <div className="empty-state"><span className="empty-orbit">⌂</span><strong>token นี้ยังไม่เห็นโปรเจกต์ใด</strong><p>API ตอบรายการว่างสำหรับบัญชีนี้<br />ไม่ได้หมายความว่าระบบยังไม่มีโปรเจกต์</p><span className="phase-label">EMPTY FROM API</span></div>
            ) : (
              <table className="registry-table">
                <thead>
                  <tr><th scope="col">Project</th><th scope="col">Status</th><th scope="col">Role</th><th scope="col">Created</th></tr>
                </thead>
                <tbody>
                  {projects.map((project) => (
                    <tr key={project.id}>
                      <td>{project.name}<span className="registry-id">{project.id.slice(0, 8)}</span></td>
                      <td>{project.status}</td>
                      <td>{project.role ?? 'tenant admin'}</td>
                      <td>{createdDay(project.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {projects !== null && projects.length > 0 && (
              <>
                <p className="registry-note">
                  โปรเจกต์ที่ {projectsOffset + 1}–{projectsOffset + projects.length} (ทีละ 50
                  {projectStatus ? `, status=${projectStatus}` : ''})
                  {projects.length < PROJECTS_PAGE_SIZE && ' · หน้านี้ไม่เต็ม 50 รายการ จึงเป็นหน้าสุดท้าย'}
                </p>
                <div className="registry-actions">
                  <button
                    className="registry-button ghost"
                    type="button"
                    onClick={() => void loadProjects(session, projectsOffset - PROJECTS_PAGE_SIZE)}
                    disabled={pageStep(projectsOffset, projects.length, PROJECTS_PAGE_SIZE, 'prev') === null}
                  >
                    ← 50 ก่อนหน้า
                  </button>
                  <button
                    className="registry-button ghost"
                    type="button"
                    onClick={() => void loadProjects(session, projectsOffset + PROJECTS_PAGE_SIZE)}
                    disabled={pageStep(projectsOffset, projects.length, PROJECTS_PAGE_SIZE, 'next') === null}
                  >
                    50 ถัดไป →
                  </button>
                </div>
              </>
            )}
          </article>
          <article className="panel activity-panel">
            <div className="panel-heading"><div><h2>Recent activity</h2><p>Durable event stream · latest first</p></div><span className="phase-label">NOT CONFIGURED</span></div>
            <div className="empty-activity"><span className="activity-line" /><span className="activity-mark">⌁</span><div><strong>No events received</strong><p>Activity will show after event ingestion is implemented.</p></div></div>
            <div className="activity-foot"><span>EVENT PIPELINE</span><strong>Phase 4 · Not configured</strong></div>
          </article>
        </section>
        <footer className="footer"><span>NO7 AI DEV TEAM <b>V2</b></span><span>Phase 1 foundation · Status is sourced from backend</span></footer>
        </>}
      </main>
    </div>
  )
}
