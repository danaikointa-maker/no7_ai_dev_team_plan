"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { Check, CornerDownLeft, RotateCcw, Sparkles, Wand2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { BOUNCY, CountUp, EASE, JELLY } from "@/components/motion";
import { AvatarStack } from "@/components/ui/Avatar";
import { CopilotOrb, type OrbMode } from "@/components/hero/CopilotOrb";
import { PLAN } from "@/lib/data";

type Props = {
  /** play the scripted run (false → render the finished plan) */
  run: boolean;
  onStep: (i: number) => void;
  onDone: () => void;
  onReplay: () => void;
};

// script timing (seconds from mount)
const T_TYPE = 0.6;
const CHAR = 0.024;

/**
 * Copilot hero band — the assistant "types" a request, thinks (the orb swirls and a light sweeps the band),
 * streams its steps while the board reorganises itself, fills the capacity gauge and writes a summary.
 */
export function Copilot({ run, onStep, onDone, onReplay }: Props) {
  const reduce = useReducedMotion();
  const live = run && !reduce;
  const [typed, setTyped] = useState(live ? 0 : PLAN.prompt.length);
  const [sent, setSent] = useState(!live);
  const [steps, setSteps] = useState(live ? 0 : PLAN.steps.length);
  const [mode, setMode] = useState<OrbMode>(live ? "idle" : "done");
  const [words, setWords] = useState(live ? 0 : PLAN.summary.split(" ").length);
  const [gauge, setGauge] = useState(!live);
  const timers = useRef<number[]>([]);
  const cbs = useRef({ onStep, onDone });
  cbs.current = { onStep, onDone };
  // the script is decided once, at mount (the parent flips `run` off when the plan lands)
  const runAtMount = useRef(run);

  useEffect(() => {
    if (!runAtMount.current) return;
    if (reduce) {
      PLAN.steps.forEach((_, i) => cbs.current.onStep(i));
      cbs.current.onDone();
      return;
    }
    const at = (s: number, fn: () => void) => timers.current.push(window.setTimeout(fn, s * 1000));
    const typeEnd = T_TYPE + PLAN.prompt.length * CHAR;
    for (let i = 1; i <= PLAN.prompt.length; i++) at(T_TYPE + i * CHAR, () => setTyped(i));
    at(typeEnd + 0.1, () => {
      setSent(true);
      setMode("thinking");
    });
    const stepAt = [typeEnd + 0.25, typeEnd + 0.5, typeEnd + 0.75, typeEnd + 1.0];
    stepAt.forEach((s, i) =>
      at(s, () => {
        setSteps(i + 1);
        cbs.current.onStep(i);
        if (i === 3) setGauge(true);
      }),
    );
    const doneAt = typeEnd + 1.35;
    at(doneAt, () => {
      setMode("done");
      cbs.current.onDone();
    });
    const n = PLAN.summary.split(" ").length;
    for (let w = 1; w <= n; w++) at(doneAt + 0.05 + w * 0.032, () => setWords(w));
    const list = timers.current;
    return () => {
      list.forEach((t) => window.clearTimeout(t));
      timers.current = [];
    };
  }, [reduce]);

  const thinking = mode === "thinking";
  const ready = mode === "done";
  const summaryWords = PLAN.summary.split(" ");

  return (
    <motion.section
      aria-label="Kanbo AI copilot"
      initial={reduce ? false : { opacity: 0, y: 26, scaleY: 0.82 }}
      animate={{ opacity: 1, y: 0, scaleY: 1 }}
      transition={{ ...JELLY, delay: 0.32, opacity: { duration: 0.3, delay: 0.32 } }}
      style={{ originY: 0 }}
      className="clay-panel relative overflow-hidden rounded-[30px] border border-white/90"
    >
      {/* mesh gradient + grain */}
      <div aria-hidden="true" className="mesh-copilot absolute inset-0" />
      <div aria-hidden="true" className="grain absolute inset-0 opacity-[0.35]" />
      {/* light sweep while thinking */}
      <AnimatePresence>
        {thinking ? (
          <motion.div
            key="sweep"
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 w-[40%] bg-gradient-to-r from-transparent via-white/70 to-transparent"
            initial={{ left: "-45%" }}
            animate={{ left: "110%" }}
            exit={{ opacity: 0 }}
            transition={{ duration: 1.1, ease: EASE, repeat: Infinity, repeatDelay: 0.15 }}
            style={{ skewX: -18 }}
          />
        ) : null}
      </AnimatePresence>

      <div className="relative flex flex-col items-stretch gap-3 p-3 md:flex-row md:gap-4">
        {/* orb */}
        <div className="relative mx-auto -my-2 grid h-[196px] w-[196px] shrink-0 place-items-center md:mx-0 md:-ml-1">
          <CopilotOrb size={196} mode={mode} />
          <motion.span
            initial={reduce ? false : { opacity: 0, scale: 0.6 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ ...BOUNCY, delay: 1.1 }}
            className="absolute bottom-2 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-white/85 px-2 py-0.5 text-[10.5px] font-bold uppercase tracking-[0.12em] text-lilac-ink shadow-[0_4px_10px_-6px_rgba(90,60,194,.6)]"
          >
            Kanbo AI
          </motion.span>
        </div>

        {/* conversation */}
        <div className="min-w-0 flex-1 md:py-2">
          <div className="flex items-center gap-2">
            <span className="font-display text-[17px] font-bold tracking-[-0.01em]">Copilot</span>
            <StatusPill thinking={thinking} ready={ready} sent={sent} />
            {ready ? (
              <motion.button
                type="button"
                onClick={onReplay}
                initial={reduce ? false : { opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                whileTap={{ scale: 0.92, rotate: -40 }}
                transition={BOUNCY}
                className="ml-auto flex h-7 items-center gap-1.5 rounded-full bg-white/70 px-2.5 text-[11.5px] font-semibold text-ink-2 hover:bg-white hover:text-ink"
              >
                <RotateCcw size={12} strokeWidth={2.6} />
                Run again
              </motion.button>
            ) : null}
          </div>

          {/* command bar */}
          <div className="mt-2.5 flex h-12 items-center gap-2.5 rounded-[18px] border border-white bg-white/85 pl-3.5 pr-1.5 shadow-[inset_0_-2px_0_rgba(35,33,43,.04),0_10px_24px_-16px_rgba(90,60,194,.55)]">
            <Sparkles size={16} className="shrink-0 text-lilac-deep" />
            <span className="min-w-0 flex-1 truncate text-[14.5px] font-medium text-ink">
              {PLAN.prompt.slice(0, typed)}
              {!sent ? <span className="ml-px inline-block h-[17px] w-[2px] translate-y-[3px] animate-[blink-caret_1s_steps(1)_infinite] bg-lilac-deep" /> : null}
              {typed === 0 ? <span className="text-ink-3">Ask Kanbo AI to plan, triage or summarise…</span> : null}
            </span>
            <motion.span
              animate={sent && !ready ? { scaleX: [1, 1.15, 0.95, 1], scaleY: [1, 0.82, 1.05, 1] } : {}}
              transition={{ duration: 0.4 }}
              className={`grid h-9 w-9 shrink-0 place-items-center rounded-[13px] transition-colors ${sent ? "bg-ink text-white" : "bg-ink/10 text-ink-3"}`}
            >
              {ready ? <Check size={16} strokeWidth={3} /> : <CornerDownLeft size={16} strokeWidth={2.4} />}
            </motion.span>
          </div>

          {/* streamed steps */}
          <ul className="mt-3 flex min-h-[28px] flex-wrap gap-1.5">
            {PLAN.steps.map((s, i) =>
              i < steps ? (
                <motion.li
                  key={s}
                  initial={reduce ? false : { opacity: 0, y: 10, scale: 0.7 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  transition={BOUNCY}
                  className="flex h-7 items-center gap-1.5 rounded-full bg-white/80 pl-1 pr-2.5 text-[12px] font-semibold text-ink-2 shadow-[0_3px_8px_-5px_rgba(35,33,43,.3)]"
                >
                  <motion.span
                    initial={reduce ? false : { scale: 0, rotate: -90 }}
                    animate={{ scale: 1, rotate: 0 }}
                    transition={{ ...BOUNCY, delay: 0.08 }}
                    className="grid h-5 w-5 place-items-center rounded-full bg-mint-deep text-white"
                  >
                    <Check size={11} strokeWidth={3.4} />
                  </motion.span>
                  {s}
                </motion.li>
              ) : null,
            )}
            {thinking && steps < PLAN.steps.length ? (
              <li className="flex h-7 items-center gap-1 rounded-full border border-dashed border-ink/15 px-2.5 text-[12px] font-medium text-ink-3">
                <span className="h-1.5 w-1.5 animate-typing rounded-full bg-lilac-deep" />
                <span className="h-1.5 w-1.5 animate-typing rounded-full bg-lilac-deep [animation-delay:.15s]" />
                <span className="h-1.5 w-1.5 animate-typing rounded-full bg-lilac-deep [animation-delay:.3s]" />
              </li>
            ) : null}
          </ul>

          {/* streamed summary */}
          <p className="mt-2.5 min-h-[40px] max-w-[640px] text-[13px] leading-[1.5] text-ink-2">
            {words > 0 ? (
              <>
                <Wand2 size={13} className="mr-1.5 inline -translate-y-px text-peach-deep" />
                {summaryWords.slice(0, words).join(" ")}
                {words < summaryWords.length ? <span className="ml-0.5 inline-block h-[13px] w-[6px] translate-y-[2px] rounded-sm bg-lilac-deep/70" /> : null}
              </>
            ) : null}
          </p>
        </div>

        {/* bold capacity block */}
        <Gauge filled={gauge} />
      </div>
    </motion.section>
  );
}

function StatusPill({ thinking, ready, sent }: { thinking: boolean; ready: boolean; sent: boolean }) {
  const label = ready ? "Plan ready" : thinking ? "Planning sprint 15…" : sent ? "Sent" : "Listening";
  const cls = ready ? "bg-mint text-mint-ink" : thinking ? "bg-lilac text-lilac-ink" : "bg-white/70 text-ink-2";
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.span
        key={label}
        initial={{ opacity: 0, y: 6, scale: 0.85 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        exit={{ opacity: 0, y: -6, scale: 0.85, transition: { duration: 0.12 } }}
        transition={BOUNCY}
        className={`inline-flex h-6 items-center gap-1.5 rounded-full px-2 text-[11.5px] font-semibold ${cls}`}
      >
        <span className={`h-1.5 w-1.5 rounded-full ${ready ? "bg-mint-deep" : thinking ? "animate-ping-soft bg-lilac-deep" : "bg-ink-3"}`} />
        {label}
      </motion.span>
    </AnimatePresence>
  );
}

/** Saturated "bold metric" card: a chunky semicircle gauge that fills when the plan lands. */
function Gauge({ filled }: { filled: boolean }) {
  const reduce = useReducedMotion();
  const pct = (PLAN.points / PLAN.capacity) * 100;
  const r = 78;
  const arc = `M ${100 - r} 96 A ${r} ${r} 0 0 1 ${100 + r} 96`;
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, x: 30, rotate: 3 }}
      animate={{ opacity: 1, x: 0, rotate: 0 }}
      transition={{ ...JELLY, delay: 0.55 }}
      className="relative w-full shrink-0 overflow-hidden rounded-[24px] bg-gradient-to-br from-[#9B7CF6] via-[#8A68EE] to-[#6C4FDB] p-4 text-white shadow-[inset_0_1px_0_rgba(255,255,255,.35),inset_0_-4px_0_rgba(40,20,110,.25),0_18px_34px_-18px_rgba(90,60,194,.9)] md:w-[248px]"
    >
      <span aria-hidden="true" className="pointer-events-none absolute -right-10 -top-12 h-36 w-36 rounded-full bg-white/15" />
      <span aria-hidden="true" className="pointer-events-none absolute -bottom-16 -left-8 h-32 w-32 rounded-full bg-peach/25" />
      <div className="relative flex items-center justify-between">
        <span className="text-[12px] font-semibold text-white/80">Sprint 15 capacity</span>
        <AvatarStack ids={["mia", "leo", "jonas", "sam"]} size={20} max={4} extra={2} ring="ring-[#8A68EE]" />
      </div>
      <div className="relative mx-auto mt-1 h-[100px] w-[200px]">
        <svg viewBox="0 0 200 104" className="absolute inset-0 h-full w-full overflow-visible" aria-hidden="true">
          <defs>
            <linearGradient id="gauge-g" x1="0" x2="1">
              <stop offset="0%" stopColor="#FFF1B8" />
              <stop offset="60%" stopColor="#FFD6C2" />
              <stop offset="100%" stopColor="#FFFFFF" />
            </linearGradient>
          </defs>
          <path d={arc} fill="none" stroke="rgba(255,255,255,.2)" strokeWidth="16" strokeLinecap="round" />
          {Array.from({ length: 11 }).map((_, i) => {
            const a = Math.PI - (i / 10) * Math.PI;
            return <line key={i} x1={100 + Math.cos(a) * 60} y1={96 - Math.sin(a) * 60} x2={100 + Math.cos(a) * 64} y2={96 - Math.sin(a) * 64} stroke="rgba(255,255,255,.45)" strokeWidth="2" strokeLinecap="round" />;
          })}
          <motion.path
            d={arc}
            fill="none"
            stroke="url(#gauge-g)"
            strokeWidth="16"
            strokeLinecap="round"
            initial={reduce ? false : { pathLength: 0 }}
            animate={{ pathLength: filled ? pct / 100 : 0.04 }}
            transition={{ type: "spring", stiffness: 70, damping: 14 }}
          />
        </svg>
        <div className="absolute inset-x-0 bottom-0 text-center leading-none">
          <span className="font-display text-[38px] font-bold tracking-[-0.03em] tabular">
            <CountUp value={filled ? pct : 0} duration={1.1} format={(v) => `${Math.round(v)}`} />
          </span>
          <span className="font-display text-[18px] font-bold text-white/80">%</span>
        </div>
      </div>
      <div className="relative mt-2 flex items-center justify-between">
        <span className="text-[12px] font-semibold text-white/85 tabular">
          <CountUp value={filled ? PLAN.points : 0} duration={1.1} />
          <span className="text-white/60"> / {PLAN.capacity} pts</span>
        </span>
        <motion.button
          type="button"
          whileHover={{ y: -1.5 }}
          whileTap={{ scaleX: 1.08, scaleY: 0.88 }}
          transition={BOUNCY}
          className="h-8 rounded-[12px] bg-white px-3 text-[12px] font-bold text-lilac-ink shadow-[inset_0_-2px_0_rgba(90,60,194,.18),0_6px_12px_-6px_rgba(40,20,110,.6)]"
        >
          Apply plan
        </motion.button>
      </div>
    </motion.div>
  );
}
