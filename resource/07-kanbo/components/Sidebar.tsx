"use client";

import { motion, useReducedMotion } from "framer-motion";
import { Activity, ChevronsUpDown, Plus, Search, Settings2, SquareCheckBig, Star } from "lucide-react";
import { BOUNCY, CountUp, JELLY, SOFT } from "@/components/motion";
import { Avatar } from "@/components/ui/Avatar";
import { LogoMark, Mascot, PingDot } from "@/components/ui/Brand";
import { ME, PEOPLE, PROJECTS, TONE } from "@/lib/data";

type Props = { project: string; onProject: (id: string) => void };

export function Sidebar({ project, onProject }: Props) {
  const reduce = useReducedMotion();
  const me = PEOPLE[ME];
  const hop = (i: number) =>
    reduce
      ? {}
      : {
          initial: { opacity: 0, y: 16, scaleY: 0.85 },
          animate: { opacity: 1, y: 0, scaleY: 1 },
          transition: { ...BOUNCY, delay: 0.18 + i * 0.06, opacity: { duration: 0.2, delay: 0.18 + i * 0.06 } },
        };

  return (
    <motion.aside
      initial={reduce ? false : { opacity: 0, x: -28 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ ...SOFT, delay: 0.02 }}
      className="relative hidden w-[248px] shrink-0 flex-col px-4 pb-4 pt-5 lg:flex"
    >
      {/* brand */}
      <div className="flex items-center gap-2.5 px-1.5">
        <LogoMark size={36} />
        <div className="min-w-0 flex-1 leading-tight">
          <div className="font-display text-[21px] font-bold tracking-[-0.02em]">Kanbo</div>
          <div className="text-[11.5px] font-medium text-ink-3">Pebble Labs · Team</div>
        </div>
        <button type="button" aria-label="Switch workspace" className="grid h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-white/70 hover:text-ink">
          <ChevronsUpDown size={16} />
        </button>
      </div>

      {/* search */}
      <motion.label {...hop(0)} className="mt-5 flex h-10 items-center gap-2 rounded-2xl border border-white/70 bg-white/60 px-3 text-[13px] text-ink-3 shadow-[0_1px_0_rgba(35,33,43,.03)] focus-within:bg-white">
        <Search size={15} />
        <input aria-label="Search tasks" placeholder="Search tasks…" className="min-w-0 flex-1 bg-transparent text-ink outline-none placeholder:text-ink-3" />
        <kbd className="rounded-md bg-ink/[0.06] px-1.5 py-0.5 font-sans text-[10.5px] font-semibold text-ink-3">⌘K</kbd>
      </motion.label>

      {/* quick links */}
      <nav aria-label="Shortcuts" className="mt-3 flex flex-col gap-0.5">
        {[
          { icon: <SquareCheckBig size={16} />, label: "My tasks", count: 7 },
          { icon: <Activity size={16} />, label: "Activity", live: true },
          { icon: <Star size={16} />, label: "Starred", count: 3 },
        ].map((l, i) => (
          <motion.button
            key={l.label}
            type="button"
            {...hop(i + 1)}
            className="flex h-9 items-center gap-2.5 rounded-xl px-2.5 text-[13.5px] font-medium text-ink-2 hover:bg-white/60 hover:text-ink"
          >
            <span className="text-ink-3">{l.icon}</span>
            {l.label}
            {l.live ? (
              <PingDot className="ml-auto" ring="ring-transparent" />
            ) : (
              <span className="ml-auto rounded-full bg-white/80 px-1.5 text-[11px] font-semibold text-ink-3 tabular">{l.count}</span>
            )}
          </motion.button>
        ))}
      </nav>

      {/* projects */}
      <div className="mt-5 flex items-center justify-between px-2.5">
        <span className="text-[11px] font-bold uppercase tracking-[0.12em] text-ink-3">Projects</span>
        <motion.button
          type="button"
          aria-label="New project"
          whileHover={{ rotate: 90 }}
          whileTap={{ scale: 0.85 }}
          transition={BOUNCY}
          className="grid h-6 w-6 place-items-center rounded-lg bg-white/70 text-ink-2 hover:bg-white"
        >
          <Plus size={14} strokeWidth={2.5} />
        </motion.button>
      </div>
      <ul className="mt-2 flex flex-col gap-1">
        {PROJECTS.map((p, i) => {
          const active = p.id === project;
          const t = TONE[p.tone];
          return (
            <motion.li key={p.id} {...hop(i + 4)}>
              <button
                type="button"
                onClick={() => onProject(p.id)}
                aria-current={active ? "true" : undefined}
                className="group relative block w-full rounded-[18px] px-3 py-2.5 text-left"
              >
                {active ? (
                  <motion.span
                    layoutId="project-active"
                    transition={reduce ? { duration: 0 } : JELLY}
                    className="clay absolute inset-0 rounded-[18px] bg-white"
                  />
                ) : (
                  <span className="absolute inset-0 rounded-[18px] bg-white/0 transition-colors group-hover:bg-white/50" />
                )}
                <span className="relative flex items-center gap-2.5">
                  <motion.span
                    className="relative grid h-[22px] w-[22px] place-items-center rounded-[8px]"
                    style={{ background: t.hex }}
                    whileHover={{ rotate: [0, -14, 10, 0], scale: 1.12 }}
                    transition={{ duration: 0.5 }}
                  >
                    <span className="h-2 w-2 rounded-full" style={{ background: t.deep }} />
                  </motion.span>
                  <span className={`min-w-0 flex-1 truncate text-[13.5px] ${active ? "font-semibold text-ink" : "font-medium text-ink-2"}`}>{p.name}</span>
                  <span className="font-display text-[12px] font-semibold text-ink-3 tabular">
                    <CountUp value={p.progress} delay={0.5 + i * 0.06} duration={1.2} format={(v) => `${Math.round(v)}%`} />
                  </span>
                </span>
                <span className="relative mt-2 flex items-center gap-2 pl-[32px]">
                  <span className="h-[5px] flex-1 overflow-hidden rounded-full bg-ink/[0.07]">
                    <motion.span
                      className="block h-full rounded-full"
                      style={{ background: t.deep, originX: 0 }}
                      initial={reduce ? false : { width: 0 }}
                      animate={{ width: `${p.progress}%` }}
                      transition={{ ...JELLY, delay: 0.55 + i * 0.07 }}
                    />
                  </span>
                  <span className="w-[42px] text-right text-[10.5px] font-medium text-ink-3 tabular">{p.open} open</span>
                </span>
              </button>
            </motion.li>
          );
        })}
      </ul>

      {/* mascot card */}
      <motion.div
        initial={reduce ? false : { opacity: 0, y: 30, scale: 0.9 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ ...JELLY, delay: 0.75 }}
        className="clay-panel relative mt-auto overflow-hidden rounded-[24px] border border-white/90 bg-gradient-to-br from-butter via-[#FFE9D9] to-lilac p-3.5"
      >
        <span className="pointer-events-none absolute -right-6 -top-8 h-24 w-24 rounded-full bg-white/40" />
        <div className="relative flex items-start gap-2.5">
          <Mascot size={58} />
          <div className="min-w-0 pt-0.5">
            <div className="font-display text-[14.5px] font-bold leading-tight">Sprint 14 wraps Friday</div>
            <div className="mt-1 text-[11.5px] leading-snug text-ink-2">12 tasks to go. You&apos;re 11 pts ahead of plan.</div>
          </div>
        </div>
        <div className="relative mt-3 flex items-center gap-1">
          {Array.from({ length: 10 }).map((_, i) => (
            <motion.span
              key={i}
              className={`h-1.5 flex-1 rounded-full ${i < 5 ? "bg-ink" : i === 5 ? "bg-ink/40" : "bg-white/70"}`}
              initial={reduce ? false : { scaleY: 0 }}
              animate={{ scaleY: 1 }}
              transition={{ ...BOUNCY, delay: 0.9 + i * 0.04 }}
            />
          ))}
        </div>
        <div className="relative mt-1.5 flex justify-between text-[10.5px] font-semibold text-ink-2">
          <span>Day 6 of 10</span>
          <span className="tabular">68%</span>
        </div>
      </motion.div>

      {/* me */}
      <div className="mt-3 flex items-center gap-2.5 rounded-2xl px-1.5 py-1">
        <Avatar id={ME} size={34} online />
        <div className="min-w-0 flex-1 leading-tight">
          <div className="truncate text-[13px] font-semibold">{me.name}</div>
          <div className="truncate text-[11.5px] text-ink-3">{me.role}</div>
        </div>
        <button type="button" aria-label="Settings" className="grid h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-white/70 hover:text-ink">
          <Settings2 size={16} />
        </button>
      </div>
    </motion.aside>
  );
}

/** Mobile: brand bar + horizontally scrolling project chips. */
export function MobileProjects({ project, onProject }: Props) {
  return (
    <div className="relative lg:hidden">
      <div className="flex items-center gap-2.5 px-4 pb-3 pt-4">
        <LogoMark size={32} />
        <div className="font-display text-[19px] font-bold tracking-[-0.02em]">Kanbo</div>
        <span className="text-[12px] font-medium text-ink-3">Pebble Labs</span>
        <span className="ml-auto">
          <Avatar id={ME} size={30} online />
        </span>
      </div>
      <div className="no-scrollbar flex gap-2 overflow-x-auto px-4 pb-3">
        {PROJECTS.map((p) => {
          const active = p.id === project;
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => onProject(p.id)}
              className={`flex shrink-0 items-center gap-2 rounded-full px-3 py-1.5 text-[12.5px] font-semibold ${active ? "bg-white text-ink shadow-sm" : "bg-white/50 text-ink-2"}`}
            >
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: TONE[p.tone].deep }} />
              {p.name}
              <span className="text-ink-3 tabular">{p.progress}%</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
