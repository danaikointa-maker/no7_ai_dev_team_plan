import assert from "node:assert/strict";
import http from "node:http";

const base = process.env.BASE_URL || "http://localhost:3002";
const email = process.env.TEST_EMAIL || "priya@kanbo.local";
const password = process.env.TEST_PASSWORD || "demo123456";
let cookie = "";
let passed = 0;

async function requestWithSession(session, path, { method = "GET", body, form, auth = true, expected = 200 } = {}) {
  const headers = {};
  if (auth && session) headers.cookie = session;
  let payload;
  if (form) {
    payload = form;
  } else if (body !== undefined) {
    headers["content-type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const response = await fetch(`${base}${path}`, { method, headers, body: payload, redirect: "manual" });
  const setCookie = response.headers.get("set-cookie");
  const nextCookie = setCookie ? setCookie.split(";")[0] : null;
  const text = await response.text();
  let json;
  try {
    json = text ? JSON.parse(text) : {};
  } catch {
    json = { raw: text };
  }
  assert.equal(response.status, expected, `${method} ${path}: expected ${expected}, got ${response.status}: ${text.slice(0, 500)}`);
  passed++;
  return { data: json.data, cookie: nextCookie };
}

async function request(path, options = {}) {
  const result = await requestWithSession(cookie, path, options);
  if (result.cookie) cookie = result.cookie;
  return result.data;
}

async function requestAs(session, path, options = {}) {
  return (await requestWithSession(session, path, options)).data;
}

async function loginAs(email, userPassword = password) {
  const result = await requestWithSession("", "/api/auth/login", { method: "POST", auth: false, body: { email, password: userPassword } });
  assert.equal(result.data.success, true);
  assert.ok(result.cookie, `login for ${email} did not return a session cookie`);
  return result.cookie;
}

const sleep = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

async function waitForAgentJob(session, jobId, expectedStatuses, timeoutMs = 20_000) {
  const expected = new Set(Array.isArray(expectedStatuses) ? expectedStatuses : [expectedStatuses]);
  const deadline = Date.now() + timeoutMs;
  let lastStatus = "unknown";
  while (Date.now() < deadline) {
    const response = await fetch(`${base}/api/agent-jobs/${jobId}`, { headers: { cookie: session } });
    const text = await response.text();
    if (!response.ok) throw new Error(`Unable to read queued agent job ${jobId}: ${response.status} ${text.slice(0, 300)}`);
    const result = JSON.parse(text).data;
    lastStatus = result.job.status;
    if (expected.has(lastStatus)) return result.job;
    if (lastStatus === "failed" || lastStatus === "rejected" || lastStatus === "applied") throw new Error(`Agent job ${jobId} reached ${lastStatus} while waiting for ${[...expected].join(", ")}: ${result.job.error || ""}`);
    await sleep(75);
  }
  throw new Error(`Timed out waiting for agent job ${jobId}; last status was ${lastStatus}`);
}

let flakyAgentCalls = 0;
const mockAgent = http.createServer((req, res) => {
  const chunks = [];
  req.on("data", (chunk) => chunks.push(chunk));
  req.on("end", () => {
    const raw = Buffer.concat(chunks).toString("utf8");
    let payload = {};
    try { payload = raw ? JSON.parse(raw) : {}; } catch {}
    const send = (status, value, headers = {}) => {
      res.writeHead(status, { "content-type": "application/json", ...headers });
      res.end(value === undefined ? "" : JSON.stringify(value));
    };
    const agentJson = { summary: "Mock agent completed a real connector call", message: "Response came from the isolated mock provider.", actions: [] };
    if (req.url === "/openai/v1/responses") {
      if (req.headers.authorization !== "Bearer openai-test-key") return send(401, { error: "missing OpenAI auth" });
      return send(200, { output_text: JSON.stringify(agentJson) });
    }
    if (req.url === "/anthropic/v1/messages") {
      if (req.headers["x-api-key"] !== "anthropic-test-key") return send(401, { error: "missing Anthropic auth" });
      return send(200, { content: [{ type: "text", text: JSON.stringify(agentJson) }] });
    }
    if (req.url?.startsWith("/gemini/v1beta/models/mock-gemini:generateContent")) {
      if (req.headers["x-goog-api-key"] !== "gemini-test-key") return send(401, { error: "missing Gemini auth" });
      return send(200, { candidates: [{ content: { parts: [{ text: JSON.stringify(agentJson) }] } }] });
    }
    if (req.url === "/local/v1/chat/completions") {
      const proposal = { summary: "Mock local agent proposes a task", actions: [{ type: "create_task", title: `Agent-created task ${Date.now()}`, description: "Created only after an administrator approves the proposal", column: "backlog", tags: ["Agent"] }] };
      return send(200, { choices: [{ message: { content: JSON.stringify(proposal) } }], usage: { prompt_tokens: 100, completion_tokens: 50, total_tokens: 150 } });
    }
    if (req.url === "/flaky/v1/chat/completions") {
      flakyAgentCalls++;
      if (flakyAgentCalls === 1) return send(503, { error: "temporary mock provider outage" });
      return send(200, { choices: [{ message: { content: JSON.stringify({ summary: "Flaky provider recovered", actions: [] }) } }], usage: { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 } });
    }
    if (req.url === "/mcp") {
      const method = payload.method;
      if (method === "initialize") return send(200, { jsonrpc: "2.0", id: payload.id, result: { protocolVersion: "2025-03-26", capabilities: {}, serverInfo: { name: "mock-mcp", version: "1" } } }, { "mcp-session-id": "mock-session" });
      if (method === "notifications/initialized") return send(202, undefined, { "mcp-session-id": "mock-session" });
      if (method === "tools/list") return send(200, { jsonrpc: "2.0", id: payload.id, result: { tools: [{ name: "mock_lookup", description: "Mock MCP lookup", inputSchema: { type: "object" } }] } }, { "mcp-session-id": "mock-session" });
      if (method === "tools/call") return send(200, { jsonrpc: "2.0", id: payload.id, result: { content: [{ type: "text", text: JSON.stringify({ summary: "Mock MCP tool executed", actions: [] }) }] } }, { "mcp-session-id": "mock-session" });
      return send(400, { error: { message: `Unknown MCP method ${method}` } });
    }
    if (req.url === "/webhook") return send(200, { summary: "Mock webhook workflow executed", actions: [] });
    if (req.url === "/async-webhook") return send(202, undefined);
    return send(404, { error: `No mock route for ${req.url}` });
  });
});
await new Promise((resolve, reject) => { mockAgent.once("error", reject); mockAgent.listen(0, "127.0.0.1", resolve); });
const mockAddress = mockAgent.address();
assert.ok(mockAddress && typeof mockAddress !== "string");
const mockBase = `http://127.0.0.1:${mockAddress.port}`;

const login = await request("/api/auth/login", { method: "POST", auth: false, body: { email, password } });
assert.equal(login.success, true);
const rejectedWorkerCall = await fetch(`${base}/api/internal/agent-worker`, { method: "POST", headers: { authorization: "Bearer invalid-worker-token" } });
assert.equal(rejectedWorkerCall.status, 404);
passed++;
console.log("✓ login/session and protected internal worker endpoint");

const boot = await request("/api/bootstrap");
assert.ok(boot.projects.length > 0);
assert.ok(boot.tasks.length > 0);
assert.ok(boot.users.length > 1);
const projectId = boot.project.id;
const otherUser = boot.users.find((user) => user.id !== boot.user.id);
const uninvitedUser = boot.users.find((user) => user.id !== boot.user.id && user.id !== otherUser?.id);
assert.ok(otherUser);
assert.ok(uninvitedUser);
console.log("✓ bootstrap, workspace, projects and real seed data");

const chatgptConnection = await request("/api/chatgpt/connection");
assert.equal(chatgptConnection.connected, false);
assert.equal(chatgptConnection.configured, false);
await request("/api/chatgpt/connect", { method: "POST", expected: 503, body: { returnTo: "/" } });
console.log("✓ ChatGPT OAuth endpoints fail closed until deployment secrets are configured");

const githubCodeStatus = await request("/api/github/status");
assert.equal(githubCodeStatus.configured, false);
assert.equal(githubCodeStatus.autonomyEnabled, false);
await request("/api/github/connect", { method: "POST", expected: 503, body: { returnTo: "/" } });
console.log("✓ GitHub App/Codex runner endpoints fail closed until deployment secrets and safety gates are configured");

const localSourceStatus = await request("/api/local-sources");
assert.equal(localSourceStatus.runtime.available, false);
await request("/api/local-sources", { method: "POST", expected: 503, body: { path: "C:\\work\\must-not-register-in-production", displayName: "Production must fail closed" } });
console.log("✓ Local Source mode exposes status but fails closed in production/Docker runtime");

const createdTask = await request("/api/tasks", { 
  method: "POST",
  expected: 201,
  body: {
    projectId,
    title: `Integration task ${Date.now()}`,
    description: "Created by the integration suite",
    column: "backlog",
    tags: ["Integration", "Bug"],
    points: 5,
    assigneeIds: [otherUser.id],
    checklist: ["Write test", "Ship it"],
  },
});
assert.equal(createdTask.column, "backlog");
assert.equal(createdTask.assignees[0], otherUser.id);
assert.equal(createdTask.checklist.length, 2);
console.log("✓ create task, assignment and checklist");

const moved = await request(`/api/tasks/${createdTask.id}`, { method: "PATCH", body: { column: "review", position: 12345, priority: "high" } });
assert.equal(moved.column, "review");
assert.equal(moved.priority, "high");
console.log("✓ update/move task with persistence payload");

const dependencyTask = await request("/api/tasks", {
  method: "POST",
  expected: 201,
  body: { projectId, title: `Dependency task ${Date.now()}`, assigneeIds: [], checklist: [] },
});
await request(`/api/tasks/${createdTask.id}`, { method: "PATCH", body: { dependencyIds: [dependencyTask.id] } });
await request(`/api/tasks/${dependencyTask.id}`, { method: "PATCH", expected: 422, body: { dependencyIds: [createdTask.id] } });
await request(`/api/tasks/${createdTask.id}`, { method: "PATCH", body: { dependencyIds: [] } });
console.log("✓ dependency validation rejects cycles");

const item = await request(`/api/tasks/${createdTask.id}/checklist`, { method: "POST", expected: 201, body: { title: "Verify API" } });
await request(`/api/checklist/${item.id}`, { method: "PATCH", body: { done: true } });
const detail = await request(`/api/tasks/${createdTask.id}`);
assert.equal(detail.checklist.find((entry) => entry.id === item.id).done, true);
await request(`/api/checklist/${item.id}`, { method: "DELETE" });
console.log("✓ checklist create/toggle/delete");

await request(`/api/tasks/${createdTask.id}/comments`, { method: "POST", expected: 201, body: { body: "Integration comment" } });
const commented = await request(`/api/tasks/${createdTask.id}`);
assert.ok(commented.comments.some((entry) => entry.body === "Integration comment"));
console.log("✓ comments and activity");

const search = await request(`/api/search?q=${encodeURIComponent(createdTask.title)}`);
assert.ok(search.tasks.some((task) => task.id === createdTask.id));
console.log("✓ global search");

const team = await request(`/api/team?projectId=${projectId}&weekStart=2026-10-26`);
assert.ok(team.members.length > 1);
await request("/api/team", { method: "POST", expected: 201, body: { projectId, taskId: createdTask.id, minutes: 45, entryDate: "2026-10-26", note: "Integration test" } });
console.log("✓ team workload and time logging");

const plan = await request("/api/ai/plan", { method: "POST", body: { projectId, prompt: "Balance the sprint and move urgent bugs forward" } });
assert.ok(["ai", "heuristic"].includes(plan.provider));
assert.ok(Array.isArray(plan.moves));
console.log(`✓ planning provider (${plan.provider}) applies validated changes`);

// Legacy API-key/local connector coverage runs only in an explicit Node test
// runtime. The optimized production acceptance build instead proves the
// production gate rejects the same request below.
const legacyAgentFixtureEnabled = process.env.NODE_ENV === "test" && process.env.TEST_AGENT_CONNECTORS === "true";
const memberCookie = await loginAs(uninvitedUser.email);
let localAgent;
let approvedAgentJob;
if (legacyAgentFixtureEnabled) {
localAgent = await request("/api/agents", {
  method: "POST",
  expected: 201,
  body: {
    name: "Integration local self-host agent",
    provider: "local",
    config: { model: "mock-local", endpoint: `${mockBase}/local/v1`, authMode: "none", jsonMode: true, inputTokenCostPerMillion: 2, outputTokenCostPerMillion: 4 },
  },
});
const localAgentTest = await request(`/api/agents/${localAgent.connection.id}/test`, { method: "POST", body: {} });
assert.match(localAgentTest.output.summary, /Mock local agent|Mock agent/);
const queuedAgentJob = await request("/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: localAgent.connection.id, projectId, taskId: createdTask.id, prompt: "Propose one scoped task for the project" } });
assert.ok(["queued", "running", "awaiting_approval"].includes(queuedAgentJob.job.status));
const agentJob = { job: await waitForAgentJob(cookie, queuedAgentJob.job.id, "awaiting_approval") };
assert.equal(agentJob.job.proposedActions[0].type, "create_task");
assert.equal(agentJob.job.usage.totalTokens, 150);
assert.equal(agentJob.job.usage.estimatedCostUsd, 0.0004);

if (process.env.TEST_APPROVAL_LEASE_TEST === "true") {
  // Simulate an administrator request that died after claiming the proposal.
  // The isolated production acceptance database is deliberately mutated here
  // so this test proves the ordinary HTTP approval flow can reject a live lease
  // and recover an expired one without an operator changing the record.
  const leaseJobQueued = await request("/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: localAgent.connection.id, projectId, taskId: createdTask.id, prompt: "Propose an approval-lease recovery task" } });
  const leaseJob = await waitForAgentJob(cookie, leaseJobQueued.job.id, "awaiting_approval");
  const { createClient } = await import("@libsql/client");
  const leaseTestDb = createClient({ url: process.env.DATABASE_URL });
  const activeLeaseExpiry = new Date(Date.now() + 60_000).toISOString();
  await leaseTestDb.execute({
    sql: "UPDATE agent_jobs SET approval_lock=1,approval_lock_token=?,approval_lock_expires_at=?,progress_message=? WHERE id=?",
    args: ["abandoned-approval-request", activeLeaseExpiry, "ผู้ดูแลกำลังนำ action ไปใช้", leaseJob.id],
  });
  const activeLease = await request(`/api/agent-jobs/${leaseJob.id}`);
  assert.equal(activeLease.job.approvalInProgress, true);
  await request(`/api/agent-jobs/${leaseJob.id}/approve`, { method: "POST", expected: 409, body: {} });
  await leaseTestDb.execute({
    sql: "UPDATE agent_jobs SET approval_lock_expires_at=? WHERE id=?",
    args: [new Date(Date.now() - 60_000).toISOString(), leaseJob.id],
  });
  const expiredLease = await request(`/api/agent-jobs/${leaseJob.id}`);
  assert.equal(expiredLease.job.approvalInProgress, false);
  const recoveredLease = await request(`/api/agent-jobs/${leaseJob.id}/approve`, { method: "POST", body: {} });
  assert.equal(recoveredLease.job.status, "applied");
  assert.equal(recoveredLease.applied.length, 1);
  leaseTestDb.close();
}

// A normal member can run an enabled, scoped agent but cannot inspect another
// member's job, configure integrations, or apply/reject proposals.
const memberConnections = await requestAs(memberCookie, "/api/agents");
assert.equal(memberConnections.canManage, false);
const redactedConnection = memberConnections.connections.find((entry) => entry.id === localAgent.connection.id);
assert.ok(redactedConnection);
assert.equal(redactedConnection.config.endpoint, undefined);
assert.equal(redactedConnection.config.apiKeyEnv, undefined);
await requestAs(memberCookie, "/api/agents", { method: "POST", expected: 403, body: { name: "Forbidden integration", provider: "local", config: { model: "mock-local", endpoint: `${mockBase}/local/v1`, authMode: "none" } } });
await requestAs(memberCookie, `/api/agents/${localAgent.connection.id}`, { method: "PATCH", expected: 403, body: { enabled: false } });
await requestAs(memberCookie, `/api/agents/${localAgent.connection.id}`, { method: "DELETE", expected: 403, body: {} });
await requestAs(memberCookie, `/api/agents/${localAgent.connection.id}/test`, { method: "POST", expected: 403, body: {} });
await requestAs(memberCookie, `/api/agent-jobs/${agentJob.job.id}`, { expected: 403 });
const memberJobsBefore = await requestAs(memberCookie, "/api/agent-jobs");
assert.ok(!memberJobsBefore.jobs.some((entry) => entry.id === agentJob.job.id));
const queuedMemberAgentJob = await requestAs(memberCookie, "/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: localAgent.connection.id, projectId, taskId: createdTask.id, prompt: "Propose a scoped member follow-up" } });
assert.ok(["queued", "running", "awaiting_approval"].includes(queuedMemberAgentJob.job.status));
const memberAgentJob = { job: await waitForAgentJob(memberCookie, queuedMemberAgentJob.job.id, "awaiting_approval") };
const ownMemberJob = await requestAs(memberCookie, `/api/agent-jobs/${memberAgentJob.job.id}`);
assert.equal(ownMemberJob.job.createdBy, uninvitedUser.id);
assert.ok(ownMemberJob.events.some((event) => event.eventType === "queued"));
await requestAs(memberCookie, `/api/agent-jobs/${memberAgentJob.job.id}/approve`, { method: "POST", expected: 403, body: {} });
await requestAs(memberCookie, `/api/agent-jobs/${memberAgentJob.job.id}/reject`, { method: "POST", expected: 403, body: {} });

const approvalAttempts = await Promise.all([0, 1].map(() => fetch(`${base}/api/agent-jobs/${agentJob.job.id}/approve`, { method: "POST", headers: { cookie, "content-type": "application/json" }, body: "{}" })));
const approvalResults = await Promise.all(approvalAttempts.map(async (response) => ({ status: response.status, payload: await response.json() })));
assert.equal(approvalResults.filter((result) => result.status === 200).length, 1);
assert.equal(approvalResults.filter((result) => [409, 422].includes(result.status)).length, 1);
passed += 2;
approvedAgentJob = approvalResults.find((result) => result.status === 200).payload.data;
assert.equal(approvedAgentJob.job.status, "applied");
assert.equal(approvedAgentJob.applied.length, 1);
const rejectedMemberJob = await request(`/api/agent-jobs/${memberAgentJob.job.id}/reject`, { method: "POST", body: {} });
assert.equal(rejectedMemberJob.job.status, "rejected");

const flakyAgent = await request("/api/agents", { method: "POST", expected: 201, body: { name: "Integration retry agent", provider: "local", config: { model: "mock-flaky", endpoint: `${mockBase}/flaky/v1`, authMode: "none" } } });
const queuedFlakyJob = await request("/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: flakyAgent.connection.id, projectId, prompt: "Verify transient retry behavior" } });
const flakyJob = await waitForAgentJob(cookie, queuedFlakyJob.job.id, "completed");
assert.equal(flakyJob.attemptCount, 2);
const flakyDetail = await request(`/api/agent-jobs/${flakyJob.id}`);
assert.ok(flakyDetail.events.some((event) => event.eventType === "retry_scheduled"));
await request(`/api/agents/${flakyAgent.connection.id}`, { method: "DELETE", body: {} });
console.log("✓ durable queue, retry events, progress and token-cost observability");
console.log("✓ agent configuration, job visibility, approval and rejection authorization");
console.log("✓ local self-host agent connector, proposal review and approved action");

if (legacyAgentFixtureEnabled) {
  const externalConnections = [
    { name: "Integration OpenAI agent", provider: "openai", config: { model: "mock-openai", endpoint: `${mockBase}/openai/v1`, apiKeyEnv: "TEST_OPENAI_KEY", openaiApiMode: "responses" } },
    { name: "Integration Claude agent", provider: "anthropic", config: { model: "mock-claude", endpoint: `${mockBase}/anthropic/v1/messages`, apiKeyEnv: "TEST_ANTHROPIC_KEY" } },
    { name: "Integration Gemini agent", provider: "gemini", config: { model: "mock-gemini", endpoint: `${mockBase}/gemini/v1beta`, apiKeyEnv: "TEST_GEMINI_KEY" } },
    { name: "Integration MCP", provider: "mcp", config: { endpoint: `${mockBase}/mcp`, authMode: "none", mcpProtocolVersion: "2025-03-26" } },
    { name: "Integration n8n", provider: "n8n", config: { endpoint: `${mockBase}/webhook`, authMode: "none", inboundEnabled: true } },
    { name: "Integration async n8n", provider: "n8n", config: { endpoint: `${mockBase}/async-webhook`, authMode: "none", inboundEnabled: true } },
    { name: "Integration custom webhook", provider: "webhook", config: { endpoint: `${mockBase}/webhook`, authMode: "none", inboundEnabled: true } },
  ];
  const createdConnections = [];
  for (const connection of externalConnections) {
    const createdConnection = await request("/api/agents", { method: "POST", expected: 201, body: connection });
    createdConnections.push(createdConnection);
    const tested = await request(`/api/agents/${createdConnection.connection.id}/test`, { method: "POST", body: {} });
    assert.ok(tested.output.summary.length > 0);
  }
  const mcp = createdConnections.find((entry) => entry.connection.provider === "mcp");
  const queuedMcpJob = await request("/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: mcp.connection.id, projectId, prompt: "Call the mock MCP tool", mcpTool: "mock_lookup", mcpArguments: { query: "Kanbo" } } });
  const mcpJob = await waitForAgentJob(cookie, queuedMcpJob.job.id, "completed");
  assert.equal(mcpJob.status, "completed");
  const n8n = createdConnections.find((entry) => entry.connection.name === "Integration n8n");
  assert.ok(n8n);
  const queuedN8nJob = await request("/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: n8n.connection.id, projectId, prompt: "Trigger the mock n8n workflow" } });
  const n8nJob = await waitForAgentJob(cookie, queuedN8nJob.job.id, "completed");
  assert.equal(n8nJob.status, "completed");
  assert.ok(n8n.inboundWebhookUrl);
  const callback = await fetch(n8n.inboundWebhookUrl, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ summary: "n8n callback reached Kanbo", actions: [] }) });
  assert.equal(callback.status, 200);
  passed++;

  const asyncN8n = createdConnections.find((entry) => entry.connection.name === "Integration async n8n");
  assert.ok(asyncN8n?.inboundWebhookUrl);
  const queuedAsyncJob = await request("/api/agent-jobs", { method: "POST", expected: 201, body: { connectionId: asyncN8n.connection.id, projectId, prompt: "Trigger an async mock n8n workflow" } });
  const asyncJob = { job: await waitForAgentJob(cookie, queuedAsyncJob.job.id, "waiting_callback") };
  assert.equal(asyncJob.job.status, "waiting_callback");
  const invalidCallbackUrl = asyncN8n.inboundWebhookUrl.replace(/[^/]+$/, "invalid-callback-token");
  const rejectedToken = await fetch(invalidCallbackUrl, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jobId: asyncJob.job.id, summary: "must not be accepted", actions: [] }) });
  assert.equal(rejectedToken.status, 404);
  passed++;
  const rejectedJob = await fetch(asyncN8n.inboundWebhookUrl, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jobId: "ajb_missing", summary: "unknown job", actions: [] }) });
  assert.equal(rejectedJob.status, 404);
  passed++;
  const completedCallback = await fetch(asyncN8n.inboundWebhookUrl, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jobId: asyncJob.job.id, summary: "async n8n callback reached Kanbo", actions: [] }) });
  assert.equal(completedCallback.status, 200);
  passed++;
  const asyncCompleted = await request(`/api/agent-jobs/${asyncJob.job.id}`);
  assert.equal(asyncCompleted.job.status, "completed");
  const duplicateCallback = await fetch(asyncN8n.inboundWebhookUrl, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jobId: asyncJob.job.id, summary: "duplicate callback", actions: [] }) });
  assert.equal(duplicateCallback.status, 409);
  passed++;
  console.log("✓ OpenAI, Claude, Gemini, MCP, n8n and custom webhook adapters");
  console.log("✓ inbound callback token, job binding and replay protection");
}
} else {
  await request("/api/agents", {
    method: "POST",
    expected: 422,
    body: {
      name: "Production legacy connector rejection",
      provider: "local",
      config: { model: "mock-local", endpoint: `${mockBase}/local/v1`, authMode: "none" },
    },
  });
  console.log("✓ production agent gate rejects API-key/local connector fallback despite test flag");
}

