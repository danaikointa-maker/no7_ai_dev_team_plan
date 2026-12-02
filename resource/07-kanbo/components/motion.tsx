"use client";

import { animate, motion, useReducedMotion, type HTMLMotionProps, type Transition } from "framer-motion";
import { useEffect, useRef, useState, type ElementType } from "react";

/* ──────────────────────────────────────────────────────────────
   Kanbo motion language — playful springs.
   BOUNCY  : hops, pops, badges (visible overshoot)
   JELLY   : wobbly settle for larger surfaces
   SOFT    : layout shifts, panels (gentle, no visible overshoot)
   ────────────────────────────────────────────────────────────── */
export const EASE = [0.22, 1, 0.36, 1] as const;
export const BOUNCY: Transition = { type: "spring", stiffness: 520, damping: 18, mass: 0.8 };
export const JELLY: Transition = { type: "spring", stiffness: 300, damping: 14, mass: 0.9 };
export const SOFT: Transition = { type: "spring", stiffness: 320, damping: 32 };

/** Hover wobble used on cards and chips (keyframes play once per hover). */
export const WOBBLE = {
  rotate: [0, -1.6, 1.3, -0.7, 0],
  y: -3,
  transition: { rotate: { duration: 0.55, ease: "easeInOut" as const }, y: BOUNCY },
};

/* ──────────────────────────────────────────────────────────────
   Pop — springs in from a squashed, slightly dropped state
   ────────────────────────────────────────────────────────────── */
type PopProps = HTMLMotionProps<"div"> & { delay?: number; y?: number; from?: number };

export function Pop({ delay = 0, y = 18, from = 0.92, children, ...rest }: PopProps) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, y, scaleX: from, scaleY: from * 0.96 }}
      animate={{ opacity: 1, y: 0, scaleX: 1, scaleY: 1 }}
      transition={{ ...JELLY, delay, opacity: { duration: 0.25, delay } }}
      {...rest}
    >
      {children}
    </motion.div>
  );
}

/* ──────────────────────────────────────────────────────────────
   BounceText — each letter hops into place
   ────────────────────────────────────────────────────────────── */
type BounceTextProps = { text: string; as?: ElementType; className?: string; delay?: number; stagger?: number };

export function BounceText({ text, as: Tag = "h1", className, delay = 0, stagger = 0.028 }: BounceTextProps) {
  const reduce = useReducedMotion();
  const words = text.split(" ");
  let index = 0;
  return (
    <Tag className={className} aria-label={text}>
      {words.map((word, wi) => (
        <span key={`${word}-${wi}`} aria-hidden="true" className="inline-block whitespace-nowrap">
          {word.split("").map((ch) => {
            const i = index++;
            return (
              <motion.span
                key={i}
                className="inline-block origin-bottom"
                initial={reduce ? false : { y: "0.7em", opacity: 0, scaleY: 0.6, scaleX: 1.2 }}
                animate={{ y: 0, opacity: 1, scaleY: 1, scaleX: 1 }}
                transition={{ ...BOUNCY, delay: delay + i * stagger, opacity: { duration: 0.15, delay: delay + i * stagger } }}
              >
                {ch}
              </motion.span>
            );
          })}
          {wi < words.length - 1 ? <span className="inline-block">&nbsp;</span> : null}
        </span>
      ))}
    </Tag>
  );
}

/* ──────────────────────────────────────────────────────────────
   CountUp — animated counter (restarts from the current value)
   ────────────────────────────────────────────────────────────── */
type CountUpProps = { value: number; delay?: number; duration?: number; format?: (v: number) => string; className?: string };

export const fmt = {
  int: (v: number) => Math.round(v).toLocaleString("en-US"),
  pct: (v: number) => `${Math.round(v)}%`,
  hours: (v: number) => `${Math.round(v)}h`,
};

export function CountUp({ value, delay = 0, duration = 1.4, format = fmt.int, className }: CountUpProps) {
  const reduce = useReducedMotion();
  const current = useRef(0);
  const [display, setDisplay] = useState(reduce ? value : 0);

  useEffect(() => {
    if (reduce) {
      current.current = value;
      setDisplay(value);
      return;
    }
    const controls = animate(current.current, value, {
      duration,
      delay: current.current === 0 ? delay : 0,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => {
        current.current = v;
        setDisplay(v);
      },
    });
    return () => controls.stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, reduce]);

  return <span className={`tabular ${className ?? ""}`}>{format(display)}</span>;
}

/* ──────────────────────────────────────────────────────────────
   Burst — a ring of pastel confetti dots (landing / success)
   ────────────────────────────────────────────────────────────── */
const BURST_COLORS = ["#F08B5E", "#4F8FEA", "#2F9A63", "#8A68EE", "#D9A62B", "#E0466E", "#F08B5E", "#8A68EE"];

export function Burst({ delay = 0, count = 10, radius = 54, className = "" }: { delay?: number; count?: number; radius?: number; className?: string }) {
  const reduce = useReducedMotion();
  if (reduce) return null;
  return (
    <span aria-hidden="true" className={`pointer-events-none absolute ${className}`}>
      {Array.from({ length: count }).map((_, i) => {
        const a = (i / count) * Math.PI * 2 - Math.PI / 2;
        const r = radius * (i % 2 ? 0.75 : 1);
        return (
          <motion.span
            key={i}
            className={`absolute left-0 top-0 block ${i % 3 === 0 ? "h-2 w-2 rounded-[3px]" : "h-1.5 w-1.5 rounded-full"}`}
            style={{ background: BURST_COLORS[i % BURST_COLORS.length] }}
            initial={{ x: 0, y: 0, scale: 0, opacity: 1, rotate: 0 }}
            animate={{ x: Math.cos(a) * r, y: Math.sin(a) * r, scale: [0, 1.3, 0.6], opacity: [1, 1, 0], rotate: 180 }}
            transition={{ duration: 0.75, delay, ease: [0.2, 0.8, 0.3, 1] }}
          />
        );
      })}
    </span>
  );
}
