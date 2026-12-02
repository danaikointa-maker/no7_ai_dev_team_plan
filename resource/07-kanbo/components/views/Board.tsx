"use client";

import { AnimatePresence, LayoutGroup, motion, useMotionValue, useReducedMotion, useSpring, type TargetAndTransition, type Transition } from "framer-motion";
import { ArrowRight, ArrowUp, Calendar, Check, ChevronDown, CircleDashed, Eye, Flame, ListChecks, Loader, MessageCircle, MoreHorizontal, Paperclip, Plus, Rocket } from "lucide-react";
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { Copilot } from "@/components/hero/Copilot";
import { BOUNCY, Burst, CountUp, JELLY, SOFT, WOBBLE } from "@/components/motion";
import { Avatar, AvatarStack } from "@/components/ui/Avatar";
import { TypingDots } from "@/components/ui/Brand";
import { TagChip } from "@/components/ui/Controls";
import { COLUMNS, ME, PEOPLE, TONE, type BoardFilter, type ColumnId, type Task } from "@/lib/data";

type Props = {
  tasks: Task[];
  filter: BoardFilter;
  hops: Record<string, number>;
  estimates: boolean;
  scan: number;
  onAdvance: (id: string) => void;
  plan: { run: boolean; key: number; onStep: (i: number) => void; onDone: () => void; onReplay: () => void };
};

const COLUMN_ICON: Record<ColumnId, React.ReactNode> = {
  backlog: <CircleDashed size={15} strokeWidth={2.5} />,
  progress: <Loader size={15} strokeWidth={2.5} />,
  review: <Eye size={15} strokeWidth={2.5} />,
  done: <Check size={15} strokeWidth={3} />,
};

// The hop: anticipation squash → stretched leap along an arc → squash on landing → settle.
const HOP_DURATION = 0.95;
const HOP: TargetAndTransition = {
  y: [0, 6, -78, -10, 0, 0],
  scaleX: [1, 1.1, 0.92, 0.98, 1.12, 1],
  scaleY: [1, 0.86, 1.1, 1.02, 0.86, 1],
  rotate: [0, -2, 5, 2, -1, 0],
  transition: { duration: HOP_DURATION, times: [0, 0.14, 0.48, 0.74, 0.86, 1], ease: "easeInOut" },
};
const HOP_LAYOUT: Transition = { duration: 0.62, delay: 0.13, ease: [0.45, 0, 0.3, 1] };

