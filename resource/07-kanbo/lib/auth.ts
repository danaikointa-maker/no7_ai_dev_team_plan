import { createHash, randomBytes } from "node:crypto";
import { cookies } from "next/headers";
import { batch, id, many, now, one, run } from "./db";

export const SESSION_COOKIE = "kanbo_session";
const SESSION_DAYS = 30;

export type User = {
  id: string;
  email: string;
  name: string;
  title: string;
  tone: string;
  avatar_url: string | null;
  capacity_hours: number;
};

export type Membership = { workspace_id: string; workspace_name: string; role: "owner" | "admin" | "member" };

export function tokenHash(token: string): string {
  return createHash("sha256").update(token).digest("base64url");
}

export async function createSession(userId: string): Promise<string> {
  const token = randomBytes(32).toString("base64url");
  const createdAt = now();
  const expiresAt = new Date(Date.now() + SESSION_DAYS * 86400_000).toISOString();
  await run("DELETE FROM sessions WHERE expires_at <= ?", [createdAt]);
  await run("INSERT INTO sessions (token_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)", [tokenHash(token), userId, expiresAt, createdAt]);
  const cookieStore = await cookies();
  cookieStore.set(SESSION_COOKIE, token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: SESSION_DAYS * 86400,
    priority: "high",
  });
  return token;
}

export async function destroySession(): Promise<void> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  if (token) await run("DELETE FROM sessions WHERE token_hash = ?", [tokenHash(token)]);
  cookieStore.set(SESSION_COOKIE, "", { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: 0 });
}

export async function getCurrentUser(): Promise<User | null> {
  const cookieStore = await cookies();
  const token = cookieStore.get(SESSION_COOKIE)?.value;
  if (!token) return null;
  return one<User>(
    `SELECT u.id, u.email, u.name, u.title, u.tone, u.avatar_url, u.capacity_hours
     FROM sessions s JOIN users u ON u.id = s.user_id
     WHERE s.token_hash = ? AND s.expires_at > ?`,
    [tokenHash(token), now()],
  );
}

export async function getMembership(userId: string): Promise<Membership | null> {
  return one<Membership>(
    `SELECT w.id AS workspace_id, w.name AS workspace_name, m.role
     FROM workspace_members m JOIN workspaces w ON w.id = m.workspace_id
     WHERE m.user_id = ? ORDER BY m.created_at LIMIT 1`,
    [userId],
  );
}

export async function requireUser(): Promise<User> {
  const user = await getCurrentUser();
  if (!user) throw new AuthError(401, "กรุณาเข้าสู่ระบบ");
  return user;
}

export async function requireMembership(userId?: string): Promise<{ user: User; membership: Membership }> {
  const user = userId ? await one<User>("SELECT id,email,name,title,tone,avatar_url,capacity_hours FROM users WHERE id = ?", [userId]) : await requireUser();
  if (!user) throw new AuthError(401, "กรุณาเข้าสู่ระบบ");
  const membership = await getMembership(user.id);
  if (!membership) throw new AuthError(403, "บัญชีนี้ยังไม่ได้อยู่ในเวิร์กสเปซ");
  return { user, membership };
}

export async function canAccessProject(userId: string, projectId: string): Promise<{ workspace_id: string; role: string } | null> {
  return one<{ workspace_id: string; role: string }>(
    `SELECT p.workspace_id, m.role FROM projects p
     JOIN workspace_members m ON m.workspace_id = p.workspace_id
     WHERE p.id = ? AND m.user_id = ?`,
    [projectId, userId],
  );
}

export async function requireProject(userId: string, projectId: string) {
  const access = await canAccessProject(userId, projectId);
  if (!access) throw new AuthError(404, "ไม่พบโปรเจกต์ หรือคุณไม่มีสิทธิ์เข้าถึง");
  return access;
}

export async function createUser(input: { email: string; name: string; passwordHash: string; title?: string }): Promise<User> {
  const userId = id("usr");
  const timestamp = now();
  await run(
    `INSERT INTO users (id,email,name,password_hash,title,tone,created_at,updated_at)
     VALUES (?,?,?,?,?,'lilac',?,?)`,
    [userId, input.email.toLowerCase(), input.name, input.passwordHash, input.title ?? "", timestamp, timestamp],
  );
  return { id: userId, email: input.email.toLowerCase(), name: input.name, title: input.title ?? "", tone: "lilac", avatar_url: null, capacity_hours: 40 };
}

export async function createWorkspaceWithOwner(name: string, userId: string): Promise<string> {
  const workspaceId = id("wsp");
  const timestamp = now();
  await batch([
    { sql: "INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", args: [workspaceId, name, timestamp, timestamp] },
    { sql: "INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,'owner',?)", args: [workspaceId, userId, timestamp] },
  ]);
  return workspaceId;
}

export class AuthError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export function publicUser(user: User) {
  return { id: user.id, email: user.email, name: user.name, title: user.title, tone: user.tone, avatarUrl: user.avatar_url, capacityHours: user.capacity_hours };
}

export async function usersExist(): Promise<boolean> {
  const row = await one<{ count: number }>("SELECT COUNT(*) AS count FROM users");
  return Number(row?.count ?? 0) > 0;
}

export async function listWorkspaceUsers(workspaceId: string) {
  return many<User & { role: string }>(
    `SELECT u.id,u.email,u.name,u.title,u.tone,u.avatar_url,u.capacity_hours,m.role
     FROM workspace_members m JOIN users u ON u.id=m.user_id
     WHERE m.workspace_id=? ORDER BY u.name`,
    [workspaceId],
  );
}