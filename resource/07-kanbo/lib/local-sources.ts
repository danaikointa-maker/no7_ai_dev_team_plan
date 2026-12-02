import { createHash, randomBytes } from "node:crypto";
import { lstat, readdir, readFile, realpath } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { z } from "zod";
import { AuthError } from "./auth";
import { batch, id, many, now, one, run } from "./db";
import { projectCreateSchema, type ProjectCreateInput } from "./project-schema";
import { validateAssignees } from "./tasks";

/**
 * Local Source Mode is intentionally a local-development-only capability.
 * It never grants a browser filesystem access: the Node server must be running
 * on the same Windows host as the source directory. Tests opt in separately so
 * they can exercise the scanner on the CI host without making non-Windows dev
 * deployments source-capable.
 */
const TEST_MODE = () => process.env.NODE_ENV === "test" && process.env.KANBO_LOCAL_SOURCE_TEST_MODE === "true";
const MAX_PATH_LENGTH = 1200;
const MAX_SCAN_FILES = 5_000;
const MAX_SCAN_DEPTH = 14;
const MAX_READ_BYTES = 256 * 1024;
const MAX_SCAN_DURATION_MS = 15_000;
const MAX_MANIFEST_FILES = 400;
const MAX_MARKER_FILES = 24;
const MAX_MARKERS_PER_FILE = 200;
const PLAN_MAX_TASKS = 16;
const APPROVAL_LEASE_MS = 5 * 60_000;

const ignoredDirectories = new Set([
  ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", ".svelte-kit", "dist", "build", "out", "coverage",
  ".cache", ".turbo", ".parcel-cache", ".vite", ".idea", ".vs", ".pytest_cache", "__pycache__", ".mypy_cache",
  ".tox", ".nox", ".venv", "venv", "vendor", "target", "bin", "obj",
]);
const ignoredFileNames = new Set([
  ".env", ".npmrc", ".pypirc", ".netrc", "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "credentials.json",
  "secrets.json", "service-account.json", "known_hosts",
]);
const manifestFileNames = new Set([
  "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "pyproject.toml", "requirements.txt",
  "poetry.lock", "pipfile", "pipfile.lock", "go.mod", "go.sum", "cargo.toml", "cargo.lock", "pom.xml", "build.gradle",
  "build.gradle.kts", "composer.json", "gemfile", "makefile", "dockerfile",
]);
const sourceExtensions = new Map<string, string>([
  [".ts", "TypeScript"], [".tsx", "TypeScript"], [".js", "JavaScript"], [".jsx", "JavaScript"], [".mjs", "JavaScript"], [".cjs", "JavaScript"],
  [".py", "Python"], [".go", "Go"], [".rs", "Rust"], [".java", "Java"], [".kt", "Kotlin"], [".kts", "Kotlin"],
  [".cs", "C#"], [".php", "PHP"], [".rb", "Ruby"], [".swift", "Swift"], [".c", "C/C++"], [".cc", "C/C++"],
  [".cpp", "C/C++"], [".h", "C/C++"], [".hpp", "C/C++"], [".vue", "Vue"], [".svelte", "Svelte"], [".sql", "SQL"],
]);

export type LocalSourceRuntime = { available: boolean; reason: string | null };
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
export type LocalSourceMarkerFile = { path: string; todo: number; fixme: number; bug: number; xxx: number; hack: number };
export type LocalSourceScanDto = {
  id: string;
  sourceId: string;
  fingerprint: string;
  summary: LocalSourceScanSummary;
  fileCount: number;
  createdAt: string;
  createdBy: string | null;
};
export type LocalSourceDto = {
  id: string;
  displayName: string;
  status: "registered" | "available" | "unavailable";
  createdAt: string;
  updatedAt: string;
  lastScan: Pick<LocalSourceScanDto, "id" | "fingerprint" | "fileCount" | "createdAt"> | null;
};
export type LocalSourcePlanTask = {
  title: string;
  description: string;
  tags: string[];
  priority: "high" | "urgent" | null;
  points: number | null;
  assigneeIds: string[];
  dependsOn: number[];
  fileRefs: string[];
};
export type LocalSourcePlanDto = {
  id: string;
  sourceId: string;
  scanId: string;
  destination: { kind: "existing"; projectId: string } | { kind: "new"; project: ProjectCreateInput };
  summary: string;
  tasks: LocalSourcePlanTask[];
  status: "draft" | "approved" | "rejected" | "stale";
  statusMessage: string | null;
  createdAt: string;
  createdBy: string | null;
  approvedAt: string | null;
  approvedBy: string | null;
};
export type LocalSourceDetailDto = {
  source: LocalSourceDto;
  scans: LocalSourceScanDto[];
  plans: LocalSourcePlanDto[];
};

const displayNameSchema = z.string().trim().min(1).max(120);
export const registerLocalSourceSchema = z.object({
  path: z.string().trim().min(1).max(MAX_PATH_LENGTH),
  displayName: displayNameSchema.optional(),
}).strip();

const localSourcePathSchema = z.string().trim().min(1).max(600).refine((value) => {
  const normalized = value.replaceAll("\\", "/");
  return !normalized.startsWith("/") && !normalized.includes("../") && normalized !== "..";
}, "ตำแหน่งไฟล์อ้างอิงต้องเป็น relative path ที่ปลอดภัย");

const localSourcePlanTaskSchema = z.object({
  title: z.string().trim().min(1).max(300),
  description: z.string().trim().max(4_000).default(""),
  tags: z.array(z.string().trim().min(1).max(30)).max(8).default([]),
  priority: z.enum(["high", "urgent"]).nullable().default(null),
  points: z.number().int().min(0).max(100).nullable().default(null),
  assigneeIds: z.array(z.string().trim().min(1).max(200)).max(10).default([]),
  dependsOn: z.array(z.number().int().min(0).max(PLAN_MAX_TASKS)).max(PLAN_MAX_TASKS).default([]),
  fileRefs: z.array(localSourcePathSchema).max(12).default([]),
}).strip();

const existingDestinationSchema = z.object({ kind: z.literal("existing"), projectId: z.string().trim().min(1).max(200) }).strip();
const newDestinationSchema = z.object({ kind: z.literal("new"), project: projectCreateSchema }).strip();
export const localSourcePlanDestinationSchema = z.discriminatedUnion("kind", [existingDestinationSchema, newDestinationSchema]);
export const createLocalSourcePlanSchema = z.object({
  scanId: z.string().trim().min(1).max(200),
  destination: localSourcePlanDestinationSchema,
}).strip();

export function localSourceRuntimeStatus(): LocalSourceRuntime {
  if (TEST_MODE()) return { available: true, reason: null };
  if (process.platform !== "win32") return { available: false, reason: "Local Source รุ่นแรกเปิดใช้เฉพาะ Windows host ที่รัน Kanbo แบบ local" };
  if (process.env.NODE_ENV !== "development") return { available: false, reason: "Local Source เปิดได้เฉพาะ Kanbo development runtime บนเครื่องเดียวกัน" };
  return { available: true, reason: null };
}

