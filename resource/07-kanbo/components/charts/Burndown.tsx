"use client";

import { motion, useReducedMotion } from "framer-motion";
import { useState } from "react";
import { EASE, JELLY } from "@/components/motion";
import { BURNDOWN } from "@/lib/data";

const W = 320;
const H = 134;
const PAD = { l: 26, r: 10, t: 14, b: 22 };
const MAX = 70;

const sx = (i: number) => PAD.l + (i / (BURNDOWN.days.length - 1)) * (W - PAD.l - PAD.r);
const sy = (v: number) => PAD.t + (1 - v / MAX) * (H - PAD.t - PAD.b);

function line(points: [number, number][]) {
  return points.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
}

/** Sprint burndown — ideal (dashed), actual (drawn), projected (dotted) + live "today" marker. */
export function Burndown({ delay = 0 }: { delay?: number }) {
  const reduce = useReducedMotion();
  const [hover, setHover] = useState<number | null>(null);
  const n = BURNDOWN.days.length;
  const ti = BURNDOWN.todayIndex;
  const ideal = (i: number) => BURNDOWN.total - (BURNDOWN.total / (n - 1)) * i;
  const actualPts = BURNDOWN.actual.map((v, i) => [sx(i), sy(v)] as [number, number]);
  const projPts = BURNDOWN.projected.map((v, i) => [sx(ti + i), sy(v)] as [number, number]);
  const area = `${line(actualPts)} L${sx(ti).toFixed(1)} ${sy(0)} L${sx(0)} ${sy(0)} Z`;
  const valueAt = (i: number) => (i <= ti ? BURNDOWN.actual[i] : BURNDOWN.projected[i - ti]);
  const today = actualPts[ti];

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full overflow-visible" role="img" aria-label="Burndown chart: 20 story points remaining, 11 ahead of the ideal line">
        <defs>
          <linearGradient id="bd-fill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#8A68EE" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#8A68EE" stopOpacity="0" />
          </linearGradient>
        </defs>

        {/* grid */}
        {[0, 20, 40, 60].map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={sy(v)} y2={sy(v)} stroke="#23212B" strokeOpacity={v === 0 ? 0.14 : 0.06} />
            <text x={PAD.l - 7} y={sy(v) + 3.5} textAnchor="end" className="fill-ink-3 text-[9.5px] font-semibold tabular">
              {v}
            </text>
          </g>
        ))}
        {BURNDOWN.days.map((d, i) => (
          <text key={d} x={sx(i)} y={H - 6} textAnchor="middle" className={`text-[9.5px] font-semibold tabular ${i === ti ? "fill-ink" : "fill-ink-3"}`}>
            {d}
          </text>
        ))}

        {/* ideal */}
        <motion.path
          d={line([
            [sx(0), sy(BURNDOWN.total)],
            [sx(n - 1), sy(0)],
          ])}
          fill="none"
          stroke="#948EA0"
          strokeWidth="1.6"
          strokeDasharray="4 5"
          initial={reduce ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.6, delay }}
        />

        {/* area + actual */}
        <motion.path d={area} fill="url(#bd-fill)" initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8, delay: delay + 0.7 }} />
        <motion.path
          d={line(actualPts)}
          fill="none"
          stroke="#8A68EE"
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={reduce ? false : { pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={{ duration: 1.1, delay: delay + 0.15, ease: EASE }}
        />
        <motion.path
          d={line(projPts)}
          fill="none"
          stroke="#8A68EE"
          strokeOpacity="0.55"
          strokeWidth="2"
          strokeLinecap="round"
          strokeDasharray="1 5"
          initial={reduce ? false : { opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.5, delay: delay + 1.2 }}
        />

        {/* points */}
        {actualPts.map(([x, y], i) => (
          <motion.circle
            key={i}
            cx={x}
            cy={y}
            r={i === ti ? 0 : 3}
            fill="#fff"
            stroke="#8A68EE"
            strokeWidth="2"
            initial={reduce ? false : { scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ ...JELLY, delay: delay + 0.2 + i * 0.16 }}
          />
        ))}

        {/* today */}
        <line x1={today[0]} x2={today[0]} y1={PAD.t - 4} y2={sy(0)} stroke="#23212B" strokeOpacity="0.25" strokeDasharray="2 3" />
        <circle cx={today[0]} cy={today[1]} r="5" fill="#8A68EE" className="svg-center animate-ping-soft" style={{ animationDelay: `${delay + 1.3}s`, opacity: 0 }} />
        <motion.circle
          cx={today[0]}
          cy={today[1]}
          r="5.5"
          fill="#8A68EE"
          stroke="#fff"
          strokeWidth="2.5"
          initial={reduce ? false : { scale: 0 }}
          animate={{ scale: 1 }}
          transition={{ ...JELLY, delay: delay + 1.1 }}
        />

        {/* hover */}
        {hover !== null ? (
          <g pointerEvents="none">
            <line x1={sx(hover)} x2={sx(hover)} y1={PAD.t} y2={sy(0)} stroke="#23212B" strokeOpacity="0.35" />
            <circle cx={sx(hover)} cy={sy(valueAt(hover))} r="4" fill="#23212B" stroke="#fff" strokeWidth="2" />
          </g>
        ) : null}
        {BURNDOWN.days.map((d, i) => (
          <rect
            key={`h${d}`}
            x={sx(i) - (W - PAD.l - PAD.r) / (n - 1) / 2}
            y={0}
            width={(W - PAD.l - PAD.r) / (n - 1)}
            height={H}
            fill="transparent"
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
          />
        ))}
      </svg>

      {/* today callout / hover tooltip */}
      <motion.div
        className="pointer-events-none absolute whitespace-nowrap rounded-xl bg-ink px-2 py-1 text-[11px] font-semibold text-white shadow-lg"
        style={{
          left: `${((hover ?? ti) === ti ? today[0] : sx(hover ?? ti)) / W * 100}%`,
          top: `${(sy(valueAt(hover ?? ti)) / H) * 100}%`,
          translateX: hover !== null && hover > 6 ? "calc(-100% - 12px)" : "12px",
          translateY: "-125%",
        }}
        initial={reduce ? false : { opacity: 0, scale: 0.6 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ ...JELLY, delay: hover === null ? delay + 1.3 : 0 }}
      >
        <span className="tabular">{valueAt(hover ?? ti)} pts</span>
        <span className="text-white/60"> {hover === null || hover === ti ? "left today" : hover > ti ? "projected" : `· ideal ${Math.round(ideal(hover))}`}</span>
      </motion.div>
    </div>
  );
}