const thread = await request("/api/threads", { method: "POST", expected: 201, body: { projectId, taskId: createdTask.id, title: `Integration thread ${Date.now()}`, participantIds: [otherUser.id], body: "First real persisted message" } });
const threadDetail = await request(`/api/threads/${thread.id}`);
assert.equal(threadDetail.messages.length, 1);
await request(`/api/threads/${thread.id}/messages`, { method: "POST", expected: 201, body: { body: "Reply from integration test", attachmentIds: [] } });
const threadAfter = await request(`/api/threads/${thread.id}`);
assert.equal(threadAfter.messages.length, 2);
const threadList = await request(`/api/threads?projectId=${projectId}`);
assert.ok(threadList.threads.some((entry) => entry.id === thread.id));
console.log("✓ persistent threads, participants and replies");

// Private thread visibility must be enforced everywhere, including search and
// message attachments; sharing a workspace alone is never sufficient.
const privateAttachmentForm = new FormData();
privateAttachmentForm.set("file", new Blob(["private thread attachment"], { type: "text/plain" }), "private-thread.txt");
privateAttachmentForm.set("messageId", thread.messageId);
const privateAttachment = await request("/api/uploads", { method: "POST", form: privateAttachmentForm });
const participantCookie = await loginAs(otherUser.email);
const participantThread = await requestAs(participantCookie, `/api/threads/${thread.id}`);
assert.equal(participantThread.thread.id, thread.id);
const hiddenThreads = await requestAs(memberCookie, `/api/threads?projectId=${projectId}`);
assert.ok(!hiddenThreads.threads.some((entry) => entry.id === thread.id));
await requestAs(memberCookie, `/api/threads/${thread.id}`, { expected: 404 });
await requestAs(memberCookie, `/api/threads/${thread.id}/messages`, { method: "POST", expected: 404, body: { body: "Unauthorized reply", attachmentIds: [] } });
await requestAs(memberCookie, `/api/threads/${thread.id}/read`, { method: "POST", expected: 404, body: {} });
await requestAs(memberCookie, "/api/ai/thread", { method: "POST", expected: 404, body: { threadId: thread.id, mode: "summary" } });
const hiddenSearch = await requestAs(memberCookie, `/api/search?q=${encodeURIComponent("First real persisted message")}`);
assert.ok(!hiddenSearch.messages.some((message) => message.threadId === thread.id));
const privateFileDenied = await fetch(`${base}/api/files/${privateAttachment.id}`, { headers: { cookie: memberCookie } });
assert.equal(privateFileDenied.status, 404);
passed++;
const blockedAttachmentForm = new FormData();
blockedAttachmentForm.set("file", new Blob(["blocked private attachment"], { type: "text/plain" }), "blocked-private-thread.txt");
blockedAttachmentForm.set("messageId", thread.messageId);
await requestAs(memberCookie, "/api/uploads", { method: "POST", expected: 404, form: blockedAttachmentForm });
const draftOnlyForm = new FormData();
draftOnlyForm.set("file", new Blob(["private unsent draft"], { type: "text/plain" }), "draft-only.txt");
const draftOnlyFile = await request("/api/uploads", { method: "POST", form: draftOnlyForm });
const draftOnlyDenied = await fetch(`${base}/api/files/${draftOnlyFile.id}`, { headers: { cookie: memberCookie } });
assert.equal(draftOnlyDenied.status, 404);
passed++;
await request(`/api/files/${draftOnlyFile.id}`, { method: "DELETE", body: {} });
const cleanupTick = await fetch(`${base}/api/internal/agent-worker`, { method: "POST", headers: { authorization: `Bearer ${process.env.AGENT_WORKER_TOKEN}` } });
assert.equal(cleanupTick.status, 200);
const cleanupState = await cleanupTick.json();
assert.ok(cleanupState.data.fileCleanup);
passed++;
const cleanupHealthResponse = await fetch(`${base}/api/health`);
assert.equal(cleanupHealthResponse.status, 200);
const cleanupHealth = await cleanupHealthResponse.json();
assert.equal(cleanupHealth.pendingFileCleanup, 0);
passed++;
console.log("✓ uninvited workspace members cannot read, search, alter, or attach to private threads");