function assertLocalSourceRuntime() {
  const runtime = localSourceRuntimeStatus();
  if (!runtime.available) throw new AuthError(503, runtime.reason || "Local Source ยังไม่พร้อมใช้งาน");
}

function validation(message: string) {
  return new AuthError(422, message);
}

async function requireLocalSourceManager(workspaceId: string, userId: string) {
  const membership = await one<{ role: string }>("SELECT role FROM workspace_members WHERE workspace_id=? AND user_id=?", [workspaceId, userId]);
  if (!membership) throw new AuthError(403, "คุณไม่ได้เป็นสมาชิกของเวิร์กสเปซนี้");
  if (membership.role !== "owner" && membership.role !== "admin") throw new AuthError(403, "เฉพาะ Owner หรือ Admin เท่านั้นที่จัดการ Local Source ได้");
  return membership.role;
}

type LocalSourceRow = {
  id: string;
  workspace_id: string;
  display_name: string;
  source_path: string;
  path_hash: string;
  status: "registered" | "available" | "unavailable";
  created_by: string | null;
  created_at: string;
  updated_at: string;
};
type LocalSourceScanRow = {
  id: string;
  source_id: string;
  fingerprint: string;
  summary: string;
  file_count: number;
  created_by: string | null;
  created_at: string;
};
type LocalSourcePlanRow = {
  id: string;
  workspace_id: string;
  source_id: string;
  scan_id: string;
  destination_kind: "existing" | "new";
  project_id: string | null;
  project_proposal: string | null;
  summary: string;
  proposed_tasks: string;
  status: "draft" | "approved" | "rejected" | "stale";
  status_message: string | null;
  approval_lock: number;
  approval_lock_token: string | null;
  approval_lock_expires_at: string | null;
  created_by: string | null;
  approved_by: string | null;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
};

type LocalSourcePlanApplicationRow = { plan_id: string; project_id: string; task_ids: string; applied_at: string };

function safeJson<T>(value: string | null | undefined, fallback: T): T {
  if (!value) return fallback;
  try { return JSON.parse(value) as T; } catch { return fallback; }
}

function parseSummary(value: string): LocalSourceScanSummary {
  const parsed = safeJson<Partial<LocalSourceScanSummary>>(value, {});
  return {
    fileCount: Number(parsed.fileCount ?? 0),
    readableFileCount: Number(parsed.readableFileCount ?? 0),
    totalBytes: Number(parsed.totalBytes ?? 0),
    ignoredDirectories: Number(parsed.ignoredDirectories ?? 0),
    ignoredSensitiveFiles: Number(parsed.ignoredSensitiveFiles ?? 0),
    skippedLinks: Number(parsed.skippedLinks ?? 0),
    skippedLargeFiles: Number(parsed.skippedLargeFiles ?? 0),
    technologies: Array.isArray(parsed.technologies) ? parsed.technologies.filter((item): item is string => typeof item === "string") : [],
    languages: Array.isArray(parsed.languages) ? parsed.languages.filter((item): item is { name: string; files: number } => Boolean(item && typeof item === "object" && typeof (item as { name?: unknown }).name === "string" && Number.isFinite(Number((item as { files?: unknown }).files)))) : [],
    manifests: Array.isArray(parsed.manifests) ? parsed.manifests.filter((item): item is string => typeof item === "string") : [],
    readmes: Array.isArray(parsed.readmes) ? parsed.readmes.filter((item): item is string => typeof item === "string") : [],
    detectedScripts: Array.isArray(parsed.detectedScripts) ? parsed.detectedScripts.filter((item): item is string => typeof item === "string") : [],
    testHints: Array.isArray(parsed.testHints) ? parsed.testHints.filter((item): item is string => typeof item === "string") : [],
    markers: {
      todo: Number(parsed.markers?.todo ?? 0),
      fixme: Number(parsed.markers?.fixme ?? 0),
      bug: Number(parsed.markers?.bug ?? 0),
      xxx: Number(parsed.markers?.xxx ?? 0),
      hack: Number(parsed.markers?.hack ?? 0),
      files: Array.isArray(parsed.markers?.files) ? parsed.markers.files.filter((item): item is LocalSourceMarkerFile => Boolean(item && typeof item === "object" && typeof (item as { path?: unknown }).path === "string")) : [],
    },
    git: {
      detected: Boolean(parsed.git?.detected),
      branch: typeof parsed.git?.branch === "string" ? parsed.git.branch : null,
      commit: typeof parsed.git?.commit === "string" ? parsed.git.commit : null,
    },
    warnings: Array.isArray(parsed.warnings) ? parsed.warnings.filter((item): item is string => typeof item === "string") : [],
  };
}

function parsePlanTasks(value: string): LocalSourcePlanTask[] {
  const result = z.array(localSourcePlanTaskSchema).min(1).max(PLAN_MAX_TASKS).safeParse(safeJson<unknown>(value, []));
  if (!result.success) throw validation("ข้อมูลแผน Local Source ที่บันทึกไว้ไม่ถูกต้อง");
  return validatePlanTasks(result.data);
}

function validatePlanTasks(tasks: LocalSourcePlanTask[]) {
  const normalized = tasks.map((task) => ({
    ...task,
    tags: [...new Set(task.tags)],
    assigneeIds: [...new Set(task.assigneeIds)],
    dependsOn: [...new Set(task.dependsOn)],
    fileRefs: [...new Set(task.fileRefs)],
  }));
  for (const [index, task] of normalized.entries()) {
    if (task.dependsOn.some((dependency) => dependency === index || dependency < 0 || dependency >= normalized.length)) {
      throw validation("Dependency ในแผน Local Source ไม่ถูกต้อง");
    }
  }
  const visiting = new Set<number>();
  const visited = new Set<number>();
  const visit = (index: number): void => {
    if (visited.has(index)) return;
    if (visiting.has(index)) throw validation("Dependency ในแผน Local Source ต้องไม่เป็นวงจร");
    visiting.add(index);
    for (const dependency of normalized[index].dependsOn) visit(dependency);
    visiting.delete(index);
    visited.add(index);
  };
  normalized.forEach((_, index) => visit(index));
  return normalized;
}

function rowToScan(row: LocalSourceScanRow): LocalSourceScanDto {
  return {
    id: row.id,
    sourceId: row.source_id,
    fingerprint: row.fingerprint,
    summary: parseSummary(row.summary),
    fileCount: Number(row.file_count),
    createdAt: row.created_at,
    createdBy: row.created_by,
  };
}

