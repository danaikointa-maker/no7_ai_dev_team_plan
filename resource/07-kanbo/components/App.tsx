"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Bell,
  Bot,
  CalendarRange,
  CheckCheck,
  ChevronDown,
  Inbox as InboxIcon,
  KanbanSquare,
  LogOut,
  GitPullRequest,
  FolderSearch,
  Plus,
  Search,
  Settings,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api, AppUser, Bootstrap, COLUMNS, formatDate, Notification, Project, TONE_HEX, Tone, Task, View } from "@/lib/client-types";
import { Avatar, AvatarStack, Button, Empty, Field, inputClass, Modal, Spinner, Toast } from "./app/ui";
import { BoardView } from "./app/BoardView";
import { InboxView } from "./app/InboxView";
import { TeamView } from "./app/TeamView";
import { TimelineView } from "./app/TimelineView";
import { TaskDialog } from "./app/TaskDialog";
import { SearchDialog } from "./app/SearchDialog";
import { SettingsDialog } from "./app/SettingsDialog";
import { AgentHubDialog } from "./app/AgentHubDialog";
import { CodeHubDialog } from "./app/CodeHubDialog";
import { LocalSourceDialog } from "./app/LocalSourceDialog";

const VIEWS: { id: View; icon: React.ReactNode }[] = [
  { id: "Board", icon: <KanbanSquare size={16} /> },
  { id: "Timeline", icon: <CalendarRange size={16} /> },
  { id: "Team", icon: <Users size={16} /> },
  { id: "Inbox", icon: <InboxIcon size={16} /> },
];

