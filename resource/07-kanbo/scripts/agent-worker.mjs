#!/usr/bin/env node

// Durable-agent worker: the application owns provider credentials and queue
// state; this small process only pulls one leased job at a time over a
// token-protected private endpoint. It works for Docker, systemd, and local
// production runs without giving a second process direct database credentials.
const token = process.env.AGENT_WORKER_TOKEN;
const port = process.env.PORT || "3000";
const endpoint = process.env.AGENT_WORKER_URL || `http://127.0.0.1:${port}/api/internal/agent-worker`;
const parsedPoll = Number(process.env.AGENT_WORKER_POLL_MS || 1000);
const pollMs = Number.isFinite(parsedPoll) ? Math.max(100, Math.min(60_000, Math.floor(parsedPoll))) : 1000;

if (!token) {
  console.error("AGENT_WORKER_TOKEN is required to run the durable agent worker.");
  process.exit(1);
}

let stopping = false;
let activeController = null;
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    stopping = true;
    activeController?.abort();
  });
}

const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));
let failures = 0;
console.log(`Kanbo agent worker polling ${endpoint}`);

while (!stopping) {
  const controller = new AbortController();
  activeController = controller;
  const timeout = setTimeout(() => controller.abort(), 90_000);
  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { authorization: `Bearer ${token}` },
      signal: controller.signal,
    });
    const text = await response.text();
    if (!response.ok) throw new Error(`Worker endpoint returned ${response.status}: ${text.slice(0, 300)}`);
    let payload = {};
    try { payload = text ? JSON.parse(text) : {}; } catch { /* endpoint payload is only used for pacing */ }
    failures = 0;
    const processed = Boolean(payload?.data?.processed);
    await sleep(processed ? Math.min(pollMs, 150) : pollMs);
  } catch (error) {
    if (stopping) break;
    failures++;
    const delay = Math.min(1_000 * 2 ** Math.min(failures - 1, 5), 30_000);
    console.error(`Kanbo agent worker error; retrying in ${delay}ms`, error instanceof Error ? error.message : error);
    await sleep(delay);
  } finally {
    clearTimeout(timeout);
    activeController = null;
  }
}

console.log("Kanbo agent worker stopped.");
