"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowLeft, CheckCircle2, FileSearch, FolderCog, Plus, RefreshCw, ScanSearch, ShieldCheck, Sparkles, XCircle } from "lucide-react";
import { api, AppUser, Bootstrap, LocalSource, LocalSourceDetail, LocalSourceOverview, LocalSourcePlan, LocalSourceScan, Project } from "@/lib/client-types";
import { Button, Empty, Field, inputClass, Modal, Spinner, Tag } from "./ui";

type Props = {
  data: Bootstrap;
  onClose: () => void;
  onRefresh: () => Promise<void>;
  notify: (message: string) => void;
};

export function LocalSourceDialog({ data, onClose, onRefresh, notify }: Props) {
  const [overview, setOverview] = useState<LocalSourceOverview | null>(null);
  const [detail, setDetail] = useState<LocalSourceDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const [registerOpen, setRegisterOpen] = useState(false);
  const [planOpen, setPlanOpen] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    try {
      const next = await api<LocalSourceOverview>("/api/local-sources");
      setOverview(next);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "โหลด Local Sources ไม่สำเร็จ");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  const loadDetail = useCallback(async (sourceId: string) => {
    setLoading(true);
    try {
      const next = await api<LocalSourceDetail>(`/api/local-sources/${encodeURIComponent(sourceId)}`);
      setDetail(next);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "โหลดรายละเอียด Source ไม่สำเร็จ");
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => { void loadOverview(); }, [loadOverview]);

  async function register(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const fields = new FormData(event.currentTarget);
    try {
      const result = await api<{ source: LocalSource }>("/api/local-sources", {
        method: "POST",
        body: JSON.stringify({ path: fields.get("path"), displayName: fields.get("displayName") || undefined }),
      });
      setRegisterOpen(false);
      await loadOverview();
      await loadDetail(result.source.id);
      notify("ลงทะเบียน Local Source แล้ว — กด Scan เพื่ออ่านข้อมูลแบบ read-only");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ลงทะเบียน Source ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function scan() {
    if (!detail) return;
    setPending(true);
    try {
      const result = await api<{ scan: LocalSourceScan }>(`/api/local-sources/${encodeURIComponent(detail.source.id)}/scans`, { method: "POST", body: "{}" });
      await loadDetail(detail.source.id);
      await loadOverview();
      notify(`สแกนเสร็จแล้ว: ${result.scan.fileCount.toLocaleString("en-US")} ไฟล์ — ยังไม่มีคำสั่งใดถูกรัน`);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "สแกน Source ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function approve(plan: LocalSourcePlan) {
    setPending(true);
    try {
      const result = await api<{ plan: LocalSourcePlan; applied: { projectId: string; taskIds: string[] } }>(`/api/local-source-plans/${encodeURIComponent(plan.id)}/approve`, { method: "POST", body: "{}" });
      await Promise.all([loadDetail(plan.sourceId), loadOverview(), onRefresh()]);
      notify(`อนุมัติแล้ว: สร้าง ${result.applied.taskIds.length} งานใน Kanbo; source เดิมยังไม่ได้ถูกแก้ไข`);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "อนุมัติแผนไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  async function reject(plan: LocalSourcePlan) {
    setPending(true);
    try {
      await api(` /api/local-source-plans/${encodeURIComponent(plan.id)}/reject`.trim(), { method: "POST", body: "{}" });
      await loadDetail(plan.sourceId);
      notify("ปฏิเสธแผน Local Source แล้ว ยังไม่มีงานหรือไฟล์ใดถูกแก้ไข");
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "ปฏิเสธแผนไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }

  return (
    <Modal open onClose={onClose} title="Local Sources" wide>
      {loading && !overview ? <Spinner label="กำลังโหลด Local Sources…" /> : !overview ? <Empty title="โหลด Local Sources ไม่สำเร็จ" action={<Button onClick={() => void loadOverview()}>ลองใหม่</Button>} /> : (
        <div className="space-y-5">
          {!overview.runtime.available ? (
            <div className="rounded-2xl border border-butter-deep/25 bg-butter/35 p-4">
              <div className="flex gap-3"><ShieldCheck className="mt-0.5 shrink-0 text-butter-ink" size={19} /><div><p className="font-semibold text-ink">Local Source ยังไม่พร้อมบน runtime นี้</p><p className="mt-1 text-sm leading-6 text-ink-2">{overview.runtime.reason}</p><p className="mt-2 text-xs leading-5 text-ink-3">Source mode จะไม่เปิดบน Docker/production หรือเครื่องอื่น และจะไม่ให้ browser เข้าถึงไฟล์ในดิสก์โดยตรง</p></div></div>
            </div>
          ) : detail ? (
            <SourceDetail
              detail={detail}
              projects={data.projects}
              users={data.users}
              pending={pending || loading}
              onBack={() => { setDetail(null); setPlanOpen(false); }}
              onScan={() => void scan()}
              onOpenPlan={() => setPlanOpen(true)}
              onApprove={(plan) => void approve(plan)}
              onReject={(plan) => void reject(plan)}
            />
          ) : registerOpen ? (
            <form onSubmit={register} className="mx-auto max-w-2xl space-y-4">
              <div className="rounded-2xl border border-sky-deep/20 bg-sky/30 p-4 text-sm leading-6 text-ink-2"><b className="text-ink">Windows local mode:</b> Kanbo server ต้องรันบนเครื่องเดียวกับ source. ระบบจะเก็บ path ไว้ฝั่ง server เท่านั้น และ scan แบบ read-only โดยไม่รัน build, test หรือ script ใด ๆ</div>
              <Field label="Source path" hint="ระบุ absolute path ของโฟลเดอร์โปรเจกต์ เช่น C:\\work\\legacy-crm">
                <input className={inputClass} name="path" required autoFocus maxLength={1200} placeholder="C:\\work\\legacy-crm" />
              </Field>
              <Field label="ชื่อแสดงใน Kanbo" hint="ไม่บังคับ — หากเว้นไว้จะใช้ชื่อโฟลเดอร์">
                <input className={inputClass} name="displayName" maxLength={120} placeholder="Legacy CRM" />
              </Field>
              <div className="flex justify-end gap-2"><Button onClick={() => setRegisterOpen(false)}>กลับ</Button><Button variant="primary" type="submit" disabled={pending}>{pending ? "กำลังตรวจสอบ…" : "ลงทะเบียน Source"}</Button></div>
            </form>
          ) : (
            <>
              <div className="flex flex-col gap-3 rounded-2xl border border-line bg-white/60 p-4 sm:flex-row sm:items-center">
                <div className="flex min-w-0 gap-3"><FolderCog className="mt-0.5 shrink-0 text-lilac-ink" size={20} /><div><p className="font-semibold">เริ่มจาก source ในเครื่องเดียวกัน</p><p className="mt-0.5 text-sm leading-5 text-ink-3">ลงทะเบียน path → Scan แบบ read-only → เลือกโปรเจกต์ทุกครั้ง → ตรวจแผนก่อนสร้างงาน</p></div></div>
                <Button variant="primary" className="sm:ml-auto" onClick={() => setRegisterOpen(true)}><Plus size={16} /> เพิ่ม Local Source</Button>
              </div>
              {overview.sources.length === 0 ? <Empty title="ยังไม่มี Local Source" body="ระบุโฟลเดอร์โปรเจกต์เก่าบน Windows เครื่องที่กำลังรัน Kanbo เพื่อเริ่มสแกนอย่างปลอดภัย" action={<Button variant="primary" onClick={() => setRegisterOpen(true)}><Plus size={16} />เพิ่ม Source</Button>} /> : (
                <div className="grid gap-3 md:grid-cols-2">
                  {overview.sources.map((source) => <button key={source.id} onClick={() => void loadDetail(source.id)} className="rounded-2xl border border-line bg-white p-4 text-left transition hover:border-lilac-deep hover:shadow-sm"><div className="flex items-start gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-lilac/55 text-lilac-ink"><FolderCog size={19} /></span><span className="min-w-0 flex-1"><span className="flex items-center gap-2"><span className="truncate font-semibold">{source.displayName}</span><StatusChip status={source.status} /></span><span className="mt-1 block text-xs text-ink-3">{source.lastScan ? `สแกนล่าสุด ${new Date(source.lastScan.createdAt).toLocaleString("th-TH")} · ${source.lastScan.fileCount.toLocaleString("en-US")} ไฟล์` : "ยังไม่เคยสแกน"}</span></span></div></button>)}
                </div>
              )}
            </>
          )}
          {detail && planOpen && <PlanCreateForm detail={detail} projects={data.projects} pending={pending} onClose={() => setPlanOpen(false)} onCreated={async () => { setPlanOpen(false); await loadDetail(detail.source.id); notify("สร้าง draft work plan แล้ว — ตรวจรายการก่อนอนุมัติ"); }} notify={notify} />}
        </div>
      )}
    </Modal>
  );
}

function SourceDetail({ detail, projects, users, pending, onBack, onScan, onOpenPlan, onApprove, onReject }: {
  detail: LocalSourceDetail;
  projects: Project[];
  users: AppUser[];
  pending: boolean;
  onBack: () => void;
  onScan: () => void;
  onOpenPlan: () => void;
  onApprove: (plan: LocalSourcePlan) => void;
  onReject: (plan: LocalSourcePlan) => void;
}) {
  const latest = detail.scans[0] ?? null;
  const markerTotal = latest ? latest.summary.markers.todo + latest.summary.markers.fixme + latest.summary.markers.bug + latest.summary.markers.xxx + latest.summary.markers.hack : 0;
  return <div className="space-y-5">
    <div className="flex flex-wrap items-center gap-3"><Button onClick={onBack}><ArrowLeft size={16} /> Sources</Button><div className="min-w-0"><div className="flex items-center gap-2"><h3 className="truncate font-display text-xl font-bold">{detail.source.displayName}</h3><StatusChip status={detail.source.status} /></div><p className="mt-0.5 text-xs text-ink-3">Path อยู่เฉพาะบน local server · ไม่มี source content ถูกเปิดเป็น public API</p></div><div className="ml-auto flex gap-2"><Button onClick={onScan} disabled={pending}><RefreshCw size={15} /> {latest ? "Scan ใหม่" : "Scan source"}</Button>{latest && <Button variant="primary" onClick={onOpenPlan} disabled={pending}><Sparkles size={15} /> สร้าง work plan</Button>}</div></div>
    {!latest ? <Empty title="ยังไม่มีผลการสแกน" body="Scan จะอ่านเฉพาะ metadata/manifest/marker ที่ปลอดภัย และไม่ execute คำสั่งในโปรเจกต์" action={<Button variant="primary" onClick={onScan} disabled={pending}><ScanSearch size={16} />Scan แบบ read-only</Button>} /> : <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><Metric label="ไฟล์ที่ตรวจ" value={latest.fileCount.toLocaleString("en-US")} /><Metric label="ภาษา/เทคโนโลยี" value={String(latest.summary.technologies.length)} /><Metric label="TODO / FIXME" value={markerTotal.toLocaleString("en-US")} /><Metric label="คำสั่งที่พบ" value={String(latest.summary.detectedScripts.length)} /></div>
      <div className="grid gap-4 lg:grid-cols-[1.2fr_.8fr]"><div className="rounded-2xl border border-line bg-white p-4"><p className="text-sm font-semibold">ผล static scan</p><div className="mt-3 flex flex-wrap gap-2">{latest.summary.technologies.length ? latest.summary.technologies.map((item) => <Tag key={item}>{item}</Tag>) : <span className="text-sm text-ink-3">ยังไม่พบ manifest ที่ระบุเทคโนโลยี</span>}</div>{latest.summary.languages.length > 0 && <p className="mt-3 text-xs leading-5 text-ink-3">{latest.summary.languages.map((language) => `${language.name} ${language.files}`).join(" · ")}</p>}{latest.summary.detectedScripts.length > 0 && <div className="mt-3 rounded-xl bg-sky/25 p-3 text-xs leading-5 text-ink-2"><b className="text-ink">ตรวจพบ command metadata:</b> {latest.summary.detectedScripts.join(", ")}<br /><span className="text-ink-3">ระบบยังไม่ได้รันคำสั่งเหล่านี้</span></div>}</div><div className="rounded-2xl border border-line bg-white p-4"><p className="text-sm font-semibold">ขอบเขตที่ข้ามอย่างปลอดภัย</p><p className="mt-2 text-xs leading-5 text-ink-3">โฟลเดอร์ที่ข้าม {latest.summary.ignoredDirectories} · ไฟล์ความลับ {latest.summary.ignoredSensitiveFiles} · link/reparse {latest.summary.skippedLinks} · ไฟล์ใหญ่ {latest.summary.skippedLargeFiles}</p>{latest.summary.git.detected && <p className="mt-3 text-xs text-ink-2">Git: {latest.summary.git.branch ?? "detached"}{latest.summary.git.commit ? ` · ${latest.summary.git.commit.slice(0, 12)}` : ""}</p>}</div></div>
      {latest.summary.markers.files.length > 0 && <div className="rounded-2xl border border-line bg-white p-4"><p className="text-sm font-semibold">ไฟล์ที่มี marker</p><div className="mt-3 grid gap-2 sm:grid-cols-2">{latest.summary.markers.files.map((file) => <div key={file.path} className="rounded-xl bg-canvas px-3 py-2 text-xs"><span className="font-semibold text-ink">{file.path}</span><span className="ml-2 text-ink-3">TODO {file.todo} · FIXME {file.fixme} · BUG {file.bug} · XXX {file.xxx}</span></div>)}</div></div>}
      {latest.summary.warnings.length > 0 && <div className="rounded-2xl border border-butter-deep/20 bg-butter/25 p-4 text-xs leading-5 text-ink-2">{latest.summary.warnings.map((warning) => <p key={warning}>• {warning}</p>)}</div>}
    </>}
    {detail.plans.length > 0 && <div className="space-y-3 border-t border-line pt-5"><div className="flex items-center gap-2"><FileSearch size={17} /><h4 className="font-display text-lg font-bold">Work plans</h4></div>{detail.plans.map((plan) => <PlanCard key={plan.id} plan={plan} projects={projects} users={users} pending={pending} onApprove={() => onApprove(plan)} onReject={() => onReject(plan)} />)}</div>}
  </div>;
}

function PlanCreateForm({ detail, projects, pending, onClose, onCreated, notify }: { detail: LocalSourceDetail; projects: Project[]; pending: boolean; onClose: () => void; onCreated: () => Promise<void>; notify: (message: string) => void }) {
  const [mode, setMode] = useState<"existing" | "new">(projects.length ? "existing" : "new");
  const [working, setWorking] = useState(false);
  const latest = detail.scans[0];
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!latest) return;
    const fields = new FormData(event.currentTarget);
    const destination = mode === "existing"
      ? { kind: "existing", projectId: String(fields.get("projectId") || "") }
      : { kind: "new", project: { name: String(fields.get("projectName") || detail.source.displayName), keyPrefix: String(fields.get("keyPrefix") || "KAN"), tone: "peach", sprint: String(fields.get("sprint") || "Sprint 1"), startDate: null, endDate: null } };
    setWorking(true);
    try {
      await api(`/api/local-sources/${encodeURIComponent(detail.source.id)}/plans`, { method: "POST", body: JSON.stringify({ scanId: latest.id, destination }) });
      await onCreated();
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "สร้าง work plan ไม่สำเร็จ");
    } finally { setWorking(false); }
  }
  return <div className="rounded-2xl border-2 border-lilac-deep/20 bg-lilac/20 p-4"><div className="flex items-center gap-2"><Sparkles size={17} className="text-lilac-ink" /><p className="font-semibold">สร้าง draft work plan จาก scan ล่าสุด</p></div><p className="mt-1 text-xs leading-5 text-ink-3">ต้องเลือกปลายทางทุกครั้ง และจะยังไม่มี task/assignment ถูกสร้างจนกว่าจะกดอนุมัติแผน</p><form onSubmit={submit} className="mt-4 space-y-3"><div className="flex gap-2 text-sm"><label className="flex items-center gap-2"><input type="radio" checked={mode === "existing"} onChange={() => setMode("existing")} disabled={!projects.length} /> ใช้โปรเจกต์เดิม</label><label className="flex items-center gap-2"><input type="radio" checked={mode === "new"} onChange={() => setMode("new")} /> เสนอสร้างโปรเจกต์ใหม่</label></div>{mode === "existing" ? <Field label="โปรเจกต์ปลายทาง"><select className={inputClass} name="projectId" defaultValue={projects[0]?.id} required>{projects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}</select></Field> : <div className="grid gap-3 sm:grid-cols-2"><Field label="ชื่อโปรเจกต์"><input className={inputClass} name="projectName" required defaultValue={detail.source.displayName} maxLength={100} /></Field><Field label="รหัสนำหน้า"><input className={inputClass} name="keyPrefix" defaultValue="KAN" required pattern="[A-Za-z][A-Za-z0-9]{1,7}" /></Field><Field label="Sprint"><input className={inputClass} name="sprint" defaultValue="Sprint 1" maxLength={80} /></Field></div>}<div className="flex justify-end gap-2"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={working || pending}>{working ? "กำลังสร้าง…" : "สร้าง draft plan"}</Button></div></form></div>;
}

function PlanCard({ plan, projects, users, pending, onApprove, onReject }: { plan: LocalSourcePlan; projects: Project[]; users: AppUser[]; pending: boolean; onApprove: () => void; onReject: () => void }) {
  const usersById = useMemo(() => new Map(users.map((user) => [user.id, user])), [users]);
  const destination = plan.destination;
  const projectName = destination.kind === "existing" ? projects.find((project) => project.id === destination.projectId)?.name ?? "โปรเจกต์เดิม" : `โปรเจกต์ใหม่: ${destination.project.name}`;
  return <article className="rounded-2xl border border-line bg-white p-4"><div className="flex flex-wrap items-start gap-2"><div className="min-w-0 flex-1"><div className="flex flex-wrap items-center gap-2"><p className="font-semibold">{projectName}</p><PlanStatusChip status={plan.status} /></div><p className="mt-1 text-xs leading-5 text-ink-3">{plan.summary}</p></div>{plan.status === "draft" && <div className="flex gap-2"><Button variant="danger" onClick={onReject} disabled={pending}><XCircle size={15} /> ปฏิเสธ</Button><Button variant="primary" onClick={onApprove} disabled={pending}><CheckCircle2 size={15} /> อนุมัติแผน</Button></div>}</div>{plan.statusMessage && <p className={`mt-3 rounded-xl px-3 py-2 text-xs ${plan.status === "stale" ? "bg-rose/35 text-rose-ink" : "bg-canvas text-ink-3"}`}>{plan.statusMessage}</p>}<ol className="mt-4 space-y-2">{plan.tasks.map((task, index) => <li key={`${plan.id}-${index}`} className="rounded-xl bg-canvas px-3 py-3"><div className="flex flex-wrap items-start gap-2"><span className="grid h-5 min-w-5 place-items-center rounded-full bg-lilac/60 px-1 text-[10px] font-bold text-lilac-ink">{index + 1}</span><div className="min-w-0 flex-1"><p className="text-sm font-semibold">{task.title}</p><p className="mt-0.5 text-xs leading-5 text-ink-3">{task.description}</p><div className="mt-2 flex flex-wrap gap-1.5">{task.tags.map((tag) => <Tag key={tag}>{tag}</Tag>)}{task.priority && <Tag>{task.priority}</Tag>}{task.points != null && <Tag>{task.points} pts</Tag>}{task.dependsOn.length > 0 && <Tag>หลังงาน {task.dependsOn.map((item) => item + 1).join(", ")}</Tag>}</div>{task.fileRefs.length > 0 && <p className="mt-2 truncate text-[11px] text-ink-3">อ้างอิง: {task.fileRefs.join(", ")}</p>}</div><span className="text-xs text-ink-3">{task.assigneeIds.length ? task.assigneeIds.map((userId) => usersById.get(userId)?.name ?? "สมาชิกเดิม").join(", ") : "ยังไม่กำหนดผู้รับผิดชอบ"}</span></div></li>)}</ol><p className="mt-3 text-[11px] leading-5 text-ink-3">การอนุมัติจะสร้าง task เป็น Backlog เท่านั้น — ไม่สั่งรัน code, build หรือ test และไม่แก้ source folder</p></article>;
}

function Metric({ label, value }: { label: string; value: string }) { return <div className="rounded-2xl border border-line bg-white p-3"><p className="text-[11px] font-semibold uppercase tracking-wide text-ink-3">{label}</p><p className="mt-1 font-display text-2xl font-bold">{value}</p></div>; }
function StatusChip({ status }: { status: LocalSource["status"] }) { const map = { registered: "ลงทะเบียนแล้ว", available: "พร้อม", unavailable: "ไม่พร้อม" }; const tone = status === "available" ? "bg-mint text-mint-ink" : status === "unavailable" ? "bg-rose text-rose-ink" : "bg-butter text-butter-ink"; return <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${tone}`}>{map[status]}</span>; }
function PlanStatusChip({ status }: { status: LocalSourcePlan["status"] }) { const map = { draft: "รอตรวจ", approved: "อนุมัติแล้ว", rejected: "ไม่อนุมัติ", stale: "ต้องสแกนใหม่" }; const tone = status === "approved" ? "bg-mint text-mint-ink" : status === "rejected" || status === "stale" ? "bg-rose text-rose-ink" : "bg-lilac text-lilac-ink"; return <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${tone}`}>{map[status]}</span>; }
