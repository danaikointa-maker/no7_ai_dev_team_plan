import { batch, id, many, now, one, run } from "./db";
import { removeStoredFile } from "./storage";

type CleanupJob = {
  id: string;
  storage_key: string;
  attempt_count: number;
  lease_expires_at: string | null;
};

type Statement = { sql: string; args?: unknown[] };

function boundedEnvInteger(name: string, fallback: number, minimum: number, maximum: number) {
  const parsed = Number(process.env[name]);
  return Number.isFinite(parsed) ? Math.max(minimum, Math.min(maximum, Math.floor(parsed))) : fallback;
}

function cleanupLeaseExpiry() {
  return new Date(Date.now() + boundedEnvInteger("FILE_CLEANUP_LEASE_SECONDS", 300, 30, 3600) * 1_000).toISOString();
}

function cleanupRetryAt(attempt: number) {
  const base = boundedEnvInteger("FILE_CLEANUP_RETRY_BASE_SECONDS", 30, 1, 600);
  const seconds = Math.min(base * 2 ** Math.max(0, attempt - 1), 3600);
  return new Date(Date.now() + seconds * 1_000).toISOString();
}

/** Queue an immutable storage key for retryable removal in the same DB batch as its owning record deletion. */
export function fileCleanupStatement(storageKey: string, reason: string, timestamp = now()): Statement {
  return {
    sql: `INSERT INTO file_cleanup_jobs (id,storage_key,reason,attempt_count,next_attempt_at,lease_expires_at,last_error,created_at)
          VALUES (?,?,?,0,?,NULL,NULL,?)
          ON CONFLICT(storage_key) DO UPDATE SET reason=excluded.reason,next_attempt_at=excluded.next_attempt_at,lease_expires_at=NULL,last_error=NULL`,
    args: [id("fcj"), storageKey, reason.slice(0, 120), timestamp, timestamp],
  };
}

/**
 * Converts abandoned message-draft uploads into durable file-cleanup jobs. The
 * INSERT ... SELECT predicate and DELETE run inside one write batch, so a file
 * that gets attached concurrently is never queued for deletion.
 */
export async function scheduleExpiredDraftUploadCleanup(workspaceId: string, limit = 25) {
  const retentionHours = boundedEnvInteger("UNATTACHED_UPLOAD_RETENTION_HOURS", 24, 1, 24 * 30);
  const cutoff = new Date(Date.now() - retentionHours * 3_600_000).toISOString();
  const drafts = await many<{ id: string }>(
    `SELECT id FROM attachments
     WHERE workspace_id=? AND task_id IS NULL AND message_id IS NULL AND created_at<=?
     ORDER BY created_at LIMIT ?`,
    [workspaceId, cutoff, Math.max(1, Math.min(Math.floor(limit), 200))],
  );
  if (!drafts.length) return 0;
  const timestamp = now();
  const statements: Statement[] = [];
  for (const draft of drafts) {
    statements.push({
      sql: `INSERT INTO file_cleanup_jobs (id,storage_key,reason,attempt_count,next_attempt_at,lease_expires_at,last_error,created_at)
            SELECT ?,storage_key,'expired_draft',0,?,NULL,NULL,?
            FROM attachments
            WHERE id=? AND workspace_id=? AND task_id IS NULL AND message_id IS NULL AND created_at<=?
            ON CONFLICT(storage_key) DO UPDATE SET reason=excluded.reason,next_attempt_at=excluded.next_attempt_at,lease_expires_at=NULL,last_error=NULL`,
      args: [id("fcj"), timestamp, timestamp, draft.id, workspaceId, cutoff],
    });
    statements.push({
      sql: "DELETE FROM attachments WHERE id=? AND workspace_id=? AND task_id IS NULL AND message_id IS NULL AND created_at<=?",
      args: [draft.id, workspaceId, cutoff],
    });
  }
  await batch(statements);
  return drafts.length;
}

async function claimFileCleanupJob(): Promise<CleanupJob | null> {
  const timestamp = now();
  const lease = cleanupLeaseExpiry();
  return one<CleanupJob>(
    `UPDATE file_cleanup_jobs
     SET attempt_count=attempt_count+1,lease_expires_at=?
     WHERE id=(
       SELECT id FROM file_cleanup_jobs
       WHERE next_attempt_at<=? AND (lease_expires_at IS NULL OR lease_expires_at<=?)
       ORDER BY next_attempt_at,created_at
       LIMIT 1
     )
     RETURNING id,storage_key,attempt_count,lease_expires_at`,
    [lease, timestamp, timestamp],
  );
}

/** Processes a small number of storage deletions; failures stay queued with backoff for a later worker/request. */
export async function processFileCleanupBatch(limit = 5) {
  const maximum = Math.max(1, Math.min(Math.floor(limit), 100));
  let removed = 0;
  let retried = 0;
  for (let index = 0; index < maximum; index++) {
    const job = await claimFileCleanupJob();
    if (!job) break;
    try {
      await removeStoredFile(job.storage_key);
      await run("DELETE FROM file_cleanup_jobs WHERE id=? AND lease_expires_at=?", [job.id, job.lease_expires_at]);
      removed++;
    } catch (error) {
      const message = error instanceof Error ? error.message.slice(0, 1000) : "Storage cleanup failed";
      await run(
        "UPDATE file_cleanup_jobs SET lease_expires_at=NULL,next_attempt_at=?,last_error=? WHERE id=? AND lease_expires_at=?",
        [cleanupRetryAt(Number(job.attempt_count)), message, job.id, job.lease_expires_at],
      );
      retried++;
    }
  }
  return { removed, retried };
}

export async function pendingFileCleanupCount() {
  const row = await one<{ count: number }>("SELECT COUNT(*) AS count FROM file_cleanup_jobs");
  return Number(row?.count ?? 0);
}
