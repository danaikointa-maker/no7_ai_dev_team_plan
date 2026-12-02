"use client";

import { useEffect, useState } from "react";
import { FolderKanban, MessageSquare, Search, SquareCheckBig, X } from "lucide-react";
import { api } from "@/lib/client-types";
import { Empty, Spinner, Tag } from "./ui";

type Results = {
  tasks: { id: string; key: string; title: string; column: string; projectId: string; projectName: string }[];
  projects: { id: string; name: string; tone: string }[];
  messages: { id: string; body: string; threadId: string; threadTitle: string; senderName: string; projectId?: string }[];
};

export function SearchDialog({ onClose, onOpenTask, onOpenProject, onOpenThread }: { onClose: () => void; onOpenTask: (taskId: string, projectId: string) => void; onOpenProject: (projectId: string) => void; onOpenThread?: (threadId: string, projectId?: string) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Results | null>(null);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (query.trim().length < 2) { setResults(null); return; }
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        setResults(await api<Results>(`/api/search?q=${encodeURIComponent(query.trim())}`));
      } finally {
        setLoading(false);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);
  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);
  const empty = results && !results.tasks.length && !results.projects.length && !results.messages.length;
  return <div className="fixed inset-0 z-[60] bg-ink/35 p-4 pt-[10vh] backdrop-blur-sm" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <section role="dialog" aria-modal="true" aria-label="ค้นหา" className="mx-auto max-w-2xl overflow-hidden rounded-[24px] border border-white bg-sheet shadow-2xl">
      <div className="flex items-center gap-3 border-b border-line px-5"><Search size={19} className="text-ink-3" /><input autoFocus value={query} onChange={(event) => setQuery(event.target.value)} placeholder="ค้นหางาน โปรเจกต์ หรือข้อความ…" className="h-14 min-w-0 flex-1 bg-transparent text-sm outline-none" /><kbd className="rounded-md bg-ink/[0.06] px-2 py-1 text-[10px] text-ink-3">ESC</kbd><button type="button" aria-label="ปิดการค้นหา" onClick={onClose} className="grid h-9 w-9 place-items-center rounded-xl text-ink-3 hover:bg-canvas hover:text-ink"><X size={17} /></button></div>
      <div className="soft-scroll max-h-[65vh] overflow-y-auto p-3">
        {loading && <Spinner label="กำลังค้นหา…" />}
        {!loading && !results && <p className="p-8 text-center text-sm text-ink-3">พิมพ์อย่างน้อย 2 ตัวอักษร</p>}
        {!loading && empty && <p className="p-8 text-center text-sm text-ink-3">ไม่พบผลลัพธ์สำหรับ “{query}”</p>}
        {!loading && results && <div className="space-y-4">
          {results.projects.length > 0 && <ResultGroup title="โปรเจกต์">{results.projects.map((project) => <ResultButton key={project.id} icon={<FolderKanban size={16} />} title={project.name} subtitle="โปรเจกต์" onClick={() => onOpenProject(project.id)} />)}</ResultGroup>}
          {results.tasks.length > 0 && <ResultGroup title="งาน">{results.tasks.map((task) => <ResultButton key={task.id} icon={<SquareCheckBig size={16} />} title={task.title} subtitle={`${task.key} · ${task.projectName}`} onClick={() => onOpenTask(task.id, task.projectId)} />)}</ResultGroup>}
          {results.messages.length > 0 && <ResultGroup title="ข้อความ">{results.messages.map((message) => <button key={message.id} onClick={() => onOpenThread?.(message.threadId, message.projectId)} className="block w-full rounded-[14px] px-3 py-2.5 text-left hover:bg-canvas"><span className="flex items-center gap-2"><MessageSquare size={15} className="text-ink-3" /><span className="text-xs font-semibold">{message.senderName} · {message.threadTitle}</span></span><span className="mt-1 line-clamp-2 block text-sm leading-5 text-ink-2">{message.body}</span></button>)}</ResultGroup>}
        </div>}
      </div>
    </section>
  </div>;
}

function ResultGroup({ title, children }: { title: string; children: React.ReactNode }) {
  return <section><h3 className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-ink-3">{title}</h3><div>{children}</div></section>;
}

function ResultButton({ icon, title, subtitle, onClick }: { icon: React.ReactNode; title: string; subtitle: string; onClick: () => void }) {
  return <button onClick={onClick} className="flex w-full items-center gap-3 rounded-[14px] px-3 py-2.5 text-left hover:bg-canvas"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white text-ink-3">{icon}</span><span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold">{title}</span><span className="block truncate text-xs text-ink-3">{subtitle}</span></span><Tag>เปิด</Tag></button>;
}

export function SearchEmpty() {
  return <Empty title="ไม่พบผลลัพธ์" body="ลองค้นหาด้วยคำอื่น" />;
}