const aiSummary = await request("/api/ai/thread", { method: "POST", body: { threadId: thread.id, mode: "summary" } });
assert.ok(aiSummary.text.length > 0);
const aiDraft = await request("/api/ai/thread", { method: "POST", body: { threadId: thread.id, mode: "draft" } });
assert.ok(aiDraft.text.length > 0);
console.log(`✓ thread AI endpoint (${aiSummary.provider})`);

const form = new FormData();
form.set("file", new Blob(["integration attachment"], { type: "text/plain" }), "integration.txt");
form.set("taskId", createdTask.id);
const upload = await request("/api/uploads", { method: "POST", form });
assert.ok(upload.id);
const fileResponse = await fetch(`${base}/api/files/${upload.id}`, { headers: { cookie } });
assert.equal(fileResponse.status, 200);
assert.equal(await fileResponse.text(), "integration attachment");
passed++;
console.log("✓ authenticated upload/download");

const notifications = await request("/api/notifications");
assert.ok(Array.isArray(notifications.notifications));
await request("/api/notifications", { method: "PATCH", body: { all: true } });
console.log("✓ notifications and read state");

const invite = await request("/api/invites", { method: "POST", expected: 201, body: { email: `new-${Date.now()}@example.com`, role: "member" } });
const token = invite.inviteUrl.split("/").pop();
const invitedEmail = invite.email;
const previousCookie = cookie;
cookie = "";
await request("/api/invites/accept", { method: "POST", expected: 201, auth: false, body: { token, name: "New Teammate", password: "newpass12345" } });
const invitedBoot = await request("/api/bootstrap");
assert.equal(invitedBoot.user.email, invitedEmail);
cookie = previousCookie;
console.log("✓ invitation and member onboarding");

