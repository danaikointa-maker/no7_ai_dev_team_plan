#!/bin/sh
# Run an explicitly allowlisted repository test command without network access
# and without host/deployment credentials. This wrapper fails closed if the
# kernel/container runtime does not permit bubblewrap's unprivileged namespace.
set -eu

if [ "$#" -lt 3 ]; then
  echo "usage: kanbo-test-sandbox <repository-dir> <command> [args...]" >&2
  exit 64
fi

repository=$1
shift
case "$repository" in
  /work/*) ;;
  *) echo "repository must be under /work" >&2; exit 64 ;;
esac
[ -d "$repository" ] || { echo "repository directory is missing" >&2; exit 64; }
command -v bwrap >/dev/null 2>&1 || { echo "bubblewrap is required for Kanbo test isolation" >&2; exit 70; }

# The base image/root filesystem is read-only in Compose. Bind the working tree
# back as the only writable project root, mount a fresh /tmp, and create an
# isolated network namespace. No OAuth, GitHub, runner, or app env variables
# are passed by codex-runner.mjs.
exec bwrap \
  --unshare-user --uid 1001 --gid 1001 \
  --unshare-pid --unshare-ipc --unshare-uts --unshare-net \
  --die-with-parent --new-session \
  --ro-bind / / \
  --bind "$repository" "$repository" \
  --tmpfs /tmp \
  --proc /proc \
  --dev /dev \
  --chdir "$repository" \
  --setenv HOME /tmp/home \
  --setenv TMPDIR /tmp \
  --setenv PATH "${PATH:-/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin}" \
  -- "$@"
