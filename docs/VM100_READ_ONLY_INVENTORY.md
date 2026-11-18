# VM100 read-only inventory

This checklist gathers the P0 evidence for the AI Trading Pro integration. It is
read-only and does not install packages, restart services, reveal environment
variables, or change firewall/network configuration. Run it only against the intended
VM100 after confirming the host is `192.168.1.10` and the SSH user is `danai`.

## Unlock the existing SSH identity

From Windows PowerShell, enter the **private-key passphrase** at the prompt. This is
the passphrase used when the key was created; it is not the Linux `danai` account
password. Never paste either value into chat or a command line:

```powershell
ssh-add -t 1h "$env:USERPROFILE\.ssh\id_ed25519_vm100"
ssh-add -l
```

The agent should list the key fingerprint. The last SSH attempt reached VM100 and the
server recognized the offered public key, but the client could not complete the
signature while no identity was loaded. If `ssh-add` reports that the agent refused
the identity, stop and resolve the local Windows OpenSSH agent/key issue. Do not fall
back to guessing passwords or generate/replace keys during this audit.

## Collect host and runtime evidence

Run this from PowerShell. It prints host/service/port/resource metadata only; it does
not request process command lines or container environment values:

```powershell
ssh -o BatchMode=yes -o ConnectTimeout=5 danai@192.168.1.10 'hostnamectl --static; uname -sr; printf "\n-- running services --\n"; systemctl list-units --type=service --state=running --no-pager --plain; printf "\n-- listening TCP ports --\n"; ss -lnt; printf "\n-- memory --\n"; free -h; printf "\n-- filesystems --\n"; df -h -x tmpfs -x devtmpfs; printf "\n-- containers --\n"; docker ps --format "table {{.Names}}\t{{.Image}}\t{{.Status}}" 2>&1; printf "\n-- repository metadata paths --\n"; find /home/danai -maxdepth 4 -type d -name .git -print 2>/dev/null'
```

If Docker is unavailable or the user lacks permission, record that exact result; do
not use `sudo` for this inventory. For each repository path returned, a separate
read-only follow-up may use `git -C <path> status --short --branch`,
`git -C <path> rev-parse HEAD`, and
`git -C <path> worktree list --porcelain`. Do not print `.env`, credentials, process
environments, full process command lines, or `docker inspect`.

## Record the result

Record the UTC collection time, hostname, OS/kernel, running service names, listening
ports, memory/filesystem headroom, container names/images/status, and repository
revision/worktree metadata. Redact any credential-like values if an unexpected command
prints them. A port/service inventory is evidence only; it does not prove health,
authorization or MT5 connectivity. MT5/Demo acceptance is a separate gate in
[`TRADING_INTEGRATION_PHASE_TRACKER.md`](TRADING_INTEGRATION_PHASE_TRACKER.md).

Do not restart, install, enable, disable or configure a service during this P0 audit.

## Latest observed snapshot

Collected read-only on **2026-11-18 06:02 UTC** from `danai@192.168.1.10`:

- Host `ai-server`; kernel `Linux 5.15.0-202-generic`.
- `systemd` reports Docker, Redis and SSH services running. Listening TCP ports include
  `0.0.0.0:22`, `127.0.0.1:8000`, `127.0.0.1:6379`, `127.0.0.1:6380`, and an
  unidentified `127.0.0.1:36613`. API and Redis are bound to loopback; they are not
  directly reachable from another LAN host.
- Host health: 15 GiB RAM, about 13 GiB available; root filesystem 98 GiB total with
  about 80 GiB available; 4 GiB swap unused.
- The API health endpoint returned HTTP 200, `env=development`, `feed_mode=simulate`,
  `model=baseline`, DB/feed `ok`, runtime `running`. The broker health payload reported
  demo labels `connext-demo` and `broker-b-demo` connected, while `connext-live`,
  `generic-mt5` and `mt5-bridge-demo` were disconnected. These are API-reported health
  fields, not independent proof of a live/demo terminal connection.
- API PID metadata showed a `python` process owned by `danai` under a `tmux` server;
  there is no corresponding system-level or user-level application service listed.
  Do not assume it will restart after reboot.
- Repository `/home/danai/no7-ai-trading-pro-dev` is clean on `main` at
  `0e30a5724659e54a6b8a8aecae1451ed79c22585`, with one worktree.
- Docker service is active, but `docker ps` returned permission denied for `danai`;
  the account is not in the `docker` group. No elevated command was used, so container
  inventory remains incomplete.

No service, container, account, port binding or repository state was changed during
this snapshot. Before any authenticated integration, resolve the intended secure
path to the loopback-only API, identify the listener on port 36613, and obtain the
remaining P2 service identity/workspace gates.

## Temporary local health-check tunnel

The API is bound to VM100 loopback, so a developer PC cannot call it directly over
the LAN. For a temporary, operator-started local check, run this in a PowerShell
window and leave it open:

```powershell
ssh -N -L 127.0.0.1:18080:127.0.0.1:8000 -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 danai@192.168.1.10
```

In a second PowerShell window, the current public health route can be checked with:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18080/api/system/health" -TimeoutSec 5 |
  Select-Object status, version, env, feed_mode
```

Stop the tunnel with `Ctrl+C` in the first window. The tunnel is a temporary TCP
forward over SSH, not the P2 machine identity. Do not enable the No7 adapter, store a
human JWT in it, or use this development/simulated API as proof of a live market feed.

**Observed through the operator-started tunnel:** `GET /api/system/health` returned
HTTP 200 with `env=development` and `feed_mode=simulate`. An unauthenticated
`GET /api/market/symbols` returned HTTP 401. This confirms the local forward and the
current route's authentication requirement only; it does not validate machine
identity, workspace isolation, actual market data, or MT5.
