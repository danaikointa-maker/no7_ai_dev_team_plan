"use client";

import { animate, motion, useMotionValue, useReducedMotion, useTransform, type Transition } from "framer-motion";
import { useCallback, useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import { BOUNCY } from "@/components/motion";

type Tab<T extends string> = { id: T; icon?: ReactNode; badge?: number };
type Props<T extends string> = { tabs: Tab<T>[]; value: T; onChange: (v: T) => void; introDelay?: number };

const LEAD: Transition = { type: "spring", stiffness: 640, damping: 34 }; // leading edge: snappy
const TRAIL: Transition = { type: "spring", stiffness: 170, damping: 19 }; // trailing edge: lazy → stretch

/**
 * View tabs with a stretchy "blob" underline.
 * The two edges of the blob travel on different springs, so it stretches toward the new tab,
 * thins out while stretched (volume is preserved) and squashes back into a chunky pill.
 */
export function BlobTabs<T extends string>({ tabs, value, onChange, introDelay = 0.5 }: Props<T>) {
  const reduce = useReducedMotion();
  const wrapRef = useRef<HTMLDivElement>(null);
  const btnRefs = useRef<Partial<Record<T, HTMLButtonElement | null>>>({});
  const left = useMotionValue(0);
  const right = useMotionValue(0);
  const target = useRef({ l: 0, r: 0 });
  const mounted = useRef(false);
  const introDone = useRef(false);
  const mountTime = useRef(0);

  const width = useTransform(() => Math.max(0, right.get() - left.get()));
  const height = useTransform(() => {
    const base = Math.max(1, target.current.r - target.current.l);
    const ratio = Math.max(0.2, (right.get() - left.get()) / base);
    return Math.min(9, Math.max(3, 6.5 / Math.pow(ratio, 0.85)));
  });

  const measure = useCallback(() => {
    const el = btnRefs.current[value];
    const wrap = wrapRef.current;
    if (!el || !wrap) return null;
    const pad = 12;
    return { l: el.offsetLeft + pad, r: el.offsetLeft + el.offsetWidth - pad };
  }, [value]);

  const runIntro = useCallback(
    (m: { l: number; r: number }) => {
      const mid = (m.l + m.r) / 2;
      left.set(mid);
      right.set(mid);
      const elapsed = (performance.now() - mountTime.current) / 1000;
      const delay = Math.max(0, introDelay - elapsed);
      animate(left, m.l, { ...BOUNCY, delay });
      animate(right, m.r, { ...BOUNCY, delay, onComplete: () => (introDone.current = true) } as Transition);
    },
    [introDelay, left, right],
  );

  useLayoutEffect(() => {
    const m = measure();
    if (!m) return;
    const prev = target.current;
    target.current = m;
    if (!mounted.current) {
      mounted.current = true;
      mountTime.current = performance.now();
      if (reduce) {
        left.set(m.l);
        right.set(m.r);
        introDone.current = true;
      } else runIntro(m);
      return;
    }
    if (reduce) {
      left.set(m.l);
      right.set(m.r);
      return;
    }
    introDone.current = true;
    const goingRight = m.l > prev.l;
    animate(left, m.l, goingRight ? TRAIL : LEAD);
    animate(right, m.r, goingRight ? LEAD : TRAIL);
  }, [value, measure, reduce, left, right, runIntro]);

  // keep the blob glued to its tab when fonts load or the window resizes
  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap || typeof ResizeObserver === "undefined") return;
    let first = true;
    const ro = new ResizeObserver(() => {
      if (first) {
        first = false;
        return;
      }
      const m = measure();
      if (!m) return;
      target.current = m;
      if (!introDone.current && !reduce) runIntro(m);
      else {
        left.set(m.l);
        right.set(m.r);
      }
    });
    ro.observe(wrap);
    Object.values(btnRefs.current).forEach((b) => b && ro.observe(b as Element));
    return () => ro.disconnect();
  }, [measure, reduce, left, right, runIntro]);

  return (
    <div ref={wrapRef} role="tablist" aria-label="Project views" className="relative flex items-center gap-1">
      {tabs.map((t) => {
        const active = t.id === value;
        return (
          <motion.button
            key={t.id}
            ref={(el) => {
              btnRefs.current[t.id] = el;
            }}
            type="button"
            role="tab"
            aria-selected={active}
            aria-label={t.id}
            onClick={() => onChange(t.id)}
            whileTap={{ scale: 0.94 }}
            className={`group relative flex h-11 items-center gap-2 rounded-2xl px-3.5 text-[14.5px] font-semibold transition-colors ${
              active ? "text-ink" : "text-ink-3 hover:text-ink-2"
            }`}
          >
            <span className="absolute inset-x-1 inset-y-1.5 -z-0 rounded-xl bg-ink/[0.045] opacity-0 transition-opacity group-hover:opacity-100" />
            <motion.span
              className="relative flex items-center gap-2"
              animate={active && !reduce ? { y: [0, -4, 0], scaleY: [1, 1.06, 1] } : { y: 0 }}
              transition={{ duration: 0.45, ease: "easeOut" }}
            >
              <span className={`hidden transition-colors sm:inline ${active ? "text-ink" : "text-ink-3"}`}>{t.icon}</span>
              {t.id}
              {t.badge ? (
                <motion.span
                  key={t.badge}
                  initial={reduce ? false : { scale: 0.4 }}
                  animate={{ scale: 1 }}
                  transition={BOUNCY}
                  className="grid h-[18px] min-w-[18px] place-items-center rounded-full bg-peach-deep px-1 font-display text-[10.5px] font-bold text-white tabular"
                >
                  {t.badge}
                </motion.span>
              ) : null}
            </motion.span>
          </motion.button>
        );
      })}
      <motion.span
        aria-hidden="true"
        className="pointer-events-none absolute bottom-0 rounded-full bg-ink"
        style={{ left, width, height, translateY: "50%" }}
      />
    </div>
  );
}
