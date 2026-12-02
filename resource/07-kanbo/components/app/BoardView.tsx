"use client";

import { useMemo, useState } from "react";
import { ArrowRight, Bug, Calendar, Check, CircleDashed, Eye, Flame, ListChecks, Loader, MessageCircle, Paperclip, Plus, Sparkles, UserRound, WandSparkles } from "lucide-react";
import { api, AppUser, Bootstrap, COLUMNS, ColumnId, formatDate, Task } from "@/lib/client-types";
import { Avatar, AvatarStack, Button, Empty, Tag } from "./ui";

type Plan = { summary: string; steps: string[]; provider: "ai" | "heuristic"; appliedMoves: number; appliedEstimates: number };

export function BoardView({ data, usersById, onOpenTask, onNewTask, onRefresh, notify }: {
  data: Bootstrap;
  usersById: Map<string, AppUser>;
  onlineIds: Set<string>;
  onOpenTask: (id: string) => void;
  onNewTask: (column: ColumnId) => void;
  onRefresh: () => void | Promise<void>;
  notify: (message: string) => void;
}) {
  const [filter, setFilter] = useState<"All" | "Mine" | "Bugs">("All");
  const [prompt, setPrompt] = useState("วางแผน sprint ถัดไปจาก backlog โดย учитывать capacity ของทีม");
  const [planning, setPlanning] = useState(false);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [dragging, setDragging] = useState<string | null>(null);

  const visible = useMemo(() => data.tasks.filter((task) => filter === "Mine" ? task.assignees.includes(data.user.id) : filter === "Bugs" ? task.tags.some((tag) => tag.toLowerCase() === "bug") : true), [data.tasks, data.user.id, filter]);

  async function moveTask(taskId: string, column: ColumnId, position: number) {
    try {
      await api(`/api/tasks/${taskId}`, { method: "PATCH", body: JSON.stringify({ column, position }) });
      await onRefresh();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ย้ายงานไม่สำเร็จ");
    }
  }

  function drop(event: React.DragEvent, column: ColumnId, index?: number) {
    event.preventDefault();
    event.stopPropagation();
    const taskId = event.dataTransfer.getData("text/task-id") || dragging;
    setDragging(null);
    if (!taskId) return;
    const items = visible.filter((task) => task.column === column).sort((a, b) => a.position - b.position);
    const targetIndex = index ?? items.length;
    let position: number;
    if (!items.length) position = Date.now();
    else if (targetIndex <= 0) position = items[0].position - 1000;
    else if (targetIndex >= items.length) position = items[items.length - 1].position + 1000;
    else position = (items[targetIndex - 1].position + items[targetIndex].position) / 2;
    if (items[targetIndex]?.id === taskId) return;
    moveTask(taskId, column, position);
  }

  async function runPlan() {
    if (!data.project || prompt.trim().length < 3) return;
    setPlanning(true);
    try {
      const result = await api<Plan>("/api/ai/plan", { method: "POST", body: JSON.stringify({ projectId: data.project.id, prompt }) });
      setPlan(result);
      await onRefresh();
      notify(result.provider === "ai" ? "AI วางแผนและปรับงานแล้ว" : "Planner วางแผนจากข้อมูลจริงแล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "วางแผนไม่สำเร็จ");
    } finally {
      setPlanning(false);
    }
  }

  return (
    <div className="soft-scroll h-full overflow-y-auto px-4 pb-8 pt-4 sm:px-7">
      <section className="clay-panel relative overflow-hidden rounded-[26px] border border-white/90 p-4 sm:p-5">
        <div className="mesh-copilot absolute inset-0 opacity-80" />
        <div className="relative flex flex-col gap-4 lg:flex-row lg:items-center">
          <div className="flex min-w-0 flex-1 items-start gap-3">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-[16px] bg-ink text-white"><WandSparkles size={20} /></span>
            <div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><h2 className="font-display text-lg font-bold">Sprint planner</h2><span className="rounded-full bg-white/75 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-lilac-ink">{process.env.NEXT_PUBLIC_AI_LABEL || "AI / Heuristic"}</span></div><p className="mt-1 text-xs leading-5 text-ink-2">วิเคราะห์งานจริง ประเมินงานที่ยังไม่มีคะแนน และย้ายงานเข้า sprint ตาม capacity</p></div>
          </div>
          <div className="flex w-full gap-2 lg:max-w-xl"><input value={prompt} onChange={(event) => setPrompt(event.target.value)} onKeyDown={(event) => event.key === "Enter" && runPlan()} className="min-w-0 flex-1 rounded-[15px] border border-white bg-white/90 px-4 py-2.5 text-sm outline-none focus:border-lilac-deep" placeholder="บอกเป้าหมายของ sprint…" /><Button variant="primary" onClick={runPlan} disabled={planning}><Sparkles size={15} />{planning ? "กำลังวางแผน…" : "วางแผน"}</Button></div>
        </div>
        {plan && <div className="relative mt-4 rounded-[18px] bg-white/80 p-4"><div className="flex flex-wrap items-center gap-2"><span className="text-xs font-bold text-lilac-ink">{plan.provider === "ai" ? "สร้างโดย AI" : "สร้างโดย built-in planner"}:</span><span className="text-xs text-ink-3">ย้าย {plan.appliedMoves} งาน · ประเมิน {plan.appliedEstimates} งาน</span></div><p className="mt-1.5 text-sm leading-6">{plan.summary}</p><div className="mt-2 flex flex-wrap gap-1.5">{plan.steps.map((step, index) => <span key={index} className="inline-flex items-center gap-1 rounded-full bg-mint px-2.5 py-1 text-[11px] font-semibold text-mint-ink"><Check size={11} />{step}</span>)}</div></div>}
      </section>

      <div className="mb-4 mt-5 flex flex-wrap items-center gap-2">
        <div className="flex rounded-[14px] border border-line bg-white p-1">{(["All", "Mine", "Bugs"] as const).map((item) => <button key={item} onClick={() => setFilter(item)} className={`flex items-center gap-1.5 rounded-[10px] px-3 py-1.5 text-xs font-semibold ${filter === item ? "bg-ink text-white" : "text-ink-3 hover:text-ink"}`}>{item === "Mine" && <UserRound size={13} />}{item === "Bugs" && <Bug size={13} />}{item === "All" ? "ทั้งหมด" : item === "Mine" ? "ของฉัน" : "บั๊ก"}</button>)}</div>
        <span className="text-xs text-ink-3">{visible.length} งาน · ลากการ์ดเพื่อเปลี่ยนสถานะ</span>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 2xl:grid-cols-4">
        {COLUMNS.map((column) => {
          const items = visible.filter((task) => task.column === column.id).sort((a, b) => a.position - b.position);
          return <section key={column.id} onDragOver={(event) => event.preventDefault()} onDrop={(event) => drop(event, column.id)} className="flex min-h-64 flex-col rounded-[24px] border border-white/70 bg-white/35 p-2.5">
            <header className="flex items-center gap-2 px-1.5 pb-2.5 pt-1"><span className="grid h-7 w-7 place-items-center rounded-full bg-white" style={{ color: column.tone === "sky" ? "#4F8FEA" : column.tone === "butter" ? "#D9A62B" : column.tone === "mint" ? "#2F9A63" : "#8A68EE"}}>{column.id === "backlog" ? <CircleDashed size={15} /> : column.id === "progress" ? <Loader size={15} /> : column.id === "review" ? <Eye size={15} /> : <Check size={15} />}</span><h3 className="font-display text-[15px] font-bold">{column.title}</h3><span className="grid h-6 min-w-6 place-items-center rounded-full bg-white px-1.5 text-xs font-bold text-ink-2">{items.length}</span><button onClick={() => onNewTask(column.id)} className="ml-auto grid h-7 w-7 place-items-center rounded-full text-ink-3 hover:bg-white hover:text-ink" aria-label={`เพิ่มงานใน ${column.title}`}><Plus size={15} /></button></header>
            <div className="flex flex-1 flex-col gap-2.5">
              {items.map((task, index) => <TaskCard key={task.id} task={task} users={task.assignees.map((id) => usersById.get(id)).filter(Boolean) as AppUser[]} editing={data.presence.find((presence) => presence.taskId === task.id && presence.userId !== data.user.id)?.name} onDragStart={() => setDragging(task.id)} onDrop={(event) => drop(event, column.id, index)} onOpen={() => onOpenTask(task.id)} onAdvance={column.id !== "done" ? () => moveTask(task.id, COLUMNS[COLUMNS.findIndex((item) => item.id === column.id) + 1].id, Date.now()) : undefined} />)}
              {items.length === 0 && <div className="grid min-h-28 flex-1 place-items-center rounded-[18px] border-2 border-dashed border-ink/10 text-xs text-ink-3">วางงานที่นี่</div>}
            </div>
          </section>;
        })}
      </div>
    </div>
  );
}

function TaskCard({ task, users, editing, onDragStart, onDrop, onOpen, onAdvance }: { task: Task; users: AppUser[]; editing?: string; onDragStart: () => void; onDrop: (event: React.DragEvent) => void; onOpen: () => void; onAdvance?: () => void }) {
  const priorityColor = task.priority === "urgent" ? "text-rose-ink bg-rose" : "text-peach-ink bg-peach";
  return <article draggable onDragStart={(event) => { event.dataTransfer.setData("text/task-id", task.id); event.dataTransfer.effectAllowed = "move"; onDragStart(); }} onDragOver={(event) => event.preventDefault()} onDrop={onDrop} onClick={onOpen} className="clay group cursor-grab rounded-[19px] border border-white bg-gradient-to-b from-white to-[#FFFCFA] p-3.5 active:cursor-grabbing">
    <div className="flex items-center gap-1.5"><span className="text-[10px] font-bold text-ink-3">{task.key}</span>{task.priority && <span className={`grid h-5 w-5 place-items-center rounded-full ${priorityColor}`} title={task.priority}><Flame size={11} /></span>}<span className="ml-auto flex gap-1">{task.tags.slice(0, 2).map((tag) => <Tag key={tag}>{tag}</Tag>)}</span></div>
    <h4 className="mt-2 text-[13.5px] font-semibold leading-[1.4]">{task.title}</h4>
    {editing && <div className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-lilac px-2 py-0.5 text-[10px] font-semibold text-lilac-ink"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-lilac-deep" />{editing} กำลังแก้ไข</div>}
    {task.checklist[1] > 0 && <div className="mt-3 flex items-center gap-2"><ListChecks size={13} className="text-ink-3" /><div className="flex flex-1 gap-0.5">{Array.from({ length: task.checklist[1] }).map((_, index) => <span key={index} className={`h-1.5 flex-1 rounded-full ${index < task.checklist[0] ? "bg-mint-deep" : "bg-ink/10"}`} />)}</div><span className="text-[10px] font-semibold text-ink-3">{task.checklist[0]}/{task.checklist[1]}</span></div>}
    <div className="mt-3 flex items-center gap-2 text-[10.5px] font-semibold text-ink-3">{task.dueDate && <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 ${task.dueTone === "late" ? "bg-rose text-rose-ink" : task.dueTone === "today" ? "bg-butter text-butter-ink" : "bg-ink/[0.05]"}`}><Calendar size={11} />{task.dueTone === "late" ? "เลยกำหนด · " : ""}{formatDate(task.dueDate)}</span>}{task.points != null && <span className="rounded-full bg-lilac px-2 py-0.5 text-lilac-ink">{task.points} pts</span>}<span className="ml-auto flex items-center gap-2">{task.comments > 0 && <span className="flex items-center gap-0.5"><MessageCircle size={11} />{task.comments}</span>}{task.files > 0 && <span className="flex items-center gap-0.5"><Paperclip size={11} />{task.files}</span>}</span></div>
    <div className="mt-3 flex items-center"><AvatarStack users={users} max={3} size={24} />{onAdvance && <button onClick={(event) => { event.stopPropagation(); onAdvance(); }} className="ml-auto grid h-7 w-7 place-items-center rounded-full bg-ink text-white opacity-0 transition group-hover:opacity-100 focus:opacity-100" aria-label={`ย้าย ${task.key} ไปขั้นถัดไป`}><ArrowRight size={13} /></button>}</div>
  </article>;
}

export function NoTasks({ onCreate }: { onCreate: () => void }) {
  return <Empty title="ยังไม่มีงาน" body="สร้างงานแรกหรือใช้ planner ช่วยแบ่งงาน" action={<Button variant="primary" onClick={onCreate}><Plus size={15} />สร้างงาน</Button>} />;
}