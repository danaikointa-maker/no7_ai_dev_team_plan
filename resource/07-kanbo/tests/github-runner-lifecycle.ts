import assert from "node:assert/strict";
import { generateKeyPairSync, randomBytes } from "node:crypto";
import { mkdtemp, rm } from "node:fs/promises";
import os from "node:os";
import path from "node:path";

const future = () => new Date(Date.now() + 60 * 60_000).toISOString();

function runnerRequest() {
  return new Request("https://kanbo.test/api/internal/code-runner/claim", {
    headers: {
      authorization: "Bearer runner-lifecycle-secret-0123456789abcdef",
      "x-kanbo-runner-id": "runner-lifecycle",
      "x-kanbo-runner-hardening": "kanbo-codex-runner-v1",
    },
  });
}

function completionResult() {
  return {
    summary: "No code changes were needed",
    assistantSummary: "Reviewed the request in an isolated test runner.",
    branch: null,
    commitSha: null,
    pullRequest: null,
    changedFiles: 0,
    patchBytes: 0,
    tests: [],
    codexThreadId: "thread_lifecycle",
  };
}

async function main() {
  const directory = await mkdtemp(path.join(os.tmpdir(), "kanbo-github-runner-lifecycle-"));
  const originalFetch = globalThis.fetch;
  const originalEnv = { ...process.env };
  const { privateKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
  const pem = privateKey.export({ type: "pkcs8", format: "pem" }).toString();
  const encryptionKey = randomBytes(32).toString("base64");
  const mintedTokenRequests: unknown[] = [];

  Object.assign(process.env, {
    DATABASE_URL: `file:${path.join(directory, "kanbo.db")}`,
    SEED_DEMO: "false",
    NODE_ENV: "test",
    GITHUB_APP_ID: "987654",
    GITHUB_APP_SLUG: "kanbo-test",
    GITHUB_APP_PRIVATE_KEY: pem,
    GITHUB_APP_PRIVATE_KEY_BASE64: "",
    GITHUB_API_URL: "https://api.github.test",
    CODEX_RUNNER_TOKEN: "runner-lifecycle-secret-0123456789abcdef",
    CODEX_AUTONOMY_ENABLED: "true",
    CODEX_KILL_SWITCH: "false",
    CODEX_RUNNER_LEASE_SECONDS: "120",
    CODEX_WORKSPACE_TOKENS_PER_DAY: "10000",
    OPENAI_CHATGPT_CLIENT_ID: "chatgpt-lifecycle-client",
    OPENAI_CHATGPT_CLIENT_SECRET: "",
    OPENAI_CHATGPT_TOKEN_AUTH_METHOD: "none",
    OPENAI_CHATGPT_ISSUER: "https://auth.openai.com",
    OPENAI_CHATGPT_REDIRECT_URI: "https://kanbo.example.test/api/chatgpt/callback",
    OPENAI_CHATGPT_SCOPES: "openid profile offline_access resource.invoke chatgpt.tokens.use.direct",
    CHATGPT_OAUTH_TOKEN_ENCRYPTION_KEY: encryptionKey,
  });

  globalThis.fetch = async (input, init) => {
    const request = input instanceof Request ? input : new Request(input, init);
    const url = new URL(request.url);
    const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status, headers: { "content-type": "application/json" } });
    if (url.pathname === "/app/installations/123/access_tokens" || url.pathname === "/app/installations/124/access_tokens") {
      const body = JSON.parse(await request.text());
      mintedTokenRequests.push(body);
      assert.deepEqual(body.permissions, { contents: "write", pull_requests: "write", metadata: "read" });
      assert.equal(Array.isArray(body.repository_ids), true, "dispatch must scope the token to one repository");
      return json({ token: `ghs_lifecycle_${body.repository_ids[0]}`, expires_at: future() });
    }
    return json({ message: `unexpected ${request.method} ${url.pathname}` }, 404);
  };

  try {
    const { encryptServerSecret } = await import("../lib/secret-crypto");
    const { now, one, ready, run } = await import("../lib/db");
    const {
      cancelGitHubCodeJob,
      claimGitHubCodeJob,
      completeGitHubCodeJob,
      getGitHubCodeJob,
      heartbeatGitHubCodeJob,
      startGitHubCodeJob,
    } = await import("../lib/github");
    await ready();
    const timestamp = now();

    await run("INSERT INTO users (id,email,name,password_hash,created_at,updated_at) VALUES (?,?,?,?,?,?)", ["usr_runner", "runner@example.test", "Runner User", "not-used", timestamp, timestamp]);
    await run("INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", ["wsp_runner", "Runner Workspace", timestamp, timestamp]);
    await run("INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)", ["wsp_runner", "usr_runner", "owner", timestamp]);
    await run(
      `INSERT INTO chatgpt_connections (
         user_id,issuer,subject,email,display_name,client_id,granted_scopes,access_token_ciphertext,refresh_token_ciphertext,id_token_ciphertext,
         access_token_expires_at,refresh_lock_token,refresh_lock_expires_at,last_error,connected_at,updated_at
       ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`,
      [
        "usr_runner", "https://auth.openai.com", "chatgpt-subject-runner", "runner@example.test", "Runner User", "chatgpt-lifecycle-client",
        JSON.stringify(["openid", "profile", "offline_access", "resource.invoke", "chatgpt.tokens.use.direct"]),
        encryptServerSecret("chatgpt_access_token_lifecycle"), encryptServerSecret("chatgpt_refresh_token_lifecycle"), null, future(), null, null, null, timestamp, timestamp,
      ],
    );
    await run(
      `INSERT INTO github_app_installations (id,workspace_id,github_installation_id,account_login,account_type,repository_selection,permissions,status,installed_by,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,?,?,?)`,
      ["ghi_runner", "wsp_runner", "123", "acme", "Organization", "selected", "{}", "active", "usr_runner", timestamp, timestamp],
    );
    await run(
      `INSERT INTO github_repositories (id,workspace_id,installation_id,github_repository_id,owner_login,name,full_name,html_url,clone_url,default_branch,is_private,enabled,policy,selected_by,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,?,?,1,1,?,?,?,?)`,
      [
        "ghr_runner", "wsp_runner", "ghi_runner", "444", "acme", "private-repo", "acme/private-repo", "https://github.example/acme/private-repo",
        "https://github.example/acme/private-repo.git", "main",
        JSON.stringify({ testCommands: [], requireTests: false, maxRuntimeMinutes: 5, maxTokenBudget: 1000, maxPatchFiles: 10, maxPatchBytes: 10_000 }), "usr_runner", timestamp, timestamp,
      ],
    );

    // Claim + heartbeat use a one-time lease token and keep installation/OAuth
    // credentials out of durable storage and browser-visible DTOs.
    const first = await startGitHubCodeJob("wsp_runner", "usr_runner", { repositoryId: "ghr_runner", prompt: "Update one private file" });
    const firstClaim = await claimGitHubCodeJob(runnerRequest());
    assert.ok(firstClaim.job);
    assert.equal(firstClaim.job.id, first.id);
    assert.equal(firstClaim.job.github.installationToken, "ghs_lifecycle_444");
    assert.equal(firstClaim.job.chatgpt.accessToken, "chatgpt_access_token_lifecycle");
    assert.equal(firstClaim.job.policy.maxTokenBudget, 1000);
    const leaseToken = firstClaim.job.leaseToken;
    const running = await one<{ runner_lease_expires_at: string; status: string }>("SELECT runner_lease_expires_at,status FROM github_code_jobs WHERE id=?", [first.id]);
    assert.equal(running?.status, "running");
    assert.ok(running?.runner_lease_expires_at && Date.parse(running.runner_lease_expires_at) > Date.now());
    const heartbeated = await heartbeatGitHubCodeJob(first.id, { leaseToken, progress: 42, message: "isolated runner is working" });
    assert.equal(heartbeated.cancelRequested, false);

    // A cancellation requested during execution always wins over a runner's
    // optimistic completed payload and blocks durable PR/result recording.
    const cancellation = await cancelGitHubCodeJob("wsp_runner", first.id, "usr_runner", "owner");
    assert.equal(cancellation.status, "cancel_requested");
    const cancellingBeat = await heartbeatGitHubCodeJob(first.id, { leaseToken, progress: 90, message: "about to publish" });
    assert.equal(cancellingBeat.cancelRequested, true);
    await completeGitHubCodeJob(first.id, {
      leaseToken,
      status: "completed",
      result: completionResult(),
      usage: { inputTokens: 10, outputTokens: 20, totalTokens: 30 },
    });
    const cancelled = await getGitHubCodeJob("wsp_runner", first.id);
    assert.equal(cancelled.status, "cancelled");
    assert.equal(cancelled.result, null);

    // The service also enforces the repository token cap even if an untrusted
    // runner reports completed after exceeding it.
    const second = await startGitHubCodeJob("wsp_runner", "usr_runner", { repositoryId: "ghr_runner", prompt: "Make a second change" });
    const secondClaim = await claimGitHubCodeJob(runnerRequest());
    assert.ok(secondClaim.job);
    await completeGitHubCodeJob(second.id, {
      leaseToken: secondClaim.job.leaseToken,
      status: "completed",
      result: completionResult(),
      usage: { inputTokens: 900, outputTokens: 101, totalTokens: 1001 },
    });
    const budgetFailed = await getGitHubCodeJob("wsp_runner", second.id);
    assert.equal(budgetFailed.status, "failed");
    assert.match(budgetFailed.error || "", /exceeding repository policy/);
    assert.equal(budgetFailed.result, null);

    // A runner cannot turn an unverifiable usage report into a successful
    // durable publication result, even if it claims the work completed.
    const missingUsage = await startGitHubCodeJob("wsp_runner", "usr_runner", { repositoryId: "ghr_runner", prompt: "Reject an incomplete usage report" });
    const missingUsageClaim = await claimGitHubCodeJob(runnerRequest());
    assert.ok(missingUsageClaim.job);
    await completeGitHubCodeJob(missingUsage.id, {
      leaseToken: missingUsageClaim.job.leaseToken,
      status: "completed",
      result: completionResult(),
      usage: { inputTokens: 10, outputTokens: 20 },
    });
    const usageFailed = await getGitHubCodeJob("wsp_runner", missingUsage.id);
    assert.equal(usageFailed.status, "failed");
    assert.match(usageFailed.error || "", /complete enforceable token usage/);
    assert.equal(usageFailed.result, null);

    // A stale runner cannot heartbeat/complete after its lease expires, and
    // recovery never retries a potentially mutating code-change job.
    const third = await startGitHubCodeJob("wsp_runner", "usr_runner", { repositoryId: "ghr_runner", prompt: "Exercise lease expiry" });
    const thirdClaim = await claimGitHubCodeJob(runnerRequest());
    assert.ok(thirdClaim.job);
    await run("UPDATE github_code_jobs SET runner_lease_expires_at=? WHERE id=?", [new Date(Date.now() - 1_000).toISOString(), third.id]);
    await assert.rejects(() => heartbeatGitHubCodeJob(third.id, { leaseToken: thirdClaim.job.leaseToken, progress: 50, message: "late heartbeat" }), /lease/);
    const recovered = await claimGitHubCodeJob(runnerRequest());
    assert.equal(recovered.job, null);
    assert.ok(recovered.recovered >= 1);
    const leaseFailed = await getGitHubCodeJob("wsp_runner", third.id);
    assert.equal(leaseFailed.status, "failed");
    assert.equal(leaseFailed.attemptCount, 1);

    // A cancellation remains cancellation—not failure—if the runner disappears
    // before acknowledging it.
    const fourth = await startGitHubCodeJob("wsp_runner", "usr_runner", { repositoryId: "ghr_runner", prompt: "Cancel before lease recovery" });
    const fourthClaim = await claimGitHubCodeJob(runnerRequest());
    assert.ok(fourthClaim.job);
    await cancelGitHubCodeJob("wsp_runner", fourth.id, "usr_runner", "owner");
    await run("UPDATE github_code_jobs SET runner_lease_expires_at=? WHERE id=?", [new Date(Date.now() - 1_000).toISOString(), fourth.id]);
    await claimGitHubCodeJob(runnerRequest());
    const leaseCancelled = await getGitHubCodeJob("wsp_runner", fourth.id);
    assert.equal(leaseCancelled.status, "cancelled");

    // A persisted unsafe shell-like policy is rejected before the server mints
    // either the GitHub installation token or the user's ChatGPT access token.
    const preCredentialMintCount = mintedTokenRequests.length;
    const unsafePolicy = await startGitHubCodeJob("wsp_runner", "usr_runner", { repositoryId: "ghr_runner", prompt: "Reject an old shell-like test policy" });
    await run("UPDATE github_code_jobs SET policy_snapshot=? WHERE id=?", [JSON.stringify({ testCommands: ["npm test; curl https://attacker.invalid"], requireTests: true, maxRuntimeMinutes: 5, maxTokenBudget: 1000, maxPatchFiles: 10, maxPatchBytes: 10_000 }), unsafePolicy.id]);
    const unsafeClaim = await claimGitHubCodeJob(runnerRequest());
    assert.equal(unsafeClaim.job, null);
    const unsafeFailed = await getGitHubCodeJob("wsp_runner", unsafePolicy.id);
    assert.equal(unsafeFailed.status, "failed");
    assert.equal(mintedTokenRequests.length, preCredentialMintCount);

    // Daily workspace budget is reserved at enqueue time and is conservative:
    // cancellation does not make a reserved plan quota reusable that day.
    Object.assign(process.env, { CODEX_WORKSPACE_TOKENS_PER_DAY: "1000" });
    await run("INSERT INTO workspaces (id,name,created_at,updated_at) VALUES (?,?,?,?)", ["wsp_budget", "Budget Workspace", timestamp, timestamp]);
    await run("INSERT INTO workspace_members (workspace_id,user_id,role,created_at) VALUES (?,?,?,?)", ["wsp_budget", "usr_runner", "owner", timestamp]);
    await run(
      `INSERT INTO github_app_installations (id,workspace_id,github_installation_id,account_login,account_type,repository_selection,permissions,status,installed_by,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,?,?,?)`,
      ["ghi_budget", "wsp_budget", "124", "acme-budget", "Organization", "selected", "{}", "active", "usr_runner", timestamp, timestamp],
    );
    await run(
      `INSERT INTO github_repositories (id,workspace_id,installation_id,github_repository_id,owner_login,name,full_name,html_url,clone_url,default_branch,is_private,enabled,policy,selected_by,created_at,updated_at)
       VALUES (?,?,?,?,?,?,?,?,?,?,1,1,?,?,?,?)`,
      [
        "ghr_budget", "wsp_budget", "ghi_budget", "445", "acme", "budget-repo", "acme/budget-repo", "https://github.example/acme/budget-repo",
        "https://github.example/acme/budget-repo.git", "main",
        JSON.stringify({ testCommands: [], requireTests: false, maxRuntimeMinutes: 5, maxTokenBudget: 1000, maxPatchFiles: 10, maxPatchBytes: 10_000 }), "usr_runner", timestamp, timestamp,
      ],
    );
    const budgetJob = await startGitHubCodeJob("wsp_budget", "usr_runner", { repositoryId: "ghr_budget", prompt: "Use the only daily budget slot" });
    await cancelGitHubCodeJob("wsp_budget", budgetJob.id, "usr_runner", "owner");
    await assert.rejects(() => startGitHubCodeJob("wsp_budget", "usr_runner", { repositoryId: "ghr_budget", prompt: "This must exceed the daily reservation" }), /token budget/);

    assert.ok(mintedTokenRequests.length >= 4, "each claimed job mints a short-lived repository-scoped installation token");
    const databaseText = JSON.stringify(await one<{ value: string }>("SELECT json_group_array(result) AS value FROM github_code_jobs", []));
    assert.ok(!databaseText.includes("ghs_lifecycle_"), "GitHub installation tokens never persist in code-job records");
    assert.ok(!databaseText.includes("chatgpt_access_token_lifecycle"), "ChatGPT OAuth access tokens never persist in code-job records");
    console.log("✓ runner claim/heartbeat/cancel/lease recovery/budget lifecycle is fail-closed and token-scoped");
  } finally {
    globalThis.fetch = originalFetch;
    for (const key of Object.keys(process.env)) if (!(key in originalEnv)) delete process.env[key];
    Object.assign(process.env, originalEnv);
    await rm(directory, { recursive: true, force: true });
  }
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
