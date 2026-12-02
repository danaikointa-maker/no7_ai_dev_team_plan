import { NextResponse } from "next/server";
import { ZodError } from "zod";
import { AuthError } from "./auth";

export function ok<T>(data: T, init?: ResponseInit) {
  return NextResponse.json({ data }, init);
}

export function created<T>(data: T) {
  return NextResponse.json({ data }, { status: 201 });
}

export function fail(status: number, message: string, details?: unknown) {
  return NextResponse.json({ error: message, details }, { status });
}

export function errorResponse(error: unknown) {
  if (error instanceof AuthError) return fail(error.status, error.message);
  if (error instanceof ZodError) return fail(422, "ข้อมูลที่ส่งมาไม่ถูกต้อง", error.flatten());
  if (error instanceof Error && error.message.includes("UNIQUE constraint failed")) return fail(409, "ข้อมูลนี้มีอยู่แล้ว");
  console.error(error);
  return fail(500, "เกิดข้อผิดพลาดภายในเซิร์ฟเวอร์");
}

export function verifyMutation(request: Request): void {
  const origin = request.headers.get("origin");
  if (!origin) return;
  const host = request.headers.get("x-forwarded-host") || request.headers.get("host");
  try {
    if (new URL(origin).host !== host) throw new AuthError(403, "คำขอนี้ไม่ได้รับอนุญาต");
  } catch (error) {
    if (error instanceof AuthError) throw error;
    throw new AuthError(403, "Origin ไม่ถูกต้อง");
  }
}

export async function body<T>(request: Request, schema: { parse: (value: unknown) => T }): Promise<T> {
  let json: unknown;
  try {
    json = await request.json();
  } catch {
    throw new AuthError(400, "รูปแบบ JSON ไม่ถูกต้อง");
  }
  return schema.parse(json);
}

export function clientKey(request: Request, suffix: string): string {
  const forwarded = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
  return `${forwarded || request.headers.get("x-real-ip") || "local"}:${suffix}`;
}