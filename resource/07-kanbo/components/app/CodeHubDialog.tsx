"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, Bot, CheckCircle2, Clock3, ExternalLink, FileCode2, Github, LoaderCircle, Play, RefreshCw, ShieldCheck, Square, XCircle } from "lucide-react";
import { Bootstrap, GitHubCodeJob, GitHubCodeJobEvent, GitHubCodeStatus, GitHubRepository, api } from "@/lib/client-types";
import { Button, Empty, Field, inputClass, Modal, Spinner, Tag } from "./ui";

type Tab = "run" | "jobs";

export function CodeHubDialog({ data, onClose, onOpenSettings, notify }: { data: Bootstrap; onClose: () => void; onOpenSettings: () => void; notify: (message: string) => void }) {
  const [tab, setTab] = useState<Tab>("run");
  const [status, setStatus] = useState<GitHubCodeStatus | null>(null);
  const [jobs, setJobs] = useState<GitHubCodeJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [repositoryId, setRepositoryId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [prompt, setPrompt] = useState("");
  const [title, setTitle] = useState("");
  const [expanded, setExpanded] = useState<string | null>(null);
  const [eventsByJob, setEventsByJob] = useState<Record<string, GitHubCodeJobEvent[]>>({});

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const [statusData, jobsData] = await Promise.all([
        api<GitHubCodeStatus>("/api/github/status"),
        api<{ jobs: GitHubCodeJob[] }>(`/api/code-jobs?projectId=${encodeURIComponent(data.project?.id ?? "")}`),
      ]);
      setStatus(statusData);
      setJobs(jobsData.jobs);
      setRepositoryId((current) => current && statusData.repositories.some((repository) => repository.id === current && repository.enabled) ? current : statusData.repositories.find((repository) => repository.enabled)?.id ?? "");
    } catch (error) {
      notify(error instanceof Error ? error.message : "โหลด Codex code jobs ไม่สำเร็จ");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, [data.project?.id, notify]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (!jobs.some((job) => ["queued", "running", "cancel_requested"].includes(job.status))) return;
    const timer = window.setInterval(() => { void load(true); }, 3_000);
    return () => window.clearInterval(timer);
  }, [jobs, load]);

  const repositories = status?.repositories.filter((repository) => repository.enabled) ?? [];
  const selectedRepository = useMemo(() => repositories.find((repository) => repository.id === repositoryId) ?? null, [repositories, repositoryId]);

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!selectedRepository || !status?.autonomyEnabled) return;
    setPending(true);
    try {
      const result = await api<{ job: GitHubCodeJob }>("/api/code-jobs", {
        method: "POST",
        body: JSON.stringify({ repositoryId: selectedRepository.id, projectId: data.project?.id ?? null, taskId: taskId || null, prompt, pullRequestTitle: title.trim() || null }),
      });
      setJobs((items) => [result.job, ...items.filter((job) => job.id !== result.job.id)]);
      setPrompt("");
      setTitle("");
      setTab("jobs");
      notify("ส่งงานให้ isolated Codex runner แล้ว");
    } catch (error) {
      notify(error instanceof Error ? error.message : "เริ่ม Codex code job ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function cancel(job: GitHubCodeJob) {
    if (!window.confirm("ยกเลิก code job นี้หรือไม่? ถ้า runner ยังทำงานอยู่ Kanbo จะส่งสัญญาณหยุดก่อนมี push/PR")) return;
    setPending(true);
    try {
      const result = await api<{ job: GitHubCodeJob }>(`/api/code-jobs/${job.id}/cancel`, { method: "POST", body: "{}" });
      setJobs((items) => items.map((item) => item.id === job.id ? result.job : item));
      notify(result.job.status === "cancelled" ? "ยกเลิก code job แล้ว" : "ส่งคำขอยกเลิกให้ runner แล้ว");
    } catch (error) {
      notify(error instanceof Error ? error.message : "ยกเลิก code job ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function inspect(job: GitHubCodeJob) {
    if (expanded === job.id) return setExpanded(null);
    setExpanded(job.id);
    try {
      const result = await api<{ job: GitHubCodeJob; events: GitHubCodeJobEvent[] }>(`/api/code-jobs/${job.id}`);
      setJobs((items) => items.map((item) => item.id === job.id ? result.job : item));
      setEventsByJob((items) => ({ ...items, [job.id]: result.events }));
    } catch (error) {
      setExpanded(null);
      notify(error instanceof Error ? error.message : "โหลด audit trail ไม่สำเร็จ");
    }
  }

  const unavailableReason = !status ? "กำลังโหลด configuration" : !status.configured ? status.configurationIssue || "GitHub App ยังไม่พร้อม" : status.killSwitch ? "Codex kill switch เปิดอยู่" : !status.runnerConfigured ? "ยังไม่มี isolated runner" : !status.autonomyEnabled ? "ผู้ดูแลยังไม่ได้เปิด autonomous runner" : repositories.length === 0 ? "ยังไม่มี private repository ที่เปิดใช้งาน" : null;

  return <Modal open onClose={onClose} title="Codex code jobs" wide>
    <div className="flex flex-wrap items-center gap-2 border-b border-line pb-4">
      <div className="flex rounded-[13px] border border-line bg-white p-1"><button type="button" onClick={() => setTab("run")} className={`rounded-[9px] px-3 py-1.5 text-xs font-semibold ${tab === "run" ? "bg-ink text-white" : "text-ink-3"}`}>สร้าง PR</button><button type="button" onClick={() => setTab("jobs")} className={`rounded-[9px] px-3 py-1.5 text-xs font-semibold ${tab === "jobs" ? "bg-ink text-white" : "text-ink-3"}`}>Jobs <span className="ml-1 rounded-full bg-white/15 px-1.5">{jobs.length}</span></button></div>
      <Button className="ml-auto min-h-8 px-2.5" onClick={() => void load(true)} disabled={loading || pending}><RefreshCw size={14} />รีเฟรช</Button>
      {status?.canManage && <Button className="min-h-8 px-2.5" onClick={onOpenSettings}><Github size={14} />ตั้งค่า GitHub</Button>}
    </div>

    {loading ? <Spinner label="กำลังโหลด Codex…" /> : tab === "run" ? <form onSubmit={run} className="space-y-4 pt-5">
      <div className="rounded-[18px] border border-lilac-deep/20 bg-lilac/25 p-3.5 text-sm leading-6 text-ink-2"><div className="flex items-center gap-2 font-semibold text-lilac-ink"><ShieldCheck size={15} />ขอบเขต automation ที่ตายตัว</div><p className="mt-1 text-xs">runner สร้าง branch, commit และ Pull Request เท่านั้น ไม่มี merge endpoint/command, ไม่มี GitHub token ใน Codex หรือ test command และใช้ ChatGPT ของผู้เริ่มงานคนเดียว</p></div>
      {unavailableReason ? <Empty title="ยังเริ่ม code job ไม่ได้" body={unavailableReason} action={status?.canManage ? <Button variant="primary" onClick={onOpenSettings}><Github size={15} />ตรวจการตั้งค่า</Button> : undefined} /> : <>
        <div className="grid gap-4 sm:grid-cols-2"><Field label="Private repository"><select className={inputClass} value={repositoryId} onChange={(event) => setRepositoryId(event.target.value)}>{repositories.map((repository) => <option key={repository.id} value={repository.id}>{repository.fullName} · {repository.defaultBranch}</option>)}</select></Field><Field label="งานที่เกี่ยวข้อง (ไม่บังคับ)"><select className={inputClass} value={taskId} onChange={(event) => setTaskId(event.target.value)}><option value="">ทั้งโปรเจกต์ {data.project?.name ?? ""}</option>{data.tasks.map((task) => <option key={task.id} value={task.id}>{task.key} · {task.title}</option>)}</select></Field></div>
        {selectedRepository && <p className="rounded-xl bg-canvas px-3 py-2 text-xs leading-5 text-ink-2">Policy: runtime ≤ {selectedRepository.policy.maxRuntimeMinutes} นาที · token budget {selectedRepository.policy.maxTokenBudget.toLocaleString()} · patch ≤ {selectedRepository.policy.maxPatchFiles} ไฟล์ / {selectedRepository.policy.maxPatchBytes.toLocaleString()} bytes · {selectedRepository.policy.requireTests ? "ต้องผ่าน test" : "test เป็นตัวเลือก"}</p>}
        <Field label="คำขอเปลี่ยนโค้ด"><textarea className={`${inputClass} min-h-32 resize-y`} value={prompt} onChange={(event) => setPrompt(event.target.value)} required minLength={3} maxLength={12_000} placeholder="อธิบายการเปลี่ยนโค้ดที่ต้องการอย่างเจาะจง" /></Field>
        <Field label="ชื่อ Pull Request (ไม่บังคับ)"><input className={inputClass} value={title} onChange={(event) => setTitle(event.target.value)} maxLength={250} placeholder="ปล่อยว่างให้ Kanbo สร้างจากคำขอ" /></Field>
        <div className="flex items-center justify-between gap-3"><p className="text-xs leading-5 text-ink-3">repository content ถือเป็นข้อมูลไม่ไว้วางใจ; runner ส่งเฉพาะ context งานที่เลือก และบันทึก audit/test result กลับ Kanbo</p><Button variant="primary" type="submit" disabled={pending || !selectedRepository}><Play size={15} />{pending ? "กำลังส่งงาน…" : "สร้าง PR ด้วย Codex"}</Button></div>
      </>}
    </form> : <div className="soft-scroll max-h-[62dvh] space-y-3 overflow-y-auto pt-5">{jobs.length === 0 ? <Empty title="ยังไม่มี code jobs" body="เลือก private repository แล้วสร้าง branch/commit/Pull Request จากแท็บแรก" /> : jobs.map((job) => <CodeJobCard key={job.id} job={job} pending={pending} expanded={expanded === job.id} events={eventsByJob[job.id]} onInspect={() => void inspect(job)} onCancel={() => void cancel(job)} />)}</div>}
  </Modal>;
}

function CodeJobCard({ job, pending, expanded, events, onInspect, onCancel }: { job: GitHubCodeJob; pending: boolean; expanded: boolean; events?: GitHubCodeJobEvent[]; onInspect: () => void; onCancel: () => void }) {
  const active = ["queued", "running", "cancel_requested"].includes(job.status);
  const status = statusMeta(job.status);
  return <article className="rounded-[19px] border border-line bg-white p-4"><div className="flex flex-wrap items-center gap-2"><span className="font-display text-sm font-bold">{job.repositoryFullName}</span><Tag>branch: {job.headBranch}</Tag><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${status.className}`}>{status.label}</span><span className="ml-auto text-[10px] text-ink-3">{new Date(job.createdAt).toLocaleString("th-TH")}</span></div><p className="mt-2 line-clamp-2 text-xs leading-5 text-ink-3">คำขอ: {job.prompt}</p>{active && <div className="mt-3 rounded-xl bg-canvas px-3 py-2 text-xs text-ink-2"><div className="flex items-center gap-2"><div className="h-1.5 flex-1 overflow-hidden rounded-full bg-ink/[0.08]"><div className="h-full rounded-full bg-lilac-deep transition-all" style={{ width: `${Math.max(3, job.progress)}%` }} /></div><span>{job.progress}%</span></div><p className="mt-1.5 leading-5">{job.progressMessage || "กำลังรอ isolated runner"}</p></div>}{job.error && <p className="mt-3 rounded-xl bg-rose px-3 py-2 text-xs leading-5 text-rose-ink">{job.error}</p>}{job.result && <div className="mt-3 rounded-[14px] bg-canvas p-3"><p className="text-sm font-semibold leading-6">{job.result.summary}</p>{job.result.assistantSummary && <p className="mt-1 whitespace-pre-wrap text-xs leading-5 text-ink-2">{job.result.assistantSummary}</p>}{job.result.pullRequest && <a href={job.result.pullRequest.url} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-lilac-ink hover:underline">Pull Request #{job.result.pullRequest.number} <ExternalLink size={12} /></a>}{job.result.tests.length > 0 && <div className="mt-3 space-y-1">{job.result.tests.map((test, index) => <p key={`${test.command}-${index}`} className={`text-[11px] ${test.exitCode === 0 ? "text-mint-ink" : "text-rose-ink"}`}><FileCode2 className="mr-1 inline" size={12} /><code>{test.command}</code> · {test.exitCode === 0 ? "ผ่าน" : test.exitCode == null ? "ไม่ทำงาน" : `exit ${test.exitCode}`}</p>)}</div>}</div>}{job.usage.totalTokens !== null && <p className="mt-2 text-[11px] text-ink-3">Codex tokens: {job.usage.totalTokens.toLocaleString()} / budget {job.policy.maxTokenBudget.toLocaleString()}</p>}<button type="button" onClick={onInspect} className="mt-3 text-xs font-semibold text-lilac-ink hover:underline">{expanded ? "ซ่อน audit trail" : "ดู audit trail"}</button>{expanded && <div className="mt-2 rounded-xl border border-line bg-canvas/55 p-3"><p className="text-[11px] font-bold text-ink-2">Audit trail</p>{events ? events.length ? <ol className="mt-2 space-y-2">{events.map((event) => <li key={event.id} className="border-l-2 border-lilac-deep/35 pl-2.5 text-[11px] leading-5 text-ink-2"><span className="font-semibold">{event.message}</span><span className="ml-1.5 text-ink-3">{new Date(event.createdAt).toLocaleString("th-TH")}</span></li>)}</ol> : <p className="mt-2 text-xs text-ink-3">ยังไม่มี event</p> : <p className="mt-2 text-xs text-ink-3">กำลังโหลด audit trail…</p>}</div>}{active && <div className="mt-4 flex justify-end"><Button className="min-h-8 px-3" onClick={onCancel} disabled={pending || job.status === "cancel_requested"}>{job.status === "cancel_requested" ? <LoaderCircle className="animate-spin" size={14} /> : <Square size={14} />}{job.status === "cancel_requested" ? "กำลังยกเลิก…" : "ยกเลิก"}</Button></div>}</article>;
}

function statusMeta(status: string) {
  const map: Record<string, { label: string; className: string }> = {
    queued: { label: "อยู่ในคิว", className: "bg-lilac text-lilac-ink" },
    running: { label: "กำลังทำงาน", className: "bg-sky text-sky-ink" },
    cancel_requested: { label: "กำลังยกเลิก", className: "bg-butter text-butter-ink" },
    cancelled: { label: "ยกเลิกแล้ว", className: "bg-ink/[0.06] text-ink-3" },
    completed: { label: "สร้าง PR แล้ว", className: "bg-mint text-mint-ink" },
    failed: { label: "ล้มเหลว", className: "bg-rose text-rose-ink" },
  };
  return map[status] ?? { label: status, className: "bg-ink/[0.06] text-ink-3" };
}
