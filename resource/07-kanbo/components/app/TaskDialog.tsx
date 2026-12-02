"use client";

import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Calendar, Check, Download, Paperclip, Plus, Send, Trash2 } from "lucide-react";
import { api, AppUser, COLUMNS, ColumnId, formatDate, Task, TaskDetail } from "@/lib/client-types";
import { Avatar, Button, Field, inputClass, Modal, Spinner, Tag } from "./ui";

type FormState = {
  title: string;
  description: string;
  column: ColumnId;
  tags: string;
  dueDate: string;
  startDate: string;
  priority: string;
  points: string;
  assigneeIds: string[];
  dependencyIds: string[];
};

const EMPTY: FormState = { title: "", description: "", column: "backlog", tags: "", dueDate: "", startDate: "", priority: "", points: "", assigneeIds: [], dependencyIds: [] };

export function TaskDialog({ taskId, initialColumn = "backlog", projectId, users, tasks, onClose, onChanged, notify }: {
  taskId?: string;
  initialColumn?: ColumnId;
  projectId: string;
  users: AppUser[];
  tasks: Task[];
  onClose: () => void;
  onChanged: () => void | Promise<void>;
  notify: (message: string) => void;
}) {
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const initialForm = { ...EMPTY, column: initialColumn };
  const [form, setForm] = useState<FormState>(initialForm);
  // React may batch an input change and a following Save click. Keep an immediate
  // snapshot so a fast save always sends the value the user just selected.
  const formRef = useRef<FormState>(initialForm);
  const formDirtyRef = useRef(false);
  const callbacksRef = useRef({ notify, onClose });
  const [loading, setLoading] = useState(Boolean(taskId));
  const [saving, setSaving] = useState(false);
  const [newChecklist, setNewChecklist] = useState("");
  const [comment, setComment] = useState("");
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    callbacksRef.current = { notify, onClose };
  }, [notify, onClose]);

  const load = useCallback(async () => {
    if (!taskId) return;
    try {
      const result = await api<TaskDetail>(`/api/tasks/${taskId}`);
      setDetail(result);
      const nextForm: FormState = {
        title: result.title,
        description: result.description,
        column: result.column,
        tags: result.tags.join(", "),
        dueDate: result.dueDate ?? "",
        startDate: result.startDate ?? "",
        priority: result.priority ?? "",
        points: result.points?.toString() ?? "",
        assigneeIds: result.assignees,
        dependencyIds: result.dependencies,
      };
      // Detail refreshes (for comments, checklists, and files) must not erase
      // values a user has already changed but not yet saved.
      if (!formDirtyRef.current) {
        formRef.current = nextForm;
        setForm(nextForm);
      }
    } catch (reason) {
      callbacksRef.current.notify(reason instanceof Error ? reason.message : "โหลดงานไม่สำเร็จ");
      callbacksRef.current.onClose();
    } finally {
      setLoading(false);
    }
  }, [taskId]);

  useEffect(() => { formDirtyRef.current = false; }, [taskId]);
  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    if (!taskId) return;
    api("/api/presence", { method: "POST", body: JSON.stringify({ projectId, taskId, state: "online" }) }).catch(() => {});
    return () => { api("/api/presence", { method: "POST", body: JSON.stringify({ projectId, taskId: null, state: "online" }) }).catch(() => {}); };
  }, [taskId, projectId]);

  const dependencyOptions = useMemo(() => tasks.filter((task) => task.id !== taskId), [tasks, taskId]);

  function set<K extends keyof FormState>(key: K, value: FormState[K]) {
    const next = { ...formRef.current, [key]: value } as FormState;
    formDirtyRef.current = true;
    formRef.current = next;
    setForm(next);
  }

  function toggleList(key: "assigneeIds" | "dependencyIds", id: string) {
    const values = formRef.current[key];
    set(key, values.includes(id) ? values.filter((item) => item !== id) : [...values, id]);
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    const currentForm = formRef.current;
    if (!currentForm.title.trim()) return;
    setSaving(true);
    const payload = {
      title: currentForm.title.trim(),
      description: currentForm.description,
      column: currentForm.column,
      tags: currentForm.tags.split(",").map((tag) => tag.trim()).filter(Boolean),
      dueDate: currentForm.dueDate || null,
      startDate: currentForm.startDate || null,
      priority: currentForm.priority || null,
      points: currentForm.points === "" ? null : Number(currentForm.points),
      assigneeIds: currentForm.assigneeIds,
      ...(taskId ? { dependencyIds: currentForm.dependencyIds } : {}),
      ...(!taskId ? { projectId, checklist: newChecklist.split("\n").map((item) => item.trim()).filter(Boolean) } : {}),
    };
    try {
      if (taskId) await api(`/api/tasks/${taskId}`, { method: "PATCH", body: JSON.stringify(payload) });
      else await api("/api/tasks", { method: "POST", body: JSON.stringify(payload) });
      await onChanged();
      notify(taskId ? "บันทึกการเปลี่ยนแปลงแล้ว" : "สร้างงานใหม่แล้ว");
      onClose();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "บันทึกไม่สำเร็จ");
    } finally {
      setSaving(false);
    }
  }

  async function removeTask() {
    if (!taskId || !window.confirm("ต้องการลบงานนี้ถาวรหรือไม่?")) return;
    try {
      await api(`/api/tasks/${taskId}`, { method: "DELETE" });
      await onChanged();
      notify("ลบงานแล้ว");
      onClose();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ลบงานไม่สำเร็จ");
    }
  }

  async function addChecklist() {
    if (!taskId || !newChecklist.trim()) return;
    try {
      await api(`/api/tasks/${taskId}/checklist`, { method: "POST", body: JSON.stringify({ title: newChecklist.trim() }) });
      setNewChecklist("");
      await Promise.all([load(), onChanged()]);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "เพิ่มรายการไม่สำเร็จ");
    }
  }

  async function toggleChecklist(id: string, done: boolean) {
    try {
      await api(`/api/checklist/${id}`, { method: "PATCH", body: JSON.stringify({ done }) });
      await Promise.all([load(), onChanged()]);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "อัปเดตรายการไม่สำเร็จ");
    }
  }

  async function deleteChecklist(id: string) {
    try {
      await api(`/api/checklist/${id}`, { method: "DELETE" });
      await Promise.all([load(), onChanged()]);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ลบรายการไม่สำเร็จ");
    }
  }

  async function addComment(event: FormEvent) {
    event.preventDefault();
    if (!taskId || !comment.trim()) return;
    try {
      await api(`/api/tasks/${taskId}/comments`, { method: "POST", body: JSON.stringify({ body: comment.trim() }) });
      setComment("");
      await Promise.all([load(), onChanged()]);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ส่งความคิดเห็นไม่สำเร็จ");
    }
  }

  async function upload(file: File | undefined) {
    if (!file || !taskId) return;
    setUploading(true);
    try {
      const body = new FormData();
      body.set("file", file);
      body.set("taskId", taskId);
      await api(`/api/uploads`, { method: "POST", body });
      await Promise.all([load(), onChanged()]);
      notify("อัปโหลดไฟล์แล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "อัปโหลดไม่สำเร็จ");
    } finally {
      setUploading(false);
    }
  }

  return (
    <Modal open onClose={onClose} title={taskId ? detail?.key ?? "รายละเอียดงาน" : "สร้างงานใหม่"} wide>
      {loading ? <Spinner /> : <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_280px]">
        <form id="task-form" onSubmit={save} className="space-y-4">
          <Field label="ชื่องาน"><input className={inputClass} value={form.title} onChange={(event) => set("title", event.target.value)} required maxLength={300} autoFocus={!taskId} placeholder="อธิบายงานที่ต้องทำ" /></Field>
          <Field label="รายละเอียด"><textarea className={`${inputClass} min-h-28 resize-y`} value={form.description} onChange={(event) => set("description", event.target.value)} maxLength={20_000} placeholder="เพิ่มบริบท เงื่อนไข หรือลิงก์ที่เกี่ยวข้อง" /></Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="สถานะ"><select className={inputClass} value={form.column} onChange={(event) => set("column", event.target.value as ColumnId)}>{COLUMNS.map((column) => <option key={column.id} value={column.id}>{column.title}</option>)}</select></Field>
            <Field label="ความสำคัญ"><select className={inputClass} value={form.priority} onChange={(event) => set("priority", event.target.value)}><option value="">ปกติ</option><option value="high">สูง</option><option value="urgent">เร่งด่วน</option></select></Field>
            <Field label="วันเริ่ม"><input className={inputClass} type="date" value={form.startDate} onChange={(event) => set("startDate", event.target.value)} /></Field>
            <Field label="วันครบกำหนด"><input className={inputClass} type="date" value={form.dueDate} onChange={(event) => set("dueDate", event.target.value)} /></Field>
            <Field label="Story points"><input className={inputClass} type="number" min={0} max={100} value={form.points} onChange={(event) => set("points", event.target.value)} /></Field>
            <Field label="แท็ก" hint="คั่นด้วยจุลภาค"><input className={inputClass} value={form.tags} onChange={(event) => set("tags", event.target.value)} placeholder="Design, iOS, Bug" /></Field>
          </div>
          <Field label="ผู้รับผิดชอบ"><div className="flex flex-wrap gap-2">{users.map((user) => <button type="button" key={user.id} onClick={() => toggleList("assigneeIds", user.id)} className={`flex items-center gap-2 rounded-full border px-2.5 py-1.5 text-xs font-semibold ${form.assigneeIds.includes(user.id) ? "border-lilac-deep bg-lilac/50" : "border-line bg-white text-ink-3"}`}><Avatar name={user.name} tone={user.tone} size={22} />{user.name}{form.assigneeIds.includes(user.id) && <Check size={13} />}</button>)}</div></Field>
          {taskId && <Field label="งานที่ต้องทำก่อน (Dependencies)"><div className="soft-scroll max-h-36 space-y-1 overflow-y-auto rounded-[14px] border border-line bg-white p-2">{dependencyOptions.length === 0 ? <p className="p-2 text-xs text-ink-3">ไม่มีงานอื่นในโปรเจกต์</p> : dependencyOptions.map((task) => <label key={task.id} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-xs hover:bg-canvas"><input type="checkbox" checked={form.dependencyIds.includes(task.id)} onChange={() => toggleList("dependencyIds", task.id)} /><span className="font-semibold">{task.key}</span><span className="truncate">{task.title}</span></label>)}</div></Field>}
          {!taskId && <Field label="Checklist เริ่มต้น" hint="หนึ่งรายการต่อบรรทัด"><textarea className={`${inputClass} min-h-20`} value={newChecklist} onChange={(event) => setNewChecklist(event.target.value)} placeholder={"ออกแบบหน้าจอ\nเขียนเทสต์\nรีวิวโค้ด"} /></Field>}
          <div className="flex flex-wrap justify-between gap-2 border-t border-line pt-4">
            <div>{taskId && <Button variant="danger" onClick={removeTask}><Trash2 size={15} />ลบงาน</Button>}</div>
            <div className="flex gap-2"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={saving}>{saving ? "กำลังบันทึก…" : taskId ? "บันทึก" : "สร้างงาน"}</Button></div>
          </div>
        </form>

        {taskId && detail && <aside className="space-y-5">
          <section className="rounded-[20px] border border-line bg-white p-4"><div className="flex items-center justify-between"><h3 className="font-display font-bold">Checklist</h3><span className="text-xs text-ink-3">{detail.checklist.filter((item) => item.done).length}/{detail.checklist.length}</span></div><div className="mt-3 space-y-2">{detail.checklist.map((item) => <div key={item.id} className="group flex items-center gap-2 text-sm"><input type="checkbox" checked={item.done} onChange={(event) => toggleChecklist(item.id, event.target.checked)} className="h-4 w-4 accent-[#8A68EE]" /><span className={`min-w-0 flex-1 ${item.done ? "text-ink-3 line-through" : ""}`}>{item.title}</span><button onClick={() => deleteChecklist(item.id)} className="text-ink-3 opacity-0 hover:text-rose-ink group-hover:opacity-100"><Trash2 size={13} /></button></div>)}</div><div className="mt-3 flex gap-2"><input className={inputClass} value={newChecklist} onChange={(event) => setNewChecklist(event.target.value)} onKeyDown={(event) => event.key === "Enter" && (event.preventDefault(), addChecklist())} placeholder="เพิ่มรายการ" /><Button onClick={addChecklist} aria-label="เพิ่ม checklist"><Plus size={15} /></Button></div></section>

          <section className="rounded-[20px] border border-line bg-white p-4"><div className="flex items-center justify-between"><h3 className="font-display font-bold">ไฟล์แนบ</h3><label className="cursor-pointer text-xs font-semibold text-lilac-ink">{uploading ? "กำลังอัปโหลด…" : "+ เพิ่มไฟล์"}<input type="file" className="hidden" disabled={uploading} onChange={(event) => upload(event.target.files?.[0])} /></label></div><div className="mt-3 space-y-2">{detail.attachments.length === 0 ? <p className="text-xs text-ink-3">ยังไม่มีไฟล์</p> : detail.attachments.map((file) => <a key={file.id} href={`/api/files/${file.id}`} className="flex items-center gap-2 rounded-xl bg-canvas px-3 py-2 text-xs hover:bg-lilac/30"><Paperclip size={13} /><span className="min-w-0 flex-1 truncate">{file.name}</span><span className="text-ink-3">{Math.ceil(file.size / 1024)} KB</span><Download size={13} /></a>)}</div></section>

          <section className="rounded-[20px] border border-line bg-white p-4"><h3 className="font-display font-bold">ความคิดเห็น</h3><div className="mt-3 space-y-3">{detail.comments.length === 0 ? <p className="text-xs text-ink-3">ยังไม่มีความคิดเห็น</p> : detail.comments.map((item) => <div key={item.id} className="flex gap-2"><Avatar name={item.author_name} tone={item.author_tone} size={26} /><div className="min-w-0 flex-1 rounded-[14px] bg-canvas px-3 py-2"><div className="flex items-center gap-2 text-[11px]"><span className="font-bold">{item.author_name}</span><span className="text-ink-3">{new Date(item.created_at).toLocaleString("th-TH")}</span></div><p className="mt-1 whitespace-pre-wrap text-xs leading-5">{item.body}</p></div></div>)}</div><form onSubmit={addComment} className="mt-3 flex gap-2"><input className={inputClass} value={comment} onChange={(event) => setComment(event.target.value)} placeholder="เขียนความคิดเห็น…" /><Button variant="primary" type="submit" aria-label="ส่งความคิดเห็น"><Send size={14} /></Button></form></section>

          <section className="rounded-[20px] border border-line bg-white p-4"><h3 className="font-display font-bold">กิจกรรม</h3><div className="mt-3 space-y-2">{detail.activities.length === 0 ? <p className="text-xs text-ink-3">ยังไม่มีกิจกรรม</p> : detail.activities.slice(0, 8).map((activity) => <div key={activity.id} className="text-xs leading-5"><span className="font-semibold">{activity.actor_name ?? "ระบบ"}:</span> <span className="text-ink-3">{activity.text}</span><div className="text-[10px] text-ink-3">{new Date(activity.created_at).toLocaleString("th-TH")}</div></div>)}</div></section>
        </aside>}
      </div>}
    </Modal>
  );
}

// Small visual helpers used by the task metadata.
export function TaskMeta({ task }: { task: Task }) {
  return <div className="flex flex-wrap items-center gap-2 text-[11px] text-ink-3">{task.dueDate && <span className="inline-flex items-center gap-1"><Calendar size={12} />{formatDate(task.dueDate)}</span>}{task.tags.map((tag) => <Tag key={tag}>{tag}</Tag>)}</div>;
}