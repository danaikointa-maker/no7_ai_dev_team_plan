#!/usr/bin/env bash
# Atomically select one already-staged No7 release for exactly one VM100
# environment after explicit, expiring approval evidence. It never fetches code,
# installs packages, or starts cloudflared. A failed transaction restores the
# prior release for that environment (or removes its first-release pointer).

set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/server-common.sh
source "${SCRIPT_DIR}/lib/server-common.sh"

APPLY=0
INITIAL_DEPLOYMENT=0
ENVIRONMENT=''
RELEASE_ID=''
APPROVAL_FILE=''
while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --initial-deployment) INITIAL_DEPLOYMENT=1 ;;
    --environment) shift; [ "$#" -gt 0 ] || fail '--environment requires staging or production'; ENVIRONMENT="$1" ;;
    --release-id) shift; [ "$#" -gt 0 ] || fail '--release-id requires a value'; RELEASE_ID="$1" ;;
    --approval-file) shift; [ "$#" -gt 0 ] || fail '--approval-file requires a path'; APPROVAL_FILE="$1" ;;
    --help)
      cat <<'USAGE'
Usage: scripts/deploy.sh --environment staging|production --release-id ID \
  --approval-file /etc/no7-officer/<environment>/approvals/approved.json --apply [--initial-deployment]

The release must already exist beneath the selected environment root:
  staging:    /opt/no7-officer-stage/releases/ID
  production: /opt/no7-officer/releases/ID

It must include a reviewed RELEASE_MANIFEST.json. --apply is mandatory. The
root-owned, mode-600 approval JSON must match the release commit and include
unexpired acceptance evidence. The first selection of an environment's current
symlink additionally requires --initial-deployment. A failed deploy restores
only that environment's previous project-owned release.
USAGE
      exit 0
      ;;
    *) fail "unknown option: $1" ;;
  esac
  shift
done

[ "$APPLY" = '1' ] || fail 'dry run is intentionally not a deploy. Add --apply after review.'
[ -n "$ENVIRONMENT" ] || fail '--environment is required'
case "$ENVIRONMENT" in staging|production) ;; *) fail '--environment must be staging or production' ;; esac
[ -n "$RELEASE_ID" ] || fail '--release-id is required'
[ -n "$APPROVAL_FILE" ] || fail '--approval-file is required'
select_no7_environment "$ENVIRONMENT"
RUNTIME_CONFIG="$(runtime_config_path)"
API_ENVIRONMENT="$(api_environment_path)"
require_root
for command in python3 systemctl ln mv readlink rm caddy stat find chown chmod; do require_command "$command"; done
APPROVAL_FILE="$(require_environment_approval_file "$APPROVAL_FILE")"
require_root_owned_private_file "$RUNTIME_CONFIG"
require_root_owned_private_file "$API_ENVIRONMENT"

RELEASE_DIRECTORY="$(release_directory "$RELEASE_ID")"
require_immutable_release "$RELEASE_DIRECTORY"
GATE_SCRIPT="${RELEASE_DIRECTORY}/scripts/deployment_gate.py"
[ -f "$GATE_SCRIPT" ] || fail "release lacks deployment gate: $GATE_SCRIPT"
python3 "$GATE_SCRIPT" --approval-file "$APPROVAL_FILE" --releases-root "$NO7_RELEASES_ROOT" --release-id "$RELEASE_ID" --environment "$ENVIRONMENT"

PREVIOUS=''
if [ -L "${NO7_ROOT}/current" ]; then
  [ "$INITIAL_DEPLOYMENT" = '0' ] || fail '--initial-deployment is only valid when no current release exists'
  PREVIOUS="$(current_release_directory)"
  require_immutable_release "$PREVIOUS"
  [ "$PREVIOUS" != "$RELEASE_DIRECTORY" ] || fail 'requested release is already current'
elif [ -e "${NO7_ROOT}/current" ]; then
  fail "${NO7_ROOT}/current exists but is not a symlink"
else
  [ "$INITIAL_DEPLOYMENT" = '1' ] || fail 'no current release exists; use --initial-deployment after separate review'
fi

restart_selected_units() {
  local units=()
  mapfile -t units < <(project_units)
  systemctl restart "${units[@]}"
}
stop_selected_units() {
  local units=()
  mapfile -t units < <(project_units)
  systemctl stop "${units[@]}"
}
rollback_on_failure() {
  local code="$?"
  set +e
  if [ "$code" -ne 0 ] && current_points_to_release "$RELEASE_DIRECTORY"; then
    if [ -n "$PREVIOUS" ]; then
      printf 'deploy failed; restoring prior %s release %s\n' "$ENVIRONMENT" "$PREVIOUS" >&2
      if replace_current_release "$PREVIOUS" rollback && \
        render_validated_gateway_config "${NO7_ROOT}/current/scripts/runtime_config.py" "$RUNTIME_CONFIG"; then
        restart_selected_units
      else
        printf 'automatic restoration could not be validated; stopping only selected No7 units instead of leaving a mixed release active\n' >&2
        stop_selected_units
      fi
    else
      printf 'initial deploy failed; removing the new selected current pointer and stopping only selected No7 units\n' >&2
      if current_points_to_release "$RELEASE_DIRECTORY"; then
        rm -f "${NO7_ROOT}/current"
      fi
      stop_selected_units
    fi
  fi
  exit "$code"
}
trap rollback_on_failure EXIT

replace_current_release "$RELEASE_DIRECTORY" next

CURRENT_GATE="${NO7_ROOT}/current/scripts/runtime_config.py"
render_validated_gateway_config "$CURRENT_GATE" "$RUNTIME_CONFIG"

restart_selected_units
"${NO7_ROOT}/current/scripts/health-check.sh" --environment "$ENVIRONMENT"

trap - EXIT
printf 'deployed release %s for %s. The other environment and every tunnel remain unchanged.\n' "$RELEASE_ID" "$ENVIRONMENT"
