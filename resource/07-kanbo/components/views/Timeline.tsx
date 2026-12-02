"use client";

import { motion, useReducedMotion, type Transition } from "framer-motion";
import { Check, Diamond } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { BOUNCY, EASE, JELLY, SOFT } from "@/components/motion";
import { Avatar } from "@/components/ui/Avatar";
import { DEPENDENCIES, MILESTONES, PEOPLE, TIMELINE, TL_DAYS, TL_START, TODAY_INDEX, TONE } from "@/lib/data";

export type Range = "2 weeks" | "4 weeks";

// Cinematic entrance: the roadmap arrives as a floating 3D plane, holds a beat while bars grow, then lands flat.
const POSE_START = { opacity: 0, y: 120, rotateX: 50, rotateZ: -14, scale: 0.76 };
const POSE_ISO = { opacity: 1, y: -46, rotateX: 40, rotateZ: -8, scale: 0.87 };
const POSE_FLAT = { opacity: 1, y: 0, rotateX: 0, rotateZ: 0, scale: 1 };
const POSE_INTRO = {
  opacity: [0, 1, 1, 1],
  y: [120, -46, -46, 0],
  rotateX: [50, 40, 40, 0],
  rotateZ: [-14, -8, -8, 0],
  scale: [0.76, 0.87, 0.87, 1],
};
const POSE_INTRO_ISO = {
  opacity: [0, 1],
  y: [120, -46],
  rotateX: [50, 40],
  rotateZ: [-14, -8],
  scale: [0.76, 0.87],
};
const INTRO_T: Transition = {
  duration: 1.75,
  times: [0, 0.32, 0.55, 1],
  ease: [
    [0.2, 0.8, 0.3, 1],
    "linear",
    [0.7, 0, 0.2, 1],
  ],
  delay: 0.04,
};

const HEADER_H = 62;
const LANE_H = 40;
const GROUP_H = 32;
const ROW_H = 45;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["S", "M", "T", "W", "T", "F", "S"];

function dateOf(i: number) {
  return new Date(TL_START.year, TL_START.month, TL_START.day + i);
}
function label(i: number) {
  const d = dateOf(i);
  return `${MONTHS[d.getMonth()]} ${d.getDate()}`;
}

