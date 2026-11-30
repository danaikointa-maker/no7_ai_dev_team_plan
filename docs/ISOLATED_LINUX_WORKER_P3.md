# P3-04 — Isolated Linux worker: execution contract

Status: **design and contract tests only**. No worker runner, container, scheduler or VM100 service is installed by this document. A successful task completion remains a worker report and is not proof of code quality.

## Existing boundaries

- The durable project-scoped Office queue, worker identity, lease fencing, attempt limit, expiry, artifacts and optional human-review gate already exist. P3-04 must reuse them; it must not create another queue or approval service.
- `config/office-task-v1.schema.json` sets `additionalProperties: false`. Tasks declare capability names, paths, budgets and expiry; they do not carry shell commands, argv, environment variables, image names, repository URLs, branch/tag refs, network settings or secret mounts. Patch and allowlisted-test requests require a 40-character immutable `base_sha`; read-only tasks remain backward compatible. The worker must still verify that commit belongs to the trusted project repository and approved source history.
- The task schema allows `repo.read`, `patch.propose`, `test.run_allowlisted` and `media.render`. The first P3-04 implementation should support only `repo.read` and `patch.propose`; tests require a trusted runner profile. `media.render` remains a separate Creative Office phase.
- Office worker identities and data remain separate from Windows Trading Pro, MT5, broker credentials and trading databases. Office has no trading capability.

## Required worker shape

1. **Controller:** authenticates to the existing project-scoped API, claims one task, checks lease generation and project status, and maps requested capabilities to an administrator-owned profile. It never interprets task text as a command.
2. **Pinned source:** resolve the project repository from the trusted project registry and use the task's `base_sha` for patch/test tasks. Verify the commit belongs to that repository and an approved source history; a syntactically valid hash alone is not authorization. Read-only tasks may use the project registry's approved snapshot policy. Do not follow a moving branch during a task. Repository credentials, if needed for checkout, stay in the controller and are never mounted into the sandbox.
3. **Disposable worktree:** create one temporary worktree per task under a fixed worker-owned root. Resolve all paths canonically; reject symlinks or paths that escape the worktree. Do not mount the home directory, `.ssh`, `.env`, Docker/Podman socket, MT5 files, or trading data.
4. **OCI isolation:** run as a non-root UID in a pinned-by-digest image; read-only image root; only the disposable worktree is writable; network disabled; drop all capabilities; no-new-privileges; default seccomp plus host MAC policy; bounded memory, CPU, process count, wall time and temporary storage. Runtime choice (rootless Podman or Docker) remains subject to VM100 inventory and acceptance.
5. **Fixed test profiles:** `test.run_allowlisted` selects an operator-owned profile by stable ID. The task cannot provide a command or arguments. Profiles use argument arrays (no shell), pinned image digests, bounded output and no network. No profile means reject the task.
6. **Evidence and cleanup:** record task/project IDs, pinned base commit, profile ID, changed paths, exit status, start/end time, output byte count and SHA-256 digests. Redact secrets before persistence. Reuse the existing immutable artifact store and extend its authorization for the current project-scoped task worker; do not create a second artifact database. Remove the worktree/container even on timeout, cancellation, lease loss or upload failure. Never report completion before cleanup succeeds.

## Fail-closed behavior

- Unknown capability/profile, missing or untrusted pinned commit, expired task, lost lease, disabled project, unsafe path, symlink escape, unavailable isolation runtime, image tag without digest, or resource limit above the worker ceiling: reject or release the task without executing it.
- On lease loss or cancellation, terminate the entire process group/container; do not leave child processes running. Do not retry an ambiguous artifact upload or completion POST automatically.
- Container tests must not reach the network or host services. The host controller's repository fetch is a separate, audited operation and must use narrowly scoped read-only Git access.
- Do not send source code to an external model provider from the sandbox. Any future model call must be a separate egress/data-governance decision with an approved provider, permitted paths, redaction and retention terms; until then, tasks requiring that egress are not executable.
- A failed cleanup, unknown container state or inability to prove lease ownership trips the worker circuit breaker; no new task is claimed until an operator resolves it.
- A worker-generated patch/evidence bundle is a proposal. Independent review, CI, PR review, merge and deployment remain separate gates.

## Acceptance tests before implementation can be marked complete

### Contract and unit

