#!/bin/sh
# Launch Codex App Server inside a second filesystem/PID boundary. The runner
# passes the OAuth token only to this process; repository-controlled commands
# must not be able to inspect parent-process environment through /proc.
#
# Network is intentionally NOT unshared here: the app server needs the
# Compose-private CONNECT gateway for OpenAI traffic. Model-generated commands
# still receive Codex workspace-write with network disabled, while test commands
# use the stricter no-network wrapper separately.
set -eu

if [ "$#" -lt 4 ]; then
  echo "usage: kanbo-codex-app-sandbox <repository-dir> <codex-home> <command> [args...]" >&2
  exit 64
fi

repository=$1
codex_home=$2
shift 2
case "$repository" in
  /work/*) ;;
  *) echo "repository must be under /work" >&2; exit 64 ;;
esac
case "$codex_home" in
  /work/*) ;;
  *) echo "codex home must be under /work" >&2; exit 64 ;;
esac
[ -d "$repository" ] || { echo "repository directory is missing" >&2; exit 64; }
[ -d "$codex_home" ] || { echo "codex home is missing" >&2; exit 64; }
command -v bwrap >/dev/null 2>&1 || { echo "bubblewrap is required for Codex app-server isolation" >&2; exit 70; }

# Bind only the worktree and ephemeral Codex home back as writable paths. The
# fresh PID/proc view keeps it separate from the runner process, but is not a
# substitute for Codex's shell-environment and network policies: those remain
# independently configured and must be validated on the deployment runtime.
# All other rootfs paths remain read-only. Environment is inherited from
# codex-runner.mjs, which is already a minimal allowlist plus ACCESS_TOKEN and
# the private egress proxy for the app-server itself.
exec bwrap \
  --unshare-user --uid 1001 --gid 1001 \
  --unshare-pid --unshare-ipc --unshare-uts \
  --die-with-parent --new-session \
  --ro-bind / / \
  --bind "$repository" "$repository" \
  --bind "$codex_home" "$codex_home" \
  --tmpfs /tmp \
  --proc /proc \
  --dev /dev \
  --chdir "$repository" \
  --setenv HOME "$codex_home" \
  --setenv CODEX_HOME "$codex_home" \
  --setenv TMPDIR /tmp \
  --setenv PATH "${PATH:-/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin}" \
  -- "$@"
