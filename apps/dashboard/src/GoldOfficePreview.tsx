import { useState } from 'react'

import {
  GOLD_AGENTS,
  projectOffice,
  SYNTHETIC_OBSERVED_AT,
  SYNTHETIC_OFFICE_EVENTS,
  SYNTHETIC_SCOPE,
  type AgentId,
} from './tradingOffice.ts'

const statusLabels: Record<string, string> = {
  queued: 'QUEUED',
  analyzing: 'ANALYZING',
  review_required: 'REVIEW',
  completed: 'COMPLETE',
  failed: 'FAILED',
  cancelled: 'CANCELLED',
  offline: 'OFFLINE',
}

const agentTones: Record<AgentId, string> = {
  gold_market_analyst: 'teal',
  gold_technical_analyst: 'blue',
  gold_quant_reviewer: 'violet',
  gold_strategy_reviewer: 'amber',
  gold_risk_observer: 'rose',
  gold_team_lead: 'green',
}

function OfficerPortrait({ id }: { id: AgentId }) {
  return (
    <svg className={`gold-agent-avatar gold-agent-portrait tone-${agentTones[id]}`} viewBox="0 0 64 64" aria-hidden="true">
      <circle className="portrait-halo" cx="32" cy="32" r="31" />
      <path className="portrait-shirt" d="M9 62c1-13 9-20 23-20s22 7 23 20" />
      <path className="portrait-neck" d="M26 37h12v10H26z" />
      <ellipse className="portrait-face" cx="32" cy="27" rx="12" ry="14" />
      <path className="portrait-hair" d="M20 27c0-12 5-18 13-18 9 0 14 7 12 18l-3-5c-6 0-11-2-15-6-1 5-3 8-7 11z" />
      <circle className="portrait-eye" cx="28" cy="28" r="1" />
      <circle className="portrait-eye" cx="36" cy="28" r="1" />
      <path className="portrait-mouth" d="M29 34q3 2 6 0" />
    </svg>
  )
}

export default function GoldOfficePreview() {
  const [replay, setReplay] = useState(false)
  const [selected, setSelected] = useState<AgentId>(GOLD_AGENTS[0].id)

  // Explicit fixture replay. Empty means truly no agent events, not a simulated live feed.
  const events = replay ? SYNTHETIC_OFFICE_EVENTS : []
  const cards = projectOffice(events, SYNTHETIC_SCOPE, SYNTHETIC_OBSERVED_AT)
  const focused = cards.find((item) => item.id === selected) ?? cards[0]

  return (
    <div className="gold-office">
      <section className="page-heading trading-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-line" /> GOLD TEAM · VIRTUAL OFFICE</div>
          <h1>Agent Operations<span className="period">.</span></h1>
          <p>ตัวอย่างการแสดงสถานะ AI Trading Agents จาก Event Contract ที่ตรวจสอบย้อนกลับได้</p>
        </div>
        <span className="synthetic-badge"><i /> OFFLINE CONCEPT</span>
      </section>

      <section className="trading-notice" role="note">
        <span className="trading-notice-mark">i</span>
        <div>
          <strong>ยังไม่มี Worker ที่ทำงานจริงในหน้านี้</strong>
          <p>{replay
            ? 'โหมด Replay ใช้ Event สังเคราะห์ที่ฝังอยู่ในโค้ดเพื่อทดสอบ UI เท่านั้น ไม่ใช่การทำงาน AI จริง'
            : 'ยังไม่มี Event เชื่อมต่อจาก VM100 หรือ Trading Pro ทุก Agent จึงแสดง Offline ตามความจริง'}</p>
        </div>
        <span className="source-state">NO LIVE CONNECTION</span>
      </section>

      <div className="gold-office-toolbar">
        <div>
          <strong>{replay ? 'SYNTHETIC EVENT REPLAY' : 'DISCONNECTED / NO EVENTS'}</strong>
          <p>ไม่ส่งคำสั่งเทรด · ไม่บันทึกลงฐานข้อมูล · ไม่รันโมเดล</p>
        </div>
        <button
          className="registry-button"
          type="button"
          aria-pressed={replay}
          onClick={() => setReplay((value) => !value)}
        >{replay ? 'กลับสู่สถานะ Offline' : 'ทดลอง Replay Event สังเคราะห์'}</button>
      </div>

      <div className="gold-office-layout">
        <section className="gold-office-floor" aria-label="แผนผังออฟฟิศ AI แบบจำลอง">
          <div className="gold-office-floor-heading">
            <span>NO7 GOLD RESEARCH FLOOR</span>
            <span>6 RESEARCH ROLES · READ ONLY</span>
          </div>
          <div className="gold-office-grid">
            {cards.map((card, index) => (
              <button
                type="button"
                key={card.id}
                className={`gold-agent-seat ${selected === card.id ? 'selected' : ''}`}
                aria-pressed={selected === card.id}
                onClick={() => setSelected(card.id)}
              >
                <span className="gold-seat-tag">STATION {String(index + 1).padStart(2, '0')}</span>
                <OfficerPortrait id={card.id} />
                <strong>{card.name}</strong>
                <span>{card.role}</span>
                <span className={`gold-agent-state status-${card.status}`}>
                  <i /> {statusLabels[card.status]} {card.freshness === 'stale' ? '· STALE' : ''}
                </span>
              </button>
            ))}
          </div>
          <div className="gold-office-floor-foot">
            <span>All agent statuses derive from event records — never from a timer or animation</span>
          </div>
        </section>

        <aside className="panel gold-agent-details" aria-label="รายละเอียด Agent ที่เลือก">
          <div className="trading-panel-heading">
            <div>
              <h2>Agent Inspector</h2>
              <p>คลิกที่โต๊ะ Agent เพื่อดูสถานะและหลักฐาน</p>
            </div>
            <span className="phase-label">READ ONLY</span>
          </div>
          <div className="gold-agent-detail-head">
            <OfficerPortrait id={focused.id} />
            <div><strong>{focused.name}</strong><span>{focused.role}</span></div>
          </div>
          <dl className="gold-agent-facts">
            <div><dt>Status</dt><dd>{statusLabels[focused.status]}</dd></div>
            <div><dt>Freshness</dt><dd>{focused.freshness}</dd></div>
            <div><dt>Task ID</dt><dd>{focused.event?.task_id ?? '—'}</dd></div>
            <div><dt>Run ID</dt><dd>{focused.event?.run_id ?? '—'}</dd></div>
            <div><dt>Symbol / Timeframe</dt><dd>{focused.event ? `${focused.event.symbol ?? '—'} / ${focused.event.timeframe ?? '—'}` : '—'}</dd></div>
            <div><dt>Source Snapshot</dt><dd>{focused.event?.source_snapshot_id ?? '—'}</dd></div>
            <div><dt>Occurred At</dt><dd>{focused.event?.occurred_at ?? '—'}</dd></div>
          </dl>
          <div className="gold-agent-detail-note" role="status">
            {focused.event?.detail ?? 'ไม่มี Event จาก Agent นี้ — ไม่แสดงกิจกรรมที่ยังไม่เกิดขึ้น'}
          </div>
          <div className="analysis-boundary">
            <span>EXECUTION BOUNDARY</span>
            <strong>Trading Pro controls all real trade execution</strong>
            <small>Virtual Office has no order, risk override or broker actions</small>
          </div>
        </aside>
      </div>

      <footer className="footer trading-preview-footer">
        <span>GOLD TEAM <b>EVENT CONTRACT PREVIEW</b></span>
        <span>Synthetic fixtures only · Trading Pro not connected</span>
      </footer>
    </div>
  )
}