export function Board({ tasks, filter, hops, estimates, scan, onAdvance, plan }: Props) {
  const reduce = useReducedMotion();
  const mountedAt = useRef(0);
  const [doneOpen, setDoneOpen] = useState(false);

  useEffect(() => {
    mountedAt.current = performance.now();
  }, []);

  const visible = tasks.filter((t) => (filter === "Mine" ? t.assignees.includes(ME) : filter === "Bugs" ? t.tags.includes("Bug") : true));
  const openOrder = visible.filter((t) => t.column !== "done").map((t) => t.id);

  return (
    <div className="relative h-full">
      <motion.div layoutScroll className="soft-scroll h-full overflow-y-auto overflow-x-hidden px-4 pb-8 pt-4 sm:px-7 lg:pb-6">
        <Copilot key={plan.key} run={plan.run} onStep={plan.onStep} onDone={plan.onDone} onReplay={plan.onReplay} />

        <LayoutGroup>
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {COLUMNS.map((col, ci) => {
              const items = visible.filter((t) => t.column === col.id);
              const t = TONE[col.tone];
              const pile = col.id === "done" && !doneOpen;
              return (
                <motion.section
                  key={col.id}
                  aria-label={`${col.title} column`}
                  initial={reduce ? false : { opacity: 0, y: 46, scaleY: 0.9 }}
                  animate={{ opacity: 1, y: 0, scaleY: 1 }}
                  transition={{ ...JELLY, delay: 0.5 + ci * 0.07, opacity: { duration: 0.25, delay: 0.5 + ci * 0.07 } }}
                  style={{ originY: 0 }}
                  className={`relative flex flex-col rounded-[26px] p-2.5 shadow-[inset_0_1px_0_rgba(255,255,255,.75),inset_0_0_0_1px_rgba(255,255,255,.35)] ${t.col}`}
                >
                  {/* copilot scan beam over the backlog */}
                  {col.id === "backlog" && scan > 0 && !reduce ? (
                    <motion.div
                      key={scan}
                      aria-hidden="true"
                      className="pointer-events-none absolute inset-x-1 z-20 h-24 rounded-[22px] bg-gradient-to-b from-transparent via-lilac-deep/25 to-transparent"
                      initial={{ top: "-10%", opacity: 0 }}
                      animate={{ top: "95%", opacity: [0, 1, 1, 0] }}
                      transition={{ duration: 0.9, ease: "easeInOut" }}
                    />
                  ) : null}

                  <header className="flex items-center gap-2 px-1.5 pb-2.5 pt-1">
                    <span className="grid h-7 w-7 place-items-center rounded-full bg-white shadow-[inset_0_-2px_0_rgba(35,33,43,.05),0_3px_8px_-3px_rgba(35,33,43,.2)]" style={{ color: t.deep }}>
                      {col.id === "progress" ? <span className="grid animate-spin-slow">{COLUMN_ICON[col.id]}</span> : COLUMN_ICON[col.id]}
                    </span>
                    <h3 className="font-display text-[15.5px] font-semibold tracking-[-0.01em]">{col.title}</h3>
                    <motion.span
                      key={items.length}
                      initial={reduce ? false : { scale: 1.6, rotate: -12 }}
                      animate={{ scale: 1, rotate: 0 }}
                      transition={BOUNCY}
                      className="grid h-[22px] min-w-[22px] place-items-center rounded-full bg-white/90 px-1.5 font-display text-[12px] font-bold text-ink-2 tabular"
                    >
                      {items.length}
                    </motion.span>
                    <span className="ml-auto flex items-center gap-0.5">
                      {col.id === "done" ? (
                        <motion.button
                          type="button"
                          onClick={() => setDoneOpen((o) => !o)}
                          whileTap={{ scale: 0.9 }}
                          aria-expanded={doneOpen}
                          className="flex h-7 items-center gap-1 rounded-full bg-white/70 px-2 text-[11.5px] font-semibold text-ink-2 hover:bg-white hover:text-ink"
                        >
                          {doneOpen ? "Stack" : "Fan out"}
                          <motion.span animate={{ rotate: doneOpen ? 180 : 0 }} transition={BOUNCY} className="grid">
                            <ChevronDown size={13} strokeWidth={2.6} />
                          </motion.span>
                        </motion.button>
                      ) : (
                        <>
                          <motion.button whileTap={{ scale: 0.85 }} whileHover={{ rotate: 90 }} transition={BOUNCY} type="button" aria-label={`Add task to ${col.title}`} className="grid h-7 w-7 place-items-center rounded-full text-ink-3 hover:bg-white/70 hover:text-ink">
                            <Plus size={15} strokeWidth={2.4} />
                          </motion.button>
                          <button type="button" aria-label={`${col.title} options`} className="grid h-7 w-7 place-items-center rounded-full text-ink-3 hover:bg-white/70 hover:text-ink">
                            <MoreHorizontal size={15} />
                          </button>
                        </>
                      )}
                    </span>
                  </header>

                  <div className={`relative flex flex-col gap-2.5 ${pile ? "pb-[34px]" : ""}`} style={pile ? { perspective: 900 } : undefined}>
                    {items.map((task, ri) => (
                      <TaskCard
                        key={task.id}
                        task={task}
                        hopping={hops[task.id] !== undefined}
                        enterDelay={0.62 + ci * 0.07 + ri * 0.06}
                        mountedAt={mountedAt}
                        estimate={estimates && task.column !== "done" ? task.points : undefined}
                        estimateOrder={openOrder.indexOf(task.id)}
                        stack={pile ? ri : -1}
                        onAdvance={col.id === "done" ? undefined : () => onAdvance(task.id)}
                      />
                    ))}
                    {items.length === 0 ? (
                      <div className="grid h-24 place-items-center rounded-[20px] border-2 border-dashed border-ink/10 text-[12.5px] font-medium text-ink-3">Nothing here</div>
                    ) : null}
                  </div>

                  {col.id === "done" ? (
                    <ShippedCard count={24} onFan={() => setDoneOpen(true)} hidden={doneOpen} />
                  ) : (
                    <motion.button
                      layout
                      type="button"
                      transition={SOFT}
                      whileHover={{ scale: 1.015 }}
                      whileTap={{ scale: 0.97 }}
                      className="mt-2.5 flex h-10 items-center justify-center gap-1.5 rounded-[16px] border-2 border-dashed border-ink/10 text-[12.5px] font-semibold text-ink-3 transition-colors hover:border-ink/20 hover:bg-white/50 hover:text-ink-2"
                    >
                      <Plus size={14} strokeWidth={2.6} />
                      Add task
                    </motion.button>
                  )}
                </motion.section>
              );
            })}
          </div>
        </LayoutGroup>
      </motion.div>
      <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-0 hidden h-10 rounded-b-[30px] bg-gradient-to-t from-sheet to-transparent lg:block" />
    </div>
  );
}