function planDestination(row: LocalSourcePlanRow): LocalSourcePlanDto["destination"] {
  if (row.destination_kind === "existing") {
    if (!row.project_id) throw validation("แผน Local Source ไม่มีโปรเจกต์ปลายทาง");
    return { kind: "existing", projectId: row.project_id };
  }
  const project = projectCreateSchema.safeParse(safeJson<unknown>(row.project_proposal, {}));
  if (!project.success) throw validation("ข้อเสนอโปรเจกต์ Local Source ที่บันทึกไว้ไม่ถูกต้อง");
  return { kind: "new", project: project.data };
}

function rowToPlan(row: LocalSourcePlanRow): LocalSourcePlanDto {
  return {
    id: row.id,
    sourceId: row.source_id,
    scanId: row.scan_id,
    destination: planDestination(row),
    summary: row.summary,
    tasks: parsePlanTasks(row.proposed_tasks),
    status: row.status,
    statusMessage: row.status_message,
    createdAt: row.created_at,
    createdBy: row.created_by,
    approvedAt: row.approved_at,
    approvedBy: row.approved_by,
  };
}

async function getSourceRow(workspaceId: string, sourceId: string) {
  const source = await one<LocalSourceRow>("SELECT * FROM local_sources WHERE id=? AND workspace_id=?", [sourceId, workspaceId]);
  if (!source) throw new AuthError(404, "ไม่พบ Local Source");
  return source;
}

async function getScanRow(workspaceId: string, sourceId: string, scanId: string) {
  const scan = await one<LocalSourceScanRow>(
    `SELECT sc.* FROM local_source_scans sc JOIN local_sources s ON s.id=sc.source_id
     WHERE sc.id=? AND sc.source_id=? AND s.workspace_id=?`,
    [scanId, sourceId, workspaceId],
  );
  if (!scan) throw new AuthError(404, "ไม่พบผลการสแกน Local Source");
  return scan;
}

async function latestScanRow(sourceId: string) {
  return one<LocalSourceScanRow>("SELECT * FROM local_source_scans WHERE source_id=? ORDER BY created_at DESC,id DESC LIMIT 1", [sourceId]);
}

async function getPlanRow(workspaceId: string, planId: string) {
  const plan = await one<LocalSourcePlanRow>("SELECT * FROM local_source_plans WHERE id=? AND workspace_id=?", [planId, workspaceId]);
  if (!plan) throw new AuthError(404, "ไม่พบแผน Local Source");
  return plan;
}

function pathHash(value: string) {
  const normalized = process.platform === "win32" ? value.toLocaleLowerCase("en-US") : value;
  return createHash("sha256").update(normalized).digest("base64url");
}

function comparablePath(value: string) {
  const normalized = value.replaceAll("/", "\\").replace(/[\\/]+$/, "");
  return process.platform === "win32" ? normalized.toLocaleLowerCase("en-US") : normalized;
}

function isInsidePath(candidate: string, parent: string) {
  const normalizedCandidate = comparablePath(candidate);
  const normalizedParent = comparablePath(parent);
  return normalizedCandidate === normalizedParent || normalizedCandidate.startsWith(`${normalizedParent}${path.sep}`) || normalizedCandidate.startsWith(`${normalizedParent}\\`);
}

function isSensitiveFile(name: string) {
  const lower = name.toLowerCase();
  return ignoredFileNames.has(lower)
    || lower.startsWith(".env.")
    || lower.endsWith(".pem")
    || lower.endsWith(".key")
    || lower.endsWith(".p12")
    || lower.endsWith(".pfx")
    || lower.endsWith(".crt")
    || lower.endsWith(".cer");
}

function isTextCandidate(relativePath: string) {
  const base = path.basename(relativePath).toLowerCase();
  if (manifestFileNames.has(base) || base === "readme" || base.startsWith("readme.") || base === "license" || base.startsWith("license.")) return true;
  return sourceExtensions.has(path.extname(base).toLowerCase()) || [".md", ".txt", ".json", ".yml", ".yaml", ".toml", ".xml", ".sh", ".ps1"].includes(path.extname(base).toLowerCase());
}

function toRelative(root: string, target: string) {
  return path.relative(root, target).split(path.sep).join("/");
}

function assertScanTime(deadline: number) {
  if (Date.now() > deadline) throw validation("การสแกนใช้เวลานานเกินขีดจำกัดความปลอดภัย กรุณาเลือกโฟลเดอร์โปรเจกต์ที่เล็กลง");
}

async function safeSmallText(filePath: string, size: number) {
  if (size > MAX_READ_BYTES) return null;
  const bytes = await readFile(filePath);
  if (bytes.includes(0)) return null;
  return bytes.toString("utf8");
}

async function inspectGit(root: string): Promise<LocalSourceScanSummary["git"]> {
  const gitRoot = path.join(root, ".git");
  try {
    const metadata = await lstat(gitRoot);
    if (!metadata.isDirectory() || metadata.isSymbolicLink()) return { detected: false, branch: null, commit: null };
    const headPath = path.join(gitRoot, "HEAD");
    const headStats = await lstat(headPath);
    if (!headStats.isFile() || headStats.isSymbolicLink()) return { detected: true, branch: null, commit: null };
    const head = await safeSmallText(headPath, headStats.size);
    if (!head) return { detected: true, branch: null, commit: null };
    const trimmed = head.trim();
    if (/^[0-9a-f]{7,64}$/i.test(trimmed)) return { detected: true, branch: null, commit: trimmed };
    const reference = trimmed.match(/^ref:\s+(refs\/heads\/[A-Za-z0-9._/-]+)$/)?.[1];
    if (!reference || reference.includes("..") || reference.includes("//")) return { detected: true, branch: null, commit: null };
    const refPath = path.resolve(gitRoot, reference);
    if (!isInsidePath(refPath, gitRoot)) return { detected: true, branch: null, commit: null };
    let commit: string | null = null;
    try {
      const refStat = await lstat(refPath);
      if (refStat.isFile() && !refStat.isSymbolicLink()) {
        const ref = await safeSmallText(refPath, refStat.size);
        commit = ref && /^[0-9a-f]{7,64}$/i.test(ref.trim()) ? ref.trim() : null;
      }
    } catch { /* A packed ref is intentionally reported without a commit. */ }
    return { detected: true, branch: reference.slice("refs/heads/".length), commit };
  } catch {
    return { detected: false, branch: null, commit: null };
  }
}

