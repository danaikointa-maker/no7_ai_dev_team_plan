import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { pageStep } from './paging.ts'
import Tasks from './Tasks.tsx'
import { effectiveMotionMode, motionDuration, motionStatus, readMotionMode, type MotionMode } from './motion.ts'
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
import {
  LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH,
  LOCAL_CONTROL_BOARD_PAGE_SIZE,
  localControlBoardCopy,
  localControlBoardLanguage,
  localControlBoardOffset,
  localControlBoardPageStep,
  localControlBoardTime,
  localControlBoardVisibleSnapshots,
  localControlProjectBoardFrom,
  localControlProjectBoardPath,
  type LocalControlBoardFilter,
  type LocalControlBoardLanguage,
  type LocalControlProjectBoard,
} from './localControlBoard.ts'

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
type ControlBoardState = 'idle' | 'loading' | 'ok' | 'error'

// A bearer token lives in this component's memory only: not localStorage, not sessionStorage, not a
// cookie, never in a URL and never in the rendered output. A reload or "ล้าง token" drops it.
type OperatorSession = { token: string } | null

const EMPTY_READINESS: ReadinessSnapshot = {
  liveness: 'unknown',
  readiness: 'unknown',
  dependencies: [],
}

const EMPTY_CONTROL_BOARD_FILTER: LocalControlBoardFilter = {
  query: '',
  storedMarker: 'all',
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
const MOTION_STORAGE_KEY = 'no7-dashboard-motion'

const navigation = [
  { icon: '◫', label: 'ภาพรวม', target: 'overview' },
  { icon: '▤', label: 'โปรเจกต์', target: 'projects' },
  { icon: '▥', label: 'กระดานงาน', target: 'tasks' },
  { icon: '◉', label: 'สำนักงาน 3D', target: 'office' },
  { icon: '⌁', label: 'สถานะบริการ', target: 'services' },
  { icon: '◇', label: 'การเชื่อมต่อ', target: 'access' },
]

function currentSection() {
  const target = window.location.hash.slice(1)
  return navigation.some(item => item.target === target && target !== 'office') ? target : 'overview'
}

export default function App() {
  const [section, setSection] = useState(currentSection)
  const [motionMode, setMotionMode] = useState<MotionMode>(() => {
    try { return readMotionMode(window.localStorage.getItem(MOTION_STORAGE_KEY)) }
    catch { return 'balanced' }
  })
  const [systemReducedMotion, setSystemReducedMotion] = useState(() =>
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false,
  )
  const activeMotionMode = effectiveMotionMode(motionMode, systemReducedMotion)
  useEffect(() => {
    const query = window.matchMedia('(prefers-reduced-motion: reduce)')
    const sync = () => {
      setSystemReducedMotion(query.matches)
    }
    query.addEventListener('change', sync)
    return () => query.removeEventListener('change', sync)
  }, [])
  useEffect(() => {
    const duration = motionDuration(motionMode, systemReducedMotion)
    document.documentElement.style.setProperty('--n7-motion-duration', `${duration}ms`)
    document.documentElement.dataset.n7Motion = activeMotionMode
    try { window.localStorage.setItem(MOTION_STORAGE_KEY, motionMode) } catch { /* Preference is optional. */ }
  }, [motionMode, systemReducedMotion, activeMotionMode])
  useEffect(() => {
    const sync = () => setSection(currentSection())
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [])
  const [connection, setConnection] = useState<Connection>('connecting')
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null)
  const [readiness, setReadiness] = useState<ReadinessSnapshot>(EMPTY_READINESS)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)
  const inFlight = useRef(false)
  // Each board click is a separate persisted HTTP observation. This sequence prevents a slow older
  // response from replacing the operator's newer project/page selection or a cleared token state.
  const controlBoardRequest = useRef(0)
  const projectsRequest = useRef(0)
  const registryRequest = useRef(0)
  const [tokenDraft, setTokenDraft] = useState('')
  const [session, setSession] = useState<OperatorSession>(null)
  const [tenants, setTenants] = useState<PlatformTenant[] | null>(null)
  const [registryState, setRegistryState] = useState<RegistryState>('idle')
  const [registryError, setRegistryError] = useState<string | null>(null)
  const [projects, setProjects] = useState<ProjectRow[] | null>(null)
  const [taskProject, setTaskProject] = useState<string | null>(null)
  const [selectedTaskProject, setSelectedTaskProject] = useState<ProjectRow | null>(null)
  const [projectsError, setProjectsError] = useState<string | null>(null)
  const [controlBoardProject, setControlBoardProject] = useState<ProjectRow | null>(null)
  const [controlBoard, setControlBoard] = useState<LocalControlProjectBoard | null>(null)
  const [controlBoardState, setControlBoardState] = useState<ControlBoardState>('idle')
  const [controlBoardError, setControlBoardError] = useState<string | null>(null)
  const [controlBoardRequestId, setControlBoardRequestId] = useState<string | null>(null)
  const [controlBoardFilter, setControlBoardFilter] = useState<LocalControlBoardFilter>(EMPTY_CONTROL_BOARD_FILTER)
  const [controlBoardLanguage, setControlBoardLanguage] = useState<LocalControlBoardLanguage>('th')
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
  const controlBoardCopy = localControlBoardCopy(controlBoardLanguage)
  const visibleControlBoardSnapshots = useMemo(
    () => controlBoard ? localControlBoardVisibleSnapshots(controlBoard.snapshots, controlBoardFilter) : [],
    [controlBoard, controlBoardFilter],
  )
  const controlBoardFilterIsActive =
    controlBoardFilter.query.trim().length > 0 || controlBoardFilter.storedMarker !== 'all'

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
    const request = ++registryRequest.current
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
      // Identity is independent of platform-admin access; a project member may receive registry403.
      try {
        const meResponse = await fetch('/api/v1/me', { headers })
        const meText = await meResponse.text()
        if (registryRequest.current !== request) return
        setIdentity(meResponse.ok ? identityFrom(meText ? JSON.parse(meText) : null) : null)
      } catch {
        if (registryRequest.current !== request) return
        setIdentity(null)
      }
      const response = await fetch(
        `/api/v1/platform/tenants${registryQuery(statusFilter, { offset: page })}`,
        {
          headers,
        },
      )
      const text = await response.text()
      const body: unknown = text ? JSON.parse(text) : null
      if (registryRequest.current !== request) return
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
    } catch {
      if (registryRequest.current !== request) return
      // A network failure or an unparseable body: report it, never render a guess.
      setTenants(null)
      setRegistryState('error')
      setRegistryError('network_error')
    }
  }, [statusFilter])

  // Projects page independently of the registry: one panel's paging must not move the other's.
  const loadProjects = useCallback(async (active: OperatorSession, offset: number = 0, status: string = projectStatus) => {
    if (!active) return
    const request = ++projectsRequest.current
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
        `/api/v1/projects${projectsQuery({ offset: page, status })}`,
        { headers },
      )
      const text = await response.text()
      const body: unknown = text ? JSON.parse(text) : null
      if (projectsRequest.current !== request) return
      if (!response.ok) {
        setProjects(null)
        setProjectsError(detailFrom(body, response.status))
        return
      }
      setProjects(projectRows(body))
    } catch {
      if (projectsRequest.current !== request) return
      setProjects(null)
      setProjectsError('network_error')
    }
  }, [projectStatus])

  // P5.2 pages the same persisted-only endpoint after an operator chooses a project. It is deliberately
  // not tied to the readiness interval: polling would make durable checkpoints look like a live feed.
  const loadControlBoard = useCallback(async (
    project: ProjectRow,
    active: OperatorSession,
    requestedOffset: number = 0,
  ) => {
    const request = controlBoardRequest.current + 1
    controlBoardRequest.current = request
    const stillCurrent = () => controlBoardRequest.current === request
    const offset = localControlBoardOffset(requestedOffset)
    setControlBoardProject(project)
    setControlBoard(null)
    setControlBoardError(null)
    setControlBoardRequestId(null)
    if (!active) {
      setControlBoardState('error')
      setControlBoardError('token_required')
      return
    }
    const path = localControlProjectBoardPath(project.id, offset)
    if (!path) {
      setControlBoardState('error')
      setControlBoardError('invalid_project_id')
      return
    }
    const headers = bearerHeaders(active.token)
    if (!headers) {
      setControlBoardState('error')
      setControlBoardError('token_required')
      return
    }
    setControlBoardState('loading')
    try {
      const response = await fetch(path, { headers })
      const text = await response.text()
      if (!stillCurrent()) return
      let body: unknown = null
      try {
        body = text ? JSON.parse(text) : null
      } catch {
        setControlBoardState('error')
        setControlBoardError('invalid_persisted_board_response')
        setControlBoardRequestId(requestIdFrom(response.headers))
        return
      }
      if (!response.ok) {
        setControlBoardState('error')
        setControlBoardError(detailFrom(body, response.status))
        setControlBoardRequestId(requestIdFrom(response.headers))
        return
      }
      const parsed = localControlProjectBoardFrom(body)
      if (
        !parsed ||
        parsed.limit !== LOCAL_CONTROL_BOARD_PAGE_SIZE ||
        parsed.offset !== offset
      ) {
        setControlBoardState('error')
        setControlBoardError('invalid_persisted_board_response')
        setControlBoardRequestId(requestIdFrom(response.headers))
        return
      }
      setControlBoard(parsed)
      setControlBoardState('ok')
    } catch {
      if (!stillCurrent()) return
      setControlBoardState('error')
      setControlBoardError('network_error')
    }
  }, [])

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
    setTaskProject(null)
    setSelectedTaskProject(null)
    setProjects(null)
    setIdentity(null)
    projectsRequest.current += 1
    // A new identity must not keep a previous token's project-scoped checkpoint rows on screen.
    controlBoardRequest.current += 1
    setControlBoardFilter(EMPTY_CONTROL_BOARD_FILTER)
    setControlBoardProject(null)
    setControlBoard(null)
    setControlBoardState('idle')
    setControlBoardError(null)
    setControlBoardRequestId(null)
    // A new token or a new status filter starts at the first page: keeping an old offset would show
    // an empty table for a filter that has data on page one.
    setRegistryOffset(0)
    setProjectsOffset(0)
    await Promise.all([loadRegistry(next, 0), loadProjects(next, 0)])
  }, [loadRegistry, loadProjects, tokenDraft])

  const clearToken = useCallback(() => {
    projectsRequest.current += 1
    registryRequest.current += 1
    setTaskProject(null)
    setSelectedTaskProject(null)
    controlBoardRequest.current += 1
    setControlBoardFilter(EMPTY_CONTROL_BOARD_FILTER)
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
    setControlBoardProject(null)
    setControlBoard(null)
    setControlBoardState('idle')
    setControlBoardError(null)
    setControlBoardRequestId(null)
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
          <span className="brand-copy"><strong>NO7</strong><small>OFFICER TEAM</small></span>
        </a>
        <div className="workspace-label">WORKSPACE</div>
        <div className="workspace-switch"><span className="workspace-avatar">N</span>
          <span><strong>Officer Studio</strong><small>Workspace preview</small></span>
        </div>
        <nav className="nav-list" aria-label="Main navigation">
          {navigation.map((item) => item.target === 'office' ? (
            <button className="nav-item" key={item.target} type="button" disabled>
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>{item.label}
              <small className="nav-soon">รอเชื่อม</small>
            </button>
          ) : (
            <a className={`nav-item ${section === item.target ? 'active' : ''}`} key={item.target}
              aria-current={section === item.target ? 'location' : undefined} href={`#${item.target}`}>
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>{item.label}
            </a>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note"><span className="note-dot" />Execution is disabled by default</div>
          <div className="profile">
            <span className="profile-avatar">7</span><span><strong>No7 Studio</strong><small>Operator workspace</small></span>
          </div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumbs"><span>Workspace</span><b>/</b><strong>{navigation.find(item => item.target === section)?.label}</strong></div>
          <div className="topbar-actions">
            <span className={`connection ${connection}`}><i />{connection === 'connected' ? 'API connected' : connection === 'connecting' ? 'Connecting…' : 'API unavailable'}</span>
            <label className="motion-setting">Motion
              <select aria-label="Motion preference" value={motionMode} onChange={event => setMotionMode(readMotionMode(event.target.value))}>
                <option value="full">Full</option>
                <option value="balanced">Balanced</option>
                <option value="reduced">Reduced</option>
                <option value="off">Off</option>
              </select>
            </label>
            <button className="icon-button" type="button" onClick={() => void refresh()} aria-label="Refresh status" title="Refresh status">↻</button>
            
          </div>
        </header>
        {motionStatus(motionMode, systemReducedMotion) && (
          <p className="motion-note" role="status">{motionStatus(motionMode, systemReducedMotion) === 'saved-off'
            ? 'Motion is off; system reduced-motion is active.'
            : 'Reduced motion from system accessibility settings is active.'}</p>
        )}

        <section className="page-heading">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> NO7  /  WORKSPACE</div>
            <h1>ภาพรวมระบบ<span className="period">.</span></h1>
            <p>ตรวจสอบบริการ เลือกโปรเจกต์ และติดตามงานจากพื้นที่เดียว</p>
          </div>
          {runtime && <div className="environment-pill"><span className="pulse" />{runtime.environment === 'synthetic-preview' ? 'เดโม · ฐานข้อมูลทดสอบ' : runtime.environment}</div>}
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

        <section id="services" className="section-heading"><div><h2>Readiness</h2><p>ผลจาก /health/live และ /health/ready ของ backend ปัจจุบัน</p></div><span className="section-tag">LIVE SOURCE</span></section>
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

        <section id="access" className="section-heading"><div><h2>Operator registry</h2><p>GET /api/v1/platform/tenants · ต้องเป็น super admin</p></div><span className="section-tag">TOKEN IN MEMORY</span></section>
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
              {registryError === 'super_admin_required' && ' — token นี้ไม่ใช่ super admin: ไม่มีสิทธิ์ดู tenant registry แต่ยังใช้ Projects และ Central tasks ตามสิทธิ์ได้'}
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

        <section id="tasks" className="section-heading" tabIndex={-1}>
          <div><h2>กระดานงาน</h2><p>ดูและแก้ไขงานจาก Task API กลางของ No7</p></div>
        </section>
        {!session && <article className="panel registry-panel">
          <p className="registry-note">เชื่อมต่อ API ด้วย bearer เพื่อเลือกโปรเจกต์และดูงาน</p>
          <a className="inline-action" href="#access">ไปที่การเชื่อมต่อ</a>
        </article>}
        {session && !projects && <article className="panel registry-panel">
          {projectsError ? <><p className="registry-error">โหลดโปรเจกต์ไม่ได้: {projectsError}</p>
            <a className="inline-action" href="#access">ไปที่การเชื่อมต่อ</a></> : <p role="status">กำลังโหลดโปรเจกต์…</p>}
        </article>}
        {session && projects && <article className="panel registry-panel">
          <label htmlFor="task-project">Project สำหรับ Central tasks</label>
          <select id="task-project" className="registry-input" value={taskProject ?? ''} onChange={e => {
            setTaskProject(e.target.value || null)
            setSelectedTaskProject(projects.find(project => project.id === e.target.value) ?? null)
          }}>
            <option value="">เลือก project</option>
            {selectedTaskProject && !projects.some(project => project.id === selectedTaskProject.id) &&
              <option value={selectedTaskProject.id}>{selectedTaskProject.name} (ที่เลือกไว้ · นอกหน้ารายการนี้)</option>}
            {projects.map(project => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
          <p className="registry-note">ตัวกรองสถานะด้านล่างกรองรายการเท่านั้น ไม่เปลี่ยนสถานะโปรเจกต์ และไม่ล้างโปรเจกต์ที่เลือกไว้</p>
          {taskProject && <Tasks key={taskProject} project={taskProject} token={session.token} />}
        </article>}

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

        <section id="projects" className="lower-grid">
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
                  const status = event.target.value
                  setProjectStatus(status)
                  void loadProjects(session, 0, status)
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
              <div className="empty-state"><span className="empty-orbit">⌂</span><strong>{projectStatus ? 'ไม่พบโปรเจกต์ตามตัวกรองนี้' : 'token นี้ยังไม่เห็นโปรเจกต์ใด'}</strong><p>{projectStatus ? `API ตอบรายการว่างสำหรับ status=${projectStatus} — เลือก “ทั้งหมด” เพื่อดูสถานะอื่น` : 'API ตอบรายการว่างสำหรับบัญชีนี้ ไม่ได้หมายความว่าระบบยังไม่มีโปรเจกต์'}</p><span className="phase-label">EMPTY FROM API</span></div>
            ) : (
              <table className="registry-table">
                <thead>
                  <tr><th scope="col">Project</th><th scope="col">Status</th><th scope="col">Role</th><th scope="col">Created</th><th scope="col">P5.1</th></tr>
                </thead>
                <tbody>
                  {projects.map((project) => (
                    <tr key={project.id}>
                      <td>{project.name}<span className="registry-id">{project.id.slice(0, 8)}</span></td>
                      <td>{project.status}</td>
                      <td>{project.role ?? 'tenant admin'}</td>
                      <td>{createdDay(project.created_at)}</td>
                      <td>
                        <button
                          className="registry-button ghost"
                          type="button"
                          onClick={() => {
                            setControlBoardFilter(EMPTY_CONTROL_BOARD_FILTER)
                            void loadControlBoard(project, session, 0)
                          }}
                          disabled={!session || controlBoardState === 'loading'}
                        >
                          Checkpoints
                        </button>
                      </td>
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
          <article className="panel activity-panel control-board-panel" lang={controlBoardLanguage}>
            <div className="panel-heading">
              <div>
                <h2>{controlBoardCopy.heading}</h2>
                <p>GET /api/v1/projects/&#123;project_id&#125;/control-events/board · choose one visible project</p>
              </div>
              <div className="control-board-heading-tools">
                <label className="control-board-language" htmlFor="control-board-language">
                  <span>{controlBoardCopy.languageLabel}</span>
                  <select
                    id="control-board-language"
                    value={controlBoardLanguage}
                    onChange={(event) => setControlBoardLanguage(localControlBoardLanguage(event.target.value))}
                  >
                    <option value="th">{controlBoardCopy.languageThai}</option>
                    <option value="en">{controlBoardCopy.languageEnglish}</option>
                  </select>
                </label>
                <span className="phase-label">{controlBoardCopy.readOnly}</span>
              </div>
            </div>
            {controlBoardState === 'idle' && (
              <div className="empty-activity">
                <span className="activity-line" />
                <span className="activity-mark">⌁</span>
                <div>
                  <strong>{controlBoardCopy.selectProjectTitle}</strong>
                  <p>{controlBoardCopy.selectProjectHelp}</p>
                </div>
              </div>
            )}
            {controlBoardState === 'loading' && (
              <p className="registry-empty" role="status">{controlBoardCopy.loading}</p>
            )}
            {controlBoardState === 'error' && (
              <p className="registry-error" role="alert">
                {controlBoardCopy.readFailed} <code>{controlBoardError}</code>
                {controlBoardError === 'project_not_found' && ` — ${controlBoardCopy.projectNotVisible}`}
                {controlBoardError === 'token_required' && ` — ${controlBoardCopy.tokenRequired}`}
                {controlBoardError === 'invalid_persisted_board_response' && ` — ${controlBoardCopy.invalidResponse}`}
                {controlBoardRequestId && <span className="registry-id"> · request {controlBoardRequestId}</span>}
              </p>
            )}
            {controlBoardState === 'ok' && controlBoard && controlBoardProject && (
              <>
                <div className="readiness-row" aria-label={controlBoardCopy.tableRegion}>
                  <span className="dep-chip">{controlBoard.totalPersistedSnapshots} {controlBoardCopy.persistedSnapshots}</span>
                  <span className="dep-chip">{controlBoardCopy.httpReadOnly}</span>
                  <span className="dep-chip">{controlBoardCopy.liveProgressNotAvailable}</span>
                </div>
                {controlBoard.snapshots.length > 0 && (
                  <fieldset className="control-board-filters" aria-describedby="control-board-filter-help">
                    <legend>{controlBoardCopy.filterLegend}</legend>
                    <p id="control-board-filter-help">{controlBoardCopy.filterHelp}</p>
                    <div className="control-board-filter-fields">
                      <label htmlFor="control-board-query">
                        <span>{controlBoardCopy.queryLabel}</span>
                        <input
                          id="control-board-query"
                          type="search"
                          value={controlBoardFilter.query}
                          maxLength={LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH}
                          placeholder={controlBoardCopy.queryPlaceholder}
                          onChange={(event) => setControlBoardFilter((current) => ({
                            ...current,
                            query: event.target.value,
                          }))}
                        />
                      </label>
                      <label htmlFor="control-board-marker">
                        <span>{controlBoardCopy.storedMarkerLabel}</span>
                        <select
                          id="control-board-marker"
                          value={controlBoardFilter.storedMarker}
                          onChange={(event) => setControlBoardFilter((current) => ({
                            ...current,
                            storedMarker: event.target.value === 'open' || event.target.value === 'closed'
                              ? event.target.value
                              : 'all',
                          }))}
                        >
                          <option value="all">{controlBoardCopy.allStoredMarkers}</option>
                          <option value="open">{controlBoardCopy.openStoredMarker}</option>
                          <option value="closed">{controlBoardCopy.closedStoredMarker}</option>
                        </select>
                      </label>
                      <button
                        className="registry-button ghost"
                        type="button"
                        onClick={() => setControlBoardFilter(EMPTY_CONTROL_BOARD_FILTER)}
                        disabled={!controlBoardFilterIsActive}
                      >
                        {controlBoardCopy.clearFilter}
                      </button>
                    </div>
                  </fieldset>
                )}
                {controlBoard.snapshots.length === 0 ? (
                  <div className="empty-activity">
                    <span className="activity-line" />
                    <span className="activity-mark">⌁</span>
                    <div>
                      <strong>
                        {controlBoard.offset === 0
                          ? `${controlBoardProject.name} · ${controlBoardCopy.emptyFirstPage}`
                          : controlBoardCopy.emptyLaterPage}
                      </strong>
                      <p>
                        {controlBoard.offset === 0
                          ? controlBoardCopy.emptyFirstPageHelp
                          : controlBoardCopy.emptyLaterPageHelp}
                      </p>
                    </div>
                  </div>
                ) : visibleControlBoardSnapshots.length === 0 ? (
                  <p className="registry-empty control-board-no-match" role="status" aria-live="polite">
                    {controlBoardCopy.noMatches}
                  </p>
                ) : (
                  <div className="control-board-table-wrap" role="region" aria-label={controlBoardCopy.tableRegion} tabIndex={0}>
                    <table className="registry-table control-board-table" aria-describedby="control-board-filter-help control-board-page-note">
                      <caption className="sr-only">{controlBoardCopy.tableCaption}</caption>
                      <thead>
                        <tr>
                          <th scope="col">{controlBoardCopy.run}</th>
                          <th scope="col">{controlBoardCopy.task}</th>
                          <th scope="col">{controlBoardCopy.storedMarker}</th>
                          <th scope="col">{controlBoardCopy.latestPersistedMetadata}</th>
                          <th scope="col">{controlBoardCopy.sequenceCount}</th>
                          <th scope="col">{controlBoardCopy.checkpointUtc}</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleControlBoardSnapshots.map((snapshot) => (
                          <tr key={snapshot.runId}>
                            <td data-label={controlBoardCopy.run}><code>{snapshot.runId}</code></td>
                            <td data-label={controlBoardCopy.task}><code>{snapshot.runtimeTaskId}</code></td>
                            <td data-label={controlBoardCopy.storedMarker}>{snapshot.streamState.toUpperCase()}</td>
                            <td data-label={controlBoardCopy.latestPersistedMetadata}>
                              <code>{snapshot.lastEventType}</code>
                              <span className="registry-id">{localControlBoardTime(snapshot.lastOccurredAt)}</span>
                            </td>
                            <td data-label={controlBoardCopy.sequenceCount}>{snapshot.snapshotSequence} / {snapshot.eventCount}</td>
                            <td data-label={controlBoardCopy.checkpointUtc}>{localControlBoardTime(snapshot.updatedAt)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <p className="registry-note" id="control-board-page-note" aria-live="polite">
                  {controlBoardProject.name} · {controlBoardCopy.showingPage}{' '}
                  {controlBoard.snapshots.length > 0
                    ? `${controlBoard.offset + 1}–${controlBoard.offset + controlBoard.snapshots.length}`
                    : controlBoardCopy.noReturnedRows}
                  {' '}· {controlBoard.totalPersistedSnapshots} {controlBoardCopy.ofPersisted} · {LOCAL_CONTROL_BOARD_PAGE_SIZE} {controlBoardCopy.perPage}
                </p>
                <div className="registry-actions control-board-actions" aria-label={controlBoardCopy.tableRegion}>
                  <button
                    className="registry-button ghost"
                    type="button"
                    onClick={() => {
                      const next = localControlBoardPageStep(controlBoard, 'prev')
                      if (next !== null) void loadControlBoard(controlBoardProject, session, next)
                    }}
                    disabled={localControlBoardPageStep(controlBoard, 'prev') === null}
                  >
                    ← {controlBoardCopy.previousPage}
                  </button>
                  <button
                    className="registry-button ghost"
                    type="button"
                    onClick={() => {
                      const next = localControlBoardPageStep(controlBoard, 'next')
                      if (next !== null) void loadControlBoard(controlBoardProject, session, next)
                    }}
                    disabled={localControlBoardPageStep(controlBoard, 'next') === null}
                  >
                    {controlBoardCopy.nextPage} →
                  </button>
                </div>
                <p className="registry-note control-board-boundary">{controlBoardCopy.pageBoundary}</p>
              </>
            )}
            {controlBoardState === 'ok' && controlBoard && (
              <div className="activity-foot">
                <span>LOCAL CONTROL SNAPSHOTS</span>
                <strong>stored marker only · no WebSocket / worker progress / execution</strong>
              </div>
            )}
          </article>
        </section>
        <footer className="footer"><span>NO7 AI DEV TEAM <b>V2</b></span><span>Phase 1 foundation · Status is sourced from backend</span></footer>
      </main>
    </div>
  )
}
