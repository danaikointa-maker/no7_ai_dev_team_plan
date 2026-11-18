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