async function canonicalizeRegisteredPath(rawPath: string): Promise<string> {
  assertLocalSourceRuntime();
  const trimmed = rawPath.trim();
  if (!trimmed || trimmed.length > MAX_PATH_LENGTH) throw validation("Source path ไม่ถูกต้อง");

  let resolved: string;
  if (TEST_MODE()) {
    if (!path.isAbsolute(trimmed)) throw validation("Source path ต้องเป็น absolute path");
    resolved = path.resolve(trimmed);
  } else {
    const windowsPath = trimmed.replaceAll("/", "\\");
    if (windowsPath.startsWith("\\\\") || windowsPath.startsWith("\\\\?\\") || !/^[A-Za-z]:\\/.test(windowsPath)) {
      throw validation("Local Source รุ่นแรกอนุญาตเฉพาะ local drive path แบบ C:\\folder\\project เท่านั้น");
    }
    resolved = path.resolve(windowsPath);
  }

  let canonical: string;
  try {
    canonical = await realpath(resolved);
  } catch {
    throw validation("ไม่พบ Source path หรือ Kanbo ไม่มีสิทธิ์อ่านโฟลเดอร์นี้");
  }
  if (process.platform === "win32" && canonical.startsWith("\\\\?\\")) canonical = canonical.slice(4);
  const stats = await lstat(canonical).catch(() => null);
  if (!stats?.isDirectory() || stats.isSymbolicLink()) throw validation("Source path ต้องเป็นโฟลเดอร์จริงและต้องไม่เป็น symbolic link หรือ junction");

  const root = path.parse(canonical).root;
  if (comparablePath(canonical) === comparablePath(root)) throw validation("ไม่อนุญาตให้ใช้ root ของ drive เป็น Source path");
  const home = await realpath(os.homedir()).catch(() => os.homedir());
  if (comparablePath(canonical) === comparablePath(home)) throw validation("ไม่อนุญาตให้ใช้ home directory ทั้งก้อนเป็น Source path");
  if (!TEST_MODE()) {
    const protectedRoots = [
      path.join(root, "Windows"),
      path.join(root, "Program Files"),
      path.join(root, "Program Files (x86)"),
      path.join(root, "ProgramData"),
    ];
    if (protectedRoots.some((protectedPath) => isInsidePath(canonical, protectedPath))) {
      throw validation("ไม่อนุญาตให้ใช้ Windows system directory เป็น Source path");
    }
  }
  return canonical;
}

async function resolveStoredSourcePath(storedPath: string) {
  assertLocalSourceRuntime();
  let resolved: string;
  try { resolved = await realpath(storedPath); } catch { throw validation("Source path เดิมไม่พร้อมใช้งานหรืออ่านไม่ได้"); }
  if (process.platform === "win32" && resolved.startsWith("\\\\?\\")) resolved = resolved.slice(4);
  const stats = await lstat(resolved).catch(() => null);
  if (!stats?.isDirectory() || stats.isSymbolicLink() || comparablePath(resolved) !== comparablePath(storedPath)) {
    throw validation("Source path เปลี่ยนแปลงหรือไม่ปลอดภัย กรุณาลงทะเบียนใหม่");
  }
  return resolved;
}

async function scanProjectFolder(root: string): Promise<{ fingerprint: string; summary: LocalSourceScanSummary }> {
  const deadline = Date.now() + MAX_SCAN_DURATION_MS;
  const hasher = createHash("sha256");
  const languages = new Map<string, number>();
  const technologies = new Set<string>();
  const manifests = new Set<string>();
  const readmes = new Set<string>();
  const scripts = new Set<string>();
  const testHints = new Set<string>();
  const markerFiles: LocalSourceMarkerFile[] = [];
  const markerTotals = { todo: 0, fixme: 0, bug: 0, xxx: 0, hack: 0 };
  const warnings: string[] = [];
  let fileCount = 0;
  let readableFileCount = 0;
  let totalBytes = 0;
  let ignoredDirectoryCount = 0;
  let ignoredSensitiveFileCount = 0;
  let skippedLinks = 0;
  let skippedLargeFiles = 0;

  const inspectText = async (absolutePath: string, relativePath: string, size: number) => {
    if (!isTextCandidate(relativePath)) return;
    const text = await safeSmallText(absolutePath, size);
    if (text === null) {
      if (size > MAX_READ_BYTES) skippedLargeFiles++;
      return;
    }
    readableFileCount++;
    const base = path.basename(relativePath).toLowerCase();
    if (base === "package.json") {
      try {
        const packageJson = JSON.parse(text) as { scripts?: unknown };
        if (packageJson.scripts && typeof packageJson.scripts === "object" && !Array.isArray(packageJson.scripts)) {
          technologies.add("Node.js");
          for (const scriptName of Object.keys(packageJson.scripts as Record<string, unknown>)) {
            if (/^(test|lint|typecheck|check)(?::[A-Za-z0-9_-]+)*$/i.test(scriptName)) {
              scripts.add(scriptName === "test" ? "npm test" : `npm run ${scriptName}`);
              if (/test|check/i.test(scriptName)) testHints.add(relativePath);
            }
          }
        }
      } catch { warnings.push(`อ่าน package.json ที่ ${relativePath} ไม่ได้ จึงไม่ใช้เป็นคำสั่งใด ๆ`); }
    }
    if (["pyproject.toml", "requirements.txt", "pipfile"].includes(base)) technologies.add("Python");
    if (base === "go.mod") technologies.add("Go");
    if (["cargo.toml", "cargo.lock"].includes(base)) technologies.add("Rust");
    if (["pom.xml", "build.gradle", "build.gradle.kts"].includes(base)) technologies.add("JVM");
    if (base === "composer.json") technologies.add("PHP");
    if (base === "gemfile") technologies.add("Ruby");
    if (/\b(test|spec)\b/i.test(relativePath) || /\b(test|spec)\b/i.test(base)) testHints.add(relativePath);

    const counts = { todo: 0, fixme: 0, bug: 0, xxx: 0, hack: 0 };
    const matches = text.matchAll(/\b(TODO|FIXME|BUG|XXX|HACK)\b/gi);
    let matched = 0;
    for (const match of matches) {
      if (matched++ >= MAX_MARKERS_PER_FILE) break;
      const marker = match[1].toLowerCase() as keyof typeof counts;
      counts[marker]++;
      markerTotals[marker]++;
    }
    if (matched > 0 && markerFiles.length < MAX_MARKER_FILES) markerFiles.push({ path: relativePath, ...counts });
  };

  const walk = async (directory: string, depth: number): Promise<void> => {
    assertScanTime(deadline);
    if (depth > MAX_SCAN_DEPTH) throw validation("โครงสร้าง Source ลึกเกินขีดจำกัดความปลอดภัย");
    let entries;
    try { entries = await readdir(directory, { withFileTypes: true }); } catch { throw validation("Kanbo อ่านโครงสร้าง Source ไม่ได้"); }
    entries.sort((left, right) => left.name.localeCompare(right.name, "en"));
    for (const entry of entries) {
      assertScanTime(deadline);
      const absolutePath = path.join(directory, entry.name);
      const relativePath = toRelative(root, absolutePath);
      const lowerName = entry.name.toLowerCase();
      if (entry.isSymbolicLink()) { skippedLinks++; continue; }
      if (entry.isDirectory()) {
        // On Windows, junctions/reparse points must be treated as links too;
        // do not rely on Dirent alone before recursing into a directory.
        const directoryStats = await lstat(absolutePath).catch(() => null);
        if (!directoryStats?.isDirectory() || directoryStats.isSymbolicLink()) { skippedLinks++; continue; }
        if (ignoredDirectories.has(lowerName)) { ignoredDirectoryCount++; continue; }
        await walk(absolutePath, depth + 1);
        continue;
      }
      if (!entry.isFile()) continue;
      if (isSensitiveFile(lowerName)) { ignoredSensitiveFileCount++; continue; }
      const stats = await lstat(absolutePath).catch(() => null);
      if (!stats?.isFile() || stats.isSymbolicLink()) { skippedLinks++; continue; }
      fileCount++;
      if (fileCount > MAX_SCAN_FILES) throw validation("Source มีไฟล์มากเกินขีดจำกัดการสแกน กรุณาเลือกโฟลเดอร์โปรเจกต์ที่เล็กลง");
      totalBytes += stats.size;
      hasher.update(`${relativePath}\u0000${stats.size}\u0000${Math.floor(stats.mtimeMs)}\n`);
      const extension = path.extname(lowerName);
      const language = sourceExtensions.get(extension);
      if (language) {
        languages.set(language, (languages.get(language) ?? 0) + 1);
        technologies.add(language);
      }
      if (manifestFileNames.has(lowerName)) manifests.add(relativePath);
      if (lowerName === "readme" || lowerName.startsWith("readme.")) readmes.add(relativePath);
      await inspectText(absolutePath, relativePath, stats.size);
    }
  };

  await walk(root, 0);
  const git = await inspectGit(root);
  if (git.detected) technologies.add("Git");
  hasher.update(JSON.stringify({ git, fileCount, totalBytes }));
  const fingerprint = hasher.digest("base64url");
  const summary: LocalSourceScanSummary = {
    fileCount,
    readableFileCount,
    totalBytes,
    ignoredDirectories: ignoredDirectoryCount,
    ignoredSensitiveFiles: ignoredSensitiveFileCount,
    skippedLinks,
    skippedLargeFiles,
    technologies: [...technologies].sort((left, right) => left.localeCompare(right, "en")),
    languages: [...languages.entries()].map(([name, files]) => ({ name, files })).sort((left, right) => right.files - left.files || left.name.localeCompare(right.name, "en")),
    manifests: [...manifests].sort((left, right) => left.localeCompare(right, "en")).slice(0, MAX_MANIFEST_FILES),
    readmes: [...readmes].sort((left, right) => left.localeCompare(right, "en")).slice(0, 30),
    detectedScripts: [...scripts].sort((left, right) => left.localeCompare(right, "en")).slice(0, 20),
    testHints: [...testHints].sort((left, right) => left.localeCompare(right, "en")).slice(0, 30),
    markers: { ...markerTotals, files: markerFiles },
    git,
    warnings: [...new Set(warnings)].slice(0, 12),
  };
  return { fingerprint, summary };
}