/* ───────────────────────── Task card ───────────────────────── */

function TaskCard({
  task,
  hopping,
  enterDelay,
  mountedAt,
  estimate,
  estimateOrder,
  stack,
  onAdvance,
}: {
  task: Task;
  hopping: boolean;
  enterDelay: number;
  mountedAt: React.MutableRefObject<number>;
  estimate?: number;
  estimateOrder: number;
  stack: number; // ≥0 → index in the 3D pile, -1 → normal list
  onAdvance?: () => void;
}) {
  const reduce = useReducedMotion();
  // cards that mount during the board's entrance stagger in; later mounts (filters) pop immediately
  const intro = mountedAt.current === 0 || performance.now() - mountedAt.current < 400;
  const delay = intro ? enterDelay : 0;
  const done = task.column === "done";

  // playful 3D tilt following the pointer
  const rx = useSpring(useMotionValue(0), { stiffness: 260, damping: 18 });
  const ry = useSpring(useMotionValue(0), { stiffness: 260, damping: 18 });
  const onMove = (e: ReactPointerEvent<HTMLElement>) => {
    if (reduce || stack > 0) return;
    const r = e.currentTarget.getBoundingClientRect();
    ry.set(((e.clientX - r.left) / r.width - 0.5) * 10);
    rx.set(-((e.clientY - r.top) / r.height - 0.5) * 10);
  };
  const onLeave = () => {
    rx.set(0);
    ry.set(0);
  };

  const entrance = reduce
    ? { initial: false as const }
    : hopping
      ? { initial: false as const, animate: HOP }
      : {
          initial: { opacity: 0, y: -26, scaleX: 0.9, scaleY: 1.08 },
          animate: { opacity: 1, y: 0, scaleX: 1, scaleY: 1, transition: { ...BOUNCY, delay, opacity: { duration: 0.2, delay } } },
        };

  const inPile = stack >= 0;
  const behind = stack > 0;
  const pileStyle = inPile
    ? { y: stack * 13, z: -stack * 42, rotateX: stack ? 7 : 0, opacity: stack > 3 ? 0 : 1 - stack * 0.08 }
    : { y: 0, z: 0, rotateX: 0, opacity: 1 };

  return (
    <motion.div
      layout
      layoutId={task.id}
      transition={{ layout: hopping && !reduce ? HOP_LAYOUT : SOFT }}
      className={behind ? "absolute inset-x-0 top-0" : "relative"}
      style={{ zIndex: hopping ? 30 : inPile ? 20 - stack : 1 }}
    >
      <motion.div
        initial={false}
        animate={pileStyle}
        transition={JELLY}
        style={{ transformPerspective: 900, originY: 0 }}
        className={behind ? "pointer-events-none" : ""}
      >
        <motion.div {...entrance} style={{ originY: 1 }}>
          <motion.article
            onPointerMove={onMove}
            onPointerLeave={onLeave}
            whileHover={reduce || behind ? undefined : WOBBLE}
            whileTap={{ scale: 0.98 }}
            style={{ rotateX: rx, rotateY: ry, transformPerspective: 700 }}
            className={`clay group relative cursor-grab rounded-[20px] border bg-gradient-to-b from-white to-[#FFFCFA] p-3.5 ${task.editing ? "border-lilac-deep/45" : "border-white"} ${
              inPile ? "h-[104px] overflow-hidden" : ""
            }`}
          >
            {task.editing ? <EditingBadge who={task.editing} /> : null}

            {done ? <DoneBody task={task} /> : <OpenBody task={task} />}

            {onAdvance ? (
              <motion.button
                type="button"
                aria-label={`Move ${task.key} forward`}
                onClick={onAdvance}
                whileTap={{ scale: 0.8 }}
                className="absolute right-2.5 top-2.5 z-10 grid h-7 w-7 place-items-center rounded-full bg-ink text-white opacity-0 shadow-md transition-opacity focus-visible:opacity-100 group-hover:opacity-100"
              >
                <ArrowRight size={14} strokeWidth={2.6} />
              </motion.button>
            ) : null}
          </motion.article>
          <AnimatePresence>
            {estimate ? <EstimateSticker key="est" value={estimate} delay={intro ? enterDelay + 0.3 : Math.max(0, estimateOrder) * 0.05} /> : null}
          </AnimatePresence>
        </motion.div>
      </motion.div>
      {hopping && !reduce ? <Burst delay={HOP_DURATION * 0.8} className="left-1/2 top-[88%]" radius={70} count={12} /> : null}
    </motion.div>
  );
}

