"use client";

import { FormEvent, useEffect, useState } from "react";
import { KeyRound, LogOut, Save, ShieldCheck, UserRound, Users } from "lucide-react";
import { api, Bootstrap, TONE_HEX } from "@/lib/client-types";
import { Avatar, Button, Field, inputClass, Modal } from "./ui";
import { AgentConnectionsSettings } from "./AgentConnectionsSettings";
import { ChatGPTConnectionSettings } from "./ChatGPTConnectionSettings";
import { GitHubCodeSettings } from "./GitHubCodeSettings";

export function SettingsDialog({ data, onClose, onSaved, notify, onLogout, initialTab = "profile" }: { data: Bootstrap; onClose: () => void; onSaved: () => void | Promise<void>; notify: (message: string) => void; onLogout: () => void; initialTab?: "profile" | "workspace" | "agents" }) {
  const [tab, setTab] = useState<"profile" | "workspace" | "agents">(initialTab);
  useEffect(() => { setTab(initialTab); }, [initialTab]);
  const [pending, setPending] = useState(false);
  const canManage = data.membership.role === "owner" || data.membership.role === "admin";

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await api("/api/profile", { method: "PATCH", body: JSON.stringify({ ...form, capacityHours: Number(form.capacityHours) }) });
      await onSaved();
      notify("บันทึกโปรไฟล์แล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "บันทึกโปรไฟล์ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = Object.fromEntries(new FormData(formElement));
    if (form.newPassword !== form.confirmPassword) return notify("รหัสผ่านใหม่ไม่ตรงกัน");
    setPending(true);
    try {
      await api("/api/profile/password", { method: "POST", body: JSON.stringify(form) });
      formElement.reset();
      notify("เปลี่ยนรหัสผ่านแล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "เปลี่ยนรหัสผ่านไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function saveWorkspace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const form = Object.fromEntries(new FormData(event.currentTarget));
    try {
      await api("/api/workspace", { method: "PATCH", body: JSON.stringify(form) });
      await onSaved();
      notify("บันทึกเวิร์กสเปซแล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "บันทึกเวิร์กสเปซไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  return <Modal open onClose={onClose} title="ตั้งค่า" wide>
    <div className="grid gap-6 sm:grid-cols-[180px_minmax(0,1fr)]">
      <nav className="flex gap-1 sm:flex-col"><button onClick={() => setTab("profile")} className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-left text-sm font-semibold ${tab === "profile" ? "bg-lilac text-lilac-ink" : "text-ink-3 hover:bg-canvas"}`}><UserRound size={16} />โปรไฟล์</button><button onClick={() => setTab("workspace")} className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-left text-sm font-semibold ${tab === "workspace" ? "bg-lilac text-lilac-ink" : "text-ink-3 hover:bg-canvas"}`}><Users size={16} />เวิร์กสเปซ</button>{canManage && <button onClick={() => setTab("agents")} className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-left text-sm font-semibold ${tab === "agents" ? "bg-lilac text-lilac-ink" : "text-ink-3 hover:bg-canvas"}`}><ShieldCheck size={16} />AI agents</button>}</nav>
      {tab === "profile" ? <div className="space-y-6">
        <form onSubmit={saveProfile} className="space-y-4"><div className="flex items-center gap-3"><Avatar name={data.user.name} tone={data.user.tone} size={52} /><div><div className="font-display font-bold">{data.user.email}</div><div className="text-xs text-ink-3">บทบาท: {data.membership.role}</div></div></div><div className="grid gap-4 sm:grid-cols-2"><Field label="ชื่อ"><input className={inputClass} name="name" defaultValue={data.user.name} required minLength={2} /></Field><Field label="ตำแหน่ง"><input className={inputClass} name="title" defaultValue={data.user.title} placeholder="เช่น Product designer" /></Field><Field label="Capacity (ชม./สัปดาห์)"><input className={inputClass} name="capacityHours" type="number" min={1} max={80} defaultValue={data.user.capacityHours} /></Field><Field label="สี Avatar"><select className={inputClass} name="tone" defaultValue={data.user.tone}>{Object.keys(TONE_HEX).map((tone) => <option key={tone} value={tone}>{tone}</option>)}</select></Field></div><Button variant="primary" type="submit" disabled={pending}><Save size={15} />บันทึกโปรไฟล์</Button></form>
        <form onSubmit={changePassword} className="space-y-4 border-t border-line pt-5"><h3 className="flex items-center gap-2 font-display font-bold"><KeyRound size={17} />เปลี่ยนรหัสผ่าน</h3><Field label="รหัสผ่านปัจจุบัน"><input className={inputClass} name="currentPassword" type="password" required autoComplete="current-password" /></Field><div className="grid gap-4 sm:grid-cols-2"><Field label="รหัสผ่านใหม่"><input className={inputClass} name="newPassword" type="password" required minLength={10} autoComplete="new-password" /></Field><Field label="ยืนยันรหัสผ่านใหม่"><input className={inputClass} name="confirmPassword" type="password" required minLength={10} autoComplete="new-password" /></Field></div><p className="text-xs text-ink-3">อย่างน้อย 10 ตัวอักษร ต้องมีตัวอักษรและตัวเลข</p><Button type="submit" disabled={pending}>เปลี่ยนรหัสผ่าน</Button></form>
        <ChatGPTConnectionSettings notify={notify} />
      </div> : tab === "workspace" ? <div className="space-y-6">
        <form onSubmit={saveWorkspace} className="space-y-4"><Field label="ชื่อเวิร์กสเปซ"><input className={inputClass} name="name" defaultValue={data.membership.name} disabled={!canManage} required minLength={2} /></Field>{canManage && <Button variant="primary" type="submit" disabled={pending}><Save size={15} />บันทึก</Button>}</form>
        <section className="border-t border-line pt-5"><h3 className="flex items-center gap-2 font-display font-bold"><ShieldCheck size={17} />สมาชิกและสิทธิ์ ({data.users.length})</h3><div className="mt-3 space-y-2">{data.users.map((user) => <div key={user.id} className="flex items-center gap-3 rounded-[15px] bg-canvas/60 p-3"><Avatar name={user.name} tone={user.tone} size={34} /><div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold">{user.name}</div><div className="truncate text-xs text-ink-3">{user.email}</div></div><span className="rounded-full bg-white px-2.5 py-1 text-[11px] font-semibold capitalize text-ink-2">{user.role}</span></div>)}</div></section>
        <section className="border-t border-line pt-5"><Button variant="danger" onClick={onLogout}><LogOut size={15} />ออกจากระบบ</Button></section>
      </div> : <div className="space-y-7"><AgentConnectionsSettings notify={notify} /><GitHubCodeSettings notify={notify} /></div>}
    </div>
  </Modal>;
}