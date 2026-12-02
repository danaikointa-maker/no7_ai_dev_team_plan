import { access, cp, rm } from "node:fs/promises";
import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const standalone = path.join(root, ".next", "standalone");
const server = path.join(standalone, "server.js");

try {
  await access(server);
} catch {
  throw new Error("Production build is missing. Run npm run build before npm run start.");
}

// Mirrors the explicit copies in Dockerfile so `npm run start` is also a true
// standalone production run when used outside the container image.
await rm(path.join(standalone, ".next", "static"), { recursive: true, force: true });
await rm(path.join(standalone, "public"), { recursive: true, force: true });
await cp(path.join(root, ".next", "static"), path.join(standalone, ".next", "static"), { recursive: true });
await cp(path.join(root, "public"), path.join(standalone, "public"), { recursive: true });

const child = spawn(process.execPath, [server], { cwd: root, env: process.env, stdio: "inherit" });
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => child.kill(signal));
child.on("exit", (code, signal) => {
  if (signal) process.kill(process.pid, signal);
  else process.exitCode = code ?? 1;
});
