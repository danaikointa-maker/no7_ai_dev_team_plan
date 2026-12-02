#!/usr/bin/env node

/*
 * Narrow CONNECT-only egress gateway for the isolated Codex runner.
 *
 * The runner is attached only to the internal Compose network. This process is
 * the sole service that has both that network and an external network. It
 * accepts HTTPS CONNECT tunnels only to an administrator supplied exact-host
 * allowlist, on port 443. It deliberately does not expose generic HTTP proxy
 * forwarding, DNS lookups, private-network destinations, credentials, or an
 * admin API.
 */

import http from "node:http";
import net from "node:net";

const listenHost = process.env.CODEX_EGRESS_PROXY_HOST || "0.0.0.0";
const listenPort = boundedInteger(process.env.CODEX_EGRESS_PROXY_PORT, 3128, 1, 65_535);
const connectionTimeoutMs = boundedInteger(process.env.CODEX_EGRESS_PROXY_TIMEOUT_MS, 30_000, 1_000, 120_000);
const maxConnections = boundedInteger(process.env.CODEX_EGRESS_PROXY_MAX_CONNECTIONS, 64, 1, 512);
const allowedHosts = parseAllowedHosts(process.env.CODEX_RUNNER_EGRESS_ALLOWED_HOSTS || "api.openai.com,api.github.com,github.com");

if (!allowedHosts.size) {
  console.error("CODEX_RUNNER_EGRESS_ALLOWED_HOSTS must contain at least one exact DNS host name.");
  process.exit(1);
}

function boundedInteger(value, fallback, minimum, maximum) {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? Math.max(minimum, Math.min(maximum, Math.floor(parsed))) : fallback;
}

function normalizeHost(value) {
  const host = String(value || "").trim().toLowerCase();
  if (!host || host.length > 253 || net.isIP(host)) return null;
  if (!/^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(host)) return null;
  return host;
}

function parseAllowedHosts(value) {
  const hosts = new Set();
  for (const entry of String(value).split(",")) {
    const host = normalizeHost(entry);
    if (!host) {
      if (entry.trim()) throw new Error(`Invalid egress allowlist host: ${entry.trim()}`);
      continue;
    }
    hosts.add(host);
  }
  return hosts;
}

function parseConnectAuthority(value) {
  // This proxy intentionally rejects IPv4/IPv6 literals, userinfo, paths,
  // query strings, alternate ports, and wildcard host patterns.
  const match = /^([A-Za-z0-9.-]+):(\d{1,5})$/.exec(String(value || ""));
  if (!match) return null;
  const host = normalizeHost(match[1]);
  const port = Number(match[2]);
  if (!host || port !== 443 || !allowedHosts.has(host)) return null;
  return { host, port };
}

function closeSocket(socket) {
  if (!socket.destroyed) socket.destroy();
}

function rejectConnect(socket, status, message) {
  if (!socket.destroyed) socket.write(`HTTP/1.1 ${status} ${message}\r\nConnection: close\r\n\r\n`);
  closeSocket(socket);
}

const server = http.createServer((request, response) => {
  // A non-proxy health endpoint lets a deployment verify that the service has
  // started without creating a forwarding path.
  if (request.method === "GET" && request.url === "/health") {
    response.writeHead(200, { "content-type": "application/json", "cache-control": "no-store" });
    response.end(JSON.stringify({ ok: true, allowedHostCount: allowedHosts.size }));
    return;
  }
  response.writeHead(405, { "content-type": "text/plain", connection: "close" });
  response.end("CONNECT only\n");
});

server.maxConnections = maxConnections;
server.headersTimeout = 10_000;
server.requestTimeout = 15_000;
server.keepAliveTimeout = 5_000;

server.on("connect", (request, clientSocket, head) => {
  const target = parseConnectAuthority(request.url);
  if (!target) {
    rejectConnect(clientSocket, 403, "Forbidden");
    return;
  }

  let connected = false;
  const upstream = net.connect({ host: target.host, port: target.port });
  const timeout = setTimeout(() => {
    if (!connected) rejectConnect(clientSocket, 504, "Gateway Timeout");
    closeSocket(upstream);
  }, connectionTimeoutMs);

  const cleanup = () => clearTimeout(timeout);
  upstream.once("connect", () => {
    connected = true;
    cleanup();
    upstream.setTimeout(connectionTimeoutMs, () => closeSocket(upstream));
    clientSocket.setTimeout(connectionTimeoutMs, () => closeSocket(clientSocket));
    if (clientSocket.destroyed) {
      closeSocket(upstream);
      return;
    }
    clientSocket.write("HTTP/1.1 200 Connection Established\r\nConnection: keep-alive\r\n\r\n");
    if (head?.length) upstream.write(head);
    clientSocket.pipe(upstream);
    upstream.pipe(clientSocket);
  });
  upstream.once("error", () => {
    cleanup();
    if (!connected) rejectConnect(clientSocket, 502, "Bad Gateway");
    else closeSocket(clientSocket);
  });
  clientSocket.once("error", () => closeSocket(upstream));
  clientSocket.once("close", () => closeSocket(upstream));
  upstream.once("close", () => {
    cleanup();
    closeSocket(clientSocket);
  });
});

server.on("clientError", (_error, socket) => rejectConnect(socket, 400, "Bad Request"));
server.on("error", (error) => {
  console.error("Codex egress proxy fatal error:", error instanceof Error ? error.message : "unknown error");
  process.exitCode = 1;
});

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => server.close(() => process.exit(0)));
}

server.listen(listenPort, listenHost, () => {
  console.log(`Kanbo Codex egress proxy listening on ${listenHost}:${listenPort}; ${allowedHosts.size} exact host(s) allowed.`);
});