async function sourceDto(row: LocalSourceRow): Promise<LocalSourceDto> {
  const latest = await latestScanRow(row.id);
  return {
    id: row.id,
    displayName: row.display_name,
    status: row.status,
    createdAt: row.created_at,
    updatedAt: row.updated_at,
    lastScan: latest ? { id: latest.id, fingerprint: latest.fingerprint, fileCount: Number(latest.file_count), createdAt: latest.created_at } : null,
  };
}

export async function listLocalSources(workspaceId: string, userId: string) {
  await requireLocalSourceManager(workspaceId, userId);
  const rows = await many<LocalSourceRow>("SELECT * FROM local_sources WHERE workspace_id=? ORDER BY updated_at DESC,id DESC LIMIT 40", [workspaceId]);
  return {
    runtime: localSourceRuntimeStatus(),
    sources: await Promise.all(rows.map(sourceDto)),
  };
}

export async function getLocalSourceDetail(workspaceId: string, sourceId: string, userId: string): Promise<LocalSourceDetailDto> {
  await requireLocalSourceManager(workspaceId, userId);
  const source = await getSourceRow(workspaceId, sourceId);
  const [scans, plans] = await Promise.all([
    many<LocalSourceScanRow>("SELECT * FROM local_source_scans WHERE source_id=? ORDER BY created_at DESC,id DESC LIMIT 12", [sourceId]),
    many<LocalSourcePlanRow>("SELECT * FROM local_source_plans WHERE source_id=? AND workspace_id=? ORDER BY created_at DESC,id DESC LIMIT 20", [sourceId, workspaceId]),
  ]);
  return { source: await sourceDto(source), scans: scans.map(rowToScan), plans: plans.map(rowToPlan) };
}

export async function registerLocalSource(workspaceId: string, userId: string, input: z.infer<typeof registerLocalSourceSchema>) {
  await requireLocalSourceManager(workspaceId, userId);
  const canonicalPath = await canonicalizeRegisteredPath(input.path);
  const hash = pathHash(canonicalPath);
  const existing = await one<LocalSourceRow>("SELECT * FROM local_sources WHERE workspace_id=? AND path_hash=?", [workspaceId, hash]);
  if (existing) return sourceDto(existing);
  const timestamp = now();
  const sourceId = id("lsr");
  const displayName = (input.displayName?.trim() || path.basename(canonicalPath) || "Local source").slice(0, 120);
  await run(
    `INSERT INTO local_sources (id,workspace_id,display_name,source_path,path_hash,status,created_by,created_at,updated_at)
     VALUES (?,?,?,?,?,'registered',?,?,?)`,
    [sourceId, workspaceId, displayName, canonicalPath, hash, userId, timestamp, timestamp],
  );
  await run(
    "INSERT INTO activities (id,workspace_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?)",
    [id("act"), workspaceId, userId, "local_source.registered", `ลงทะเบียน Local Source “${displayName}”`, JSON.stringify({ sourceId }), timestamp],
  );
  return sourceDto(await getSourceRow(workspaceId, sourceId));
}

export async function scanLocalSource(workspaceId: string, sourceId: string, userId: string) {
  await requireLocalSourceManager(workspaceId, userId);
  const source = await getSourceRow(workspaceId, sourceId);
  let canonicalPath: string;
  try {
    canonicalPath = await resolveStoredSourcePath(source.source_path);
  } catch (error) {
    await run("UPDATE local_sources SET status='unavailable',updated_at=? WHERE id=? AND workspace_id=?", [now(), sourceId, workspaceId]);
    throw error;
  }
  const snapshot = await scanProjectFolder(canonicalPath);
  const scanId = id("lss");
  const timestamp = now();
  await batch([
    {
      sql: "INSERT INTO local_source_scans (id,source_id,fingerprint,summary,file_count,created_by,created_at) VALUES (?,?,?,?,?,?,?)",
      args: [scanId, sourceId, snapshot.fingerprint, JSON.stringify(snapshot.summary), snapshot.summary.fileCount, userId, timestamp],
    },
    { sql: "UPDATE local_sources SET status='available',updated_at=? WHERE id=? AND workspace_id=?", args: [timestamp, sourceId, workspaceId] },
    {
      sql: "INSERT INTO activities (id,workspace_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?)",
      args: [id("act"), workspaceId, userId, "local_source.scanned", `สแกน Local Source “${source.display_name}” แบบ read-only`, JSON.stringify({ sourceId, scanId, fileCount: snapshot.summary.fileCount, fingerprint: snapshot.fingerprint }), timestamp],
    },
  ]);
  return rowToScan(await getScanRow(workspaceId, sourceId, scanId));
}