export default function App() {
  const [data, setData] = useState<Bootstrap | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [view, setView] = useState<View>("Board");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [taskDialog, setTaskDialog] = useState<{ id?: string; column?: Task["column"] } | null>(null);
  const [projectDialog, setProjectDialog] = useState(false);
  const [inviteDialog, setInviteDialog] = useState(false);
  const [settingsDialog, setSettingsDialog] = useState(false);
  const [settingsTab, setSettingsTab] = useState<"profile" | "workspace" | "agents">("profile");
  const [agentHubOpen, setAgentHubOpen] = useState(false);
  const [codeHubOpen, setCodeHubOpen] = useState(false);
  const [localSourcesOpen, setLocalSourcesOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [inboxThread, setInboxThread] = useState<string | null>(null);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const currentProject = useRef<string | null>(null);
  const currentTask = useRef<string | null>(null);

  const notify = useCallback((message: string) => setToast(message), []);

  const load = useCallback(async (requestedProject?: string | null, quiet = false) => {
    if (!quiet) setLoading(true);
    try {
      const suffix = requestedProject ? `?projectId=${encodeURIComponent(requestedProject)}` : "";
      const next = await api<Bootstrap>(`/api/bootstrap${suffix}`);
      setData(next);
      setProjectId(next.project?.id ?? null);
      currentProject.current = next.project?.id ?? null;
      setError("");
      return next;
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "โหลดข้อมูลไม่สำเร็จ");
      return null;
    } finally {
      if (!quiet) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const requestedView = params.get("view") as View | null;
    if (requestedView && VIEWS.some((item) => item.id === requestedView)) setView(requestedView);
    const chatgptResult = params.get("chatgpt");
    const githubResult = params.get("github");
    if (chatgptResult || githubResult) {
      params.delete("chatgpt");
      params.delete("github");
      const cleanUrl = `${window.location.pathname}${params.size ? `?${params.toString()}` : ""}${window.location.hash}`;
      window.history.replaceState({}, "", cleanUrl);
      if (chatgptResult === "connected") {
        setSettingsTab("profile");
        setSettingsDialog(true);
        notify("เชื่อมต่อ ChatGPT แล้ว");
      } else if (chatgptResult === "failed") {
        notify("เชื่อมต่อ ChatGPT ไม่สำเร็จ กรุณาลองใหม่");
      } else if (chatgptResult === "resume") {
        notify("กรุณาเข้าสู่ระบบ Kanbo ก่อนเชื่อมต่อ ChatGPT");
      }
      if (githubResult === "connected") {
        setSettingsTab("agents");
        setSettingsDialog(true);
        notify("เชื่อมต่อ GitHub App แล้ว — เลือก private repository ต่อได้ใน AI agents");
      } else if (githubResult === "failed") {
        notify("เชื่อมต่อ GitHub App ไม่สำเร็จ กรุณาลองใหม่");
      } else if (githubResult === "resume") {
        notify("กรุณาเข้าสู่ระบบ Kanbo ก่อนเชื่อมต่อ GitHub App");
      }
    }
    load(params.get("project"));
    const task = params.get("task");
    const thread = params.get("thread");
    if (task) setTaskDialog({ id: task });
    if (thread) setInboxThread(thread);
  }, [load, notify]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setSearchOpen(true);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const loadNotifications = useCallback(async () => {
    try {
      const result = await api<{ notifications: Notification[]; unread: number }>("/api/notifications");
      setNotifications(result.notifications);
      setUnreadCount(result.unread);
    } catch {}
  }, []);

  useEffect(() => {
    loadNotifications();
    const timer = window.setInterval(loadNotifications, 15_000);
    return () => window.clearInterval(timer);
  }, [loadNotifications]);

  useEffect(() => {
    const heartbeat = () => api("/api/presence", { method: "POST", body: JSON.stringify({ projectId: currentProject.current, taskId: currentTask.current, state: "online" }) }).catch(() => {});
    heartbeat();
    const timer = window.setInterval(heartbeat, 25_000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    currentTask.current = taskDialog?.id ?? null;
  }, [taskDialog]);

  function updateUrl(next: { project?: string | null; view?: View; task?: string | null; thread?: string | null }) {
    const url = new URL(window.location.href);
    const values = {
      project: next.project === undefined ? projectId : next.project,
      view: next.view ?? view,
      task: next.task === undefined ? taskDialog?.id : next.task,
      thread: next.thread === undefined ? inboxThread : next.thread,
    };
    for (const [key, value] of Object.entries(values)) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    window.history.replaceState({}, "", url);
  }

  async function switchProject(idToLoad: string) {
    setProjectId(idToLoad);
    updateUrl({ project: idToLoad });
    await load(idToLoad);
  }

  function switchView(next: View) {
    setView(next);
    updateUrl({ view: next });
  }

  function openThread(idToOpen: string, targetProject?: string | null) {
    const destinationProject = targetProject ?? projectId;
    setInboxThread(idToOpen);
    setView("Inbox");
    if (targetProject && targetProject !== projectId) void switchProject(targetProject);
    updateUrl({ project: destinationProject, view: "Inbox", thread: idToOpen });
  }

  function openTask(idToOpen: string) {
    setTaskDialog({ id: idToOpen });
    updateUrl({ task: idToOpen });
  }

  function closeTask() {
    setTaskDialog(null);
    updateUrl({ task: null });
  }

  async function logout() {
    await api("/api/auth/logout", { method: "POST", body: "{}" });
    window.location.href = "/login";
  }

  async function markAllNotifications() {
    await api("/api/notifications", { method: "PATCH", body: JSON.stringify({ all: true }) });
    await loadNotifications();
  }

  async function openNotificationItem(notification: Notification) {
    setNotificationsOpen(false);
    if (!notification.readAt) {
      setNotifications((items) => items.map((item) => item.id === notification.id ? { ...item, readAt: new Date().toISOString() } : item));
      setUnreadCount((count) => Math.max(0, count - 1));
      try {
        await api("/api/notifications", { method: "PATCH", body: JSON.stringify({ ids: [notification.id] }) });
      } catch {
        await loadNotifications();
      }
    }
    if (notification.link) openNotification(notification.link, openTask, switchView, switchProject, openThread);
  }

  const onlineIds = useMemo(() => new Set(data?.presence.map((item) => item.userId) ?? []), [data?.presence]);
  const usersById = useMemo(() => new Map(data?.users.map((user) => [user.id, user]) ?? []), [data?.users]);
  const canManage = data?.membership.role === "owner" || data?.membership.role === "admin";

  if (loading && !data) return <div className="grid min-h-dvh place-items-center bg-canvas"><Spinner label="กำลังเปิดเวิร์กสเปซ…" /></div>;
  if (error && !data) return <div className="grid min-h-dvh place-items-center bg-canvas p-6"><Empty title="เปิดเวิร์กสเปซไม่สำเร็จ" body={error} action={<Button variant="primary" onClick={() => load()}>ลองใหม่</Button>} /></div>;
  if (!data) return null;

  return (
    <div className="relative flex min-h-dvh flex-col bg-canvas text-ink lg:h-dvh lg:flex-row lg:overflow-hidden">
      <aside className="relative hidden w-[252px] shrink-0 flex-col px-4 pb-4 pt-5 lg:flex">
        <div className="flex items-center gap-2.5 px-1.5">
          <span className="grid h-10 w-10 place-items-center rounded-[14px] bg-ink font-display text-lg font-bold text-white shadow-[3px_3px_0_#8A68EE]">K</span>
          <div className="min-w-0 flex-1"><div className="font-display text-xl font-bold tracking-tight">Kanbo</div><div className="truncate text-[11px] text-ink-3">{data.membership.name}</div></div>
          <button onClick={() => { setSettingsTab("profile"); setSettingsDialog(true); }} className="grid h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-white" aria-label="ตั้งค่า"><Settings size={16} /></button>
        </div>

        <button onClick={() => setSearchOpen(true)} className="mt-5 flex h-10 items-center gap-2 rounded-2xl border border-white/80 bg-white/60 px-3 text-left text-[13px] text-ink-3 hover:bg-white">
          <Search size={15} /> ค้นหางาน ข้อความ… <kbd className="ml-auto rounded-md bg-ink/[0.06] px-1.5 py-0.5 text-[10px]">⌘K</kbd>
        </button>

        <div className="mb-2 mt-6 flex items-center justify-between px-2.5">
          <span className="text-[11px] font-bold uppercase tracking-[0.12em] text-ink-3">Projects</span>
          {canManage && <button onClick={() => setProjectDialog(true)} className="grid h-6 w-6 place-items-center rounded-lg bg-white/70 hover:bg-white" aria-label="สร้างโปรเจกต์"><Plus size={14} /></button>}
        </div>
        <div className="soft-scroll min-h-0 flex-1 space-y-1 overflow-y-auto">
          {data.projects.map((project) => <ProjectButton key={project.id} project={project} active={project.id === projectId} onClick={() => switchProject(project.id)} />)}
        </div>

        <div className="mt-3 flex items-center gap-2.5 rounded-2xl bg-white/55 p-2.5">
          <Avatar name={data.user.name} tone={data.user.tone} size={34} online />
          <button onClick={() => { setSettingsTab("profile"); setSettingsDialog(true); }} className="min-w-0 flex-1 text-left"><span className="block truncate text-[13px] font-semibold">{data.user.name}</span><span className="block truncate text-[11px] text-ink-3">{data.user.email}</span></button>
          <button onClick={logout} className="grid h-8 w-8 place-items-center rounded-xl text-ink-3 hover:bg-white hover:text-rose-ink" aria-label="ออกจากระบบ"><LogOut size={16} /></button>
        </div>
      </aside>

      <main className="relative flex min-w-0 flex-1 flex-col lg:py-3 lg:pr-3">
        <div className="sheet relative flex min-h-0 flex-1 flex-col rounded-t-[28px] border border-white/90 lg:rounded-[30px]">
          <header className="flex flex-col gap-3 px-4 pt-4 sm:px-7 lg:flex-row lg:items-center lg:pb-2 lg:pt-5">
            <div className="flex min-w-0 items-center gap-3.5">
              <span className="grid h-[48px] w-[48px] shrink-0 place-items-center rounded-[16px] border-2 border-ink font-display text-xl font-bold shadow-[3px_3px_0_#23212B]" style={{ background: TONE_HEX[data.project?.tone ?? "peach"] }}>{data.project?.name[0] ?? "K"}</span>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-x-2 text-xs text-ink-3"><span>{data.project?.sprint ?? "ยังไม่มีโปรเจกต์"}</span>{data.project?.endDate && <><span>·</span><span>ถึง {formatDate(data.project.endDate)}</span></>}</div>
                <h1 className="truncate font-display text-[26px] font-bold tracking-[-0.025em] sm:text-[30px]">{data.project?.name ?? "เริ่มโปรเจกต์แรกของคุณ"}</h1>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 lg:ml-auto">
              {data.project && <div className="hidden items-center gap-3 rounded-[17px] border border-white bg-white px-3.5 py-2 md:flex"><Progress value={data.project.progress} /><div><div className="text-[11px] text-ink-3">ความคืบหน้า</div><div className="font-display text-sm font-bold">{data.project.progress}% · {data.project.openTasks} งานเปิด</div></div></div>}
              <button onClick={() => setSearchOpen(true)} className="grid h-10 w-10 place-items-center rounded-[14px] border border-line bg-white text-ink-2 lg:hidden" aria-label="ค้นหา"><Search size={17} /></button>
              <div className="relative">
                <button onClick={() => setNotificationsOpen((open) => !open)} className="relative grid h-10 w-10 place-items-center rounded-[14px] border border-line bg-white text-ink-2" aria-label="การแจ้งเตือน"><Bell size={17} />{unreadCount > 0 && <span className="absolute -right-1 -top-1 grid min-h-5 min-w-5 place-items-center rounded-full bg-rose-deep px-1 text-[10px] font-bold text-white">{unreadCount}</span>}</button>
                {notificationsOpen && <NotificationPanel notifications={notifications} onClose={() => setNotificationsOpen(false)} onReadAll={markAllNotifications} onOpen={openNotificationItem} />}
              </div>
              {canManage && <Button onClick={() => setInviteDialog(true)} className="hidden sm:inline-flex"><UserPlus size={15} /> เชิญ</Button>}
              <Button onClick={() => setAgentHubOpen(true)} className="px-3"><Bot size={15} /><span className="hidden sm:inline">AI agents</span></Button>
              <Button onClick={() => setCodeHubOpen(true)} className="px-3"><GitPullRequest size={15} /><span className="hidden sm:inline">Codex</span></Button>
              {canManage && <Button onClick={() => setLocalSourcesOpen(true)} className="px-3"><FolderSearch size={15} /><span className="hidden sm:inline">Local source</span></Button>}
              <Button variant="primary" onClick={() => setTaskDialog({ column: "backlog" })} disabled={!data.project}><Plus size={16} /> งานใหม่</Button>
            </div>
          </header>

          <div className="mt-2 flex flex-col gap-2 border-b border-line px-4 sm:px-7 lg:flex-row lg:items-center">
            <nav className="no-scrollbar flex gap-1 overflow-x-auto" aria-label="มุมมอง">
              {VIEWS.map((item) => <button key={item.id} onClick={() => switchView(item.id)} className={`relative flex h-11 items-center gap-2 px-3.5 text-[13px] font-semibold ${view === item.id ? "text-ink" : "text-ink-3 hover:text-ink-2"}`}>{item.icon}{item.id}{view === item.id && <span className="absolute inset-x-2 bottom-0 h-1 rounded-t-full bg-lilac-deep" />}</button>)}
            </nav>
            <div className="hidden pb-2 text-xs text-ink-3 lg:ml-auto lg:block">ข้อมูลซิงก์กับฐานข้อมูล · ออนไลน์ {onlineIds.size} คน</div>
          </div>

          <div className="relative min-h-0 flex-1">
            {!data.project ? (
              <div className="p-6"><Empty title="ยังไม่มีโปรเจกต์" body="สร้างโปรเจกต์แรกเพื่อเริ่มเพิ่มงานและวางแผนกับทีม" action={canManage ? <Button variant="primary" onClick={() => setProjectDialog(true)}><Plus size={16} />สร้างโปรเจกต์</Button> : undefined} /></div>
            ) : view === "Board" ? (
              <BoardView data={data} usersById={usersById} onlineIds={onlineIds} onOpenTask={openTask} onNewTask={(column) => setTaskDialog({ column })} onRefresh={async () => { await load(projectId, true); }} notify={notify} />
            ) : view === "Timeline" ? (
              <TimelineView tasks={data.tasks} project={data.project} onOpenTask={openTask} />
            ) : view === "Team" ? (
              <TeamView projectId={data.project.id} users={data.users} tasks={data.tasks} notify={notify} />
            ) : (
              <InboxView projectId={data.project.id} currentUser={data.user} users={data.users} tasks={data.tasks} initialThreadId={inboxThread} onOpenTask={openTask} notify={notify} />
            )}
          </div>
        </div>
      </main>

      {taskDialog && data.project && <TaskDialog taskId={taskDialog.id} initialColumn={taskDialog.column} projectId={data.project.id} users={data.users} tasks={data.tasks} onClose={closeTask} onChanged={async () => { await load(projectId, true); }} notify={notify} />}
      {projectDialog && <ProjectDialog onClose={() => setProjectDialog(false)} onSaved={async (id) => { setProjectDialog(false); await load(id); notify("สร้างโปรเจกต์แล้ว"); }} notify={notify} />}
      {inviteDialog && <InviteDialog onClose={() => setInviteDialog(false)} notify={notify} />}
      {settingsDialog && <SettingsDialog data={data} initialTab={settingsTab} onClose={() => setSettingsDialog(false)} onSaved={async () => { await load(projectId, true); }} notify={notify} onLogout={logout} />}
      {agentHubOpen && <AgentHubDialog data={data} onClose={() => setAgentHubOpen(false)} onRefresh={async () => { await load(projectId, true); }} onOpenSettings={() => { setAgentHubOpen(false); setSettingsTab("agents"); setSettingsDialog(true); }} notify={notify} />}
      {codeHubOpen && <CodeHubDialog data={data} onClose={() => setCodeHubOpen(false)} onOpenSettings={() => { setCodeHubOpen(false); setSettingsTab("agents"); setSettingsDialog(true); }} notify={notify} />}
      {localSourcesOpen && <LocalSourceDialog data={data} onClose={() => setLocalSourcesOpen(false)} onRefresh={async () => { await load(projectId, true); }} notify={notify} />}
      {searchOpen && <SearchDialog onClose={() => setSearchOpen(false)} onOpenTask={(id, project) => { setSearchOpen(false); if (project !== projectId) void switchProject(project); openTask(id); }} onOpenProject={(id) => { setSearchOpen(false); void switchProject(id); }} onOpenThread={(thread, project) => { setSearchOpen(false); openThread(thread, project); }} />}
      {toast && <Toast message={toast} onClose={() => setToast("")} />}
    </div>
  );
}

function ProjectButton({ project, active, onClick }: { project: Project; active: boolean; onClick: () => void }) {
  return <button onClick={onClick} className={`group relative block w-full rounded-[17px] px-3 py-2.5 text-left ${active ? "bg-white shadow-sm" : "hover:bg-white/55"}`}><span className="flex items-center gap-2.5"><span className="h-3 w-3 rounded-[5px]" style={{ background: TONE_HEX[project.tone] }} /><span className="min-w-0 flex-1 truncate text-[13px] font-semibold">{project.name}</span><span className="text-[11px] text-ink-3">{project.progress}%</span></span><span className="mt-2 flex items-center gap-2 pl-[22px]"><span className="h-1 flex-1 overflow-hidden rounded-full bg-ink/[0.07]"><span className="block h-full rounded-full bg-lilac-deep" style={{ width: `${project.progress}%` }} /></span><span className="w-12 text-right text-[10px] text-ink-3">{project.openTasks} เปิด</span></span></button>;
}

function Progress({ value }: { value: number }) {
  return <span className="relative grid h-10 w-10 place-items-center rounded-full" style={{ background: `conic-gradient(#8A68EE ${value * 3.6}deg, rgba(35,33,43,.08) 0)` }}><span className="grid h-7 w-7 place-items-center rounded-full bg-white text-[9px] font-bold">{value}%</span></span>;
}

function NotificationPanel({ notifications, onClose, onReadAll, onOpen }: { notifications: Notification[]; onClose: () => void; onReadAll: () => void; onOpen: (notification: Notification) => void }) {
  return <div className="absolute right-0 top-12 z-40 w-[min(390px,calc(100vw-2rem))] overflow-hidden rounded-[22px] border border-line bg-white shadow-2xl"><div className="flex items-center border-b border-line px-4 py-3"><h3 className="font-display font-bold">การแจ้งเตือน</h3><button onClick={onReadAll} className="ml-auto flex items-center gap-1 text-xs font-semibold text-lilac-ink"><CheckCheck size={14} />อ่านทั้งหมด</button><button onClick={onClose} className="ml-2 text-ink-3"><X size={16} /></button></div><div className="soft-scroll max-h-[420px] overflow-y-auto">{notifications.length === 0 ? <p className="p-6 text-center text-sm text-ink-3">ไม่มีการแจ้งเตือน</p> : notifications.map((item) => <button key={item.id} onClick={() => onOpen(item)} className={`block w-full border-b border-line/70 px-4 py-3 text-left hover:bg-canvas/60 ${item.readAt ? "" : "bg-lilac/20"}`}><span className="block text-[13px] font-semibold">{item.title}</span>{item.body && <span className="mt-0.5 line-clamp-2 block text-xs leading-5 text-ink-3">{item.body}</span>}<span className="mt-1 block text-[10px] text-ink-3">{new Date(item.createdAt).toLocaleString("th-TH")}</span></button>)}</div></div>;
}

function ProjectDialog({ onClose, onSaved, notify }: { onClose: () => void; onSaved: (id: string) => void; notify: (message: string) => void }) {
  const [pending, setPending] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const payload = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await api<{ id: string }>("/api/projects", { method: "POST", body: JSON.stringify(payload) });
      onSaved(result.id);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "สร้างโปรเจกต์ไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }
  return <Modal open onClose={onClose} title="สร้างโปรเจกต์ใหม่"><form onSubmit={submit} className="space-y-4"><Field label="ชื่อโปรเจกต์"><input className={inputClass} name="name" required maxLength={100} autoFocus placeholder="เช่น Mobile app 3.0" /></Field><div className="grid gap-4 sm:grid-cols-2"><Field label="รหัสนำหน้างาน"><input className={inputClass} name="keyPrefix" defaultValue="KAN" pattern="[A-Za-z][A-Za-z0-9]{1,7}" /></Field><Field label="Sprint"><input className={inputClass} name="sprint" defaultValue="Sprint 1" /></Field><Field label="วันเริ่ม"><input className={inputClass} name="startDate" type="date" /></Field><Field label="วันสิ้นสุด"><input className={inputClass} name="endDate" type="date" /></Field></div><Field label="สี"><select className={inputClass} name="tone" defaultValue="peach">{Object.keys(TONE_HEX).map((tone) => <option key={tone} value={tone}>{tone}</option>)}</select></Field><div className="flex justify-end gap-2"><Button onClick={onClose}>ยกเลิก</Button><Button variant="primary" type="submit" disabled={pending}>{pending ? "กำลังสร้าง…" : "สร้างโปรเจกต์"}</Button></div></form></Modal>;
}

function InviteDialog({ onClose, notify }: { onClose: () => void; notify: (message: string) => void }) {
  const [link, setLink] = useState("");
  const [pending, setPending] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    const payload = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await api<{ inviteUrl: string }>("/api/invites", { method: "POST", body: JSON.stringify(payload) });
      setLink(result.inviteUrl);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "สร้างคำเชิญไม่สำเร็จ");
    } finally {
      setPending(false);
    }
  }
  if (link) {
    return (
      <Modal open onClose={onClose} title="เชิญสมาชิกเข้าทีม">
        <div className="space-y-4">
          <p className="text-sm leading-6 text-ink-2">สร้างลิงก์เชิญแล้ว ส่งลิงก์นี้ให้สมาชิก ลิงก์มีอายุ 7 วัน</p>
          <div className="flex gap-2">
            <input readOnly className={inputClass} value={link} onFocus={(event) => event.target.select()} />
            <Button variant="primary" onClick={async () => { await navigator.clipboard.writeText(link); notify("คัดลอกลิงก์แล้ว"); }}>คัดลอก</Button>
          </div>
          <Button onClick={() => setLink("")}>เชิญคนอื่น</Button>
        </div>
      </Modal>
    );
  }

  return (
    <Modal open onClose={onClose} title="เชิญสมาชิกเข้าทีม">
      <form onSubmit={submit} className="space-y-4">
        <Field label="อีเมล">
          <input className={inputClass} type="email" name="email" required autoFocus placeholder="friend@company.com" />
        </Field>
        <Field label="สิทธิ์">
          <select className={inputClass} name="role" defaultValue="member">
            <option value="member">Member</option>
            <option value="admin">Admin</option>
          </select>
        </Field>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>ยกเลิก</Button>
          <Button variant="primary" type="submit" disabled={pending}>{pending ? "กำลังสร้าง…" : "สร้างลิงก์เชิญ"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function openNotification(link: string, openTask: (id: string) => void, switchView: (view: View) => void, switchProject: (id: string) => void, openThread: (id: string, project?: string | null) => void) {
  const url = new URL(link, window.location.origin);
  if (url.origin !== window.location.origin) return;
  const project = url.searchParams.get("project");
  const task = url.searchParams.get("task");
  const thread = url.searchParams.get("thread");
  const view = url.searchParams.get("view") as View | null;
  if (thread) {
    openThread(thread, project);
    return;
  }
  if (project) void switchProject(project);
  if (view && VIEWS.some((item) => item.id === view)) switchView(view);
  if (task) openTask(task);
}

// Keep the column constant exercised in development so invalid persisted values are visible during QA.
void COLUMNS;
void ChevronDown;