export function Timeline({ range, showDeps, iso }: { range: Range; showDeps: boolean; iso: boolean }) {
  const reduce = useReducedMotion();
  const [from, days] = range === "4 weeks" ? [0, TL_DAYS] : [7, 14];
  const x = (day: number) => ((day - from) / days) * 100;
  const chartRef = useRef<HTMLDivElement>(null);
  const [chartW, setChartW] = useState(880);
  const [hover, setHover] = useState<string | null>(null);
  const firstRender = useRef(true);
  const [phase, setPhase] = useState<"intro" | "ready">("intro");
  useEffect(() => {
    const t = window.setTimeout(() => setPhase("ready"), 1900);
    return () => window.clearTimeout(t);
  }, []);

  useEffect(() => {
    const el = chartRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setChartW(el.clientWidth));
    ro.observe(el);
    setChartW(el.clientWidth);
    const t = window.setTimeout(() => (firstRender.current = false), 1500);
    return () => {
      ro.disconnect();
      window.clearTimeout(t);
    };
  }, []);

  // vertical layout of rows (for bars + dependency arrows)
  const layout = useMemo(() => {
    const pos: Record<string, number> = {};
    let y = LANE_H;
    const groups = TIMELINE.map((g) => {
      const gy = y;
      y += GROUP_H;
      const rows = g.rows.map((r) => {
        pos[r.id] = y + ROW_H / 2;
        const ry = y;
        y += ROW_H;
        return { ...r, y: ry };
      });
      return { ...g, y: gy, rows };
    });
    return { groups, pos, height: y };
  }, []);

  const rowsById = useMemo(() => Object.fromEntries(TIMELINE.flatMap((g) => g.rows).map((r) => [r.id, r])), []);
  const dayIdx = Array.from({ length: days }, (_, i) => from + i);
  const pxPerDay = chartW / days;
  const total = TIMELINE.reduce((n, g) => n + g.rows.length, 0);

  return (
    <div className="relative h-full px-4 pb-5 pt-4 sm:px-7">
      {/* soft floor shadow, visible when the roadmap floats in 3D */}
      <motion.div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-[8%] bottom-0 h-24 rounded-[50%]"
        style={{ background: "radial-gradient(closest-side, rgba(70,40,120,.28), rgba(70,40,120,0))" }}
        initial={false}
        animate={{ opacity: iso ? 1 : 0, scaleX: iso ? 1 : 0.6 }}
        transition={SOFT}
      />
      <motion.div
        initial={reduce ? false : POSE_START}
        animate={reduce ? POSE_FLAT : phase === "intro" ? (iso ? POSE_INTRO_ISO : POSE_INTRO) : iso ? POSE_ISO : POSE_FLAT}
        transition={phase === "intro" ? INTRO_T : { type: "spring", stiffness: 90, damping: 17, mass: 1 }}
        style={{ transformPerspective: 1500, originY: 0.55 }}
        className={`soft-scroll relative h-full overflow-auto rounded-[26px] border border-white bg-white ${iso ? "shadow-[0_2px_0_#E4DCEB,0_4px_0_#DDD4E5,0_6px_0_#D6CCDF,0_8px_0_#CFC4D9,0_40px_60px_-30px_rgba(70,40,120,.5)]" : "clay"}`}
      >
        <div className="flex min-w-[760px]">
          {/* ── left: task list ── */}
          <div className="sticky left-0 z-20 w-[230px] shrink-0 border-r border-line bg-white">
            <div className="flex items-end justify-between border-b border-line px-4 pb-2.5" style={{ height: HEADER_H }}>
              <span className="font-display text-[15px] font-semibold">Roadmap</span>
              <span className="text-[11.5px] font-semibold text-ink-3 tabular">{total} tasks</span>
            </div>
            <div className="flex items-center gap-2 px-4 text-[12px] font-semibold text-ink-3" style={{ height: LANE_H }}>
              <Diamond size={13} strokeWidth={2.6} className="text-lilac-deep" />
              Milestones
            </div>
            {layout.groups.map((g, gi) => (
              <div key={g.id}>
                <motion.div
                  initial={reduce ? false : { opacity: 0, x: -12 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ ...SOFT, delay: 0.15 + gi * 0.08 }}
                  className="flex items-center gap-2 border-t border-line bg-canvas/40 px-4"
                  style={{ height: GROUP_H }}
                >
                  <span className="h-2.5 w-2.5 rounded-[4px]" style={{ background: TONE[g.tone].deep }} />
                  <span className="text-[11.5px] font-bold uppercase tracking-[0.08em] text-ink-2">{g.title}</span>
                  <span className="ml-auto text-[11px] font-semibold text-ink-3 tabular">{g.rows.length}</span>
                </motion.div>
                {g.rows.map((r, ri) => (
                  <motion.div
                    key={r.id}
                    onMouseEnter={() => setHover(r.id)}
                    onMouseLeave={() => setHover(null)}
                    initial={reduce ? false : { opacity: 0, x: -12 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ ...SOFT, delay: 0.2 + gi * 0.08 + ri * 0.04 }}
                    className={`flex items-center gap-2.5 px-4 transition-colors ${hover === r.id ? "bg-canvas/70" : ""}`}
                    style={{ height: ROW_H }}
                  >
                    <StatusDot done={r.done} tone={r.tone} />
                    <span className="min-w-0 flex-1 truncate text-[13px] font-medium text-ink">{r.title}</span>
                    <Avatar id={r.who} size={22} />
                  </motion.div>
                ))}
              </div>
            ))}
          </div>

          {/* ── right: chart ── */}
          <div ref={chartRef} className="relative min-w-0 flex-1">
            {/* header */}
            <div className="sticky top-0 z-10 border-b border-line bg-white" style={{ height: HEADER_H }}>
              <div className="relative h-[24px]">
                {dayIdx
                  .filter((d) => dateOf(d).getDay() === 1)
                  .map((d) => (
                    <span key={`w${d}`} className="absolute top-[8px] whitespace-nowrap pl-2 text-[11px] font-semibold text-ink-2" style={{ left: `${x(d)}%` }}>
                      {label(d)} – {label(d + 6).split(" ")[1]}
                    </span>
                  ))}
              </div>
              <div className="relative flex h-[38px]">
                {dayIdx.map((d) => {
                  const dt = dateOf(d);
                  const today = d === TODAY_INDEX;
                  const weekend = dt.getDay() === 0 || dt.getDay() === 6;
                  return (
                    <div key={d} className="flex flex-1 flex-col items-center justify-center leading-none">
                      <span className={`text-[9.5px] font-bold ${weekend ? "text-ink-3/60" : "text-ink-3"}`}>{WEEKDAYS[dt.getDay()]}</span>
                      <span
                        className={`mt-1 grid h-[18px] min-w-[18px] place-items-center rounded-full px-1 text-[11px] font-semibold tabular ${
                          today ? "bg-ink text-white" : weekend ? "text-ink-3/70" : "text-ink-2"
                        }`}
                      >
                        {dt.getDate()}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* body */}
            <div className="relative overflow-hidden" style={{ height: layout.height }}>
              {/* day grid + weekends */}
              <div className="absolute inset-0 flex">
                {dayIdx.map((d) => {
                  const wd = dateOf(d).getDay();
                  const weekend = wd === 0 || wd === 6;
                  return <div key={d} className={`flex-1 border-l ${wd === 1 ? "border-line" : "border-line/45"} ${weekend ? "weekend-stripes" : ""}`} />;
                })}
              </div>

              {/* group bands */}
              {layout.groups.map((g) => (
                <div key={g.id} className="absolute inset-x-0 border-t border-line bg-canvas/40" style={{ top: g.y, height: GROUP_H }} />
              ))}

              {/* row hover band */}
              {hover ? (
                <div className="absolute inset-x-0 bg-canvas/70 transition-all" style={{ top: layout.pos[hover] - ROW_H / 2, height: ROW_H }} />
              ) : null}

              {/* milestone guides + diamonds */}
              {MILESTONES.map((m, i) => {
                const mx = x(m.day + 0.5);
                if (mx < 0 || mx > 100) return null;
                const left = m.side === "left" ? mx > 14 : mx > 84;
                return (
                  <div key={m.id}>
                    <motion.div
                      className="absolute bottom-0 w-0 border-l-2 border-dashed"
                      style={{ left: `${mx}%`, top: LANE_H / 2, borderColor: `${TONE[m.tone].deep}55`, originY: 0 }}
                      initial={reduce ? false : { scaleY: 0 }}
                      animate={{ scaleY: 1 }}
                      transition={{ duration: 0.9, delay: 0.9 + i * 0.12, ease: EASE }}
                    />
                    <motion.div
                      className="absolute z-[5] flex items-center gap-1.5"
                      style={{ left: `${mx}%`, top: LANE_H / 2, x: left ? "calc(-100% + 9px)" : -9, y: "-50%", flexDirection: left ? "row-reverse" : "row" }}
                      initial={reduce ? false : { opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.2, delay: 0.75 + i * 0.12 }}
                    >
                      <motion.span
                        className="block h-[18px] w-[18px] rounded-[5px] border-2 border-ink"
                        style={{ background: TONE[m.tone].hex }}
                        initial={reduce ? false : { scale: 0, rotate: -135 }}
                        animate={{ scale: 1, rotate: 45 }}
                        whileHover={{ scale: 1.25, rotate: 135 }}
                        transition={{ ...BOUNCY, delay: firstRender.current ? 0.75 + i * 0.12 : 0 }}
                      />
                      <span title={label(m.day)} className="whitespace-nowrap rounded-full bg-white/90 px-1.5 text-[11.5px] font-semibold text-ink">
                        {m.title}
                        {days <= 14 ? <span className="ml-1.5 font-medium text-ink-3">{label(m.day)}</span> : null}
                      </span>
                    </motion.div>
                  </div>
                );
              })}

              {/* bars */}
              {layout.groups.flatMap((g, gi) =>
                g.rows.map((r, ri) => {
                  const order = gi * 3 + ri;
                  const t = TONE[r.tone];
                  const wPx = r.length * pxPerDay;
                  const left = x(r.start);
                  const width = (r.length / days) * 100;
                  return (
                    <motion.div
                      key={r.id}
                      className="group absolute z-[6]"
                      style={{ top: r.y + (ROW_H - 28) / 2, height: 28 }}
                      initial={reduce ? false : { left: `${left}%`, width: "0%" }}
                      animate={{ left: `${left}%`, width: `${width}%` }}
                      transition={{
                        left: SOFT,
                        width: firstRender.current ? { type: "spring", stiffness: 170, damping: 15, delay: 0.3 + order * 0.07 } : SOFT,
                      }}
                      onMouseEnter={() => setHover(r.id)}
                      onMouseLeave={() => setHover(null)}
                    >
                      <motion.div
                        whileHover={{ scaleY: 1.12, y: -1 }}
                        transition={BOUNCY}
                        className="relative flex h-full items-center overflow-hidden rounded-full border pl-[3px] pr-2.5"
                        style={{
                          background: `linear-gradient(180deg, color-mix(in srgb, white 35%, ${t.hex}), ${t.hex})`,
                          borderColor: `${t.deep}40`,
                          boxShadow: `inset 0 1.5px 0 rgba(255,255,255,.75), inset 0 -2px 0 ${t.deep}22, 0 ${iso ? 7 : 3}px 0 color-mix(in srgb, ${t.deep} 55%, ${t.hex}), 0 ${iso ? 16 : 8}px 16px -8px ${t.deep}88`,
                        }}
                      >
                        <motion.span
                          className="absolute inset-y-0 left-0 rounded-full"
                          style={{ background: `color-mix(in srgb, ${t.deep} 34%, ${t.hex})` }}
                          initial={reduce ? false : { width: 0 }}
                          animate={{ width: `${r.done}%` }}
                          transition={{ duration: 0.8, delay: firstRender.current ? 0.75 + order * 0.07 : 0, ease: EASE }}
                        />
                        <span className="relative flex min-w-0 flex-1 items-center gap-1.5">
                          <Avatar id={r.who} size={22} />
                          {wPx > 150 ? (
                            <span className="truncate whitespace-nowrap text-[11.5px] font-semibold text-ink/80">
                              {label(r.start)} → {label(r.start + r.length - 1)}
                            </span>
                          ) : null}
                        </span>
                        <span className="relative ml-1.5 flex items-center text-[11px] font-bold tabular" style={{ color: t.ink }}>
                          {r.done === 100 ? (
                            <span className="grid h-[18px] w-[18px] place-items-center rounded-full text-white" style={{ background: t.deep }}>
                              <Check size={11} strokeWidth={3.4} />
                            </span>
                          ) : wPx > 70 ? (
                            `${r.done}%`
                          ) : null}
                        </span>
                      </motion.div>
                      {/* tooltip */}
                      <span className="pointer-events-none absolute -top-2 left-1/2 z-30 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-xl bg-ink px-2.5 py-1.5 text-[11.5px] font-medium text-white opacity-0 shadow-lg transition-opacity group-hover:opacity-100">
                        <span className="font-semibold">{r.title}</span>
                        <span className="text-white/60"> · {PEOPLE[r.who].first} · {r.length} days · {r.done}%</span>
                      </span>
                    </motion.div>
                  );
                }),
              )}

              {/* dependency arrows */}
              {showDeps ? (
                <svg key={range} className="pointer-events-none absolute inset-0 z-[4] h-full w-full" viewBox={`0 0 100 ${layout.height}`} preserveAspectRatio="none" aria-hidden="true">
                  {DEPENDENCIES.map(([a, b], i) => {
                    const A = rowsById[a];
                    const B = rowsById[b];
                    const x1 = x(A.start + A.length);
                    const x2 = x(B.start);
                    const y1 = layout.pos[a];
                    const y2 = layout.pos[b];
                    const k = Math.max(1.6, Math.abs(x2 - x1) * 0.5 + 1.2);
                    const d = `M ${x1} ${y1} C ${x1 + k} ${y1}, ${x2 - k} ${y2}, ${x2} ${y2}`;
                    return (
                      <motion.path
                        key={`${a}-${b}`}
                        d={d}
                        fill="none"
                        stroke="#23212B"
                        strokeOpacity={0.45}
                        strokeWidth={1.6}
                        strokeLinecap="round"
                        vectorEffect="non-scaling-stroke"
                        initial={reduce ? false : { pathLength: 0 }}
                        animate={{ pathLength: 1 }}
                        transition={{ duration: 0.7, delay: (firstRender.current ? 1.25 : 0.35) + i * 0.15, ease: EASE }}
                      />
                    );
                  })}
                </svg>
              ) : null}

              {/* today line */}
              {x(TODAY_INDEX + 0.5) >= 0 && x(TODAY_INDEX + 0.5) <= 100 ? (
                <motion.div
                  className="pointer-events-none absolute inset-y-0 z-[8] w-0"
                  initial={false}
                  animate={{ left: `${x(TODAY_INDEX + 0.5)}%` }}
                  transition={SOFT}
                >
                  <motion.span
                    className="absolute inset-y-0 -left-px w-[2px] bg-ink"
                    style={{ originY: 0 }}
                    initial={reduce ? false : { scaleY: 0 }}
                    animate={{ scaleY: 1 }}
                    transition={{ duration: 1, delay: 0.5, ease: EASE }}
                  />
                  <span className="absolute -left-[6px] top-[3px] h-3 w-3 rounded-full bg-ink ring-[3px] ring-white" />
                  <span className="absolute -left-[6px] top-[3px] h-3 w-3 animate-ping-soft rounded-full bg-ink/60" />
                  <span className="absolute -left-[4px] top-0 h-[70px] w-[8px] animate-[beam_2.8s_ease-in-out_infinite] rounded-full bg-gradient-to-b from-transparent via-lilac-deep/70 to-transparent" />
                  <motion.span
                    className="absolute left-[10px] top-[2px] whitespace-nowrap rounded-full bg-ink px-2 py-[2px] text-[10.5px] font-bold text-white"
                    initial={reduce ? false : { opacity: 0, x: -6, scale: 0.6 }}
                    animate={{ opacity: 1, x: 0, scale: 1 }}
                    transition={{ ...BOUNCY, delay: firstRender.current ? 1.1 : 0 }}
                  >
                    Today
                  </motion.span>
                </motion.div>
              ) : null}
            </div>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

function StatusDot({ done, tone }: { done: number; tone: keyof typeof TONE }) {
  const t = TONE[tone];
  if (done === 100)
    return (
      <span className="grid h-[18px] w-[18px] shrink-0 place-items-center rounded-full text-white" style={{ background: t.deep }}>
        <Check size={11} strokeWidth={3.4} />
      </span>
    );
  if (done === 0) return <span className="h-[18px] w-[18px] shrink-0 rounded-full border-2 border-dashed border-ink/25" />;
  const r = 7;
  const c = 2 * Math.PI * r;
  return (
    <svg width="18" height="18" viewBox="0 0 18 18" className="shrink-0 -rotate-90">
      <circle cx="9" cy="9" r={r} fill="none" stroke="rgba(35,33,43,.1)" strokeWidth="2.5" />
      <circle cx="9" cy="9" r={r} fill="none" stroke={t.deep} strokeWidth="2.5" strokeDasharray={`${(done / 100) * c} ${c}`} strokeLinecap="round" />
    </svg>
  );
}
