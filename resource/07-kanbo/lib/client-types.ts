export type Tone = "peach" | "mint" | "sky" | "lilac" | "butter" | "rose";
export type ColumnId = "backlog" | "progress" | "review" | "done";
export type View = "Board" | "Timeline" | "Team" | "Inbox";

export type AppUser = {
  id: string;
  email: string;
  name: string;
  title: string;
  tone: Tone;
  avatarUrl: string | null;
  capacityHours: number;
  role?: "owner" | "admin" | "member";
};

export type Project = {
  id: string;
  name: string;
  keyPrefix: string;
  tone: Tone;
  sprint: string;
  startDate: string | null;
  endDate: string | null;
  progress: number;
  openTasks: number;
  taskCount: number;
  pointsDone: number;
  pointsTotal: number;
  daysLeft: number;
};

export type ChecklistItem = { id: string; title: string; done: boolean; position?: number };
export type Task = {
  id: string;
  key: string;
  title: string;
  description: string;
  column: ColumnId;
  tags: string[];
  dueDate: string | null;
  startDate: string | null;
  dueTone?: "late" | "today" | "soon";
  priority: "high" | "urgent" | null;
  points: number | null;
  progress: number;
  position: number;
  assignees: string[];
  checklist: [number, number];
  checklistItems: ChecklistItem[];
  dependencies: string[];
  comments: number;
  files: number;
  createdAt: string;
  updatedAt: string;
};

export type Activity = { id: string; type: string; text: string; createdAt: string; actorName: string | null };
export type Presence = { userId: string; projectId: string | null; taskId: string | null; state: string; updatedAt: string; name: string };
export type Bootstrap = {
  user: AppUser;
  membership: { workspaceId: string; name: string; role: "owner" | "admin" | "member" };
  users: AppUser[];
  projects: Project[];
  project: Project | null;
  tasks: Task[];
  activities: Activity[];
  presence: Presence[];
};

export type TaskDetail = Omit<Task, "checklist" | "comments" | "files"> & {
  workspaceId: string;
  projectId: string;
  projectName: string;
  checklist: ChecklistItem[];
  comments: { id: string; body: string; created_at: string; author_id: string; author_name: string; author_tone: Tone }[];
  attachments: { id: string; name: string; mimeType: string; size: number; createdAt: string }[];
  activities: { id: string; type: string; text: string; created_at: string; actor_name: string | null }[];
};

export type Notification = { id: string; type: string; title: string; body: string; link: string | null; readAt: string | null; createdAt: string; actorName: string | null };

export type LocalSourceRuntime = { available: boolean; reason: string | null };
export type LocalSourceMarkerFile = { path: string; todo: number; fixme: number; bug: number; xxx: number; hack: number };
export type LocalSourceScanSummary = {
  fileCount: number;
  readableFileCount: number;
  totalBytes: number;
  ignoredDirectories: number;
  ignoredSensitiveFiles: number;
  skippedLinks: number;
  skippedLargeFiles: number;
  technologies: string[];
  languages: { name: string; files: number }[];
  manifests: string[];
  readmes: string[];
  detectedScripts: string[];
  testHints: string[];
  markers: { todo: number; fixme: number; bug: number; xxx: number; hack: number; files: LocalSourceMarkerFile[] };
  git: { detected: boolean; branch: string | null; commit: string | null };
  warnings: string[];
};
export type LocalSourceScan = { id: string; sourceId: string; fingerprint: string; summary: LocalSourceScanSummary; fileCount: number; createdAt: string; createdBy: string | null };
export type LocalSource = {
  id: string;
  displayName: string;
  status: "registered" | "available" | "unavailable";
  createdAt: string;
  updatedAt: string;
  lastScan: Pick<LocalSourceScan, "id" | "fingerprint" | "fileCount" | "createdAt"> | null;
};
export type LocalSourcePlanTask = { title: string; description: string; tags: string[]; priority: "high" | "urgent" | null; points: number | null; assigneeIds: string[]; dependsOn: number[]; fileRefs: string[] };
export type LocalSourcePlan = {
  id: string;
  sourceId: string;
  scanId: string;
  destination: { kind: "existing"; projectId: string } | { kind: "new"; project: { name: string; keyPrefix: string; tone: Tone; sprint: string; startDate?: string | null; endDate?: string | null } };
  summary: string;
  tasks: LocalSourcePlanTask[];
  status: "draft" | "approved" | "rejected" | "stale";
  statusMessage: string | null;
  createdAt: string;
  createdBy: string | null;
  approvedAt: string | null;
  approvedBy: string | null;
};
export type LocalSourceDetail = { source: LocalSource; scans: LocalSourceScan[]; plans: LocalSourcePlan[] };
export type LocalSourceOverview = { runtime: LocalSourceRuntime; sources: LocalSource[] };

