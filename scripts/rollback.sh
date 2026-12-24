#!/usr/bin/env bash
# Repoint exactly one environment's project-owned current symlink to a reviewed
# prior release. It cannot select an arbitrary path and requires the same
# approval gate as a deploy. If health checking fails, it restores the release
# that was current when this invocation began.

set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/server-common.sh
source "${SCRIPT_DIR}/lib/server-common.sh"

APPLY=0
ENVIRONMENT=''
RELEASE_ID=''
APPROVAL_FILE=''
while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --environment) shift; [ "$#" -gt 0 ] || fail '--environment requires a value'; ENVIRONMENT="$1" ;;
    --release-id) shift; [ "$#" -gt 0 ] || fail '--release-id requires a value'; RELEASE_ID="$1" ;;
    --approval-file) shift; [ "$#" -gt 0 ] || fail '--approval-file requires a path'; APPROVAL_FILE="$1" ;;
    --help)
      printf '%s\n' 'Usage: scripts/rollback.sh --environment staging|production --release-id ID --approval-file PATH --apply'
      exit 0
      ;;
    *) fail "unknown option: $1" ;;
  esac
  shift
done

[ "$APPLY" = '1' ] || fail 'rollback is an operational state change; add --apply after review'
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

PREVIOUS="$(current_release_directory)"
require_immutable_release "$PREVIOUS"
RELEASE_DIRECTORY="$(release_directory "$RELEASE_ID")"
require_immutable_release "$RELEASE_DIRECTORY"
[ "$PREVIOUS" != "$RELEASE_DIRECTORY" ] || fail 'requested release is already current'
python3 "${RELEASE_DIRECTORY}/scripts/deployment_gate.py" --approval-file "$APPROVAL_FILE" --releases-root "$NO7_RELEASES_ROOT" --release-id "$RELEASE_ID" --environment "$ENVIRONMENT"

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
restore_on_failure() {
  local code="$?"
  set +e
  if [ "$code" -ne 0 ] && current_points_to_release "$RELEASE_DIRECTORY"; then
    printf 'rollback failed; restoring %s release %s\n' "$ENVIRONMENT" "$PREVIOUS" >&2
    if replace_current_release "$PREVIOUS" restore && \
      render_validated_gateway_config "${NO7_ROOT}/current/scripts/runtime_config.py" "$RUNTIME_CONFIG"; then
      restart_selected_units
    else
      printf 'rollback restoration could not be validated; stopping only selected No7 units\n' >&2
      stop_selected_units
    fi
  fi
  exit "$code"
}
trap restore_on_failure EXIT

replace_current_release "$RELEASE_DIRECTORY" rollback
render_validated_gateway_config "${NO7_ROOT}/current/scripts/runtime_config.py" "$RUNTIME_CONFIG"
restart_selected_units
"${NO7_ROOT}/current/scripts/health-check.sh" --environment "$ENVIRONMENT"

trap - EXIT
printf 'rolled back %s current release to %s. The other environment and every tunnel remain unchanged.\n' "$ENVIRONMENT" "$RELEASE_ID"
