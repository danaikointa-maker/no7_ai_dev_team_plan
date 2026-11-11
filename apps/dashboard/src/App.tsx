import { useCallback, useEffect, useRef, useState } from 'react'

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

const navigation = [
  { icon: '◫', label: 'Overview', active: true },
  { icon: '▤', label: 'Projects', active: false },
  { icon: '⌘', label: 'Task board', active: false },
  { icon: '◉', label: 'Virtual office', active: false },
  { icon: '⌁', label: 'Activity & logs', active: false },
]

export default function App() {
  const [connection, setConnection] = useState<Connection>('connecting')
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null)
  const [readiness, setReadiness] = useState<ReadinessSnapshot>(EMPTY_READINESS)
  const [checkedAt, setCheckedAt] = useState<Date | null>(null)
  const inFlight = useRef(false)

  const loadSnapshot = useCallback(async () => {
    const [statusResult, liveResult, readyResult] = await Promise.all([
      readJson<RuntimeStatus>('/api/v1/status'),
      readJson<{ status?: string }>('/health/live'),
      readJson<{ status?: string; dependencies?: Record<string, string> }>('/health/ready'),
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
    setCheckedAt(new Date())
  }, [])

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
            <button className={`nav-item ${item.active ? 'active' : ''}`} key={item.label} type="button" aria-current={item.active ? 'page' : undefined}>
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
          <div className="breadcrumbs"><span>Workspace</span><b>/</b><strong>Overview</strong></div>
          <div className="topbar-actions">
            <span className={`connection ${connection}`}><i />{connection === 'connected' ? 'API connected' : connection === 'connecting' ? 'Connecting…' : 'API unavailable'}</span>
            <button className="icon-button" type="button" onClick={() => void refresh()} aria-label="Refresh status" title="Refresh status">↻</button>
            <button className="avatar-button" type="button" aria-label="Operator profile">7</button>
          </div>
        </header>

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

        <section className="lower-grid">
          <article className="panel project-panel">
            <div className="panel-heading"><div><h2>Projects</h2><p>Project registry will appear here</p></div><span className="count-pill">—</span></div>
            <div className="empty-state"><span className="empty-orbit">⌂</span><strong>No projects registered</strong><p>Project onboarding is planned for Phase 2.<br />No project data is fabricated in this view.</p><span className="phase-label">AVAILABLE IN PHASE 2</span></div>
          </article>
          <article className="panel activity-panel">
            <div className="panel-heading"><div><h2>Recent activity</h2><p>Durable event stream · latest first</p></div><span className="phase-label">NOT CONFIGURED</span></div>
            <div className="empty-activity"><span className="activity-line" /><span className="activity-mark">⌁</span><div><strong>No events received</strong><p>Activity will show after event ingestion is implemented.</p></div></div>
            <div className="activity-foot"><span>EVENT PIPELINE</span><strong>Phase 4 · Not configured</strong></div>
          </article>
        </section>
        <footer className="footer"><span>NO7 AI DEV TEAM <b>V2</b></span><span>Phase 1 foundation · Status is sourced from backend</span></footer>
      </main>
    </div>
  )
}
