"use client";

import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AtSign, CheckCheck, Download, FileText, Paperclip, PenSquare, Send, Sparkles, Users } from "lucide-react";
import { api, AppUser, formatDate, Task } from "@/lib/client-types";
import { Avatar, AvatarStack, Button, Empty, Field, inputClass, Modal, Spinner } from "./ui";

type ThreadSummary = { id: string; projectId: string | null; taskId: string | null; taskKey: string | null; taskTitle: string | null; title: string; status: string; updatedAt: string; lastMessage: string | null; lastSender: string | null; unread: number; participants: string[] };
type Message = { id: string; body: string; createdAt: string; senderId: string; senderName: string; senderTone: AppUser["tone"] };
type ThreadDetail = { thread: ThreadSummary & { projectName: string | null }; messages: Message[]; participants: AppUser[]; attachments: { id: string; messageId: string; name: string; mimeType: string; size: number }[] };

export function InboxView({ projectId, currentUser, users, tasks, initialThreadId, onOpenTask, notify }: { projectId: string; currentUser: AppUser; users: AppUser[]; tasks: Task[]; initialThreadId?: string | null; onOpenTask: (id: string) => void; notify: (message: string) => void }) {
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [selected, setSelected] = useState<string | null>(initialThreadId ?? null);

  useEffect(() => {
    if (initialThreadId) setSelected(initialThreadId);
  }, [initialThreadId]);
  const [detail, setDetail] = useState<ThreadDetail | null>(null);
  const [filter, setFilter] = useState<"All" | "Unread">("All");
  const [loading, setLoading] = useState(true);
  const [draft, setDraft] = useState("");
  const [compose, setCompose] = useState(false);
  const [aiText, setAiText] = useState<{ text: string; provider: string; mode: string } | null>(null);
  const [aiPending, setAiPending] = useState(false);
  const [attachmentIds, setAttachmentIds] = useState<string[]>([]);
  const [uploading, setUploading] = useState(false);
  const messagesEnd = useRef<HTMLDivElement>(null);

  const loadThreads = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const result = await api<{ threads: ThreadSummary[] }>(`/api/threads?projectId=${projectId}`);
      setThreads(result.threads);
      setSelected((current) => current && result.threads.some((thread) => thread.id === current) ? current : result.threads[0]?.id ?? null);
    } catch (reason) {
      if (!quiet) notify(reason instanceof Error ? reason.message : "โหลดข้อความไม่สำเร็จ");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, [projectId, notify]);

  const loadThread = useCallback(async (threadId: string | null, quiet = false) => {
    if (!threadId) { setDetail(null); return; }
    try {
      const result = await api<ThreadDetail>(`/api/threads/${threadId}`);
      setDetail(result);
      setAiText(null);
      if (!quiet) requestAnimationFrame(() => messagesEnd.current?.scrollIntoView({ behavior: "smooth" }));
    } catch (reason) {
      if (!quiet) notify(reason instanceof Error ? reason.message : "โหลดบทสนทนาไม่สำเร็จ");
    }
  }, [notify]);

  useEffect(() => { loadThreads(); }, [loadThreads]);
  useEffect(() => { loadThread(selected); }, [selected, loadThread]);
  useEffect(() => {
    const timer = window.setInterval(() => { loadThreads(true); if (selected) loadThread(selected, true); }, 5000);
    return () => window.clearInterval(timer);
  }, [loadThreads, loadThread, selected]);

  const visible = useMemo(() => threads.filter((thread) => filter === "All" || thread.unread > 0), [threads, filter]);
  const unreadTotal = threads.reduce((sum, thread) => sum + thread.unread, 0);

  async function send(text = draft) {
    if (!selected || !text.trim()) return;
    try {
      await api(`/api/threads/${selected}/messages`, { method: "POST", body: JSON.stringify({ body: text.trim(), attachmentIds }) });
      setDraft("");
      setAttachmentIds([]);
      await Promise.all([loadThread(selected, true), loadThreads(true)]);
      requestAnimationFrame(() => messagesEnd.current?.scrollIntoView({ behavior: "smooth" }));
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ส่งข้อความไม่สำเร็จ");
    }
  }

  async function runAi(mode: "summary" | "draft") {
    if (!selected) return;
    setAiPending(true);
    try {
      const result = await api<{ text: string; provider: string }>("/api/ai/thread", { method: "POST", body: JSON.stringify({ threadId: selected, mode }) });
      if (mode === "draft") { setDraft(result.text); setAiText(null); }
      else setAiText({ ...result, mode });
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ประมวลผลข้อความไม่สำเร็จ");
    } finally {
      setAiPending(false);
    }
  }

  async function upload(file: File | undefined) {
    if (!file) return;
    setUploading(true);
    try {
      const body = new FormData();
      body.set("file", file);
      const result = await api<{ id: string }>("/api/uploads", { method: "POST", body });
      setAttachmentIds((ids) => [...ids, result.id]);
      notify("แนบไฟล์แล้ว กดส่งเพื่อส่งข้อความ");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "อัปโหลดไม่สำเร็จ");
    } finally {
      setUploading(false);
    }
  }

  async function discardPendingAttachments() {
    const pending = attachmentIds;
    setAttachmentIds([]);
    const outcomes = await Promise.allSettled(pending.map((id) => api(`/api/files/${id}`, { method: "DELETE" })));
    if (outcomes.some((outcome) => outcome.status === "rejected")) notify("ลบไฟล์แนบบางรายการไม่สำเร็จ");
  }

  return <div className="grid h-full min-h-0 grid-cols-1 gap-4 p-4 sm:px-7 lg:grid-cols-[350px_minmax(0,1fr)]">
    <section className="flex min-h-0 flex-col overflow-hidden rounded-[24px] border border-line bg-white">
      <div className="flex items-center gap-2 border-b border-line px-4 py-3"><h2 className="font-display text-lg font-bold">Inbox</h2>{unreadTotal > 0 && <span className="rounded-full bg-peach px-2 py-0.5 text-[11px] font-bold text-peach-ink">{unreadTotal} ใหม่</span>}<Button className="ml-auto min-h-8 px-2.5" onClick={() => setCompose(true)}><PenSquare size={14} />เขียน</Button></div>
      <div className="flex gap-1 border-b border-line px-3 py-2">{(["All", "Unread"] as const).map((item) => <button key={item} onClick={() => setFilter(item)} className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${filter === item ? "bg-lilac text-lilac-ink" : "text-ink-3"}`}>{item === "All" ? "ทั้งหมด" : "ยังไม่อ่าน"}</button>)}</div>
      <div className="soft-scroll min-h-0 flex-1 overflow-y-auto p-2">{loading ? <Spinner /> : visible.length === 0 ? <p className="p-6 text-center text-sm text-ink-3">ไม่มีบทสนทนา</p> : visible.map((thread) => <button key={thread.id} onClick={() => setSelected(thread.id)} className={`relative block w-full rounded-[18px] px-3 py-3 text-left ${selected === thread.id ? "bg-lilac/45" : "hover:bg-canvas"}`}><span className="flex items-center gap-2"><span className={`truncate text-[13px] ${thread.unread ? "font-bold" : "font-semibold"}`}>{thread.title}</span>{thread.unread > 0 && <span className="ml-auto h-2 w-2 shrink-0 rounded-full bg-peach-deep" />}</span><span className="mt-1 flex items-center gap-1.5 text-[11px] text-ink-3">{thread.taskKey && <span className="rounded bg-white px-1.5 py-0.5 font-bold">{thread.taskKey}</span>}<span>{new Date(thread.updatedAt).toLocaleString("th-TH", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</span></span><span className="mt-1 line-clamp-2 block text-xs leading-5 text-ink-3">{thread.lastSender ? `${thread.lastSender}: ` : ""}{thread.lastMessage}</span></button>)}</div>
    </section>

    <section className="flex min-h-[520px] min-w-0 flex-col overflow-hidden rounded-[24px] border border-line bg-white lg:min-h-0">
      {!detail ? <div className="grid flex-1 place-items-center"><Empty title="เลือกบทสนทนา" body="หรือเริ่มบทสนทนาใหม่กับทีม" action={<Button variant="primary" onClick={() => setCompose(true)}><PenSquare size={15} />เขียนข้อความ</Button>} /></div> : <>
        <header className="flex flex-wrap items-center gap-3 border-b border-line px-5 py-3.5"><div className="min-w-0"><div className="flex items-center gap-2 text-[11px] text-ink-3">{detail.thread.taskKey && <span className="rounded-md bg-lilac px-1.5 py-0.5 font-bold text-lilac-ink">{detail.thread.taskKey}</span>}<span>{detail.thread.projectName}</span></div><h3 className="mt-0.5 truncate font-display text-lg font-bold">{detail.thread.title}</h3></div><div className="ml-auto flex items-center gap-2"><AvatarStack users={detail.participants} size={28} />{detail.thread.taskId && <Button onClick={() => onOpenTask(detail.thread.taskId!)}>เปิดงาน</Button>}</div></header>
        <div className="flex flex-wrap items-center gap-2 border-b border-line bg-canvas/40 px-5 py-2"><Button className="min-h-8 px-2.5" onClick={() => runAi("summary")} disabled={aiPending}><Sparkles size={13} />{aiPending ? "กำลังประมวลผล…" : "สรุปบทสนทนา"}</Button><Button className="min-h-8 px-2.5" onClick={() => runAi("draft")} disabled={aiPending}><PenSquare size={13} />ร่างคำตอบ</Button><span className="ml-auto text-[10px] text-ink-3">AI จะทำงานเมื่อตั้งค่าเซิร์ฟเวอร์แล้ว</span></div>
        {aiText && <div className="mx-5 mt-4 rounded-[16px] border border-lilac-deep/20 bg-lilac/30 p-3.5"><div className="flex items-center gap-2 text-[11px] font-bold text-lilac-ink"><Sparkles size={13} />{aiText.provider === "ai" ? "AI Summary" : "สรุปแบบ Extractive"}</div><p className="mt-1.5 whitespace-pre-wrap text-sm leading-6">{aiText.text}</p></div>}
        <div className="soft-scroll min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-5">{detail.messages.map((message) => { const mine = message.senderId === currentUser.id; const files = detail.attachments.filter((file) => file.messageId === message.id); return <div key={message.id} className={`flex gap-2.5 ${mine ? "flex-row-reverse" : ""}`}><Avatar name={message.senderName} tone={message.senderTone} size={30} /><div className={`flex max-w-[80%] flex-col ${mine ? "items-end" : "items-start"}`}><div className="flex items-center gap-2 px-1 text-[11px]"><span className="font-semibold">{mine ? "คุณ" : message.senderName}</span><span className="text-ink-3">{new Date(message.createdAt).toLocaleString("th-TH", { hour: "2-digit", minute: "2-digit", day: "numeric", month: "short" })}</span></div><div className={`mt-1 whitespace-pre-wrap rounded-[18px] px-3.5 py-2.5 text-[13px] leading-6 ${mine ? "rounded-tr-md bg-ink text-white" : "rounded-tl-md bg-canvas"}`}>{message.body}</div>{files.map((file) => <a key={file.id} href={`/api/files/${file.id}`} className="mt-1 flex items-center gap-2 rounded-xl border border-line bg-white px-3 py-2 text-xs"><FileText size={13} />{file.name}<span className="text-ink-3">{Math.ceil(file.size / 1024)} KB</span><Download size={12} /></a>)}</div></div>; })}<div ref={messagesEnd} /></div>
        <div className="border-t border-line p-4"><div className="mb-2 flex flex-wrap gap-1.5">{["รับทราบครับ/ค่ะ", "ดำเนินการให้แล้ว", "ขอซิงก์ตอน 14:00"].map((quick) => <button key={quick} onClick={() => send(quick)} className="rounded-full bg-canvas px-3 py-1 text-[11px] font-semibold text-ink-2 hover:bg-lilac/40">{quick}</button>)}</div>{attachmentIds.length > 0 && <div className="mb-2 flex items-center gap-2 text-xs text-lilac-ink"><Paperclip size={12} />แนบไฟล์ {attachmentIds.length} ไฟล์ <button type="button" onClick={discardPendingAttachments} className="underline">ยกเลิก</button></div>}<form onSubmit={(event) => { event.preventDefault(); send(); }} className="flex items-center gap-2 rounded-[18px] border border-line-strong bg-canvas/40 p-1.5 pl-3 focus-within:border-lilac-deep focus-within:bg-white"><input value={draft} onChange={(event) => setDraft(event.target.value)} className="min-w-0 flex-1 bg-transparent text-sm outline-none" placeholder="พิมพ์ข้อความ…" aria-label="ข้อความ" /><label className="grid h-9 w-9 cursor-pointer place-items-center rounded-xl text-ink-3 hover:bg-white" title="แนบไฟล์">{uploading ? <span className="h-4 w-4 animate-spin rounded-full border-2 border-ink/20 border-t-ink" /> : <Paperclip size={16} />}<input type="file" className="hidden" disabled={uploading} onChange={(event) => upload(event.target.files?.[0])} /></label><Button variant="primary" type="submit" disabled={!draft.trim() && !attachmentIds.length}>ส่ง<Send size={14} /></Button></form></div>
      </>}
    </section>
    {compose && <ComposeDialog projectId={projectId} users={users.filter((user) => user.id !== currentUser.id)} tasks={tasks} onClose={() => setCompose(false)} onCreated={async (threadId) => { setCompose(false); await loadThreads(); setSelected(threadId); notify("เริ่มบทสนทนาแล้ว"); }} notify={notify} />}
  </div>;
}

function ComposeDialog({ projectId, users, tasks, onClose, onCreated, notify }: { projectId: string; users: AppUser[]; tasks: Task[]; onClose: () => void; onCreated: (id: string) => void; notify: (message: string) => void }) {
  const [selected, setSelected] = useState<string[]>([]);
  const [pending, setPending] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected.length) return notify("เลือกผู้รับอย่างน้อยหนึ่งคน");
    setPending(true);
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await api<{ id: string }>("/api/threads", { method: "POST", body: JSON.stringify({ ...form, projectId, taskId: form.taskId || null, participantIds: selected }) });
      onCreated(result.id);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "สร้างบทสนทนาไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }
  return <Modal open onClose={onClose} title="เริ่มบทสนทนาใหม่"><form onSubmit={submit} className="space-y-4"><Field label="หัวข้อ"><input className={inputClass} name="title" required maxLength={300} autoFocus placeholder="เรื่องที่ต้องการคุย" /></Field><Field label="เชื่อมกับงาน (ไม่บังคับ)"><select className={inputClass} name="taskId" defaultValue=""><option value="">ไม่เชื่อมกับงาน</option>{tasks.map((task) => <option key={task.id} value={task.id}>{task.key} · {task.title}</option>)}</select></Field><Field label="ผู้รับ"><div className="flex max-h-40 flex-wrap gap-2 overflow-y-auto">{users.map((user) => <button type="button" key={user.id} onClick={() => setSelected((ids) => ids.includes(user.id) ? ids.filter((id) => id !== user.id) : [...ids, user.id])} className={`flex items-center gap-2 rounded-full border px-2.5 py-1.5 text-xs font-semibold ${selected.includes(user.id) ? "border-lilac-deep bg-lilac/40" : "border-line bg-white"}`}><Avatar name={user.name} tone={user.tone} size={22} />{user.name}</button>)}</div></Field><Field label="ข้อความแรก"><textarea className={inputClass} name="body" required minLength={1} maxLength={10_000} rows={5} placeholder="เขียนข้อความถึงทีม…" /></Field><div className="flex justify-end gap-2"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={pending}>{pending ? "กำลังส่ง…" : "เริ่มบทสนทนา"}</Button></div></form></Modal>;
}

export function InboxHint() {
  return <div className="flex items-center gap-2 text-xs text-ink-3"><Users size={13} /><AtSign size={13} /><CheckCheck size={13} />ข้อความซิงก์กับฐานข้อมูลทุก 5 วินาที</div>;
}

export function DateLabel({ date }: { date: string }) {
  return <span>{formatDate(date)}</span>;
}