await request("/api/profile", { method: "PATCH", body: { title: "Integration Lead", capacityHours: 35 } });
await request("/api/workspace", { method: "PATCH", body: { name: "Pebble Labs Test" } });
await request("/api/presence", { method: "POST", body: { projectId, taskId: createdTask.id, state: "online" } });
console.log("✓ profile, workspace settings and presence");

const newProject = await request("/api/projects", { method: "POST", expected: 201, body: { name: "Temporary integration project", keyPrefix: "TMP", tone: "mint", sprint: "Sprint T" } });
await request(`/api/projects/${newProject.id}`, { method: "PATCH", body: { name: "Renamed integration project" } });
await request(`/api/projects/${newProject.id}`, { method: "DELETE" });
console.log("✓ project create/update/delete");

if (approvedAgentJob) await request(`/api/tasks/${approvedAgentJob.applied[0].id}`, { method: "DELETE" });
await request(`/api/tasks/${createdTask.id}`, { method: "DELETE" });
await request(`/api/tasks/${dependencyTask.id}`, { method: "DELETE" });
if (localAgent) await request(`/api/agents/${localAgent.connection.id}`, { method: "DELETE", body: {} });
await request("/api/health", { auth: false });
await new Promise((resolve) => mockAgent.close(resolve));
console.log("✓ cleanup and health check");

console.log(`\n${passed} integration assertions passed.`);
