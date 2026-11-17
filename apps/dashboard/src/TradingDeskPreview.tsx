import { useState } from 'react'

import insightFixture from '../../../examples/trading-insight-proposed-v1.json'
import tradingFixture from '../../../examples/trading-api-v1/responses.synthetic.json'
import snapshotFixture from '../../../examples/trading/market-snapshot-v1.synthetic.json'

const preview = tradingFixture.market_candles
const previewCandles = preview.candles
const samplePrice = preview.ticker.last
const chartMin = Math.floor(Math.min(...previewCandles.map((candle) => candle.l)) / 20) * 20
const chartMax = Math.ceil(Math.max(...previewCandles.map((candle) => candle.h)) / 20) * 20
const chartY = (price: number) => 18 + ((chartMax - price) / (chartMax - chartMin)) * 205

export default function TradingDeskPreview() {
  const [showInsightExample, setShowInsightExample] = useState(false)

  return (
    <div className="trading-preview">
      <section className="page-heading trading-heading">
        <div>
          <div className="eyebrow"><span className="eyebrow-line" /> TRADING PRO · READ-ONLY CONCEPT</div>
          <h1>Gold Trading Desk<span className="period">.</span></h1>
          <p>พื้นที่วิเคราะห์ทองคำแยกจาก AI Development Team และระบบส่งคำสั่ง</p>
        </div>
        <span className="synthetic-badge"><i /> SYNTHETIC PREVIEW</span>
      </section>

      <section className="trading-notice" role="note">
        <span className="trading-notice-mark">i</span>
        <div>
          <strong>ข้อมูลตัวอย่างสังเคราะห์ · ไม่ใช่ราคาตลาด</strong>
          <p>Trading Pro ยังไม่ได้เชื่อมต่อกับหน้านี้ ไม่มีสัญญาณสด พอร์ตจริง หรือการส่งคำสั่งซื้อขาย</p>
        </div>
        <span className="source-state">SOURCE DISCONNECTED</span>
      </section>

      <section className="trading-metrics" aria-label="ตัวอย่างตัวชี้วัด">
        <article className="trading-metric">
          <span>SYMBOL</span><strong>{preview.symbol}</strong><small>synthetic fixture</small>
        </article>
        <article className="trading-metric">
          <span>LAST SAMPLE</span><strong>{samplePrice.toLocaleString('en-US', { minimumFractionDigits: 2 })}</strong><small>illustrative value only</small>
        </article>
        <article className="trading-metric">
          <span>TIMEFRAME</span><strong>{preview.timeframe}</strong><small>sample bars · no live clock</small>
        </article>
        <article className="trading-metric">
          <span>PORTFOLIO / RISK</span><strong>Not connected</strong><small>Trading Pro owns these values</small>
        </article>
      </section>

      <section className="trading-main-grid">
        <article className="panel trading-chart-panel">
          <div className="trading-panel-heading">
            <div>
              <h2>{preview.symbol} · {preview.timeframe}</h2>
              <p title={`SHA-256 ${snapshotFixture.source.sha256}`}>
                Snapshot {snapshotFixture.snapshot_id} · SHA-256 {snapshotFixture.source.sha256.slice(0, 12)}…
              </p>
            </div>
            <span className="count-pill">{previewCandles.length} SAMPLE BARS</span>
          </div>
          <div className="trading-chart-wrap">
            <svg className="trading-chart" viewBox="0 0 760 260" role="img" aria-label="กราฟแท่งเทียนสังเคราะห์ ไม่ใช่ราคาตลาด">
              {[0, 1, 2, 3, 4].map((step) => {
                const y = 20 + step * 48
                const price = chartMax - step * ((chartMax - chartMin) / 4)
                return (
                  <g key={step}>
                    <line x1="0" x2="710" y1={y} y2={y} className="chart-gridline" />
                    <text x="720" y={y + 4} className="chart-axis-label">{price.toFixed(0)}</text>
                  </g>
                )
              })}
              {previewCandles.map((candle, index) => {
                const x = 22 + index * 45
                const top = chartY(Math.max(candle.o, candle.c))
                const bottom = chartY(Math.min(candle.o, candle.c))
                const rising = candle.c >= candle.o
                return (
                  <g key={`${candle.t}-${index}`} className={rising ? 'chart-candle rising' : 'chart-candle falling'}>
                    <line x1={x + 10} x2={x + 10} y1={chartY(candle.h)} y2={chartY(candle.l)} />
                    <rect x={x + 3} y={top} width="14" height={Math.max(3, bottom - top)} rx="2" />
                  </g>
                )
              })}
              <line x1="0" x2="710" y1={chartY(samplePrice)} y2={chartY(samplePrice)} className="chart-last-line" />
              <text x="720" y={chartY(samplePrice) + 4} className="chart-last-label">SAMPLE</text>
            </svg>
          </div>
          <div className="trading-chart-legend"><span><i className="legend-up" /> sample close higher</span><span><i className="legend-down" /> sample close lower</span><span>Values are synthetic</span></div>
        </article>

        <article className="panel trading-analysis-panel">
          <div className="trading-panel-heading">
            <div><h2>Analysis snapshot</h2><p>No AI run performed · explicit fixture preview only</p></div>
            <span className="phase-label">NOT CONNECTED</span>
          </div>
          <div className="analysis-empty">
            <span className="empty-orbit">◇</span>
            <strong>ยังไม่มีผลวิเคราะห์จริงจาก agent</strong>
            <p>กราฟและ snapshot ด้านล่างอ้างถึง fixture สังเคราะห์ชุดเดียวกัน แต่ Insight เป็นตัวอย่าง ไม่ใช่ผลวิเคราะห์จาก agent หรือข้อมูลตลาดจริง</p>
          </div>
          <button
            className="registry-button ghost analysis-insight-toggle"
            type="button"
            aria-pressed={showInsightExample}
            onClick={() => setShowInsightExample((visible) => !visible)}
          >{showInsightExample ? 'ซ่อนตัวอย่าง Insight' : 'แสดงตัวอย่าง Insight สังเคราะห์'}</button>
          {showInsightExample && (
            <section className="analysis-insight-preview" role="note" aria-label="ตัวอย่าง Insight สังเคราะห์">
              <span className="synthetic-badge"><i /> SYNTHETIC · ADVISORY ONLY</span>
              <strong>{insightFixture.summary}</strong>
              <dl>
                <div><dt>Agent</dt><dd>{insightFixture.agent_id}</dd></div>
                <div><dt>Model</dt><dd>{insightFixture.model_version}</dd></div>
                <div><dt>Fixture snapshot</dt><dd title={`SHA-256 ${insightFixture.source_snapshot_sha256}`}>{insightFixture.source_snapshot_id} · linked · {insightFixture.source_snapshot_sha256.slice(0, 12)}…</dd></div>
                <div><dt>Occurred at</dt><dd>{insightFixture.occurred_at}</dd></div>
              </dl>
              {insightFixture.evidence.map((item, index) => (
                <div className="analysis-insight-evidence" key={`${item.source}-${index}`}>
                  <span>{item.source}</span><p>{item.observation}</p>
                </div>
              ))}
            </section>
          )}
          <div className="analysis-boundary"><span>EXECUTION AUTHORITY</span><strong>Trading Pro Risk Engine</strong><small>LLM output remains advisory</small></div>
        </article>
      </section>

      <footer className="footer trading-preview-footer"><span>GOLD TRADING TEAM <b>CONCEPT</b></span><span>UI preview only · no market or account connection</span></footer>
    </div>
  )
}
