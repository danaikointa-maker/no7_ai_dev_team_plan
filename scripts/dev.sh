#!/usr/bin/env sh
# One command for the local stack: the same Compose file the target VM uses, brought up in the
# foreground so Ctrl-C stops it. Every check below fails before Docker touches the machine.
set -eu

compose_file="infra/compose.yaml"

die() {
  echo "$1" >&2
  exit 1
}

[ -f "$compose_file" ] || die "Run this from the repository root: $compose_file not found."
[ -f .env ] || die 'Missing .env. Copy .env.example to .env and change the local-only password.'

command -v docker >/dev/null 2>&1 || die 'docker is not installed.'
docker compose version >/dev/null 2>&1 ||
  die 'The Compose v2 plugin is required: docker compose version must print v2.x.'

# The file holds the database password; a world-readable copy is a warning, not a refusal, because the
# operator may have a reason but should hear about it.
env_mode="$(stat -c %a .env 2>/dev/null || stat -f %Lp .env 2>/dev/null || echo 600)"
case "$env_mode" in
  600 | 400) ;;
  *) echo "warning: .env is mode $env_mode; chmod 600 .env" >&2 ;;
esac

detach=""
for argument in "$@"; do
  case "$argument" in
    --detach | -d) detach="--detach" ;;
    *) ;;
  esac
done

if [ -n "$detach" ]; then
  exec docker compose --env-file .env -f "$compose_file" up --build --detach
fi

exec docker compose --env-file .env -f "$compose_file" up --build "$@"
