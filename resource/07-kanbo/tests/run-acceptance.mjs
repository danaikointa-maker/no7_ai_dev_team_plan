import { spawn } from "node:child_process";
import { access, cp, mkdir, rm } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const port = Number(process.env.TEST_PORT || 3100);
// Browsers treat localhost as a secure context, allowing the production Secure
// session cookie to be exercised without weakening cookie settings for tests.
const base = `http://localhost:${port}`;
const runtimeDir = path.join(root, ".test-runtime");

try {
  await access(path.join(root, ".next", "standalone", "server.js"));
} catch {
  throw new Error("Production build is missing. Run npm run build before the acceptance suite.");
}

// Next keeps static client assets next to the source build. The Docker image
// copies them into the standalone directory, so mirror that production layout
// before running the standalone server directly in this suite.
await rm(path.join(root, ".next", "standalone", ".next", "static"), { recursive: true, force: true });
await rm(path.join(root, ".next", "standalone", "public"), { recursive: true, force: true });
await cp(path.join(root, ".next", "static"), path.join(root, ".next", "standalone", ".next", "static"), { recursive: true });
await cp(path.join(root, "public"), path.join(root, ".next", "standalone", "public"), { recursive: true });

await rm(runtimeDir, { recursive: true, force: true });
await mkdir(path.join(runtimeDir, "uploads"), { recursive: true });

const env = {
  ...process.env,
  // Keep the standalone acceptance server in production mode. The integration
  // suite verifies that TEST_AGENT_CONNECTORS alone cannot reopen legacy paths;
  // their isolated fixture coverage runs under explicit NODE_ENV=test elsewhere.
  NODE_ENV: "production",
  PORT: String(port),
  HOSTNAME: "0.0.0.0",
  NEXT_TELEMETRY_DISABLED: "1",
  DATABASE_URL: `file:${path.join(runtimeDir, "kanbo.db")}`,
  UPLOAD_DIR: path.join(runtimeDir, "uploads"),
  SEED_DEMO: "true",
  DEMO_PASSWORD: "demo123456",
  AI_API_KEY: "",
  ALLOW_PRIVATE_AGENT_ENDPOINTS: "true",
  ALLOW_INSECURE_AGENT_ENDPOINTS: "true",
  TEST_AGENT_CONNECTORS: "true",
  TEST_OPENAI_KEY: "openai-test-key",
  TEST_ANTHROPIC_KEY: "anthropic-test-key",
  TEST_GEMINI_KEY: "gemini-test-key",
  AGENT_WORKER_TOKEN: "acceptance-agent-worker-token",
  AGENT_WORKER_POLL_MS: "50",
  AGENT_JOB_RETRY_BASE_SECONDS: "1",
  AGENT_APPROVAL_LEASE_SECONDS: "30",
  TEST_APPROVAL_LEASE_TEST: "true",
};

let serverLog = "";
let workerLog = "";
let worker;
const server = spawn(process.execPath, [".next/standalone/server.js"], {
  cwd: root,
  env,
  stdio: ["ignore", "pipe", "pipe"],
});
server.stdout.on("data", (chunk) => { serverLog += chunk.toString(); });
server.stderr.on("data", (chunk) => { serverLog += chunk.toString(); });

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

async function waitForServer() {
  for (let attempt = 0; attempt < 80; attempt++) {
    if (server.exitCode !== null) throw new Error(`Production server exited before it was ready.\n${serverLog}`);
    try {
      const response = await fetch(`${base}/api/health`);
      if (response.ok) return;
    } catch {
      // The server has not bound its port yet.
    }
    await sleep(250);
  }
  throw new Error(`Timed out waiting for ${base}/api/health.\n${serverLog}`);
}

function run(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { cwd: root, env: { ...env, BASE_URL: base }, stdio: "inherit" });
    child.on("error", reject);
    child.on("exit", (code, signal) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} ${args.join(" ")} failed (${signal || code})`));
    });
  });
}

try {
  await waitForServer();
  worker = spawn(process.execPath, ["scripts/agent-worker.mjs"], {
    cwd: root,
    env: { ...env, AGENT_WORKER_URL: `${base}/api/internal/agent-worker` },
    stdio: ["ignore", "pipe", "pipe"],
  });
  worker.stdout.on("data", (chunk) => { workerLog += chunk.toString(); });
  worker.stderr.on("data", (chunk) => { workerLog += chunk.toString(); });
  console.log(`Production acceptance server ready at ${base}`);
  await run(process.execPath, ["tests/integration.mjs"]);
  await run(process.execPath, ["tests/e2e.mjs"]);
  console.log("\nProduction acceptance suite passed.");
} finally {
  if (worker?.exitCode === null) {
    worker.kill("SIGTERM");
    await Promise.race([
      new Promise((resolve) => worker.once("exit", resolve)),
      sleep(5_000),
    ]);
  }
  if (worker?.exitCode === null) worker.kill("SIGKILL");
  if (server.exitCode === null) {
    server.kill("SIGTERM");
    await Promise.race([
      new Promise((resolve) => server.once("exit", resolve)),
      sleep(5_000),
    ]);
  }
  if (server.exitCode === null) server.kill("SIGKILL");
  await rm(runtimeDir, { recursive: true, force: true });
}
