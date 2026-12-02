"use client";

import { useMemo, useState } from "react";
import { CalendarRange, ChevronLeft, ChevronRight, Diamond, Link2 } from "lucide-react";
import { COLUMNS, formatDate, Project, Task, TONE_HEX } from "@/lib/client-types";
import { Button, Empty, Tag } from "./ui";

export function TimelineView({ tasks, project, onOpenTask }: { tasks: Task[]; project: Project; onOpenTask: (id: string) => void }) {
  const [range, setRange] = useState<14 | 28>(14);
  const [offset, setOffset] = useState(0);
  const base = useMemo(() => {
    const initial = project.startDate ? new Date(`${project.startDate}T00:00:00Z`) : startOfWeek(new Date());
    initial.setUTCDate(initial.getUTCDate() + offset * range);
    return initial;
  }, [project.startDate, offset, range]);
  const days = useMemo(() => Array.from({ length: range }, (_, index) => new Date(base.getTime() + index * 86400_000)), [base, range]);
  const end = days[days.length - 1];
  const scheduled = tasks.filter((task) => task.startDate || task.dueDate).sort((a, b) => (a.startDate || a.dueDate || "").localeCompare(b.startDate || b.dueDate || ""));
  const unscheduled = tasks.filter((task) => !task.startDate && !task.dueDate);
  const today = new Date().toISOString().slice(0, 10);

  function position(task: Task) {
    const taskStart = task.startDate || task.dueDate!;
    const taskEnd = task.dueDate || task.startDate!;
    const startIndex = Math.floor((Date.parse(`${taskStart}T00:00:00Z`) - base.getTime()) / 86400_000);
    const endIndex = Math.floor((Date.parse(`${taskEnd}T00:00:00Z`) - base.getTime()) / 86400_000);
    const from = Math.max(0, startIndex);
    const to = Math.min(range - 1, Math.max(startIndex, endIndex));
    if (to < 0 || from >= range) return null;
    return { from, span: Math.max(1, to - from + 1) };
  }

  return <div className="soft-scroll h-full overflow-auto p-4 sm:p-6">
    <div className="mb-5 flex flex-wrap items-center gap-2"><div className="mr-auto"><h2 className="font-display text-xl font-bold">Timeline</h2><p className="text-xs text-ink-3">{formatDate(base.toISOString().slice(0, 10))} – {formatDate(end.toISOString().slice(0, 10))}</p></div><Button onClick={() => setOffset((value) => value - 1)} aria-label="ช่วงก่อนหน้า"><ChevronLeft size={16} /></Button><Button onClick={() => setOffset(0)}>วันนี้</Button><Button onClick={() => setOffset((value) => value + 1)} aria-label="ช่วงถัดไป"><ChevronRight size={16} /></Button><div className="flex rounded-[13px] border border-line bg-white p-1">{([14, 28] as const).map((value) => <button key={value} onClick={() => setRange(value)} className={`rounded-[9px] px-3 py-1.5 text-xs font-semibold ${range === value ? "bg-ink text-white" : "text-ink-3"}`}>{value / 7} สัปดาห์</button>)}</div></div>
    {scheduled.length === 0 ? <Empty title="ยังไม่มีงานในช่วงเวลานี้" body="กำหนดวันเริ่มและวันครบกำหนดในงานเพื่อให้แสดงบนไทม์ไลน์" /> : <div className="min-w-max overflow-hidden rounded-[22px] border border-line bg-white">
      <div className="grid" style={{ gridTemplateColumns: `230px repeat(${range}, 42px)` }}>
        <div className="sticky left-0 z-20 border-b border-r border-line bg-white px-4 py-3 text-xs font-bold text-ink-3">งาน</div>
        {days.map((day) => { const value = day.toISOString().slice(0, 10); return <div key={value} className={`border-b border-r border-line/70 px-1 py-2 text-center ${value === today ? "bg-lilac/50" : ""}`}><div className="text-[9px] uppercase text-ink-3">{day.toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" })}</div><div className={`text-xs font-bold ${value === today ? "text-lilac-ink" : ""}`}>{day.getUTCDate()}</div></div>; })}
        {scheduled.map((task) => { const bar = position(task); return <div key={task.id} className="contents">
          <button onClick={() => onOpenTask(task.id)} className="sticky left-0 z-10 flex min-h-[58px] items-center gap-2 border-b border-r border-line bg-white px-4 text-left hover:bg-canvas"><span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: TONE_HEX[COLUMNS.find((column) => column.id === task.column)!.tone] }} /><span className="min-w-0"><span className="block truncate text-xs font-semibold">{task.title}</span><span className="text-[10px] text-ink-3">{task.key} · {task.progress}%</span></span></button>
          <div className="relative col-span-full grid grid-cols-subgrid border-b border-line/60" style={{ gridColumn: `2 / span ${range}` }}>{days.map((day) => <div key={day.toISOString()} className={`min-h-[58px] border-r border-line/40 ${day.toISOString().slice(0, 10) === today ? "bg-lilac/15" : ""}`} />)}{bar && <button onClick={() => onOpenTask(task.id)} className="absolute inset-y-2 z-10 flex items-center overflow-hidden rounded-[11px] border border-white/80 px-2 text-left text-[10px] font-bold shadow-sm" style={{ left: `${bar.from * 42 + 3}px`, width: `${bar.span * 42 - 6}px`, background: TONE_HEX[COLUMNS.find((column) => column.id === task.column)!.tone] }} title={`${task.key}: ${task.title}`}>{task.column === "done" && <Diamond size={10} className="mr-1 shrink-0" />}<span className="truncate">{task.title}</span><span className="ml-auto shrink-0 pl-1">{task.progress}%</span></button>}</div>
        </div>; })}
      </div>
    </div>}
    {unscheduled.length > 0 && <section className="mt-6"><h3 className="font-display font-bold">งานที่ยังไม่กำหนดวันที่ ({unscheduled.length})</h3><div className="mt-3 flex flex-wrap gap-2">{unscheduled.map((task) => <button key={task.id} onClick={() => onOpenTask(task.id)} className="rounded-[14px] border border-line bg-white px-3 py-2 text-left text-xs hover:border-lilac-deep"><span className="font-bold">{task.key}</span> · {task.title}</button>)}</div></section>}
    <section className="mt-6"><h3 className="font-display font-bold">Dependencies</h3>{tasks.some((task) => task.dependencies.length) ? <div className="mt-3 space-y-2">{tasks.filter((task) => task.dependencies.length).map((task) => <div key={task.id} className="flex flex-wrap items-center gap-2 rounded-[14px] bg-white/70 px-3 py-2 text-xs"><Link2 size={13} className="text-ink-3" /><button onClick={() => onOpenTask(task.id)} className="font-bold hover:underline">{task.key}</button><span className="text-ink-3">รอ</span>{task.dependencies.map((dependency) => { const target = tasks.find((item) => item.id === dependency); return target ? <Tag key={dependency}>{target.key} · {target.title}</Tag> : null; })}</div>)}</div> : <p className="mt-2 text-xs text-ink-3">ยังไม่มีการเชื่อมงาน สามารถเพิ่มได้จากหน้ารายละเอียดงาน</p>}</section>
  </div>;
}

function startOfWeek(date: Date) {
  const result = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const day = result.getUTCDay() || 7;
  result.setUTCDate(result.getUTCDate() - day + 1);
  return result;
}

export function TimelineLegend() {
  return <div className="flex flex-wrap gap-2 text-xs text-ink-3"><CalendarRange size={14} /> สีของแถบแสดงสถานะงานปัจจุบัน</div>;
}