- Reject payload-supplied `command`, `argv`, `env`, image, moving Git refs, network and secret mount fields; require a valid immutable `base_sha` for patch/test capabilities and reject commits outside the trusted project history.
- Reject unknown capabilities, unsafe paths, symlink escapes, unpinned refs, unpinned image tags and profiles not in the worker-owned allowlist.
- Enforce lower of task budget and worker hard ceiling for wall time, CPU, memory, PIDs, temporary space and output bytes.
- Verify stable artifact hashes and deterministic cleanup after success, failure, timeout, cancellation, lease loss and API timeout.

### Linux integration, before VM100 acceptance

- Execute a harmless fixture inside a disposable container and prove it cannot resolve external hosts, reach loopback services, read host/home/secret paths, access the container runtime socket, gain root/capabilities, or leave processes/files after cleanup.
- Run an allowlisted test profile and verify exit code, capped/redacted output, evidence hashes, idempotent worker report and dependency behavior.
- Interrupt worker/API/runtime at each lifecycle edge; prove stale workers cannot publish artifacts or complete a reclaimed lease.
- Repeat with concurrent tasks and resource exhaustion; verify bounded cleanup and circuit-breaker behavior.

### VM100 target acceptance

- Inventory the installed Linux kernel, OCI runtime, rootless support, seccomp/MAC policy, storage and resource limits before choosing runtime flags.
- Use a dedicated non-login worker identity, no sudo, short-lived scoped API identity, secret-manager injection and outbound HTTPS only. No SSH-based task dispatch, public command endpoint or Cloudflare route to the worker/runtime.
- Use a disposable test repository and harmless fixture first. Save commit/config/runtime version, test output, evidence hashes and rollback proof. Keep real source tasks disabled until the operator reviews this evidence.
- VM100, Cloudflare and actual source-code execution remain **NOT TESTED** until this target procedure is explicitly run and recorded.

## Current local evidence

The API schema rejects unknown task properties and trading capabilities. `apps/api/tests/test_contracts.py` and `apps/api/tests/test_office_tasks.py` pin behavior for execution, host-configuration and secret-mount fields at both schema and API boundaries; contract tests also require a valid immutable `base_sha` for patch/test capabilities. The API currently validates SHA syntax only; trusted repository membership remains a worker acceptance requirement. This is contract evidence only; it does not prove Linux isolation or worker execution.

## VM100 read-only inventory — 2026-11-30

SSH was available for a credential-free inventory as `danai`; no VM files, packages, users, services or runtime state were changed.

- **Host:** Ubuntu 22.04 on KVM, kernel `5.15.0-204-generic`; 2 vCPU, about 15 GiB RAM and about 75 GiB free on `/` at inspection time.
- **Rootless Podman:** 3.4.4 with `runc` 1.3.4, cgroup v2/systemd, user namespaces enabled, `slirp4netns`, `fuse-overlayfs`, CNI plugins and seccomp enabled. The `danai` rootless Podman socket is active; that user's image and container counts are both zero. Podman reports `apparmorEnabled=false`.
- **Host policy:** the AppArmor kernel module reports enabled, but profile status could not be read as `danai`; passwordless sudo is unavailable, so AppArmor enforcement and rootful Docker inventory remain **NOT TESTED**. The Docker service is active and its socket is `root:docker`; `danai` cannot access it directly.
- **Identity boundary:** `danai` belongs to `sudo` and `lxd`; do not run the worker under this account. `no7admin` exists with a login shell and `sudo` membership, so it is not a worker identity either. Proposed `no7-office-worker` account and its subordinate UID/GID ranges do not exist. Current subordinate-ID allocations are `danai:100000:65536` and `no7admin:165536:65536`.
- **Readiness:** VM100 is **NOT READY for worker execution**. An administrator must provision a dedicated non-login identity with no sudo/LXD/Docker access and subordinate ID ranges, then verify its rootless runtime and AppArmor/seccomp behavior. The actual no-network fixture/container acceptance must run under that identity before any real source task is enabled.
- **Scope:** no container was launched, no image was pulled, no service/token was provisioned, and no production or trading service was touched.

### Approved account-provisioning handoff

The user approved provisioning the dedicated staging identity. `scripts/provision_vm100_office_worker.sh` is pinned to `ai-server` and Ubuntu 22.04; `--check-only` validates the host/account/sub-ID conflict checks without root or changing state. Provision mode refuses conflicting mappings or privileged groups and only creates/locks the non-login worker identity and its home/sub-ID mappings. It does not install packages, change services, pull images, launch containers or enable lingering. The script was staged at `/tmp/no7-office-worker-provision.sh`; remote `bash -n` and `--check-only` passed, and SHA-256 matched the local source. The user ran provision mode in their SSH terminal. Read-only verification now confirms UID/GID 998, only the worker's primary group, `/usr/sbin/nologin`, home mode 0700, and exact subuid/subgid mappings `231072:65536`. The provisioning output reported password locked; shadow status cannot be read by `danai`. No package, service or container was changed.

