import { timingSafeEqual } from "node:crypto";
import { processNextAgentJob } from "@/lib/agents";
import { errorResponse, fail, ok } from "@/lib/http";

export const runtime = "nodejs";

function workerAuthorized(request: Request) {
  const secret = process.env.AGENT_WORKER_TOKEN;
  const authorization = request.headers.get("authorization") || "";
  const candidate = authorization.startsWith("Bearer ") ? authorization.slice("Bearer ".length) : "";
  if (!secret || !candidate) return false;
  const expected = Buffer.from(secret);
  const received = Buffer.from(candidate);
  return expected.length === received.length && timingSafeEqual(expected, received);
}

/**
 * Internal pull endpoint for the durable worker. Keep this behind a private
 * network in production and set a high-entropy AGENT_WORKER_TOKEN. It claims
 * one queued job at a time, so several workers can safely call it in parallel.
 */
export async function POST(request: Request) {
  try {
    if (!workerAuthorized(request)) return fail(404, "ไม่พบ endpoint");
    return ok(await processNextAgentJob());
  } catch (error) {
    return errorResponse(error);
  }
}
