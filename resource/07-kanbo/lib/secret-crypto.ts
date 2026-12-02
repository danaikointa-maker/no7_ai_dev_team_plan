import { createCipheriv, createDecipheriv, randomBytes } from "node:crypto";
import { AuthError } from "./auth";

const KEY_ENV = "CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY";

function encryptionKey(): Buffer {
  const value = process.env[KEY_ENV]?.trim();
  if (!value) throw new AuthError(503, `ยังไม่ได้ตั้งค่า ${KEY_ENV} บนเซิร์ฟเวอร์`);
  let key: Buffer;
  try {
    // Node accepts both standard base64 and URL-safe base64 here. Keeping the
    // format textual makes it suitable for deployment secret managers.
    key = Buffer.from(value, "base64url");
  } catch {
    throw new AuthError(503, `${KEY_ENV} ต้องเป็น base64 ของคีย์ 32 bytes`);
  }
  if (key.length !== 32) throw new AuthError(503, `${KEY_ENV} ต้องเป็น base64 ของคีย์ 32 bytes`);
  return key;
}

/** Encrypts OAuth material with AES-256-GCM; output contains no plaintext. */
export function encryptServerSecret(plaintext: string): string {
  if (!plaintext) throw new Error("Cannot encrypt an empty secret");
  const iv = randomBytes(12);
  const cipher = createCipheriv("aes-256-gcm", encryptionKey(), iv);
  const ciphertext = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
  const tag = cipher.getAuthTag();
  return `v1.${iv.toString("base64url")}.${ciphertext.toString("base64url")}.${tag.toString("base64url")}`;
}

/** Decrypts a value emitted by encryptServerSecret, or fails closed. */
export function decryptServerSecret(payload: string): string {
  const [version, ivText, ciphertextText, tagText, extra] = payload.split(".");
  if (version !== "v1" || !ivText || !ciphertextText || !tagText || extra) throw new AuthError(503, "รูปแบบ credential ที่เข้ารหัสไม่ถูกต้อง");
  try {
    const decipher = createDecipheriv("aes-256-gcm", encryptionKey(), Buffer.from(ivText, "base64url"));
    decipher.setAuthTag(Buffer.from(tagText, "base64url"));
    return Buffer.concat([decipher.update(Buffer.from(ciphertextText, "base64url")), decipher.final()]).toString("utf8");
  } catch (error) {
    if (error instanceof AuthError) throw error;
    throw new AuthError(503, "ไม่สามารถอ่าน credential ที่เข้ารหัสได้ กรุณาเชื่อมต่อ ChatGPT ใหม่");
  }
}

export function isServerSecretEncryptionConfigured(): boolean {
  try {
    encryptionKey();
    return true;
  } catch {
    return false;
  }
}
