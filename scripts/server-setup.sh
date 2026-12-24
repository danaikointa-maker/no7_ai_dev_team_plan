#!/usr/bin/env bash
# Prepare only one selected No7 VM100 environment's directories and systemd
# units. Default mode is a dry run; --apply is required for mutation.

set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/server-common.sh
source "${SCRIPT_DIR}/lib/server-common.sh"

APPLY=0
ENABLE=0
ENVIRONMENT=''
RELEASE_ID=''
while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --enable) ENABLE=1 ;;
    --environment) shift; [ "$#" -gt 0 ] || fail '--environment requires staging or production'; ENVIRONMENT="$1" ;;
    --release-id) shift; [ "$#" -gt 0 ] || fail '--release-id requires a value'; RELEASE_ID="$1" ;;
    --help)
      cat <<'USAGE'
Usage: scripts/server-setup.sh --environment staging|production --release-id ID [--apply] [--enable]

Use the reviewed, already-staged release ID as the source of the environment's
unit templates. Without --apply the command prints the No7-owned directories
and units it would create. It never selects a current release, installs
packages, changes firewall rules, touches PostgreSQL/Redis, or changes another
application's systemd service. --enable enables only the selected No7 target;
it never starts it or enables the tunnel unit.
USAGE
      exit 0
      ;;
    *) fail "unknown option: $1" ;;
  esac
  shift
done

[ -n "$ENVIRONMENT" ] || fail '--environment is required'
[ -n "$RELEASE_ID" ] || fail '--release-id is required; no unreviewed current checkout is used for unit templates'
select_no7_environment "$ENVIRONMENT"
if [ "$APPLY" = '1' ]; then require_root; fi
for command in install systemctl getent useradd groupadd id cut stat find chgrp chmod; do require_command "$command"; done

STAGED_RELEASE="$(release_directory "$RELEASE_ID")"
require_immutable_release "$STAGED_RELEASE"
unit_source="${STAGED_RELEASE}/infra/systemd"
[ -d "$unit_source" ] || fail "staged release has no systemd unit directory: $unit_source"

if getent passwd "$NO7_SERVICE_USER" >/dev/null; then
  existing_home="$(getent passwd "$NO7_SERVICE_USER" | cut -d: -f6)"
  existing_group="$(id -gn "$NO7_SERVICE_USER")"
  [ "$existing_home" = "$NO7_ROOT" ] || fail "existing service user has unexpected home: $NO7_SERVICE_USER"
  [ "$existing_group" = "$NO7_SERVICE_USER" ] || fail "existing service user has unexpected primary group: $NO7_SERVICE_USER"
else
  if ! getent group "$NO7_SERVICE_USER" >/dev/null; then
    run_apply groupadd --system "$NO7_SERVICE_USER"
  fi
  run_apply useradd --system --no-create-home --home-dir "$NO7_ROOT" --shell /usr/sbin/nologin --gid "$NO7_SERVICE_USER" "$NO7_SERVICE_USER"
fi

# A reviewed release may arrive root:root. Give only the selected service group
# read/traverse access; never grant group write access to immutable release code.
run_apply chgrp -R "$NO7_SERVICE_USER" "$STAGED_RELEASE"
run_apply chmod -R g=rX "$STAGED_RELEASE"
if [ "$APPLY" = '1' ]; then require_immutable_release "$STAGED_RELEASE"; fi

# Releases/current and generated gateway/tunnel inputs are root-controlled and
# only readable by the selected service account. Caddy alone may write its own
# certificate/config state below runtime/caddy; application processes never get
# a writable route or tunnel configuration directory.
run_apply install -d -o root -g "$NO7_SERVICE_USER" -m 0750 "$NO7_ROOT"
run_apply install -d -o root -g "$NO7_SERVICE_USER" -m 0750 "$NO7_RELEASES_ROOT"
run_apply install -d -o root -g "$NO7_SERVICE_USER" -m 0750 "$NO7_RUNTIME_ROOT"
run_apply install -d -o root -g "$NO7_SERVICE_USER" -m 0750 "${NO7_RUNTIME_ROOT}/gateway"
run_apply install -d -o "$NO7_SERVICE_USER" -g "$NO7_SERVICE_USER" -m 0750 "${NO7_RUNTIME_ROOT}/caddy"
run_apply install -d -o root -g "$NO7_SERVICE_USER" -m 0750 "${NO7_RUNTIME_ROOT}/cloudflared"
run_apply install -d -o root -g root -m 0750 "${NO7_ROOT}/config"
run_apply install -d -o root -g root -m 0755 /etc/no7-officer
run_apply install -d -o root -g root -m 0750 "$NO7_ETC_ROOT"
run_apply install -d -o root -g root -m 0750 "${NO7_ETC_ROOT}/approvals"

for unit in $(project_units); do
  [ -f "${unit_source}/${unit}" ] || fail "unit template missing from staged release: ${unit}"
  run_apply install -o root -g root -m 0644 "${unit_source}/${unit}" "/etc/systemd/system/${unit}"
done
# The tunnel unit is installed for an approved future use but is not part of
# the target and this script never enables or starts it.
TUNNEL_UNIT="$(tunnel_unit)"
[ -f "${unit_source}/${TUNNEL_UNIT}" ] || fail 'tunnel unit template is missing from staged release'
run_apply install -o root -g root -m 0644 "${unit_source}/${TUNNEL_UNIT}" "/etc/systemd/system/${TUNNEL_UNIT}"
TARGET_UNIT="$(target_unit)"
[ -f "${unit_source}/${TARGET_UNIT}" ] || fail 'target unit template is missing from staged release'
run_apply install -o root -g root -m 0644 "${unit_source}/${TARGET_UNIT}" "/etc/systemd/system/${TARGET_UNIT}"

run_apply systemctl daemon-reload
if [ "$ENABLE" = '1' ]; then
  run_apply systemctl enable "$TARGET_UNIT"
fi

printf 'No7 %s server setup %s from staged release %s. Units are not started by this script.\n' \
  "$ENVIRONMENT" "$( [ "$APPLY" = '1' ] && printf applied || printf previewed )" "$RELEASE_ID"
