"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, ExternalLink, GitBranch, Github, Link2, LoaderCircle, Pencil, Plus, Power, PowerOff, RefreshCw, ShieldCheck, Unplug } from "lucide-react";
import { GitHubCodeStatus, GitHubInstallation, GitHubRepository, GitHubRepositoryPolicy, api } from "@/lib/client-types";
import { Button, Empty, Field, inputClass, Modal, Spinner, Tag } from "./ui";

type AvailableRepository = {
  githubRepositoryId: string;
  owner: string;
  name: string;
  fullName: string;
  htmlUrl: string;
  defaultBranch: string;
  isPrivate: boolean;
  selectable: boolean;
};

const DEFAULT_POLICY: GitHubRepositoryPolicy = {
  testCommands: [],
  requireTests: false,
  maxRuntimeMinutes: 15,
  maxTokenBudget: 40_000,
  maxPatchFiles: 60,
  maxPatchBytes: 500_000,
};

export function GitHubCodeSettings({ notify }: { notify: (message: string) => void }) {
  const [status, setStatus] = useState<GitHubCodeStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [picker, setPicker] = useState<GitHubInstallation | null>(null);
  const [available, setAvailable] = useState<AvailableRepository[] | null>(null);
  const [editing, setEditing] = useState<GitHubRepository | null>(null);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      setStatus(await api<GitHubCodeStatus>("/api/github/status"));
    } catch (error) {
      notify(error instanceof Error ? error.message : "ไม่สามารถอ่านสถานะ GitHub App ได้");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, [notify]);

  useEffect(() => { void load(); }, [load]);

  async function connect() {
    setPending(true);
    try {
      const result = await api<{ installationUrl: string }>("/api/github/connect", { method: "POST", body: JSON.stringify({ returnTo: "/" }) });
      window.location.assign(result.installationUrl);
    } catch (error) {
      notify(error instanceof Error ? error.message : "เริ่มเชื่อมต่อ GitHub App ไม่สำเร็จ");
      setPending(false);
    }
  }

  async function openPicker(installation: GitHubInstallation) {
    setPicker(installation);
    setAvailable(null);
    try {
      const result = await api<{ repositories: AvailableRepository[] }>(`/api/github/installations/${installation.id}/repositories`);
      setAvailable(result.repositories);
    } catch (error) {
      setPicker(null);
      notify(error instanceof Error ? error.message : "ไม่สามารถอ่าน repository จาก GitHub ได้");
    }
  }

  async function selectRepository(repository: AvailableRepository) {
    if (!picker) return;
    setPending(true);
    try {
      await api<{ repository: GitHubRepository }>("/api/github/repositories", {
        method: "POST",
        body: JSON.stringify({ installationId: picker.id, githubRepositoryId: repository.githubRepositoryId, policy: DEFAULT_POLICY }),
      });
      setPicker(null);
      await load(true);
      notify(`เลือก ${repository.fullName} แล้ว`);
    } catch (error) {
      notify(error instanceof Error ? error.message : "เลือก repository ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function toggle(repository: GitHubRepository) {
    setPending(true);
    try {
      await api(`/api/github/repositories/${repository.id}`, { method: "PATCH", body: JSON.stringify({ enabled: !repository.enabled }) });
      await load(true);
      notify(repository.enabled ? "ปิด repository สำหรับ Codex แล้ว" : "เปิด repository สำหรับ Codex แล้ว");
    } catch (error) {
      notify(error instanceof Error ? error.message : "อัปเดต repository ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function disconnect(installation: GitHubInstallation) {
    if (!window.confirm(`ตัดการเชื่อมต่อ GitHub App ของ ${installation.accountLogin} หรือไม่? Kanbo จะปิด repository ที่เลือกไว้ แต่จะไม่ uninstall App จาก GitHub`)) return;
    setPending(true);
    try {
      await api(`/api/github/installations/${installation.id}`, { method: "DELETE", body: "{}" });
      await load(true);
      notify("ตัดการเชื่อมต่อ GitHub App แล้ว");
    } catch (error) {
      notify(error instanceof Error ? error.message : "ตัดการเชื่อมต่อ GitHub App ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  if (loading && !status) return <section className="border-t border-line pt-5"><Spinner label="กำลังอ่านสถานะ GitHub App…" /></section>;
  if (!status) return null;

  return <section className="space-y-4 border-t border-line pt-5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h3 className="flex items-center gap-2 font-display text-lg font-bold"><Github size={18} />GitHub App และ Codex runner</h3>
        <p className="mt-1 max-w-2xl text-xs leading-5 text-ink-3">Kanbo ใช้ GitHub App เพื่อเลือก private repository เท่านั้น และออก installation token ระยะสั้นเฉพาะตอนส่งงานให้ isolated runner — browser และฐานข้อมูลไม่เคยได้รับ token นั้น</p>
      </div>
      <div className="flex gap-2"><Button className="min-h-8 px-2.5" onClick={() => void load(true)} disabled={pending}><RefreshCw size={14} />รีเฟรช</Button><Button variant="primary" className="min-h-8 px-3" onClick={connect} disabled={pending || !status.configured}>{pending ? <LoaderCircle className="animate-spin" size={14} /> : <Link2 size={14} />}{status.installations.length ? "เพิ่ม installation" : "เชื่อมต่อ GitHub App"}</Button></div>
    </div>

    {!status.configured ? <div className="rounded-[15px] border border-butter-deep/30 bg-butter/35 p-3 text-xs leading-5 text-butter-ink"><AlertTriangle className="mr-1 inline" size={14} />ผู้ดูแล deployment ต้องตั้งค่า GitHub App ก่อน: {status.configurationIssue || "configuration ยังไม่พร้อม"}</div> : <>
      {!status.runnerConfigured && <div className="rounded-[15px] border border-butter-deep/30 bg-butter/35 p-3 text-xs leading-5 text-butter-ink"><AlertTriangle className="mr-1 inline" size={14} />ยังไม่ได้ตั้งค่า isolated runner token — repository เชื่อมต่อได้ แต่ยังเริ่ม code job ไม่ได้</div>}
      {status.killSwitch ? <div className="rounded-[15px] border border-rose-deep/30 bg-rose/35 p-3 text-xs leading-5 text-rose-ink"><AlertTriangle className="mr-1 inline" size={14} />Codex kill switch เปิดอยู่ งานที่กำลังทำงานจะได้รับคำสั่งหยุด และยังเริ่มงานใหม่ไม่ได้</div> : !status.autonomyEnabled ? <div className="rounded-[15px] border border-butter-deep/30 bg-butter/35 p-3 text-xs leading-5 text-butter-ink"><ShieldCheck className="mr-1 inline" size={14} />runner ยังอยู่ในโหมดปิดโดยค่าเริ่มต้น ต้องตั้ง <code>CODEX_AUTONOMY_ENABLED=true</code> หลังตรวจ sandbox, budget และ monitoring แล้วเท่านั้น</div> : <div className="rounded-[15px] border border-mint-deep/25 bg-mint/30 p-3 text-xs leading-5 text-mint-ink"><CheckCircle2 className="mr-1 inline" size={14} />autonomous code runner พร้อมสร้าง branch, commit และ Pull Request เท่านั้น — ไม่มี merge capability</div>}

      {status.installations.length === 0 ? <Empty title="ยังไม่มี GitHub App installation" body="เชื่อมต่อ GitHub App จากปุ่มด้านบน แล้วเลือก private repository ที่อนุญาตให้ Codex ใช้งาน" /> : <div className="space-y-3">{status.installations.map((installation) => <article key={installation.id} className="rounded-[18px] border border-line bg-white p-4"><div className="flex flex-wrap items-center gap-2"><div className="min-w-0 flex-1"><div className="flex items-center gap-2"><span className="font-semibold">{installation.accountLogin}</span><Tag>{installation.accountType || "GitHub account"}</Tag><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${installation.status === "active" ? "bg-mint text-mint-ink" : "bg-ink/[0.06] text-ink-3"}`}>{installation.status === "active" ? "เชื่อมต่อแล้ว" : "ตัดการเชื่อมต่อ"}</span></div><p className="mt-1 text-xs text-ink-3">Repository selection: {installation.repositorySelection || "ตามการตั้งค่า GitHub App"}</p></div><div className="flex flex-wrap gap-1.5">{installation.status === "active" && <Button className="min-h-8 px-2.5" onClick={() => void openPicker(installation)} disabled={pending}><Plus size={14} />เลือก repository</Button>}<Button className="min-h-8 px-2.5" onClick={() => void disconnect(installation)} disabled={pending || installation.status !== "active"}><Unplug size={14} />ตัดการเชื่อมต่อ</Button></div></div></article>)}</div>}

      <div className="border-t border-line pt-4"><h4 className="font-display font-bold">Repositories ที่เลือก</h4><p className="mt-1 text-xs leading-5 text-ink-3">นโยบายทุกข้อจะถูก snapshot ลงใน job ก่อนส่ง runner; runner ปิด network สำหรับ command ของ Codex และทำ PR โดยขั้นตอน fixed-function ที่ไม่มี merge endpoint</p>{status.repositories.length === 0 ? <p className="mt-3 text-sm text-ink-3">ยังไม่ได้เลือก repository</p> : <div className="mt-3 space-y-3">{status.repositories.map((repository) => <article key={repository.id} className="rounded-[18px] border border-line bg-white p-4"><div className="flex flex-wrap items-start gap-2"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><GitBranch size={15} className="text-lilac-ink" /><a href={repository.htmlUrl} target="_blank" rel="noreferrer" className="font-semibold hover:underline">{repository.fullName} <ExternalLink className="ml-0.5 inline" size={11} /></a><Tag>private</Tag>{repository.enabled ? <span className="rounded-full bg-mint px-2 py-0.5 text-[10px] font-bold text-mint-ink">พร้อมใช้</span> : <span className="rounded-full bg-ink/[0.06] px-2 py-0.5 text-[10px] font-bold text-ink-3">ปิดอยู่</span>}</div><p className="mt-1 text-xs text-ink-3">base: <code>{repository.defaultBranch}</code> · test commands: {repository.policy.testCommands.length || "ไม่มี"} · runtime ≤ {repository.policy.maxRuntimeMinutes} นาที · token budget {repository.policy.maxTokenBudget.toLocaleString()}</p></div><div className="flex flex-wrap gap-1.5"><Button className="min-h-8 px-2.5" onClick={() => setEditing(repository)} disabled={pending}><Pencil size={14} />นโยบาย</Button><Button className="min-h-8 px-2.5" onClick={() => void toggle(repository)} disabled={pending}>{repository.enabled ? <PowerOff size={14} /> : <Power size={14} />}{repository.enabled ? "ปิด" : "เปิด"}</Button></div></div></article>)}</div>}</div>
    </>}

    {picker && <RepositoryPicker installation={picker} repositories={available} pending={pending} onClose={() => setPicker(null)} onSelect={(repository) => void selectRepository(repository)} />}
    {editing && <RepositoryPolicyForm repository={editing} onClose={() => setEditing(null)} onSaved={async () => { setEditing(null); await load(true); notify("บันทึกนโยบาย repository แล้ว"); }} notify={notify} />}
  </section>;
}

function RepositoryPicker({ installation, repositories, pending, onClose, onSelect }: { installation: GitHubInstallation; repositories: AvailableRepository[] | null; pending: boolean; onClose: () => void; onSelect: (repository: AvailableRepository) => void }) {
  return <Modal open onClose={onClose} title={`เลือก repository · ${installation.accountLogin}`} wide><div className="space-y-3"><div className="rounded-xl bg-lilac/25 p-3 text-xs leading-5 text-lilac-ink"><ShieldCheck className="mr-1 inline" size={14} />แสดงเฉพาะ repository ใน GitHub App installation นี้ และ Kanbo จะรับเฉพาะ private repository สำหรับ ChatGPT OAuth Codex automation</div>{!repositories ? <Spinner label="กำลังอ่าน repository จาก GitHub…" /> : repositories.length === 0 ? <Empty title="ไม่พบ repository ที่ GitHub App เข้าถึงได้" body="ตรวจสอบการติดตั้ง GitHub App และ repository selection ใน GitHub" /> : <div className="soft-scroll max-h-[55dvh] space-y-2 overflow-y-auto">{repositories.map((repository) => <div key={repository.githubRepositoryId} className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-canvas/50 p-3"><div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold">{repository.fullName}</div><div className="mt-0.5 text-xs text-ink-3">base: {repository.defaultBranch} · {repository.isPrivate ? "private" : "public"}</div></div><Button variant="primary" className="min-h-8 px-3" disabled={pending || !repository.selectable} onClick={() => onSelect(repository)}>{repository.selectable ? "เลือก" : "ต้องเป็น private"}</Button></div>)}</div>}</div></Modal>;
}

function RepositoryPolicyForm({ repository, onClose, onSaved, notify }: { repository: GitHubRepository; onClose: () => void; onSaved: () => void | Promise<void>; notify: (message: string) => void }) {
  const [pending, setPending] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    const testCommands = String(form.testCommands || "").split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
    const policy: GitHubRepositoryPolicy = {
      testCommands,
      requireTests: form.requireTests === "on",
      maxRuntimeMinutes: Number(form.maxRuntimeMinutes),
      maxTokenBudget: Number(form.maxTokenBudget),
      maxPatchFiles: Number(form.maxPatchFiles),
      maxPatchBytes: Number(form.maxPatchBytes),
    };
    setPending(true);
    try {
      await api(`/api/github/repositories/${repository.id}`, { method: "PATCH", body: JSON.stringify({ policy }) });
      await onSaved();
    } catch (error) {
      notify(error instanceof Error ? error.message : "บันทึกนโยบาย repository ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }
  return <Modal open onClose={onClose} title={`นโยบาย Codex · ${repository.fullName}`} wide><form onSubmit={submit} className="space-y-4"><div className="rounded-xl border border-rose-deep/20 bg-rose/20 p-3 text-xs leading-5 text-rose-ink"><ShieldCheck className="mr-1 inline" size={14} />Automation มีสิทธิ์คงที่: สร้าง branch, commit และเปิด Pull Request เท่านั้น Kanbo ไม่มี UI/API สำหรับ merge และ runner ไม่ส่ง GitHub token ให้ Codex หรือ test command</div><Field label="คำสั่งทดสอบที่อนุญาต (หนึ่งคำสั่งต่อบรรทัด)" hint="ใช้ argv ของ test runner เท่านั้น เช่น npm test หรือ pytest -q — shell syntax, pipe, redirect, variable expansion และคำสั่งติดตั้งถูกปฏิเสธ. runner เรียกเฉพาะรายการนี้หลัง Codex แก้โค้ด โดยไม่มี OAuth/GitHub credential และอยู่ใน sandbox ที่ปิด network"><textarea className={`${inputClass} min-h-28 resize-y font-mono text-xs`} name="testCommands" defaultValue={repository.policy.testCommands.join("\n")} placeholder={"เช่น npm test -- --runInBand\nหรือ pytest -q"} maxLength={3_000} /></Field><label className="flex items-center gap-2 rounded-xl bg-canvas px-3 py-2.5 text-xs"><input name="requireTests" type="checkbox" defaultChecked={repository.policy.requireTests} />ต้องมีคำสั่งทดสอบและต้องผ่านก่อน push/PR</label><div className="grid gap-4 sm:grid-cols-2"><Field label="เวลารวมสูงสุด (นาที)"><input className={inputClass} name="maxRuntimeMinutes" type="number" min={1} max={30} defaultValue={repository.policy.maxRuntimeMinutes} required /></Field><Field label="Codex token budget สูงสุด"><input className={inputClass} name="maxTokenBudget" type="number" min={1_000} max={200_000} step={1000} defaultValue={repository.policy.maxTokenBudget} required /></Field><Field label="จำนวนไฟล์ที่แก้สูงสุด"><input className={inputClass} name="maxPatchFiles" type="number" min={1} max={200} defaultValue={repository.policy.maxPatchFiles} required /></Field><Field label="ขนาด diff สูงสุด (bytes)"><input className={inputClass} name="maxPatchBytes" type="number" min={1024} max={2_000_000} step={1000} defaultValue={repository.policy.maxPatchBytes} required /></Field></div><div className="flex justify-end gap-2 border-t border-line pt-4"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={pending}>{pending ? <LoaderCircle className="animate-spin" size={15} /> : <CheckCircle2 size={15} />}บันทึกนโยบาย</Button></div></form></Modal>;
}
