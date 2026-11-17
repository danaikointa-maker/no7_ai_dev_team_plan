type PreviewCandle = {
  open: number
  high: number
  low: number
  close: number
}

const previewCandles: PreviewCandle[] = [
  { open: 2402, high: 2410, low: 2396, close: 2407 },
  { open: 2407, high: 2412, low: 2401, close: 2404 },
  { open: 2404, high: 2418, low: 2402, close: 2415 },
  { open: 2415, high: 2421, low: 2408, close: 2410 },
  { open: 2410, high: 2414, low: 2398, close: 2401 },
  { open: 2401, high: 2408, low: 2394, close: 2406 },
  { open: 2406, high: 2426, low: 2403, close: 2422 },
  { open: 2422, high: 2430, low: 2416, close: 2419 },
  { open: 2419, high: 2424, low: 2409, close: 2412 },
  { open: 2412, high: 2420, low: 2407, close: 2418 },
  { open: 2418, high: 2438, low: 2415, close: 2434 },
  { open: 2434, high: 2440, low: 2424, close: 2428 },
  { open: 2428, high: 2432, low: 2418, close: 2421 },
  { open: 2421, high: 2430, low: 2417, close: 2427 },
  { open: 2427, high: 2444, low: 2422, close: 2439 },
]

const chartMin = 2380
const chartMax = 2460
const chartY = (price: number) => 18 + ((chartMax - price) / (chartMax - chartMin)) * 205

export default function TradingDeskPreview() {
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
          <span>SYMBOL</span><strong>XAUUSD</strong><small>synthetic fixture</small>
        </article>
        <article className="trading-metric">
          <span>LAST SAMPLE</span><strong>2,439.00</strong><small>illustrative value only</small>
        </article>
        <article className="trading-metric">
          <span>TIMEFRAME</span><strong>M15</strong><small>sample bars · no live clock</small>
        </article>
        <article className="trading-metric">
          <span>PORTFOLIO / RISK</span><strong>Not connected</strong><small>Trading Pro owns these values</small>
        </article>
      </section>

      <section className="trading-main-grid">
        <article className="panel trading-chart-panel">
          <div className="trading-panel-heading">
            <div><h2>XAUUSD · M15</h2><p>Illustrative OHLC only · source snapshot unavailable</p></div>
            <span className="count-pill">15 SAMPLE BARS</span>
          </div>
          <div className="trading-chart-wrap">
            <svg className="trading-chart" viewBox="0 0 760 260" role="img" aria-label="กราฟแท่งเทียนสังเคราะห์ ไม่ใช่ราคาตลาด">
              {[0, 1, 2, 3, 4].map((step) => {
                const y = 20 + step * 48
                const price = chartMax - step * 20
                return (
                  <g key={step}>
                    <line x1="0" x2="710" y1={y} y2={y} className="chart-gridline" />
                    <text x="720" y={y + 4} className="chart-axis-label">{price.toFixed(0)}</text>
                  </g>
                )
              })}
              {previewCandles.map((candle, index) => {
                const x = 22 + index * 45
                const top = chartY(Math.max(candle.open, candle.close))
                const bottom = chartY(Math.min(candle.open, candle.close))
                const rising = candle.close >= candle.open
                return (
                  <g key={`${candle.open}-${index}`} className={rising ? 'chart-candle rising' : 'chart-candle falling'}>
                    <line x1={x + 10} x2={x + 10} y1={chartY(candle.high)} y2={chartY(candle.low)} />
                    <rect x={x + 3} y={top} width="14" height={Math.max(3, bottom - top)} rx="2" />
                  </g>
                )
              })}
              <line x1="0" x2="710" y1={chartY(2439)} y2={chartY(2439)} className="chart-last-line" />
              <text x="720" y={chartY(2439) + 4} className="chart-last-label">SAMPLE</text>
            </svg>
          </div>
          <div className="trading-chart-legend"><span><i className="legend-up" /> sample close higher</span><span><i className="legend-down" /> sample close lower</span><span>Values are synthetic</span></div>
        </article>

        <article className="panel trading-analysis-panel">
          <div className="trading-panel-heading">
            <div><h2>Analysis snapshot</h2><p>Example layout · no AI run performed</p></div>
            <span className="phase-label">NOT CONNECTED</span>
          </div>
          <div className="analysis-empty">
            <span className="empty-orbit">◇</span>
            <strong>ยังไม่มีผลวิเคราะห์จาก agent</strong>
            <p>เมื่อมี event ที่บันทึกจริง ระบบจะแสดงข้อสังเกตพร้อมหลักฐานและ source snapshot ที่ตรวจสอบย้อนกลับได้</p>
          </div>
          <div className="analysis-boundary"><span>EXECUTION AUTHORITY</span><strong>Trading Pro Risk Engine</strong><small>LLM output remains advisory</small></div>
        </article>
      </section>

      <footer className="footer trading-preview-footer"><span>GOLD TRADING TEAM <b>CONCEPT</b></span><span>UI preview only · no market or account connection</span></footer>
    </div>
  )
}