async function suggestedAssigneeIds(workspaceId: string, taskCount: number) {
  const members = await many<{ user_id: string; active_count: number }>(
    `SELECT m.user_id,
       COUNT(DISTINCT CASE WHEN t.column_id <> 'done' THEN a.task_id END) AS active_count
     FROM workspace_members m
     LEFT JOIN task_assignees a ON a.user_id=m.user_id
     LEFT JOIN tasks t ON t.id=a.task_id
     WHERE m.workspace_id=? AND m.role='member'
     GROUP BY m.user_id
     ORDER BY active_count ASC,m.user_id ASC`,
    [workspaceId],
  );
  if (!members.length) return Array.from({ length: taskCount }, () => [] as string[]);
  const load = members.map((member) => ({ id: member.user_id, count: Number(member.active_count) }));
  return Array.from({ length: taskCount }, () => {
    load.sort((left, right) => left.count - right.count || left.id.localeCompare(right.id, "en"));
    const selected = load[0];
    selected.count++;
    return [selected.id];
  });
}

function markerLabel(marker: LocalSourceMarkerFile) {
  if (marker.fixme || marker.bug) return "FIXME / BUG";
  if (marker.xxx || marker.hack) return "XXX / HACK";
  return "TODO";
}

async function heuristicPlan(workspaceId: string, displayName: string, scan: LocalSourceScanDto): Promise<{ summary: string; tasks: LocalSourcePlanTask[] }> {
  const summary = scan.summary;
  const tasks: LocalSourcePlanTask[] = [];
  const baselineRefs = [...summary.readmes, ...summary.manifests].slice(0, 8);
  tasks.push({
    title: `สำรวจ baseline ของ ${displayName}`,
    description: `ตรวจทานโครงสร้าง เอกสาร และ manifest ที่ตรวจพบจาก static scan (${summary.fileCount.toLocaleString("en-US")} ไฟล์) ก่อนเริ่มแก้ไขงานเก่า`,
    tags: ["Local Source", "Discovery"],
    priority: null,
    points: 2,
    assigneeIds: [],
    dependsOn: [],
    fileRefs: baselineRefs,
  });
  tasks.push({
    title: summary.testHints.length ? "ตรวจสอบ test setup ที่ตรวจพบ" : "กำหนด baseline สำหรับการทดสอบ",
    description: summary.testHints.length
      ? `พบจุดที่เกี่ยวข้องกับการทดสอบ ${summary.testHints.length} รายการ และพบ command metadata ${summary.detectedScripts.length} รายการ; ตรวจสอบกับทีมก่อนอนุญาตให้รันคำสั่งใด ๆ`
      : "ยังไม่พบ test hint ที่ชัดเจนจาก static scan; ระบุวิธีตรวจสอบงานเก่าและสิ่งที่ต้องให้มนุษย์ยืนยัน",
    tags: ["Local Source", "QA"],
    priority: null,
    points: 2,
    assigneeIds: [],
    dependsOn: [0],
    fileRefs: [...summary.testHints, ...summary.manifests].slice(0, 8),
  });
  for (const marker of summary.markers.files.slice(0, Math.max(0, PLAN_MAX_TASKS - tasks.length - 1))) {
    const markerCount = marker.todo + marker.fixme + marker.bug + marker.xxx + marker.hack;
    const high = marker.fixme + marker.bug + marker.xxx + marker.hack > 0;
    tasks.push({
      title: `ตรวจสอบ ${markerLabel(marker)} ใน ${marker.path}`,
      description: `Static scan พบ marker ${markerCount} จุดในไฟล์นี้ ให้ตรวจสอบเจตนา ขอบเขต และงานที่ยังค้างก่อนสร้างการเปลี่ยนแปลงจริง`,
      tags: high ? ["Local Source", "Source review", "Bug"] : ["Local Source", "Source review"],
      priority: high ? "high" : null,
      points: high ? 3 : 2,
      assigneeIds: [],
      dependsOn: [0],
      fileRefs: [marker.path],
    });
  }
  if (summary.manifests.length && tasks.length < PLAN_MAX_TASKS) {
    tasks.push({
      title: "ตรวจสอบ dependency และ build metadata",
      description: "ทบทวน manifest และ lockfile ที่ตรวจพบเพื่อระบุความเสี่ยงของ dependency โดยไม่ install, update หรือรัน command อัตโนมัติ",
      tags: ["Local Source", "Dependencies"],
      priority: null,
      points: 2,
      assigneeIds: [],
      dependsOn: [0],
      fileRefs: summary.manifests.slice(0, 8),
    });
  }
  const assignments = await suggestedAssigneeIds(workspaceId, tasks.length);
  const assigned = tasks.map((task, index) => ({ ...task, assigneeIds: assignments[index] }));
  const markerTotal = summary.markers.todo + summary.markers.fixme + summary.markers.bug + summary.markers.xxx + summary.markers.hack;
  return {
    summary: `สร้างแผนแบบ heuristic จาก static scan ของ ${displayName}: ${summary.fileCount.toLocaleString("en-US")} ไฟล์, ${summary.technologies.join(", ") || "ยังไม่ระบุเทคโนโลยี"}, marker ${markerTotal} จุด. แผนนี้ยังไม่สร้างงานหรือรันโค้ดจนกว่า Owner/Admin จะอนุมัติ`,
    tasks: validatePlanTasks(assigned),
  };
}

async function assertDestination(workspaceId: string, destination: z.infer<typeof localSourcePlanDestinationSchema>) {
  if (destination.kind === "existing") {
    const project = await one<{ id: string }>("SELECT id FROM projects WHERE id=? AND workspace_id=?", [destination.projectId, workspaceId]);
    if (!project) throw new AuthError(404, "ไม่พบโปรเจกต์ปลายทางในเวิร์กสเปซนี้");
  }
}

