"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Bot, Check, ClipboardCheck, Clock3, ExternalLink, Play, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { AgentConnection, AgentJob, AgentJobEvent, api, Bootstrap } from "@/lib/client-types";
import { Button, Empty, Field, inputClass, Modal, Spinner, Tag } from "./ui";

type ConnectionResponse = { canManage: boolean; connections: AgentConnection[] };

export function AgentHubDialog({ data, onClose, onRefresh, onOpenSettings, notify }: {
  data: Bootstrap;
  onClose: () => void;
  onRefresh: () => void | Promise<void>;
  onOpenSettings: () => void;
  notify: (message: string) => void;
}) {
  const [tab, setTab] = useState<"run" | "jobs">("run");
  const [connections, setConnections] = useState<AgentConnection[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [jobs, setJobs] = useState<AgentJob[]>([]);
  const [eventsByJob, setEventsByJob] = useState<Record<string, AgentJobEvent[]>>({});
  const [expandedJob, setExpandedJob] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [connectionId, setConnectionId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [prompt, setPrompt] = useState("วิเคราะห์งานนี้ แล้วเสนอขั้นตอนถัดไปที่ทำได้จริง");
  const [mcpTool, setMcpTool] = useState("");
  const [mcpArguments, setMcpArguments] = useState("{}");
  const [proposalScope, setProposalScope] = useState<"project" | "workspace_project">("project");

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const [connectionData, jobData] = await Promise.all([
        api<ConnectionResponse>("/api/agents"),
        api<{ jobs: AgentJob[] }>(`/api/agent-jobs?projectId=${encodeURIComponent(proposalScope === "project" ? data.project?.id ?? "" : "")}`),
      ]);
      setConnections(connectionData.connections.filter((connection) => connection.enabled));
      setCanManage(connectionData.canManage);
      if (!connectionData.canManage) setProposalScope("project");
      setJobs(jobData.jobs);
      setConnectionId((current) => current && connectionData.connections.some((connection) => connection.id === current && connection.enabled) ? current : connectionData.connections.find((connection) => connection.enabled)?.id ?? "");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "โหลด agent integrations ไม่สำเร็จ");
    } finally {
      if (!quiet) setLoading(false);
    }
  }, [data.project?.id, notify, proposalScope]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!jobs.some((job) => ["queued", "running", "waiting_callback"].includes(job.status) || job.approvalInProgress)) return;
    const timer = window.setInterval(() => { void load(true); }, 3_000);
    return () => window.clearInterval(timer);
  }, [jobs, load]);
  const selected = useMemo(() => connections.find((connection) => connection.id === connectionId) ?? null, [connections, connectionId]);
  const workspaceProjectProposal = proposalScope === "workspace_project";

  async function run(event: FormEvent) {
    event.preventDefault();
    if (!selected) return;
    if (workspaceProjectProposal && !canManage) return notify("เฉพาะ Owner หรือ Admin เท่านั้นที่เริ่มข้อเสนอสร้างโปรเจกต์ได้");
    let parsedArguments: unknown = {};
    if (selected.provider === "mcp") {
      if (!mcpTool.trim()) return notify("ระบุ MCP tool ก่อนเริ่มงาน");
      try { parsedArguments = JSON.parse(mcpArguments); } catch { return notify("MCP arguments ต้องเป็น JSON ที่ถูกต้อง"); }
    }
    setPending(true);
    try {
      const result = await api<{ job: AgentJob }>("/api/agent-jobs", {
        method: "POST",
        body: JSON.stringify({
          connectionId: selected.id,
          projectId: workspaceProjectProposal ? null : data.project?.id ?? null,
          taskId: workspaceProjectProposal ? null : taskId || null,
          proposalScope: workspaceProjectProposal ? "workspace_project" : "project",
          prompt,
          mcpTool: selected.provider === "mcp" ? mcpTool.trim() : null,
          mcpArguments: parsedArguments,
        }),
      });
      setJobs((items) => [result.job, ...items.filter((item) => item.id !== result.job.id)]);
      setTab("jobs");
      if (result.job.status === "failed") notify(result.job.error || "Agent ทำงานไม่สำเร็จ");
      else if (result.job.status === "waiting_callback") notify("ส่งงานแล้ว กำลังรอ callback จาก workflow");
      else notify("Agent ประมวลผลงานเสร็จแล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "เริ่ม agent job ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function approve(job: AgentJob) {
    setPending(true);
    try {
      const result = await api<{ job: AgentJob; applied: { type: string; id: string }[] }>(`/api/agent-jobs/${job.id}/approve`, { method: "POST", body: "{}" });
      setJobs((items) => items.map((item) => item.id === job.id ? result.job : item));
      await onRefresh();
      notify(`นำ ${result.applied.length} action ไปใช้แล้ว`);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "อนุมัติ action ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function reject(job: AgentJob) {
    setPending(true);
    try {
      const result = await api<{ job: AgentJob }>(`/api/agent-jobs/${job.id}/reject`, { method: "POST", body: "{}" });
      setJobs((items) => items.map((item) => item.id === job.id ? result.job : item));
      notify("ปฏิเสธ action ของ agent แล้ว");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ปฏิเสธ action ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function inspect(job: AgentJob) {
    if (expandedJob === job.id) return setExpandedJob(null);
    setExpandedJob(job.id);
    if (eventsByJob[job.id]) return;
    try {
      const result = await api<{ job: AgentJob; events: AgentJobEvent[] }>(`/api/agent-jobs/${job.id}`);
      setJobs((items) => items.map((item) => item.id === job.id ? result.job : item));
      setEventsByJob((items) => ({ ...items, [job.id]: result.events }));
    } catch (reason) {
      setExpandedJob(null);
      notify(reason instanceof Error ? reason.message : "โหลดประวัติ agent job ไม่สำเร็จ");
    }
  }

  return <Modal open onClose={onClose} title="AI agents" wide>
    <div className="flex flex-wrap items-center gap-2 border-b border-line pb-4">
      <div className="flex rounded-[13px] border border-line bg-white p-1"><button type="button" onClick={() => setTab("run")} className={`rounded-[9px] px-3 py-1.5 text-xs font-semibold ${tab === "run" ? "bg-ink text-white" : "text-ink-3"}`}>เริ่มงาน</button><button type="button" onClick={() => setTab("jobs")} className={`rounded-[9px] px-3 py-1.5 text-xs font-semibold ${tab === "jobs" ? "bg-ink text-white" : "text-ink-3"}`}>Jobs <span className="ml-1 rounded-full bg-white/15 px-1.5">{jobs.length}</span></button></div>
      <Button className="ml-auto min-h-8 px-2.5" onClick={() => load(true)} disabled={loading || pending}><RefreshCw size={14} />รีเฟรช</Button>
      {canManage && <Button className="min-h-8 px-2.5" onClick={onOpenSettings}><Bot size={14} />ตั้งค่า integrations</Button>}
    </div>

    {loading ? <Spinner label="กำลังโหลด agents…" /> : tab === "run" ? <form onSubmit={run} className="space-y-4 pt-5">
      {connections.length === 0 ? <Empty title="ยังไม่มี agent ที่พร้อมใช้งาน" body="ผู้ดูแลต้องเพิ่ม integration และกำหนด secret บนเซิร์ฟเวอร์ก่อน" action={canManage ? <Button variant="primary" onClick={onOpenSettings}><Bot size={15} />เพิ่ม integration</Button> : undefined} /> : <>
        <div className="rounded-[18px] border border-lilac-deep/20 bg-lilac/25 p-3.5 text-sm leading-6 text-ink-2"><div className="flex items-center gap-2 font-semibold text-lilac-ink"><ShieldCheck size={15} />การเปลี่ยนข้อมูลจะเป็น “ข้อเสนอ” ก่อน</div><p className="mt-1 text-xs">{workspaceProjectProposal ? "Agent เสนอได้เพียงหนึ่งโปรเจกต์ พร้อมงานเริ่มต้นสูงสุด 20 รายการ และจะยังไม่สร้างอะไรจนกว่า Owner/Admin จะอนุมัติ" : "Agent จะไม่แก้ไขงานทันที ผู้ดูแลต้องตรวจและกดอนุมัติ action ที่เสนอทุกครั้ง"}</p></div>
        {canManage && <Field label="ขอบเขตข้อเสนอ"><select className={inputClass} value={proposalScope} onChange={(event) => setProposalScope(event.target.value as "project" | "workspace_project")}><option value="project">งานในโปรเจกต์ที่เลือก</option><option value="workspace_project">เสนอโปรเจกต์ใหม่สำหรับเวิร์กสเปซ</option></select></Field>}
        <div className={`grid gap-4 ${workspaceProjectProposal ? "" : "sm:grid-cols-2"}`}><Field label="Agent integration"><select className={inputClass} value={connectionId} onChange={(event) => setConnectionId(event.target.value)}>{connections.map((connection) => <option key={connection.id} value={connection.id}>{connection.name} · {providerLabel(connection.provider)}</option>)}</select></Field>{!workspaceProjectProposal && <Field label="งานที่เกี่ยวข้อง (ไม่บังคับ)"><select className={inputClass} value={taskId} onChange={(event) => setTaskId(event.target.value)}><option value="">ทั้งโปรเจกต์ {data.project?.name ?? ""}</option>{data.tasks.map((task) => <option key={task.id} value={task.id}>{task.key} · {task.title}</option>)}</select></Field>}</div>
        {selected?.provider === "mcp" && <div className="grid gap-4 sm:grid-cols-2"><Field label="MCP tool"><input className={inputClass} value={mcpTool} onChange={(event) => setMcpTool(event.target.value)} placeholder="เช่น create_issue" /></Field><Field label="MCP arguments (JSON)"><input className={inputClass} value={mcpArguments} onChange={(event) => setMcpArguments(event.target.value)} placeholder='{"title":"…"}' /></Field></div>}
        <Field label="คำสั่งสำหรับ agent"><textarea className={`${inputClass} min-h-32 resize-y`} value={prompt} onChange={(event) => setPrompt(event.target.value)} required minLength={3} maxLength={12_000} placeholder={workspaceProjectProposal ? "อธิบายเป้าหมายของโปรเจกต์ ทีมที่เกี่ยวข้อง และงานเริ่มต้นที่ต้องการให้เสนอ" : "อธิบายสิ่งที่ต้องการให้ agent วิเคราะห์หรือทำ"} /></Field>
        <div className="flex items-center justify-between gap-3"><p className="text-xs leading-5 text-ink-3">{workspaceProjectProposal ? "ระบบส่งเฉพาะบริบทสมาชิกของเวิร์กสเปซไปยัง integration เพื่อเสนอผู้รับผิดชอบ และตรวจทุก ID อีกครั้งก่อนสร้างจริง" : "ข้อมูลของโปรเจกต์และงานที่เลือกจะถูกส่งไปยัง integration นี้เท่านั้น"}</p><Button variant="primary" type="submit" disabled={pending || !selected || (workspaceProjectProposal && !canManage)}><Play size={15} />{pending ? "กำลังเริ่มงาน…" : workspaceProjectProposal ? "ขอข้อเสนอโปรเจกต์" : "เริ่ม agent job"}</Button></div>
      </>}
    </form> : <div className="soft-scroll max-h-[62dvh] space-y-3 overflow-y-auto pt-5">
      {jobs.length === 0 ? <Empty title="ยังไม่มี agent jobs" body="เลือก agent แล้วเริ่มงานจากแท็บแรก" /> : jobs.map((job) => <JobCard key={job.id} job={job} canManage={canManage} pending={pending} events={eventsByJob[job.id]} expanded={expandedJob === job.id} onInspect={() => inspect(job)} onApprove={() => approve(job)} onReject={() => reject(job)} />)}
    </div>}
  </Modal>;
}

function JobCard({ job, canManage, pending, events, expanded, onInspect, onApprove, onReject }: {
  job: AgentJob;
  canManage: boolean;
  pending: boolean;
  events?: AgentJobEvent[];
  expanded: boolean;
  onInspect: () => void;
  onApprove: () => void;
  onReject: () => void;
}) {
  const status = statusMeta(job.status);
  const active = ["queued", "running", "waiting_callback"].includes(job.status);
  return <article className="rounded-[19px] border border-line bg-white p-4">
    <div className="flex flex-wrap items-center gap-2">
      <span className="font-display text-sm font-bold">{job.connectionName}</span>
      <Tag>{providerLabel(job.connectionProvider)}</Tag>
      <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${status.className}`}>{status.label}</span>
      <span className="ml-auto text-[10px] text-ink-3">{new Date(job.createdAt).toLocaleString("th-TH")}</span>
    </div>
    <p className="mt-2 line-clamp-2 text-xs leading-5 text-ink-3">คำสั่ง: {job.prompt}</p>
    {active && <div className="mt-3 rounded-xl bg-canvas px-3 py-2 text-xs text-ink-2">
      <div className="flex items-center gap-2"><div className="h-1.5 flex-1 overflow-hidden rounded-full bg-ink/[0.08]"><div className="h-full rounded-full bg-lilac-deep transition-all" style={{ width: `${Math.max(3, job.progress)}%` }} /></div><span>{job.progress}%</span></div>
      <p className="mt-1.5 leading-5">{job.progressMessage || "กำลังรอ worker"} · ครั้งที่ {job.attemptCount}/{job.maxAttempts}</p>
    </div>}
    {job.error && <p className="mt-3 rounded-xl bg-rose px-3 py-2 text-xs leading-5 text-rose-ink">{job.error}</p>}
    {job.output && <div className="mt-3 rounded-[14px] bg-canvas p-3"><p className="text-sm font-semibold leading-6">{job.output.summary}</p>{job.output.message && <p className="mt-1 whitespace-pre-wrap text-xs leading-5 text-ink-2">{job.output.message}</p>}</div>}
    {(job.usage.totalTokens !== null || job.usage.estimatedCostUsd !== null) && <p className="mt-2 text-[11px] text-ink-3">{job.usage.totalTokens !== null && <>Tokens: {job.usage.totalTokens.toLocaleString()}</>}{job.usage.totalTokens !== null && job.usage.estimatedCostUsd !== null && " · "}{job.usage.estimatedCostUsd !== null && <>ต้นทุนประมาณ ${job.usage.estimatedCostUsd.toFixed(6)}</>}</p>}
    {job.proposedActions.length > 0 && <div className="mt-3"><div className="flex items-center gap-2 text-xs font-bold"><ClipboardCheck size={14} />ข้อเสนอ {job.proposedActions.length} รายการ</div><ul className="mt-2 space-y-1.5">{job.proposedActions.map((action, index) => <li key={index} className="rounded-xl border border-lilac-deep/15 bg-lilac/20 px-3 py-2 text-xs leading-5">{actionLabel(action)}</li>)}</ul></div>}
    <button type="button" onClick={onInspect} className="mt-3 text-xs font-semibold text-lilac-ink hover:underline">{expanded ? "ซ่อนประวัติการทำงาน" : "ดูประวัติการทำงาน"}</button>
    {expanded && <div className="mt-2 rounded-xl border border-line bg-canvas/55 p-3"><p className="text-[11px] font-bold text-ink-2">Audit trail</p>{events ? events.length ? <ol className="mt-2 space-y-2">{events.map((event) => <li key={event.id} className="border-l-2 border-lilac-deep/35 pl-2.5 text-[11px] leading-5 text-ink-2"><span className="font-semibold">{event.message}</span><span className="ml-1.5 text-ink-3">{new Date(event.createdAt).toLocaleString("th-TH")}</span></li>)}</ol> : <p className="mt-2 text-xs text-ink-3">ยังไม่มี event</p> : <p className="mt-2 text-xs text-ink-3">กำลังโหลดประวัติ…</p>}</div>}
    {job.status === "awaiting_approval" && canManage && <div className="mt-4 flex flex-wrap justify-end gap-2">{job.approvalInProgress && <span className="mr-auto self-center text-xs text-ink-3">ผู้ดูแลคนอื่นกำลังดำเนินการ</span>}<Button className="min-h-8 px-3" onClick={onReject} disabled={pending || job.approvalInProgress}><XCircle size={14} />ปฏิเสธ</Button><Button variant="primary" className="min-h-8 px-3" onClick={onApprove} disabled={pending || job.approvalInProgress}><Check size={14} />ตรวจแล้วและนำไปใช้</Button></div>}
    {job.status === "waiting_callback" && <p className="mt-3 flex items-center gap-1.5 text-xs text-butter-ink"><Clock3 size={13} />กำลังรอ workflow ภายนอก callback กลับมา</p>}
  </article>;
}

function actionLabel(action: AgentJob["proposedActions"][number]) {
  if (action.type === "create_task") return `สร้างงาน: ${action.title}`;
  if (action.type === "update_task") return `แก้ไขงาน ${action.taskId}`;
  if (action.type === "create_project") return `สร้างโปรเจกต์: ${action.name}${action.initialTasks?.length ? ` พร้อมงานเริ่มต้น ${action.initialTasks.length} รายการ` : ""}`;
  return `เพิ่มความคิดเห็นในงาน ${action.taskId}: ${action.body}`;
}

function providerLabel(provider: AgentConnection["provider"]) {
  return ({ openai: "OpenAI Agents", anthropic: "Claude", gemini: "Gemini", "openai-compatible": "OpenAI-compatible", local: "Local self-host", mcp: "MCP", n8n: "n8n", webhook: "Custom webhook" } as Record<string, string>)[provider] || provider;
}

function statusMeta(status: string) {
  const map: Record<string, { label: string; className: string }> = {
    queued: { label: "อยู่ในคิว", className: "bg-lilac text-lilac-ink" },
    running: { label: "กำลังทำงาน", className: "bg-sky text-sky-ink" },
    waiting_callback: { label: "รอ callback", className: "bg-butter text-butter-ink" },
    awaiting_approval: { label: "รอตรวจ", className: "bg-lilac text-lilac-ink" },
    completed: { label: "เสร็จแล้ว", className: "bg-mint text-mint-ink" },
    applied: { label: "นำไปใช้แล้ว", className: "bg-mint text-mint-ink" },
    rejected: { label: "ไม่อนุมัติ", className: "bg-rose text-rose-ink" },
    failed: { label: "ล้มเหลว", className: "bg-rose text-rose-ink" },
  };
  return map[status] ?? { label: status, className: "bg-ink/[0.06] text-ink-3" };
}
