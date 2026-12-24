#!/usr/bin/env bash
# Read-only local health check for one project-owned VM100 environment. It
# never uses an insecure curl TLS bypass: an untrusted Caddy certificate fails.

set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/server-common.sh
source "${SCRIPT_DIR}/lib/server-common.sh"

ENVIRONMENT=''
while [ "$#" -gt 0 ]; do
  case "$1" in
    --environment) shift; [ "$#" -gt 0 ] || fail '--environment requires a value'; ENVIRONMENT="$1" ;;
    --help)
      printf '%s\n' 'Usage: scripts/health-check.sh --environment staging|production'
      exit 0
      ;;
    *) fail "unknown option: $1" ;;
  esac
  shift
done
[ -n "$ENVIRONMENT" ] || fail '--environment is required'
case "$ENVIRONMENT" in staging|production) ;; *) fail '--environment must be staging or production' ;; esac
select_no7_environment "$ENVIRONMENT"
RUNTIME_CONFIG="$(runtime_config_path)"
API_ENVIRONMENT="$(api_environment_path)"
require_root
for command in python3 curl systemctl stat find; do require_command "$command"; done
require_root_controlled_directory "$NO7_ETC_ROOT"
require_root_owned_private_file "$RUNTIME_CONFIG"
require_root_owned_private_file "$API_ENVIRONMENT"
CURRENT_RELEASE="$(current_release_directory)"
require_immutable_release "$CURRENT_RELEASE"

DESCRIPTION="$(python3 "${NO7_ROOT}/current/scripts/runtime_config.py" --config "$RUNTIME_CONFIG" --environment "$ENVIRONMENT" describe)"
LOCAL_URL="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["gateway"]["local_url"])' <<<"$DESCRIPTION")"
ROOT_CA="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["gateway"]["caddy_root_ca_path"])' <<<"$DESCRIPTION")"
API_URL="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["api"]["url"])' <<<"$DESCRIPTION")"

[ -f "$ROOT_CA" ] && [ ! -L "$ROOT_CA" ] || fail "Caddy public root CA is missing: $ROOT_CA"
mapfile -t UNITS < <(project_units)
for unit in "${UNITS[@]}"; do
  systemctl is-active --quiet "$unit" || fail "systemd unit is not active: $unit"
done

curl --fail --silent --show-error --cacert "$ROOT_CA" "${LOCAL_URL}/" >/dev/null
curl --fail --silent --show-error --cacert "$ROOT_CA" "${LOCAL_URL}/office" >/dev/null
curl --fail --silent --show-error --cacert "$ROOT_CA" "${LOCAL_URL}/api/v1/status" >/dev/null
curl --fail --silent --show-error "$API_URL" >/dev/null

printf 'local gateway, Kanbo, Lamplark and No7 API health checks passed for %s.\n' "$ENVIRONMENT"