export async function createLocalSourcePlan(workspaceId: string, sourceId: string, userId: string, input: z.infer<typeof createLocalSourcePlanSchema>) {
  await requireLocalSourceManager(workspaceId, userId);
  const source = await getSourceRow(workspaceId, sourceId);
  const scan = await getScanRow(workspaceId, sourceId, input.scanId);
  const latest = await latestScanRow(sourceId);
  if (!latest || latest.id !== scan.id) throw new AuthError(409, "กรุณาใช้ผลการสแกนล่าสุดก่อนสร้างแผน");
  await assertDestination(workspaceId, input.destination);
  const proposal = await heuristicPlan(workspaceId, source.display_name, rowToScan(scan));
  const planId = id("lsp");
  const timestamp = now();
  await run(
    `INSERT INTO local_source_plans (
       id,workspace_id,source_id,scan_id,destination_kind,project_id,project_proposal,summary,proposed_tasks,status,created_by,created_at,updated_at
     ) VALUES (?,?,?,?,?,?,?,?,?,'draft',?,?,?)`,
    [
      planId,
      workspaceId,
      sourceId,
      scan.id,
      input.destination.kind,
      input.destination.kind === "existing" ? input.destination.projectId : null,
      input.destination.kind === "new" ? JSON.stringify(input.destination.project) : null,
      proposal.summary,
      JSON.stringify(proposal.tasks),
      userId,
      timestamp,
      timestamp,
    ],
  );
  await run(
    "INSERT INTO activities (id,workspace_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?)",
    [id("act"), workspaceId, userId, "local_source.plan_created", `สร้าง draft work plan จาก Local Source “${source.display_name}”`, JSON.stringify({ sourceId, scanId: scan.id, planId, taskCount: proposal.tasks.length }), timestamp],
  );
  return rowToPlan(await getPlanRow(workspaceId, planId));
}

function approvalLease() {
  return new Date(Date.now() + APPROVAL_LEASE_MS).toISOString();
}

async function sourceHasNotChanged(source: LocalSourceRow, scan: LocalSourceScanRow) {
  const canonicalPath = await resolveStoredSourcePath(source.source_path);
  const current = await scanProjectFolder(canonicalPath);
  return current.fingerprint === scan.fingerprint;
}

async function markPlanStale(workspaceId: string, planId: string, token: string, message: string) {
  await run(
    `UPDATE local_source_plans
     SET status='stale',status_message=?,approval_lock=0,approval_lock_token=NULL,approval_lock_expires_at=NULL,updated_at=?
     WHERE id=? AND workspace_id=? AND status='draft' AND approval_lock_token=?`,
    [message, now(), planId, workspaceId, token],
  );
}

function applicationTaskIds(application: LocalSourcePlanApplicationRow) {
  const parsed = safeJson<unknown>(application.task_ids, []);
  return Array.isArray(parsed) ? parsed.filter((value): value is string => typeof value === "string") : [];
}

async function existingApplication(planId: string) {
  return one<LocalSourcePlanApplicationRow>("SELECT * FROM local_source_plan_applications WHERE plan_id=?", [planId]);
}

async function finalizeRecoveredPlan(workspaceId: string, planId: string, token: string | null, approverId: string, application: LocalSourcePlanApplicationRow) {
  const timestamp = now();
  const lockClause = token ? "AND approval_lock_token=?" : "";
  const args: unknown[] = [application.project_id, approverId, timestamp, "อนุมัติและสร้างงานจาก Local Source แล้ว", timestamp, planId, workspaceId];
  if (token) args.push(token);
  await run(
    `UPDATE local_source_plans
     SET status='approved',project_id=?,approved_by=?,approved_at=?,status_message=?,approval_lock=0,approval_lock_token=NULL,approval_lock_expires_at=NULL,updated_at=?
     WHERE id=? AND workspace_id=? ${lockClause}`,
    args,
  );
  return { projectId: application.project_id, taskIds: applicationTaskIds(application) };
}

async function validatePlanAssignees(workspaceId: string, tasks: LocalSourcePlanTask[]) {
  await validateAssignees(workspaceId, [...new Set(tasks.flatMap((task) => task.assigneeIds))]);
}

async function createPlanRecords(workspaceId: string, plan: LocalSourcePlanRow, approverId: string, tasks: LocalSourcePlanTask[]) {
  const destination = planDestination(plan);
  let projectId: string;
  let projectName: string;
  let taskStart = 1;
  const timestamp = now();
  const statements: { sql: string; args?: unknown[] }[] = [];
  if (destination.kind === "existing") {
    const allocation = await one<{ task_seq: number; name: string }>(
      `UPDATE projects SET task_seq=task_seq+?,updated_at=?
       WHERE id=? AND workspace_id=? RETURNING task_seq,name`,
      [tasks.length, timestamp, destination.projectId, workspaceId],
    );
    if (!allocation) throw new AuthError(404, "ไม่พบโปรเจกต์ปลายทางในเวิร์กสเปซนี้");
    projectId = destination.projectId;
    projectName = allocation.name;
    taskStart = Number(allocation.task_seq) - tasks.length + 1;
  } else {
    const project = projectCreateSchema.parse(destination.project);
    projectId = id("prj");
    projectName = project.name;
    statements.push({
      sql: `INSERT INTO projects (id,workspace_id,name,key_prefix,task_seq,tone,sprint,start_date,end_date,position,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,(SELECT COALESCE(MAX(position),-1)+1 FROM projects WHERE workspace_id=?),?,?)`,
      args: [projectId, workspaceId, project.name, project.keyPrefix, tasks.length, project.tone, project.sprint, project.startDate ?? null, project.endDate ?? null, workspaceId, timestamp, timestamp],
    });
    statements.push({
      sql: "INSERT INTO activities (id,workspace_id,project_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?,?)",
      args: [id("act"), workspaceId, projectId, approverId, "local_source.project_created", `สร้างโปรเจกต์จาก Local Source plan: “${project.name}”`, JSON.stringify({ planId: plan.id }), timestamp],
    });
  }

  const taskIds = tasks.map(() => id("tsk"));
  // For a newly proposed project, insert the parent project first: SQLite
  // checks this application record's project FK immediately. Existing-project
  // plans can use the same marker before their task records.
  statements.push({
    sql: "INSERT INTO local_source_plan_applications (plan_id,project_id,task_ids,applied_at) VALUES (?,?,?,?)",
    args: [plan.id, projectId, JSON.stringify(taskIds), timestamp],
  });

  for (const [index, task] of tasks.entries()) {
    const taskId = taskIds[index];
    const assignees = [...new Set(task.assigneeIds)];
    statements.push({
      sql: `INSERT INTO tasks (id,project_id,number,title,description,column_id,tags,priority,points,progress,position,created_by,created_at,updated_at)
            VALUES (?,?,?,?,?,'backlog',?,?,?,?,?,?,?,?)`,
      args: [taskId, projectId, taskStart + index, task.title, task.description, JSON.stringify(task.tags), task.priority, task.points, 0, index, approverId, timestamp, timestamp],
    });
    statements.push(...assignees.map((userId) => ({ sql: "INSERT INTO task_assignees (task_id,user_id) VALUES (?,?)", args: [taskId, userId] })));
    statements.push(...task.dependsOn.map((dependencyIndex) => ({ sql: "INSERT INTO task_dependencies (task_id,depends_on_id) VALUES (?,?)", args: [taskId, taskIds[dependencyIndex]] })));
    statements.push({
      sql: "INSERT INTO activities (id,workspace_id,project_id,task_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
      args: [id("act"), workspaceId, projectId, taskId, approverId, "local_source.task_created", `สร้างงานจาก Local Source plan: “${task.title}”`, JSON.stringify({ planId: plan.id, sourceId: plan.source_id, scanId: plan.scan_id, fileRefs: task.fileRefs }), timestamp],
    });
    statements.push(...assignees.filter((userId) => userId !== approverId).map((userId) => ({
      sql: "INSERT INTO notifications (id,user_id,actor_id,type,title,body,link,created_at) VALUES (?,?,?,?,?,?,?,?)",
      args: [id("ntf"), userId, approverId, "assigned", "คุณได้รับมอบหมายงานจาก Local Source plan", task.title, `/?project=${projectId}&task=${taskId}`, timestamp],
    })));
  }
  try {
    await batch(statements);
  } catch (error) {
    const applied = await existingApplication(plan.id);
    if (applied) return { projectId: applied.project_id, taskIds: applicationTaskIds(applied), projectName };
    throw error;
  }
  return { projectId, taskIds, projectName };
}