/** Clay sticker with the story-point estimate the copilot added. */
function EstimateSticker({ value, delay }: { value: number; delay: number }) {
  const reduce = useReducedMotion();
  const tone = value >= 8 ? "bg-peach text-peach-ink" : value >= 5 ? "bg-lilac text-lilac-ink" : "bg-mint text-mint-ink";
  return (
    <motion.span
      initial={reduce ? false : { scale: 0, rotate: -40 }}
      animate={{ scale: 1, rotate: -8 }}
      exit={{ scale: 0, transition: { duration: 0.15 } }}
      transition={{ ...BOUNCY, delay }}
      className={`pointer-events-none absolute -left-1.5 -top-2 z-20 grid h-[26px] min-w-[26px] place-items-center rounded-full border-2 border-white px-1.5 font-display text-[11.5px] font-bold tabular shadow-[0_4px_10px_-4px_rgba(35,33,43,.35),inset_0_-2px_0_rgba(35,33,43,.08)] ${tone}`}
      title={`${value} story points`}
    >
      {value}
    </motion.span>
  );
}

function OpenBody({ task }: { task: Task }) {
  const [doneN, total] = task.checklist;
  const complete = doneN === total;
  return (
    <>
      <div className="flex items-center gap-1.5">
        {task.tags.map((tag) => (
          <TagChip key={tag} tag={tag} />
        ))}
        <span className="ml-auto flex items-center gap-1 text-[11px] font-semibold text-ink-3 transition-opacity group-hover:opacity-0">
          {task.priority === "urgent" ? (
            <span className="grid h-5 w-5 place-items-center rounded-full bg-rose text-rose-ink" title="Urgent">
              <Flame size={12} strokeWidth={2.6} />
            </span>
          ) : task.priority === "high" ? (
            <span className="grid h-5 w-5 place-items-center rounded-full bg-peach text-peach-ink" title="High priority">
              <ArrowUp size={12} strokeWidth={2.8} />
            </span>
          ) : (
            <span className="tabular">{task.key}</span>
          )}
        </span>
      </div>

      <h4 className="mt-2.5 text-[14px] font-semibold leading-[1.3] text-ink">{task.title}</h4>

      {task.cover === "carousel" ? <CarouselCover /> : null}

      {/* checklist */}
      <div className="mt-3 flex items-center gap-2">
        <ListChecks size={14} className={complete ? "text-mint-deep" : "text-ink-3"} />
        <div className="flex flex-1 gap-[3px]">
          {Array.from({ length: total }).map((_, i) => (
            <span key={i} className={`h-[6px] flex-1 rounded-full ${i < doneN ? (complete ? "bg-mint-deep" : "bg-ink") : "bg-ink/10"}`} />
          ))}
        </div>
        <span className={`text-[11.5px] font-semibold tabular ${complete ? "text-mint-ink" : "text-ink-2"}`}>
          {doneN}/{total}
        </span>
      </div>

      {/* footer */}
      <div className="mt-3 flex items-center gap-2.5 text-[11.5px] font-semibold text-ink-3">
        <DueChip task={task} />
        <span className="flex items-center gap-1 tabular">
          <MessageCircle size={13} />
          {task.comments}
        </span>
        {task.files ? (
          <span className="flex items-center gap-1 tabular">
            <Paperclip size={13} />
            {task.files}
          </span>
        ) : null}
        <span className="ml-auto">
          <AvatarStack ids={task.assignees} size={24} max={3} />
        </span>
      </div>
    </>
  );
}

