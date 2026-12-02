"use client";

import { motion, useReducedMotion } from "framer-motion";
import { AlarmClock, Check, Orbit, Palmtree, TrendingDown, Users } from "lucide-react";
import type { ReactNode } from "react";
import { Burndown } from "@/components/charts/Burndown";
import { ORBIT_LEGEND, TeamOrbit } from "@/components/charts/TeamOrbit";
import { BOUNCY, CountUp, JELLY, Pop } from "@/components/motion";
import { Avatar, AvatarStack } from "@/components/ui/Avatar";
import { AVAIL, PEOPLE, WORK_KEYS, WORKLOAD, type Week } from "@/lib/data";

const SCALE = 48; // hours shown on the capacity axis
const DAYS = ["M", "T", "W", "T", "F"];

export function Team({ week }: { week: Week }) {
  const reduce = useReducedMotion();
  const totals = WORKLOAD.map((w) => Object.values(w.hours[week]).reduce((a, b) => a + b, 0));
  const capacity = WORKLOAD.reduce((n, w) => n + w.capacity, 0);
  const booked = totals.reduce((a, b) => a + b, 0);
  const bookedPct = Math.round((booked / capacity) * 100);
  const overloaded = WORKLOAD.filter((w, i) => totals[i] > w.capacity).length;
  const away = week === "This week" ? 2 : 1;

  return (
    <div className="soft-scroll h-full overflow-y-auto px-4 pb-6 pt-4 sm:px-7 lg:overflow-hidden lg:pb-5">
      <div className="flex h-full flex-col gap-4">
        {/* KPI row — one bold block + calm tiles */}
        <div className="grid grid-cols-2 gap-3 xl:grid-cols-[1.35fr_1fr_1fr_1fr]">
          <BoldBooked booked={booked} pct={bookedPct} week={week} />
          <Kpi delay={0.11} icon={<Users size={17} />} iconCls="bg-peach text-peach-ink" label="Team capacity" value={capacity} unit="h" note="7 people · 35 days" side={<MiniBars values={totals} delay={0.4} />} />
          <Kpi
            delay={0.17}
            icon={<AlarmClock size={17} />}
            iconCls="bg-rose text-rose-ink"
            label="Over capacity"
            value={overloaded}
            unit={overloaded === 1 ? " person" : " people"}
            note={overloaded ? "Jonas +4h · rebalance?" : "Everyone fits"}
            side={overloaded ? <Avatar id="jonas" size={38} /> : <span className="grid h-9 w-9 place-items-center rounded-full bg-mint text-mint-deep"><Check size={17} strokeWidth={3} /></span>}
          />
          <Kpi
            delay={0.23}
            icon={<Palmtree size={17} />}
            iconCls="bg-butter text-butter-ink"
            label={week === "This week" ? "Out this week" : "Out next week"}
            value={away}
            unit={away === 1 ? " person" : " people"}
            note={week === "This week" ? "Elif Wed–Thu · Hana Fri" : "Leo Mon (half)"}
            side={<AvatarStack ids={week === "This week" ? ["elif", "hana"] : ["leo"]} size={34} />}
          />
        </div>

        <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 xl:grid-cols-[1fr_372px]">
          {/* workload */}
          <Pop delay={0.18} y={24} className="clay flex min-h-0 flex-col rounded-[26px] border border-white bg-white p-5 pb-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div>
                <h3 className="font-display text-[17px] font-semibold tracking-[-0.01em]">Workload</h3>
                <p className="text-[12px] text-ink-3">Booked hours by project · {week.toLowerCase()}</p>
              </div>
              <ul className="ml-auto flex flex-wrap items-center gap-x-3.5 gap-y-1" aria-label="Legend">
                {WORK_KEYS.map((k) => (
                  <li key={k.key} className="flex items-center gap-1.5 text-[11.5px] font-semibold text-ink-2">
                    <span className="h-2.5 w-2.5 rounded-[4px]" style={{ background: k.color }} />
                    {k.label}
                  </li>
                ))}
                <li className="flex items-center gap-1.5 text-[11.5px] font-semibold text-ink-2">
                  <span className="hatch h-2.5 w-2.5 rounded-[4px] border border-rose-deep/50" />
                  Over
                </li>
              </ul>
            </div>

            {/* axis */}
            <div className="mt-4 hidden items-center gap-4 md:flex">
              <div className="w-[190px] shrink-0" />
              <div className="flex w-[104px] shrink-0 justify-between px-[3px] text-[10px] font-bold text-ink-3">
                {DAYS.map((d, i) => (
                  <span key={i} className={`w-[16px] text-center ${week === "This week" && i === 0 ? "rounded-full bg-ink text-white" : ""}`}>
                    {d}
                  </span>
                ))}
              </div>
              <div className="relative h-4 flex-1">
                {[0, 8, 16, 24, 32, 40, 48].map((h) => (
                  <span key={h} className="absolute -translate-x-1/2 text-[10.5px] font-semibold text-ink-3 tabular" style={{ left: `${(h / SCALE) * 100}%` }}>
                    {h}h
                  </span>
                ))}
              </div>
              <div className="w-[64px] shrink-0" />
            </div>

            <ul className="mt-1 flex min-h-0 flex-1 flex-col justify-between">
              {WORKLOAD.map((w, i) => {
                const p = PEOPLE[w.who];
                const total = totals[i];
                const over = total - w.capacity;
                const a = AVAIL[week === "Next week" && w.status === "away" ? "available" : w.status];
                const days = week === "This week" ? w.days : w.who === "leo" ? (["half", "in", "in", "in", "in"] as const) : (["in", "in", "in", "in", "in"] as const);
                let acc = 0;
                return (
                  <motion.li
                    key={w.who}
                    initial={reduce ? false : { opacity: 0, x: -16 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ ...JELLY, delay: 0.3 + i * 0.06 }}
                    className="group flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-line/70 py-2.5 first:border-t-0 md:flex-nowrap"
                  >
                    <div className="flex w-[190px] shrink-0 items-center gap-2.5">
                      <motion.span whileHover={{ y: -3, rotate: -6 }} transition={BOUNCY}>
                        <Avatar id={w.who} size={34} online={p.online} />
                      </motion.span>
                      <div className="min-w-0 leading-tight">
                        <div className="truncate text-[13.5px] font-semibold">{p.name}</div>
                        <div className="flex items-center gap-1.5 truncate text-[11.5px] text-ink-3">
                          <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${a.dot}`} />
                          {a.label}
                        </div>
                      </div>
                    </div>

                    {/* availability dots */}
                    <div className="flex w-[104px] shrink-0 justify-between">
                      {days.map((d, c) => (
                        <motion.span
                          key={`${week}-${c}`}
                          title={`${["Mon", "Tue", "Wed", "Thu", "Fri"][c]} · ${d === "in" ? "available" : d === "half" ? "half day" : "off"}`}
                          className={`relative h-[16px] w-[16px] overflow-hidden rounded-[6px] shadow-[inset_0_-2px_0_rgba(0,0,0,.08),inset_0_1px_0_rgba(255,255,255,.6)] ${d === "in" ? "bg-mint" : d === "half" ? "bg-butter" : "bg-peach"}`}
                          initial={reduce ? false : { scale: 0 }}
                          animate={{ scale: 1 }}
                          transition={{ ...BOUNCY, delay: 0.45 + i * 0.04 + c * 0.03 }}
                        >
                          {d === "half" ? <span className="absolute inset-y-0 right-0 w-1/2 bg-butter-deep/55" /> : null}
                          {d === "off" ? <span className="hatch absolute inset-0 opacity-50" /> : null}
                        </motion.span>
                      ))}
                    </div>

                    {/* stacked capacity bar */}
                    <div className="relative h-[20px] min-w-[160px] flex-1 rounded-full bg-ink/[0.05] shadow-[inset_0_2px_3px_rgba(35,33,43,.06)]">
                      <div className="absolute inset-0 flex overflow-hidden rounded-full">
                        {WORK_KEYS.map((k) => {
                          const h = w.hours[week][k.key];
                          const start = acc;
                          acc += h;
                          return (
                            <motion.span
                              key={k.key}
                              title={`${k.label}: ${h}h`}
                              className="block h-full shrink-0 rounded-r-[6px] border-r-2 border-white first:rounded-l-full"
                              style={{ background: `linear-gradient(180deg, color-mix(in srgb, white 22%, ${k.color}), ${k.color})`, borderRightWidth: h ? 2 : 0, boxShadow: "inset 0 -2px 0 rgba(0,0,0,.1)" }}
                              initial={reduce ? false : { width: "0%" }}
                              animate={{ width: `${(h / SCALE) * 100}%` }}
                              transition={{ type: "spring", stiffness: 210, damping: 17, delay: 0.45 + i * 0.06 + (start / SCALE) * 0.6 }}
                            />
                          );
                        })}
                      </div>
                      {over > 0 ? (
                        <motion.span
                          className="hatch absolute inset-y-0 rounded-r-full border-l-2 border-white"
                          style={{ left: `${(w.capacity / SCALE) * 100}%`, width: `${(over / SCALE) * 100}%` }}
                          initial={reduce ? false : { opacity: 0, scaleX: 0 }}
                          animate={{ opacity: 1, scaleX: 1 }}
                          transition={{ ...BOUNCY, delay: 1.1 }}
                        />
                      ) : null}
                      <span className="absolute -inset-y-1.5 w-[2px] rounded-full bg-ink" style={{ left: `calc(${(w.capacity / SCALE) * 100}% - 1px)` }} />
                    </div>

                    <div className="w-[64px] shrink-0 text-right leading-tight">
                      <div className={`font-display text-[14.5px] font-bold tabular ${over > 0 ? "text-rose-ink" : "text-ink"}`}>
                        <CountUp value={total} delay={0.5 + i * 0.06} duration={1} />
                        <span className="text-[11.5px] font-semibold text-ink-3">/{w.capacity}h</span>
                      </div>
                      <div className={`text-[10.5px] font-semibold ${over > 0 ? "text-rose-ink" : "text-ink-3"}`}>{over > 0 ? `+${over}h over` : `${w.capacity - total}h free`}</div>
                    </div>
                  </motion.li>
                );
              })}
            </ul>
          </Pop>

          {/* right column */}
          <div className="flex min-h-0 flex-col gap-4">
            <Pop delay={0.24} y={24} className="clay mesh-soft relative overflow-hidden rounded-[26px] border border-white px-5 pb-3 pt-4">
              <div className="relative flex items-start justify-between gap-3">
                <div>
                  <h3 className="flex items-center gap-1.5 font-display text-[17px] font-semibold tracking-[-0.01em]">
                    <Orbit size={16} className="text-lilac-deep" />
                    Team orbit
                  </h3>
                  <p className="text-[12px] text-ink-3">Ring = load · bubble = booked hours</p>
                </div>
                <span className="rounded-full bg-white/80 px-2 py-0.5 text-[11px] font-semibold text-ink-2">Hover to pause</span>
              </div>
              <TeamOrbit booked={bookedPct} people={WORKLOAD.map((w, i) => ({ who: w.who, hours: totals[i], capacity: w.capacity }))} />
              <ul className="relative -mt-1 flex justify-center gap-4" aria-label="Orbit legend">
                {ORBIT_LEGEND.map((l) => (
                  <li key={l.label} className="flex items-center gap-1.5 text-[11px] font-semibold text-ink-2">
                    <span className={`h-2 w-2 rounded-full ${l.cls}`} />
                    {l.label}
                  </li>
                ))}
              </ul>
            </Pop>

            <Pop delay={0.32} y={24} className="clay flex min-h-0 flex-1 flex-col rounded-[26px] border border-white bg-white p-5 pb-3.5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-display text-[17px] font-semibold tracking-[-0.01em]">Burndown</h3>
                  <p className="text-[12px] text-ink-3">Sprint 14 · story points left</p>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-mint px-2 py-1 text-[11px] font-bold text-mint-ink">
                  <TrendingDown size={12} strokeWidth={2.6} />
                  11 pts ahead
                </span>
              </div>
              <div className="mt-auto pt-1">
                <Burndown delay={0.45} />
              </div>
              <div className="mt-1 flex items-center gap-3.5 text-[11px] font-semibold text-ink-2">
                <span className="flex items-center gap-1.5">
                  <span className="h-[3px] w-4 rounded-full bg-lilac-deep" />
                  Actual
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-4 border-t-2 border-dashed border-ink-3" />
                  Ideal
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="w-4 border-t-2 border-dotted border-lilac-deep/60" />
                  Projected
                </span>
              </div>
            </Pop>
          </div>
        </div>
      </div>
    </div>
  );
}

/** The bold metric block: saturated gradient, huge rolling number, glossy highlight. */
function BoldBooked({ booked, pct, week }: { booked: number; pct: number; week: Week }) {
  const reduce = useReducedMotion();
  return (
    <Pop delay={0.04} y={22} className="col-span-2 xl:col-span-1">
      <motion.div
        whileHover={{ rotate: [0, -1, 0.8, 0], y: -2 }}
        transition={{ duration: 0.45 }}
        className="relative h-full overflow-hidden rounded-[22px] bg-gradient-to-br from-[#9B7CF6] via-[#8A68EE] to-[#6C4FDB] px-5 py-3.5 text-white shadow-[inset_0_1px_0_rgba(255,255,255,.35),inset_0_-4px_0_rgba(40,20,110,.25),0_18px_34px_-18px_rgba(90,60,194,.9)]"
      >
        <span aria-hidden="true" className="pointer-events-none absolute -right-8 -top-14 h-40 w-40 rounded-full bg-white/15" />
        <span aria-hidden="true" className="pointer-events-none absolute -bottom-20 left-10 h-36 w-36 rounded-full bg-peach/25" />
        <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 left-0 w-1/3 animate-[shimmer_4.5s_ease-in-out_infinite] bg-gradient-to-r from-transparent via-white/15 to-transparent" />
        <div className="relative flex items-end justify-between gap-3">
          <div className="leading-none">
            <div className="text-[12px] font-semibold text-white/80">Booked {week.toLowerCase()}</div>
            <div className="mt-2 font-display text-[44px] font-bold tracking-[-0.035em] tabular">
              <CountUp value={booked} delay={0.2} duration={1.3} />
              <span className="ml-0.5 text-[20px] font-bold text-white/75">h</span>
            </div>
          </div>
          <div className="mb-1 flex h-[58px] items-end gap-[5px]" aria-hidden="true">
            {[52, 64, 58, 76, 70, pct].map((v, i) => (
              <motion.span
                key={i}
                className={`w-[9px] rounded-full ${i === 5 ? "bg-white" : "bg-white/35"}`}
                style={{ height: `${v}%`, originY: 1 }}
                initial={reduce ? false : { scaleY: 0 }}
                animate={{ scaleY: 1 }}
                transition={{ ...BOUNCY, delay: 0.35 + i * 0.05 }}
              />
            ))}
          </div>
        </div>
        <div className="relative mt-2 flex items-center gap-2 text-[11.5px] font-semibold text-white/85">
          <span className="rounded-full bg-white/20 px-2 py-0.5 tabular">{pct}% of capacity</span>
          <span className="text-white/70">+6% vs last sprint</span>
        </div>
      </motion.div>
    </Pop>
  );
}

function Kpi({ icon, iconCls, label, value, unit, note, delay, side }: { icon: ReactNode; iconCls: string; label: string; value: number; unit: string; note: string; delay: number; side?: ReactNode }) {
  return (
    <Pop delay={delay} y={22} className="clay relative overflow-hidden rounded-[22px] border border-white bg-white px-4 py-3.5">
      {side ? <div className="absolute right-4 top-4 z-[1] hidden sm:block">{side}</div> : null}
      <motion.div whileHover={{ rotate: [0, -1.5, 1.2, 0] }} transition={{ duration: 0.45 }}>
        <span className={`grid h-9 w-9 place-items-center rounded-[13px] shadow-[inset_0_-2px_0_rgba(35,33,43,.08)] ${iconCls}`}>{icon}</span>
        <div className="mt-2.5 text-[12px] font-semibold text-ink-3">{label}</div>
        <div className="font-display text-[24px] font-bold leading-tight tracking-[-0.02em] tabular">
          <CountUp value={value} delay={delay + 0.2} duration={1.1} />
          <span className="text-[13px] font-semibold text-ink-2">{unit}</span>
        </div>
        <div className="truncate text-[11.5px] font-medium text-ink-3">{note}</div>
      </motion.div>
    </Pop>
  );
}

/** Little per-person bars for the capacity tile. */
function MiniBars({ values, delay }: { values: number[]; delay: number }) {
  const reduce = useReducedMotion();
  const max = Math.max(...values, 40);
  return (
    <span className="flex h-9 items-end gap-[3px]" aria-hidden="true">
      {values.map((v, i) => (
        <motion.span
          key={i}
          className={`block w-[6px] rounded-full ${v > 40 ? "bg-rose-deep" : "bg-peach-deep/60"}`}
          style={{ height: `${(v / max) * 100}%`, originY: 1 }}
          initial={reduce ? false : { scaleY: 0 }}
          animate={{ scaleY: 1 }}
          transition={{ ...BOUNCY, delay: delay + i * 0.05 }}
        />
      ))}
    </span>
  );
}
