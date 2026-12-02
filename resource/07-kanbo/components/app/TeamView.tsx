"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, CalendarDays, ChevronLeft, ChevronRight, Clock3, Plus, Users } from "lucide-react";
import { api, AppUser, formatDate, Task } from "@/lib/client-types";
import { Avatar, Button, Empty, Field, inputClass, Modal, Spinner } from "./ui";

type Member = { id: string; name: string; email: string; title: string; tone: AppUser["tone"]; capacityHours: number; role: string; presence: string; loggedMinutes: number; openTasks: number; assignedPoints: number };
type TeamData = { weekStart: string; members: Member[]; burndown: { date: string; remaining: number }[] };

export function TeamView({ projectId, users, tasks, notify }: { projectId: string; users: AppUser[]; tasks: Task[]; notify: (message: string) => void }) {
  const [weekStart, setWeekStart] = useState(startOfWeek(new Date()));
  const [data, setData] = useState<TeamData | null>(null);
  const [loading, setLoading] = useState(true);
  const [logOpen, setLogOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await api<TeamData>(`/api/team?projectId=${projectId}&weekStart=${weekStart}`));
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "โหลดข้อมูลทีมไม่สำเร็จ");
    } finally {
      setLoading(false);
    }
  }, [projectId, weekStart, notify]);

  useEffect(() => { load(); }, [load]);

  function shiftWeek(amount: number) {
    const date = new Date(`${weekStart}T00:00:00Z`);
    date.setUTCDate(date.getUTCDate() + amount * 7);
    setWeekStart(date.toISOString().slice(0, 10));
  }

  if (loading && !data) return <Spinner label="กำลังคำนวณภาระงาน…" />;
  if (!data) return null;
  const totalCapacity = data.members.reduce((sum, member) => sum + member.capacityHours * 60, 0);
  const totalLogged = data.members.reduce((sum, member) => sum + member.loggedMinutes, 0);
  const maxRemaining = Math.max(1, ...data.burndown.map((point) => point.remaining));

  return <div className="soft-scroll h-full overflow-y-auto p-4 sm:p-6">
    <div className="flex flex-wrap items-center gap-2"><div className="mr-auto"><h2 className="font-display text-xl font-bold">Team workload</h2><p className="text-xs text-ink-3">สัปดาห์ {formatDate(data.weekStart)} · คำนวณจากเวลาและงานจริง</p></div><Button onClick={() => shiftWeek(-1)} aria-label="สัปดาห์ก่อน"><ChevronLeft size={16} /></Button><Button onClick={() => setWeekStart(startOfWeek(new Date()))}>สัปดาห์นี้</Button><Button onClick={() => shiftWeek(1)} aria-label="สัปดาห์ถัดไป"><ChevronRight size={16} /></Button><Button variant="primary" onClick={() => setLogOpen(true)}><Clock3 size={15} />บันทึกเวลา</Button></div>

    <div className="mt-5 grid gap-3 sm:grid-cols-3"><Metric icon={<Users size={18} />} label="สมาชิก" value={`${data.members.length} คน`} note={`${data.members.filter((member) => member.presence !== "offline").length} ออนไลน์`} /><Metric icon={<Clock3 size={18} />} label="เวลาที่บันทึก" value={`${(totalLogged / 60).toFixed(1)} ชม.`} note={`จาก capacity ${(totalCapacity / 60).toFixed(0)} ชม.`} /><Metric icon={<Activity size={18} />} label="งานที่ยังเปิด" value={`${tasks.filter((task) => task.column !== "done").length} งาน`} note={`${tasks.filter((task) => task.column === "done").length} งานเสร็จแล้ว`} /></div>

    <section className="mt-5 overflow-hidden rounded-[22px] border border-line bg-white"><div className="overflow-x-auto"><table className="w-full min-w-[720px] border-collapse text-left"><thead><tr className="border-b border-line bg-canvas/50 text-[11px] uppercase tracking-wide text-ink-3"><th className="px-4 py-3 font-semibold">สมาชิก</th><th className="px-4 py-3 font-semibold">สถานะ</th><th className="px-4 py-3 font-semibold">งานเปิด / Points</th><th className="px-4 py-3 font-semibold">เวลาสัปดาห์นี้</th><th className="px-4 py-3 font-semibold"> Utilization</th></tr></thead><tbody>{data.members.map((member) => { const utilization = member.capacityHours ? Math.round((member.loggedMinutes / 60 / member.capacityHours) * 100) : 0; return <tr key={member.id} className="border-b border-line/70 last:border-0"><td className="px-4 py-3"><div className="flex items-center gap-3"><Avatar name={member.name} tone={member.tone} size={34} online={member.presence !== "offline"} /><div><div className="text-sm font-semibold">{member.name}</div><div className="text-[11px] text-ink-3">{member.title || member.role}</div></div></div></td><td className="px-4 py-3"><span className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${member.presence === "offline" ? "bg-ink/[0.06] text-ink-3" : "bg-mint text-mint-ink"}`}>{member.presence === "offline" ? "Offline" : "Online"}</span></td><td className="px-4 py-3 text-sm"><span className="font-semibold">{member.openTasks}</span> <span className="text-ink-3">งาน · {member.assignedPoints} pts</span></td><td className="px-4 py-3 text-sm font-semibold">{(member.loggedMinutes / 60).toFixed(1)} <span className="font-normal text-ink-3">/ {member.capacityHours} ชม.</span></td><td className="px-4 py-3"><div className="flex items-center gap-2"><div className="h-2 w-28 overflow-hidden rounded-full bg-ink/[0.07]"><div className={`h-full rounded-full ${utilization > 100 ? "bg-rose-deep" : utilization > 80 ? "bg-butter-deep" : "bg-mint-deep"}`} style={{ width: `${Math.min(100, utilization)}%` }} /></div><span className={`w-10 text-xs font-bold ${utilization > 100 ? "text-rose-ink" : "text-ink-2"}`}>{utilization}%</span></div></td></tr>; })}</tbody ></table></div></section>

    <section className="mt-5 rounded-[22px] border border-line bg-white p-5"><div className="flex items-center gap-2"><Activity size={17} /><h3 className="font-display font-bold">Burndown จากสถานะงานจริง</h3></div>{data.burndown.every((point) => point.remaining === maxRemaining) ? <p className="mt-4 text-sm text-ink-3">ยังไม่มีเหตุการณ์ปิดงานในสัปดาห์นี้ เมื่อย้ายงานไป Done กราฟจะอัปเดตจากสถานะจริง</p> : <div className="mt-5 flex h-48 items-end gap-2">{data.burndown.map((point) => <div key={point.date} className="flex h-full flex-1 flex-col justify-end gap-2"><span className="text-center text-[10px] font-bold text-ink-3">{point.remaining}</span><div className="rounded-t-[8px] bg-lilac-deep/75 transition-all" style={{ height: `${Math.max(3, (point.remaining / maxRemaining) * 100)}%` }} title={`${point.date}: ${point.remaining} points`} /><span className="text-center text-[10px] text-ink-3">{new Date(`${point.date}T00:00:00`).toLocaleDateString("th-TH", { weekday: "short" })}</span></div>)}</div>}</section>

    {logOpen && <TimeDialog projectId={projectId} tasks={tasks} weekStart={weekStart} onClose={() => setLogOpen(false)} onSaved={async () => { setLogOpen(false); await load(); notify("บันทึกเวลาแล้ว"); }} notify={notify} />}
  </div>;
}

function Metric({ icon, label, value, note }: { icon: React.ReactNode; label: string; value: string; note: string }) {
  return <div className="rounded-[20px] border border-white bg-white p-4"><div className="flex items-center gap-2 text-ink-3">{icon}<span className="text-xs font-semibold">{label}</span></div><div className="mt-2 font-display text-2xl font-bold">{value}</div><div className="mt-0.5 text-[11px] text-ink-3">{note}</div></div>;
}

function TimeDialog({ projectId, tasks, weekStart, onClose, onSaved, notify }: { projectId: string; tasks: Task[]; weekStart: string; onClose: () => void; onSaved: () => void; notify: (message: string) => void }) {
  const [pending, setPending] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await api("/api/team", { method: "POST", body: JSON.stringify({ ...form, projectId, minutes: Number(form.minutes), taskId: form.taskId || null }) });
      onSaved();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "บันทึกเวลาไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }
  return <Modal open onClose={onClose} title="บันทึกเวลาทำงาน"><form onSubmit={submit} className="space-y-4"><Field label="งาน"><select className={inputClass} name="taskId" defaultValue=""><option value="">ไม่ระบุงาน</option>{tasks.map((task) => <option key={task.id} value={task.id}>{task.key} · {task.title}</option>)}</select></Field><div className="grid gap-4 sm:grid-cols-2"><Field label="วันที่"><input className={inputClass} name="entryDate" type="date" required defaultValue={weekStart} /></Field><Field label="ระยะเวลา (นาที)" hint="อย่างน้อย 15 นาที"><input className={inputClass} name="minutes" type="number" min={15} max={1440} step={15} required defaultValue={60} /></Field></div><Field label="บันทึกช่วยจำ"><textarea className={inputClass} name="note" maxLength={500} placeholder="ทำอะไรไปบ้าง" /></Field><div className="flex justify-end gap-2"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={pending}>{pending ? "กำลังบันทึก…" : "บันทึกเวลา"}</Button></div></form></Modal>;
}

export function TeamEmpty() {
  return <Empty title="ยังไม่มีสมาชิก" body="เชิญทีมเพื่อเริ่มมอบหมายงาน" action={<Button variant="primary"><Plus size={15} />เชิญสมาชิก</Button>} />;
}

export function WeekLabel({ date }: { date: string }) {
  return <span className="inline-flex items-center gap-1"><CalendarDays size={13} />{formatDate(date)}</span>;
}

export { startOfWeek };
function startOfWeek(date: Date) {
  const result = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const day = result.getUTCDay() || 7;
  result.setUTCDate(result.getUTCDate() - day + 1);
  return result.toISOString().slice(0, 10);
}

// Keep the user type visible to generated declarations.
export type TeamUser = AppUser;