function DoneBody({ task }: { task: Task }) {
  return (
    <>
      <div className="flex items-start gap-2.5 pr-6">
        <span className="mt-px grid h-5 w-5 shrink-0 place-items-center rounded-full bg-mint-deep text-white shadow-[inset_0_-2px_0_rgba(0,0,0,.12)]">
          <Check size={12} strokeWidth={3.4} />
        </span>
        <h4 className="line-clamp-2 text-[13.5px] font-semibold leading-[1.3] text-ink-2">{task.title}</h4>
      </div>
      <div className="mt-2.5 flex items-center gap-2 pl-[30px] text-[11.5px] font-semibold text-ink-3">
        <TagChip tag={task.tags[0]} />
        <span className="tabular">{task.due}</span>
        <span className="ml-auto">
          <AvatarStack ids={task.assignees} size={22} max={2} />
        </span>
      </div>
    </>
  );
}

/** Under the Done pile: a chunky clay mini-chart of tasks shipped this sprint. */
function ShippedCard({ count, onFan, hidden }: { count: number; onFan: () => void; hidden: boolean }) {
  const reduce = useReducedMotion();
  const bars = [2, 3, 1, 4, 3, 5, 2, 4];
  return (
    <motion.div layout transition={SOFT} className={`mt-3 rounded-[20px] bg-white/60 p-3.5 shadow-[inset_0_1px_0_#fff] ${hidden ? "hidden" : ""}`}>
      <div className="flex items-center gap-2">
        <span className="grid h-7 w-7 place-items-center rounded-[10px] bg-mint-deep text-white shadow-[inset_0_-2px_0_rgba(0,0,0,.15)]">
          <Rocket size={14} strokeWidth={2.4} />
        </span>
        <div className="leading-tight">
          <div className="text-[11.5px] font-semibold text-ink-3">Shipped in sprint 14</div>
          <div className="font-display text-[20px] font-bold tracking-[-0.02em] tabular">
            <CountUp value={count} delay={0.9} duration={1.2} /> <span className="text-[12px] font-semibold text-mint-ink">+6 vs S13</span>
          </div>
        </div>
      </div>
      <div className="mt-3 flex h-14 items-end gap-1.5">
        {bars.map((b, i) => (
          <motion.span
            key={i}
            className={`flex-1 rounded-[7px] shadow-[inset_0_2px_0_rgba(255,255,255,.45),inset_0_-2px_0_rgba(0,0,0,.08)] ${i === bars.length - 1 ? "bg-mint-deep" : "bg-mint-deep/45"}`}
            style={{ height: `${(b / 5) * 100}%`, originY: 1 }}
            initial={reduce ? false : { scaleY: 0 }}
            animate={{ scaleY: 1 }}
            transition={{ ...BOUNCY, delay: 1 + i * 0.05 }}
          />
        ))}
      </div>
      <div className="mt-1.5 flex justify-between text-[10px] font-semibold text-ink-3">
        <span>Oct 19</span>
        <button type="button" onClick={onFan} className="font-semibold text-mint-ink hover:underline">
          See all
        </button>
        <span>Today</span>
      </div>
    </motion.div>
  );
}

