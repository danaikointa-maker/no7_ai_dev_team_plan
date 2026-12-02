"use client";

import { motion, useReducedMotion } from "framer-motion";
import { EASE, JELLY } from "@/components/motion";

/** Chunky progress ring (rounded caps) that draws itself on mount / value change. */
export function ProgressRing({ value, size = 46, stroke = 6, color, track = "rgba(35,33,43,.08)", delay = 0 }: { value: number; size?: number; stroke?: number; color: string; track?: string; delay?: number }) {
  const reduce = useReducedMotion();
  const r = (size - stroke) / 2;
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden="true">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={track} strokeWidth={stroke} />
      <motion.circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke={color}
        strokeWidth={stroke}
        strokeLinecap="round"
        initial={reduce ? false : { pathLength: 0 }}
        animate={{ pathLength: value / 100, stroke: color }}
        transition={{ pathLength: { duration: 1.3, delay, ease: EASE }, stroke: { duration: 0.4 } }}
      />
    </svg>
  );
}

/** Tiny sparkline with a draw-on stroke and an end dot that pops. */
export function Sparkline({ data, width = 64, height = 26, color = "#23212B", delay = 0 }: { data: number[]; width?: number; height?: number; color?: string; delay?: number }) {
  const reduce = useReducedMotion();
  const min = Math.min(...data);
  const max = Math.max(...data);
  const pts = data.map((v, i) => [(i / (data.length - 1)) * (width - 6) + 3, height - 4 - ((v - min) / (max - min || 1)) * (height - 8)] as const);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");
  const last = pts[pts.length - 1];
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <motion.path
        d={d}
        fill="none"
        stroke={color}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={reduce ? false : { pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 1, delay, ease: EASE }}
      />
      <motion.circle
        cx={last[0]}
        cy={last[1]}
        r="3.2"
        fill={color}
        stroke="#fff"
        strokeWidth="1.5"
        initial={reduce ? false : { scale: 0 }}
        animate={{ scale: 1 }}
        transition={{ ...JELLY, delay: delay + 0.9 }}
      />
    </svg>
  );
}