`scripts/verify_vm100_office_worker.sh` checks the locked account, permissions, sub-ID mappings, AppArmor enforcing profile count and Podman/seccomp/AppArmor flags. It uses temporary storage roots for its rootful Podman info probe and cleans them up; it never pulls or starts an image. It requires sudo because AppArmor and account state need root-level inspection. The operator ran the staged verifier on 2026-11-30: account, rootless Podman and seccomp checks passed; rootful Podman, seccomp and AppArmor capability probes also passed. The host AppArmor module was enabled with 51 enforced profiles. Rootless Podman 3.4.4 still reports `apparmorEnabled=false`, so the VM host has AppArmor active but the current rootless Podman route has not demonstrated container AppArmor confinement and is **not accepted**. The rootful probe establishes runtime capability only, not effective in-container confinement. No image was pulled, and no container or service was started. Do not enable lingering to silence the non-fatal systemd-cgroup warning. Next: implement/review a narrowly brokered rootful OCI launcher that runs container processes as the unprivileged worker and applies a named AppArmor profile, or evaluate another runtime with equivalent isolation. Preserve fail-closed behavior until a no-network fixture confirms the effective confinement and cleanup.

The observed distinction is consistent with Podman's rootless AppArmor limitation: rootless `podman info` can report AppArmor disabled, and profiles may not be applied even when host AppArmor profiles are loaded. Podman's CLI documents explicit AppArmor profiles for containers, but this installation does not expose that capability in its rootless mode. See the [Podman rootless AppArmor report](https://github.com/containers/common/issues/2543) and the [Podman security option documentation](https://docs.podman.io/en/v3.4.3/markdown/podman-run.1.html#security-options).

### Rootful Podman broker candidate — design only

The operator-run verifier reports `RootfulPodman=PASS`, `RootfulSeccomp=PASS` and `RootfulAppArmor=PASS` using temporary storage paths. This is a runtime capability probe only. It did not create a container or prove that a process inside a container receives an enforced AppArmor profile. The rootless path remains rejected.

`scripts/office_rootful_podman_policy.py` is an offline policy builder, not a broker or service. It returns a fixed Podman argv only when given an administrator-owned digest-pinned profile, an explicit AppArmor name, a seccomp file under the dedicated policy root, a UUID task ID and a real non-symlink worktree below the fixed worktree root. It cannot run Podman, claim tasks or accept task-provided command/argv. Its unit tests verify the security flags and reject unsafe profile/path inputs; passing them is not evidence of VM100 enforcement.

If this candidate is implemented, use one root-owned, fixed-purpose controller as the only process allowed to invoke rootful Podman. Do not grant `sudo podman`, Docker/Podman socket access, or arbitrary root command execution to `no7-office-worker`. The controller must:

- Claim work only from the existing project-scoped Office API, validate project and lease fencing, and map a known capability to a root-owned profile. Task text, paths, profile IDs, image references and commands must never be interpolated into a shell command.
- Fetch only the trusted repository and immutable commit through a separately controlled, read-only credential. Keep API/Git credentials outside the container and inject them to the controller through a secret manager or systemd credential file.
- Use an administrator-pinned image digest and a fixed command/profile. Launch with a non-root process identity (`998:998` for the current worker), `--network=none`, read-only root filesystem, only the disposable worktree mounted, all capabilities dropped, `no-new-privileges`, a pinned seccomp profile, an explicit loaded AppArmor profile, and hard memory/CPU/PID/time/storage/output limits.
- Keep the rootful Podman socket, host home directories, system paths, MT5 data, broker credentials and Trading Pro databases unavailable to the container. Rootful controller logs must record the profile ID and immutable image digest without logging secrets or task source.
- Remove the worktree/container on every exit path and trip the circuit breaker on uncertain cleanup, lease loss or unknown runtime state.

Before enabling the controller, provision an approved image digest and worker API identity, then run a no-network canary and prove from inside the container: effective AppArmor profile name is the expected enforced profile; UID is not 0; seccomp is active; capabilities are empty; root filesystem is read-only; network, host files and runtime sockets are unreachable; resource ceilings apply; and the container/worktree are gone after success, timeout, cancellation and service restart. Rootful `podman info` alone is not acceptance evidence. Keep source tasks disabled until this evidence and an independent review are recorded. No rootful service, sudo rule, image, profile or container has been installed or started on VM100.
