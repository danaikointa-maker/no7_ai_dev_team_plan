import { randomBytes, scryptSync, timingSafeEqual } from "node:crypto";

const N = 16384;
const r = 8;
const p = 1;
const KEY_LENGTH = 64;

export function hashPassword(password: string): string {
  if (password.length < 10) throw new Error("Password must contain at least 10 characters");
  const salt = randomBytes(16).toString("base64url");
  const hash = scryptSync(password, salt, KEY_LENGTH, { N, r, p }).toString("base64url");
  return `scrypt$${N}$${r}$${p}$${salt}$${hash}`;
}

export function verifyPassword(password: string, stored: string): boolean {
  try {
    const [algorithm, n, rr, pp, salt, expected] = stored.split("$");
    if (algorithm !== "scrypt" || !salt || !expected) return false;
    const actual = scryptSync(password, salt, KEY_LENGTH, { N: Number(n), r: Number(rr), p: Number(pp) });
    const wanted = Buffer.from(expected, "base64url");
    return actual.length === wanted.length && timingSafeEqual(actual, wanted);
  } catch {
    return false;
  }
}

export function validatePassword(password: string): string | null {
  if (password.length < 10) return "รหัสผ่านต้องมีอย่างน้อย 10 ตัวอักษร";
  if (password.length > 200) return "รหัสผ่านยาวเกินไป";
  if (!/[A-Za-z]/.test(password) || !/[0-9]/.test(password)) return "รหัสผ่านต้องมีทั้งตัวอักษรและตัวเลข";
  return null;
}