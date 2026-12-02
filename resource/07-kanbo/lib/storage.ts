import { unlink } from "node:fs/promises";
import path from "node:path";

export function uploadRoot() {
  return path.resolve(/* turbopackIgnore: true */ process.env.UPLOAD_DIR || path.join(process.cwd(), "storage", "uploads"));
}

export function storagePath(storageKey: string) {
  const root = uploadRoot();
  const destination = path.resolve(root, storageKey);
  if (!destination.startsWith(`${root}${path.sep}`)) throw new Error("Invalid storage path");
  return destination;
}

export async function removeStoredFile(storageKey: string) {
  try {
    await unlink(/* turbopackIgnore: true */ storagePath(storageKey));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") throw error;
  }
}
