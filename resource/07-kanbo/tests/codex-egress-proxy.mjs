import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import http from "node:http";
import net from "node:net";
import path from "node:path";

const projectRoot = path.resolve(new URL("..", import.meta.url).pathname);
const proxyScript = path.join(projectRoot, "scripts", "codex-egress-proxy.mjs");

async function unusedPort() {
  const server = net.createServer();
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("could not allocate a TCP port");
  const port = address.port;
  server.close();
  await once(server, "close");
  return port;
}

function withTimeout(promise, milliseconds, message) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(message)), milliseconds);
    promise.then((value) => { clearTimeout(timer); resolve(value); }, (error) => { clearTimeout(timer); reject(error); });
  });
}

function rawRequest(port, request) {
  return new Promise((resolve, reject) => {
    const socket = net.connect({ host: "127.0.0.1", port });
    let data = "";
    socket.setTimeout(5_000, () => socket.destroy(new Error("proxy response timed out")));
    socket.once("connect", () => socket.write(request));
    socket.on("data", (chunk) => { data += chunk.toString("utf8"); });
    socket.once("error", reject);
    socket.once("close", () => resolve(data));
  });
}

async function main() {
  const port = await unusedPort();
  const child = spawn(process.execPath, [proxyScript], {
    cwd: projectRoot,
    env: {
      ...process.env,
      CODEX_EGRESS_PROXY_HOST: "127.0.0.1",
      CODEX_EGRESS_PROXY_PORT: String(port),
      CODEX_RUNNER_EGRESS_ALLOWED_HOSTS: "api.openai.com,api.github.com,github.com",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stdout = "";
  let stderr = "";
  child.stdout.on("data", (chunk) => { stdout += chunk.toString(); });
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });

  try {
    await withTimeout(once(child.stdout, "data"), 5_000, "egress proxy did not start");
    const health = await fetch(`http://127.0.0.1:${port}/health`);
    assert.equal(health.status, 200);
    assert.deepEqual(await health.json(), { ok: true, allowedHostCount: 3 });
    const methodRejected = await fetch(`http://127.0.0.1:${port}/not-a-proxy-route`);
    assert.equal(methodRejected.status, 405);
    const deniedHost = await rawRequest(port, "CONNECT metadata.google.internal:443 HTTP/1.1\r\nHost: metadata.google.internal:443\r\n\r\n");
    assert.match(deniedHost, /^HTTP\/1\.1 403 Forbidden/m);
    const deniedPort = await rawRequest(port, "CONNECT api.github.com:8443 HTTP/1.1\r\nHost: api.github.com:8443\r\n\r\n");
    assert.match(deniedPort, /^HTTP\/1\.1 403 Forbidden/m);
    const deniedIp = await rawRequest(port, "CONNECT 127.0.0.1:443 HTTP/1.1\r\nHost: 127.0.0.1:443\r\n\r\n");
    assert.match(deniedIp, /^HTTP\/1\.1 403 Forbidden/m);
  } finally {
    if (child.exitCode === null) child.kill("SIGTERM");
    await withTimeout(once(child, "exit"), 3_000, "egress proxy did not stop").catch(() => undefined);
  }
  assert.equal(stderr, "");
  assert.match(stdout, /3 exact host\(s\) allowed/);
  console.log("✓ CONNECT-only runner egress proxy rejects non-allowlisted hosts, ports, and IPs");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
