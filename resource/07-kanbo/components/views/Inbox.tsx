"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { AtSign, Download, ExternalLink, FileText, Paperclip, SendHorizontal, Smile, Wand2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { BOUNCY, JELLY, SOFT } from "@/components/motion";
import { Avatar, AvatarStack } from "@/components/ui/Avatar";
import { TypingDots } from "@/components/ui/Brand";
import { Segmented } from "@/components/ui/Controls";
import { COLUMNS, INBOX_FILTERS, ME, PEOPLE, QUICK_REPLIES, THREADS, TONE, type InboxFilter, type Msg, type PersonId } from "@/lib/data";

type Props = { read: Set<string>; onRead: (id: string) => void };

export function Inbox({ read, onRead }: Props) {
  const reduce = useReducedMotion();
  const [filter, setFilter] = useState<InboxFilter>("All");
  const [selected, setSelected] = useState(THREADS[0].id);
  const [extra, setExtra] = useState<Record<string, Msg[]>>({});
  const [typing, setTyping] = useState<Record<string, boolean>>({});
  const [draft, setDraft] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const timers = useRef<number[]>([]);
  const [drafting, setDrafting] = useState(false);
  const draftTimer = useRef<number | null>(null);

  function draftReply(text: string) {
    if (draftTimer.current) window.clearInterval(draftTimer.current);
    if (reduce) {
      setDraft(text);
      return;
    }
    setDrafting(true);
    let i = 0;
    setDraft("");
    draftTimer.current = window.setInterval(() => {
      i += 2;
      setDraft(text.slice(0, i));
      if (i >= text.length) {
        if (draftTimer.current) window.clearInterval(draftTimer.current);
        draftTimer.current = null;
        setDrafting(false);
      }
    }, 22);
  }
  useEffect(() => () => {
    if (draftTimer.current) window.clearInterval(draftTimer.current);
  }, []);

  useEffect(() => () => timers.current.forEach((t) => window.clearTimeout(t)), []);

  const counts = useMemo(
    () => ({ All: THREADS.length, Mentions: THREADS.filter((t) => t.mention).length, Unread: THREADS.filter((t) => !read.has(t.id)).length }),
    [read],
  );
  const list = THREADS.filter((t) => (filter === "Mentions" ? t.mention : filter === "Unread" ? !read.has(t.id) || t.id === selected : true));
  const thread = THREADS.find((t) => t.id === selected) ?? THREADS[0];
  const messages = [...thread.messages, ...(extra[thread.id] ?? [])];
  const isTyping = typing[thread.id] ?? true;
  const status = COLUMNS.find((c) => c.id === thread.status)!;
  const participants = Array.from(new Set([thread.from, ...thread.messages.map((m) => m.from), ME])) as PersonId[];

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: reduce ? "auto" : "smooth" });
  }, [messages.length, selected, isTyping, reduce]);

  function select(id: string) {
    setSelected(id);
    // reading a thread clears its unread dot after a beat (so the dot visibly pops away)
    timers.current.push(window.setTimeout(() => onRead(id), 900));
  }

  function send(text: string) {
    const body = text.trim();
    if (!body) return;
    const id = thread.id;
    setExtra((e) => ({ ...e, [id]: [...(e[id] ?? []), { from: ME, time: "Just now", text: body }] }));
    setDraft("");
    setTyping((t) => ({ ...t, [id]: true }));
    onRead(id);
    if (thread.autoReply && thread.typing) {
      const who = thread.typing;
      const reply = thread.autoReply;
      timers.current.push(
        window.setTimeout(() => {
          setExtra((e) => ({ ...e, [id]: [...(e[id] ?? []), { from: who, time: "Just now", text: reply }] }));
          setTyping((t) => ({ ...t, [id]: false }));
        }, 2200),
      );
    }
  }

  return (
    <div className="grid h-full grid-cols-1 gap-4 px-4 pb-6 pt-4 sm:px-7 lg:grid-cols-[372px_1fr] lg:pb-5">
      {/* ── list ── */}
      <motion.section
        aria-label="Messages"
        initial={reduce ? false : { opacity: 0, x: -30 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ ...JELLY, delay: 0.05 }}
        className="flex min-h-0 flex-col rounded-[26px] border border-line bg-white"
      >
        <div className="flex items-center justify-between gap-3 px-4 pb-3 pt-4">
          <div className="flex items-center gap-2">
            <h3 className="font-display text-[17px] font-semibold tracking-[-0.01em]">Messages</h3>
            <motion.span
              key={counts.Unread}
              initial={reduce ? false : { scale: 0.5 }}
              animate={{ scale: 1 }}
              transition={BOUNCY}
              className="rounded-full bg-peach px-2 py-0.5 text-[11px] font-bold text-peach-ink tabular"
            >
              {counts.Unread} new
            </motion.span>
          </div>
          <Segmented label="Filter messages" size="sm" options={INBOX_FILTERS} value={filter} onChange={setFilter} />
        </div>
        <ul className="soft-scroll min-h-0 flex-1 overflow-y-auto px-2 pb-2">
          <AnimatePresence initial={false} mode="popLayout">
            {list.map((t, i) => {
              const p = PEOPLE[t.from];
              const active = t.id === selected;
              const unread = !read.has(t.id);
              return (
                <motion.li
                  key={t.id}
                  layout
                  initial={reduce ? false : { opacity: 0, y: 18, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.15 } }}
                  transition={{ ...JELLY, delay: 0.12 + i * 0.05, layout: SOFT }}
                >
                  <button
                    type="button"
                    onClick={() => select(t.id)}
                    aria-current={active ? "true" : undefined}
                    className="group relative flex w-full gap-3 rounded-[20px] px-3 py-3 text-left"
                  >
                    {active ? (
                      <motion.span
                        layoutId="inbox-active"
                        transition={reduce ? { duration: 0 } : JELLY}
                        className="absolute inset-0 rounded-[20px] bg-lilac/55 ring-1 ring-lilac-deep/20"
                      />
                    ) : (
                      <span className="absolute inset-0 rounded-[20px] transition-colors group-hover:bg-canvas/70" />
                    )}
                    <span className="relative">
                      <Avatar id={t.from} size={38} online={p.online} />
                    </span>
                    <span className="relative min-w-0 flex-1">
                      <span className="flex items-baseline gap-1.5">
                        <span className={`truncate text-[13.5px] ${unread ? "font-bold" : "font-semibold"}`}>{p.first}</span>
                        <span className="truncate text-[12px] text-ink-3">{t.action}</span>
                        <span className="ml-auto shrink-0 text-[11px] font-medium text-ink-3">{t.time}</span>
                      </span>
                      <span className="mt-1 flex items-center gap-1.5 text-[12px] font-semibold text-ink-2">
                        <span className={`shrink-0 rounded-md px-1.5 py-px text-[10.5px] font-bold ${TONE[COLUMNS.find((c) => c.id === t.status)!.tone].chip}`}>{t.taskKey}</span>
                        <span className="truncate">{t.taskTitle}</span>
                      </span>
                      <span className={`mt-1 line-clamp-1 pr-5 text-[12.5px] ${unread ? "text-ink" : "text-ink-3"}`}>{[...t.messages].reverse().find((m) => m.from === t.from)?.text}</span>
                    </span>
                    <AnimatePresence>
                      {unread ? (
                        <motion.span
                          className="absolute bottom-4 right-3.5 flex h-2.5 w-2.5"
                          initial={false}
                          exit={reduce ? { opacity: 0 } : { scale: [1, 1.8, 0], opacity: [1, 1, 0], transition: { duration: 0.4 } }}
                        >
                          <span className="absolute inset-0 animate-ping-soft rounded-full bg-peach-deep" style={{ animationDelay: `${i * 0.2}s` }} />
                          <span className="relative h-2.5 w-2.5 rounded-full bg-peach-deep ring-2 ring-white" />
                        </motion.span>
                      ) : null}
                    </AnimatePresence>
                  </button>
                </motion.li>
              );
            })}
          </AnimatePresence>
        </ul>
      </motion.section>

      {/* ── thread ── */}
      <motion.section
        aria-label="Thread"
        initial={reduce ? false : { opacity: 0, y: 26, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ ...JELLY, delay: 0.15 }}
        className="flex min-h-[560px] flex-col rounded-[26px] border border-line bg-white lg:min-h-0"
      >
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={thread.id}
            initial={{ opacity: 0, x: 16 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -10, transition: { duration: 0.12 } }}
            transition={SOFT}
            className="flex min-h-0 flex-1 flex-col"
          >
            {/* header */}
            <div className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-4">
              <div className="min-w-0">
                <div className="flex items-center gap-2 text-[11.5px] font-semibold text-ink-3">
                  <span className="tabular">{thread.taskKey}</span>
                  <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 ${TONE[status.tone].chip}`}>
                    <span className="h-1.5 w-1.5 rounded-full" style={{ background: TONE[status.tone].deep }} />
                    {status.title}
                  </span>
                </div>
                <h3 className="mt-1 truncate font-display text-[20px] font-bold tracking-[-0.02em]">{thread.taskTitle}</h3>
              </div>
              <div className="ml-auto flex items-center gap-3">
                <AvatarStack ids={participants} size={28} max={4} />
                <motion.button
                  type="button"
                  whileTap={{ scale: 0.94 }}
                  className="flex h-9 items-center gap-1.5 rounded-[13px] border border-line-strong px-3 text-[12.5px] font-semibold text-ink-2 hover:text-ink"
                >
                  <ExternalLink size={14} />
                  Open task
                </motion.button>
              </div>
            </div>

            <AiSummary key={thread.id} text={thread.summary} count={thread.messages.length} people={participants.length - 1} onDraft={() => draftReply(thread.draft)} drafting={drafting} />

            {/* messages */}
            <div ref={scrollRef} className="soft-scroll min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-5 [mask-image:linear-gradient(to_bottom,transparent,#000_28px)]">
              <div className="flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.1em] text-ink-3">
                <span className="h-px flex-1 bg-line" />
                Conversation
                <span className="h-px flex-1 bg-line" />
              </div>
              <AnimatePresence initial={true}>
                {messages.map((m, i) => (
                  <Message key={`${thread.id}-${i}`} msg={m} delay={i < thread.messages.length ? 0.2 + i * 0.12 : 0} />
                ))}
              </AnimatePresence>
              {thread.typing && isTyping ? <Typing who={thread.typing} /> : null}
            </div>

            {/* composer */}
            <div className="border-t border-line px-5 pb-4 pt-3">
              <div className="mb-2.5 flex flex-wrap gap-1.5">
                {QUICK_REPLIES.map((q, i) => (
                  <motion.button
                    key={q}
                    type="button"
                    onClick={() => send(q)}
                    initial={reduce ? false : { opacity: 0, y: 10, scale: 0.8 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    whileHover={{ y: -2, rotate: i % 2 ? 1.5 : -1.5 }}
                    whileTap={{ scale: 0.92 }}
                    transition={{ ...BOUNCY, delay: 0.5 + i * 0.06 }}
                    className={`rounded-full px-3 py-1 text-[12px] font-semibold ${["bg-mint text-mint-ink", "bg-peach text-peach-ink", "bg-sky text-sky-ink"][i % 3]}`}
                  >
                    {q}
                  </motion.button>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  send(draft);
                }}
                className={`flex items-center gap-2 rounded-[20px] border py-1.5 pl-4 pr-1.5 transition-colors focus-within:border-lilac-deep/50 focus-within:bg-white ${drafting ? "border-lilac-deep/50 bg-lilac/30" : "border-line-strong bg-canvas/40"}`}
              >
                <input
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  aria-label="Reply"
                  placeholder={drafting ? "Kanbo AI is drafting…" : `Reply to ${PEOPLE[thread.from].first}…`}
                  className="min-w-0 flex-1 bg-transparent text-[13.5px] text-ink outline-none placeholder:text-ink-3"
                />
                {[<AtSign key="a" size={16} />, <Paperclip key="p" size={16} />, <Smile key="s" size={16} />].map((icon, i) => (
                  <button key={i} type="button" aria-label={["Mention", "Attach file", "Emoji"][i]} className="hidden h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-white hover:text-ink sm:grid">
                    {icon}
                  </button>
                ))}
                <motion.button
                  type="submit"
                  aria-label="Send reply"
                  whileHover={{ scale: 1.05, rotate: -3 }}
                  whileTap={{ scaleX: 1.15, scaleY: 0.85 }}
                  transition={BOUNCY}
                  className="flex h-9 items-center gap-1.5 rounded-[14px] bg-ink px-3.5 text-[13px] font-semibold text-white"
                >
                  Send
                  <SendHorizontal size={14} />
                </motion.button>
              </form>
            </div>
          </motion.div>
        </AnimatePresence>
      </motion.section>
    </div>
  );
}

function Message({ msg, delay }: { msg: Msg; delay: number }) {
  const reduce = useReducedMotion();
  const mine = msg.from === ME;
  const p = PEOPLE[msg.from];
  return (
    <motion.div
      layout
      initial={reduce ? false : { opacity: 0, y: 16, scale: 0.85 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ ...BOUNCY, delay, opacity: { duration: 0.2, delay } }}
      style={{ originX: mine ? 1 : 0, originY: 1 }}
      className={`flex gap-2.5 ${mine ? "flex-row-reverse" : ""}`}
    >
      <Avatar id={msg.from} size={32} />
      <div className={`flex max-w-[78%] flex-col ${mine ? "items-end" : "items-start"}`}>
        <div className="flex items-baseline gap-2 px-1 text-[12px]">
          <span className="font-semibold">{mine ? "You" : p.first}</span>
          <span className="text-[11px] text-ink-3">{msg.time}</span>
        </div>
        <div
          className={`mt-1 rounded-[20px] px-3.5 py-2.5 text-[13.5px] leading-[1.45] ${
            mine ? "rounded-tr-md bg-ink text-white" : "rounded-tl-md bg-canvas text-ink"
          }`}
        >
          {msg.text.split(/(@\w+)/g).map((part, i) =>
            part.startsWith("@") ? (
              <span key={i} className={`rounded-md px-1 font-semibold ${mine ? "bg-white/15" : "bg-lilac text-lilac-ink"}`}>
                {part}
              </span>
            ) : (
              <span key={i}>{part}</span>
            ),
          )}
        </div>
        {msg.attachment ? <Attachment name={msg.attachment.name} size={msg.attachment.size} /> : null}
      </div>
    </motion.div>
  );
}

function Attachment({ name, size }: { name: string; size: string }) {
  const image = name.endsWith(".png") || name.endsWith(".fig");
  return (
    <motion.div whileHover={{ y: -2, rotate: -0.6 }} transition={BOUNCY} className="mt-2 flex w-[280px] items-center gap-3 rounded-[18px] border border-line bg-white p-2 pr-3 shadow-[0_6px_16px_-12px_rgba(35,33,43,.4)]">
      {image ? <SettingsThumb /> : (
        <span className="grid h-12 w-12 place-items-center rounded-[12px] bg-butter text-butter-ink">
          <FileText size={18} />
        </span>
      )}
      <div className="min-w-0 flex-1 leading-tight">
        <div className="truncate text-[12.5px] font-semibold">{name}</div>
        <div className="mt-0.5 text-[11px] text-ink-3">{size}</div>
      </div>
      <button type="button" aria-label={`Download ${name}`} className="grid h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-canvas hover:text-ink">
        <Download size={15} />
      </button>
    </motion.div>
  );
}

/** Tiny phone mock of the notification settings screen (pure CSS). */
function SettingsThumb() {
  return (
    <div className="relative h-[58px] w-[76px] shrink-0 overflow-hidden rounded-[12px] bg-gradient-to-br from-sky to-lilac">
      <div className="absolute left-1/2 top-2 h-[64px] w-[40px] -translate-x-1/2 rounded-[8px] border-[1.5px] border-ink bg-white px-1 pt-1.5">
        {[1, 0, 1, 1].map((on, i) => (
          <div key={i} className="mb-[3px] flex items-center justify-between">
            <span className="h-[3px] w-3.5 rounded-full bg-ink/40" />
            <span className={`flex h-[6px] w-[11px] items-center rounded-full p-px ${on ? "justify-end bg-mint-deep" : "bg-ink/20"}`}>
              <span className="h-1 w-1 rounded-full bg-white" />
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

function Typing({ who }: { who: PersonId }) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, y: 10, scale: 0.9 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ ...BOUNCY, delay: 0.7 }}
      style={{ originX: 0 }}
      className="flex items-center gap-2.5"
    >
      <Avatar id={who} size={32} />
      <span className="flex h-9 items-center rounded-[18px] rounded-tl-md bg-canvas px-3.5">
        <TypingDots color="#5D5869" size={6} />
      </span>
      <span className="text-[11.5px] font-medium text-ink-3">{PEOPLE[who].first} is typing…</span>
    </motion.div>
  );
}

/** AI summary — a gradient-bordered card whose text streams in word by word, with a light sweep. */
function AiSummary({ text, count, people, onDraft, drafting }: { text: string; count: number; people: number; onDraft: () => void; drafting: boolean }) {
  const reduce = useReducedMotion();
  const words = text.split(" ");
  const [n, setN] = useState(reduce ? words.length : 0);
  useEffect(() => {
    if (reduce) return;
    let i = 0;
    let id = 0;
    const start = window.setTimeout(() => {
      id = window.setInterval(() => {
        i += 1;
        setN(i);
        if (i >= words.length) window.clearInterval(id);
      }, 38);
    }, 450);
    return () => {
      window.clearTimeout(start);
      window.clearInterval(id);
    };
  }, [reduce, words.length]);
  const streaming = n < words.length;
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, y: 12, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ ...JELLY, delay: 0.2 }}
      className="ai-border relative mx-5 mt-4 overflow-hidden rounded-[20px] shadow-[0_14px_30px_-20px_rgba(90,60,194,.6)]"
    >
      <div aria-hidden="true" className="mesh-soft absolute inset-0 opacity-80" />
      {streaming && !reduce ? (
        <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 left-0 w-1/3 animate-[shimmer_1.6s_ease-in-out_infinite] bg-gradient-to-r from-transparent via-white/80 to-transparent" />
      ) : null}
      <div className="relative flex items-start gap-3 p-3.5">
        <MiniOrb active={streaming} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="bg-gradient-to-r from-lilac-deep via-peach-deep to-sky-deep bg-clip-text text-[11px] font-bold uppercase tracking-[0.12em] text-transparent">AI summary</span>
            <span className="text-[11px] font-medium text-ink-3">
              {count} messages · {people} people
            </span>
          </div>
          <p className="mt-1 min-h-[40px] text-[13px] leading-[1.5] text-ink" aria-label={text}>
            <span aria-hidden="true">
              {words.slice(0, n).join(" ")}
              {streaming ? <span className="ml-0.5 inline-block h-[13px] w-[6px] translate-y-[2px] rounded-sm bg-lilac-deep/70" /> : null}
            </span>
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <motion.button
              type="button"
              onClick={onDraft}
              disabled={drafting}
              whileHover={{ y: -1.5 }}
              whileTap={{ scale: 0.94 }}
              transition={BOUNCY}
              className="flex h-7 items-center gap-1.5 rounded-full bg-ink px-2.5 text-[11.5px] font-semibold text-white shadow-[0_6px_12px_-6px_rgba(35,33,43,.6)] disabled:opacity-70"
            >
              <Wand2 size={12} />
              {drafting ? "Drafting…" : "Draft reply"}
            </motion.button>
            {["Create subtask", "Mark resolved"].map((c) => (
              <motion.button key={c} type="button" whileHover={{ y: -1.5 }} whileTap={{ scale: 0.94 }} transition={BOUNCY} className="h-7 rounded-full bg-white/80 px-2.5 text-[11.5px] font-semibold text-ink-2 hover:text-ink">
                {c}
              </motion.button>
            ))}
          </div>
        </div>
      </div>
    </motion.div>
  );
}

function MiniOrb({ active }: { active: boolean }) {
  return (
    <span className="relative mt-0.5 grid h-9 w-9 shrink-0 place-items-center" aria-hidden="true">
      <span className="absolute -inset-2 rounded-full" style={{ background: "radial-gradient(closest-side, rgba(226,217,255,.9), rgba(226,217,255,0))" }} />
      <span className={`absolute inset-0 rounded-full ${active ? "animate-spin-slow" : ""}`} style={{ background: "conic-gradient(from 0deg, #8A68EE, #F08B5E, #4F8FEA, #2F9A63, #8A68EE)", animationDuration: "2.4s" }} />
      <span className="absolute inset-[3px] animate-breathe rounded-full" style={{ background: "radial-gradient(circle at 35% 30%, #fff, #FFD6C2 35%, #B8A0FF 75%)" }} />
    </span>
  );
}
