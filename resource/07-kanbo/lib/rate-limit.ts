import { one, run } from "./db";

let lastPruneAt = 0;

async function pruneExpiredLimits(timestamp: string) {
  // Avoid an unbounded key table without turning every protected request into a
  // maintenance query. Each process opportunistically prunes at most once per
  // ten minutes; the DELETE is safe when several replicas do it together.
  if (Date.now() - lastPruneAt < 10 * 60_000) return;
  lastPruneAt = Date.now();
  await run("DELETE FROM rate_limits WHERE reset_at<=?", [timestamp]).catch((error) => console.error("Unable to prune rate limits", error));
}

/**
 * A conditional UPDATE is used instead of read-then-write so concurrent route
 * handlers cannot all observe the same remaining allowance and oversubscribe a
 * limit. The insert/retry path handles a previously unseen key without an
 * application-level lock.
 */
export async function rateLimit(key: string, limit: number, windowSeconds: number): Promise<boolean> {
  const boundedLimit = Math.max(0, Math.floor(limit));
  if (!boundedLimit) return false;
  const timestamp = new Date().toISOString();
  const resetAt = new Date(Date.now() + Math.max(1, Math.floor(windowSeconds)) * 1000).toISOString();
  await pruneExpiredLimits(timestamp);

  const consumeExisting = () => one<{ count: number }>(
    `UPDATE rate_limits
     SET count=CASE WHEN reset_at<=? THEN 1 ELSE count+1 END,
         reset_at=CASE WHEN reset_at<=? THEN ? ELSE reset_at END
     WHERE key=? AND (reset_at<=? OR count<?)
     RETURNING count`,
    [timestamp, timestamp, resetAt, key, timestamp, boundedLimit],
  );

  if (await consumeExisting()) return true;
  const inserted = await one<{ count: number }>(
    "INSERT INTO rate_limits (key,count,reset_at) VALUES (?,1,?) ON CONFLICT(key) DO NOTHING RETURNING count",
    [key, resetAt],
  );
  if (inserted) return true;
  // A competing request may have inserted this key between the UPDATE and
  // INSERT. Try one conditional consume against the newly-created row.
  return Boolean(await consumeExisting());
}