export async function approveLocalSourcePlan(workspaceId: string, planId: string, approverId: string) {
  await requireLocalSourceManager(workspaceId, approverId);
  const current = await getPlanRow(workspaceId, planId);
  const alreadyApplied = await existingApplication(planId);
  if (current.status === "approved" && alreadyApplied) {
    return { plan: rowToPlan(current), applied: { projectId: alreadyApplied.project_id, taskIds: applicationTaskIds(alreadyApplied) } };
  }
  if (current.status !== "draft") throw validation("แผน Local Source นี้ไม่อยู่ในสถานะรออนุมัติ");

  const token = randomBytes(18).toString("base64url");
  const claimed = await one<{ id: string }>(
    `UPDATE local_source_plans
     SET approval_lock=1,approval_lock_token=?,approval_lock_expires_at=?,status_message=?,updated_at=?
     WHERE id=? AND workspace_id=? AND status='draft'
       AND (approval_lock=0 OR approval_lock_expires_at IS NULL OR approval_lock_expires_at<=?)
     RETURNING id`,
    [token, approvalLease(), "Owner/Admin กำลังตรวจสอบและสร้างงาน", now(), planId, workspaceId, now()],
  );
  if (!claimed) {
    const refreshed = await getPlanRow(workspaceId, planId);
    const recovered = await existingApplication(planId);
    if (refreshed.status === "approved" && recovered) return { plan: rowToPlan(refreshed), applied: { projectId: recovered.project_id, taskIds: applicationTaskIds(recovered) } };
    throw new AuthError(409, "มีผู้ดูแลกำลังดำเนินการกับแผน Local Source นี้");
  }

  const plan = await getPlanRow(workspaceId, planId);
  try {
    const recovered = await existingApplication(planId);
    if (recovered) {
      const applied = await finalizeRecoveredPlan(workspaceId, planId, token, approverId, recovered);
      return { plan: rowToPlan(await getPlanRow(workspaceId, planId)), applied };
    }
    const source = await getSourceRow(workspaceId, plan.source_id);
    const scan = await getScanRow(workspaceId, plan.source_id, plan.scan_id);
    const latest = await latestScanRow(plan.source_id);
    if (!latest || latest.id !== scan.id || !(await sourceHasNotChanged(source, scan))) {
      await markPlanStale(workspaceId, planId, token, "Source เปลี่ยนหลังจาก scan กรุณาสแกนและสร้างแผนใหม่ก่อนอนุมัติ");
      throw new AuthError(409, "Source เปลี่ยนหลังจาก scan กรุณาสแกนและสร้างแผนใหม่ก่อนอนุมัติ");
    }
    const tasks = parsePlanTasks(plan.proposed_tasks);
    await validatePlanAssignees(workspaceId, tasks);
    const applied = await createPlanRecords(workspaceId, plan, approverId, tasks);
    await finalizeRecoveredPlan(workspaceId, planId, token, approverId, { plan_id: planId, project_id: applied.projectId, task_ids: JSON.stringify(applied.taskIds), applied_at: now() });
    await run(
      "INSERT INTO activities (id,workspace_id,project_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?,?)",
      [id("act"), workspaceId, applied.projectId, approverId, "local_source.plan_approved", `อนุมัติ Local Source plan และสร้าง ${applied.taskIds.length} งานใน “${applied.projectName}”`, JSON.stringify({ planId, sourceId: plan.source_id, scanId: plan.scan_id, taskIds: applied.taskIds }), now()],
    );
    return { plan: rowToPlan(await getPlanRow(workspaceId, planId)), applied: { projectId: applied.projectId, taskIds: applied.taskIds } };
  } catch (error) {
    if (!(error instanceof AuthError && error.status === 409)) {
      await run(
        `UPDATE local_source_plans
         SET approval_lock=0,approval_lock_token=NULL,approval_lock_expires_at=NULL,status_message=?,updated_at=?
         WHERE id=? AND workspace_id=? AND status='draft' AND approval_lock_token=?`,
        [error instanceof Error ? error.message.slice(0, 600) : "ไม่สามารถอนุมัติแผนได้", now(), planId, workspaceId, token],
      ).catch(() => {});
    }
    throw error;
  }
}

export async function rejectLocalSourcePlan(workspaceId: string, planId: string, actorId: string) {
  await requireLocalSourceManager(workspaceId, actorId);
  const timestamp = now();
  const rejected = await one<{ id: string }>(
    `UPDATE local_source_plans
     SET status='rejected',status_message=?,approved_by=?,approved_at=?,approval_lock=0,approval_lock_token=NULL,approval_lock_expires_at=NULL,updated_at=?
     WHERE id=? AND workspace_id=? AND status='draft'
       AND (approval_lock=0 OR approval_lock_expires_at IS NULL OR approval_lock_expires_at<=?)
     RETURNING id`,
    ["Owner/Admin ไม่อนุมัติแผนนี้", actorId, timestamp, timestamp, planId, workspaceId, timestamp],
  );
  if (!rejected) throw new AuthError(409, "แผน Local Source นี้ไม่พร้อมให้ปฏิเสธ");
  const plan = await getPlanRow(workspaceId, planId);
  await run(
    "INSERT INTO activities (id,workspace_id,actor_id,type,text,metadata,created_at) VALUES (?,?,?,?,?,?,?)",
    [id("act"), workspaceId, actorId, "local_source.plan_rejected", "ไม่อนุมัติ Local Source plan", JSON.stringify({ planId, sourceId: plan.source_id }), timestamp],
  );
  return rowToPlan(plan);
}