export type AgentProvider = "openai" | "anthropic" | "gemini" | "openai-compatible" | "local" | "mcp" | "n8n" | "webhook";
export type AgentConfig = {
  model?: string;
  endpoint?: string;
  apiKeyEnv?: string;
  authSource?: "api_key" | "chatgpt_oauth";
  authMode?: "bearer" | "header" | "none";
  authHeaderName?: string;
  openaiApiMode?: "responses" | "chat-completions";
  jsonMode?: boolean;
  mcpProtocolVersion?: string;
  inboundEnabled?: boolean;
  inputTokenCostPerMillion?: number;
  outputTokenCostPerMillion?: number;
};
export type AgentConnection = {
  id: string;
  name: string;
  provider: AgentProvider;
  enabled: boolean;
  config: AgentConfig;
  inboundWebhookEnabled: boolean;
  createdAt: string;
  updatedAt: string;
};
export type AgentProjectInitialTask = { title: string; description?: string; column?: ColumnId; tags?: string[]; dueDate?: string | null; startDate?: string | null; priority?: "high" | "urgent" | null; points?: number | null; assigneeIds?: string[] };
export type AgentAction =
  | { type: "create_task"; title: string; description?: string; column?: ColumnId; tags?: string[]; dueDate?: string | null; startDate?: string | null; priority?: "high" | "urgent" | null; points?: number | null; assigneeIds?: string[] }
  | { type: "update_task"; taskId: string; title?: string; description?: string; column?: ColumnId; tags?: string[]; dueDate?: string | null; startDate?: string | null; priority?: "high" | "urgent" | null; points?: number | null; assigneeIds?: string[] }
  | { type: "add_comment"; taskId: string; body: string }
  | { type: "create_project"; name: string; keyPrefix?: string; tone?: Tone; sprint?: string; startDate?: string | null; endDate?: string | null; initialTasks?: AgentProjectInitialTask[] };
export type AgentOutput = { summary: string; message?: string; actions: AgentAction[] };
export type AgentJobEvent = { id: string; eventType: string; message: string; details: Record<string, unknown>; createdAt: string };
export type AgentJob = {
  id: string;
  projectId: string | null;
  taskId: string | null;
  connectionId: string;
  connectionName: string;
  connectionProvider: AgentProvider;
  type: string;
  status: string;
  attemptCount: number;
  maxAttempts: number;
  nextAttemptAt: string | null;
  leaseExpiresAt: string | null;
  callbackDeadlineAt: string | null;
  progress: number;
  progressMessage: string | null;
  approvalInProgress: boolean;
  prompt: string;
  output: AgentOutput | null;
  rawOutput: string | null;
  proposedActions: AgentAction[];
  error: string | null;
  usage: { inputTokens: number | null; outputTokens: number | null; totalTokens: number | null; estimatedCostUsd: number | null };
  createdBy: string | null;
  creatorName: string | null;
  approvedBy: string | null;
  approvedAt: string | null;
  createdAt: string;
  startedAt: string | null;
  completedAt: string | null;
};

export type GitHubRepositoryPolicy = {
  testCommands: string[];
  requireTests: boolean;
  maxRuntimeMinutes: number;
  maxTokenBudget: number;
  maxPatchFiles: number;
  maxPatchBytes: number;
};
export type GitHubInstallation = {
  id: string;
  accountLogin: string;
  accountType: string | null;
  repositorySelection: string | null;
  status: "active" | "disconnected";
  createdAt: string;
  updatedAt: string;
};
export type GitHubRepository = {
  id: string;
  installationId: string;
  githubRepositoryId: string;
  owner: string;
  name: string;
  fullName: string;
  htmlUrl: string;
  defaultBranch: string;
  isPrivate: boolean;
  enabled: boolean;
  policy: GitHubRepositoryPolicy;
  createdAt: string;
  updatedAt: string;
};
export type GitHubCodeStatus = {
  canManage: boolean;
  configured: boolean;
  configurationIssue: string | null;
  runnerConfigured: boolean;
  autonomyEnabled: boolean;
  killSwitch: boolean;
  installations: GitHubInstallation[];
  repositories: GitHubRepository[];
};
export type GitHubCodeJobEvent = { id: string; eventType: string; message: string; details: Record<string, unknown>; createdAt: string };
export type GitHubCodeJob = {
  id: string;
  projectId: string | null;
  taskId: string | null;
  repositoryId: string;
  repositoryFullName: string;
  prompt: string;
  pullRequestTitle: string;
  baseBranch: string;
  headBranch: string;
  status: string;
  attemptCount: number;
  maxAttempts: number;
  progress: number;
  progressMessage: string | null;
  cancellationRequestedAt: string | null;
  policy: GitHubRepositoryPolicy;
  result: {
    summary: string;
    assistantSummary: string | null;
    branch: string | null;
    commitSha: string | null;
    pullRequest: { number: number; url: string } | null;
    changedFiles: number;
    patchBytes: number;
    tests: { command: string; exitCode: number | null; output: string }[];
    codexThreadId: string | null;
  } | null;
  error: string | null;
  usage: { inputTokens: number | null; outputTokens: number | null; totalTokens: number | null };
  createdBy: string | null;
  creatorName: string | null;
  createdAt: string;
  startedAt: string | null;
  completedAt: string | null;
};

export const COLUMNS: { id: ColumnId; title: string; tone: Tone }[] = [
  { id: "backlog", title: "Backlog", tone: "lilac" },
  { id: "progress", title: "In progress", tone: "sky" },
  { id: "review", title: "Review", tone: "butter" },
  { id: "done", title: "Done", tone: "mint" },
];

export const TONE_HEX: Record<Tone, string> = {
  peach: "#FFD6C2",
  mint: "#CDEFD9",
  sky: "#CFE3FF",
  lilac: "#E2D9FF",
  butter: "#FFF1B8",
  rose: "#FFD3DD",
};

export async function api<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    ...options,
    headers: options?.body instanceof FormData ? options.headers : { "content-type": "application/json", ...options?.headers },
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.error || `คำขอล้มเหลว (${response.status})`);
  return result.data as T;
}

export function formatDate(value: string | null | undefined) {
  if (!value) return "ยังไม่กำหนด";
  return new Intl.DateTimeFormat("th-TH", { day: "numeric", month: "short" }).format(new Date(`${value}T00:00:00`));
}

export function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase();
}