function DueChip({ task }: { task: Task }) {
  const cls =
    task.dueTone === "soon"
      ? "bg-peach text-peach-ink"
      : task.dueTone === "today"
        ? "bg-butter text-butter-ink"
        : task.dueTone === "late"
          ? "bg-rose text-rose-ink"
          : "bg-ink/[0.05] text-ink-2";
  return (
    <span className={`inline-flex h-[22px] items-center gap-1 rounded-full px-2 ${cls}`}>
      <Calendar size={12} strokeWidth={2.4} />
      {task.dueTone === "late" ? `Overdue · ${task.due}` : task.due}
    </span>
  );
}

function EditingBadge({ who }: { who: keyof typeof PEOPLE }) {
  return (
    <>
      <span aria-hidden="true" className="pointer-events-none absolute -inset-[3px] animate-breathe rounded-[23px] border-2 border-lilac-deep/50" />
      <span className="absolute -top-3 right-4 z-10 flex items-center gap-1.5 rounded-full bg-lilac-deep py-0.5 pl-0.5 pr-2 text-[10.5px] font-semibold text-white shadow-[0_4px_10px_-4px_rgba(138,104,238,.8)]">
        <Avatar id={who} size={18} ring="ring-lilac-deep" />
        {PEOPLE[who].first} is editing
        <TypingDots color="#fff" size={3.5} />
      </span>
    </>
  );
}

/** Mini illustration: three onboarding screens fanned out. */
function CarouselCover() {
  const screens = [
    { bg: "#FFD6C2", r: -9, x: -58, accent: "#F08B5E" },
    { bg: "#E2D9FF", r: 0, x: 0, accent: "#8A68EE" },
    { bg: "#CDEFD9", r: 9, x: 58, accent: "#2F9A63" },
  ];
  return (
    <div className="relative mt-3 h-[84px] overflow-hidden rounded-[14px] bg-gradient-to-br from-butter/70 to-sky/60">
      {screens.map((s, i) => (
        <div key={i} className="absolute left-1/2 top-3" style={{ transform: `translateX(${s.x - 25}px) rotate(${s.r}deg)`, zIndex: i === 1 ? 2 : 1 }}>
          <div className="h-[92px] w-[50px] animate-float rounded-[10px] border-2 border-ink bg-white p-1" style={{ animationDelay: `${i * 0.3}s`, ["--amp" as string]: i === 1 ? "-4px" : "-2px" }}>
            <div className="h-[34px] rounded-[6px]" style={{ background: s.bg }}>
              <div className="mx-auto mt-2 h-3.5 w-3.5 rounded-full" style={{ background: s.accent }} />
            </div>
            <div className="mt-1.5 h-1 w-7 rounded-full bg-ink/70" />
            <div className="mt-1 h-1 w-9 rounded-full bg-ink/15" />
            <div className="mt-1 flex gap-0.5">
              {[0, 1, 2].map((d) => (
                <span key={d} className="h-1 w-1 rounded-full" style={{ background: d === i ? s.accent : "rgba(35,33,43,.15)" }} />
              ))}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
