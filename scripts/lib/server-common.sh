#!/usr/bin/env bash
# Shared helpers for VM100 project-owned deployment scripts. Source this file;
# do not execute it directly. It deliberately avoids Docker, WSL and broad
# system cleanup operations.

set -euo pipefail

# A staging stack must never share a release symlink, runtime directory,
# EnvironmentFile, service account, or backup directory with production.
# These two roots are fixed rather than caller-configurable so a privileged
# deployment command cannot be repointed at another VM100 application.
NO7_ENVIRONMENT=''
NO7_ROOT=''
NO7_RELEASES_ROOT=''
NO7_RUNTIME_ROOT=''
NO7_ETC_ROOT=''
NO7_SERVICE_USER=''
NO7_UNIT_PREFIX=''

fail() {
  printf 'no7-server: %s\n' "$*" >&2
  exit 2
}

select_no7_environment() {
  case "$1" in
    staging)
      NO7_ENVIRONMENT='staging'
      NO7_ROOT='/opt/no7-officer-stage'
      NO7_SERVICE_USER='no7staging'
      NO7_UNIT_PREFIX='no7-officer-staging'
      NO7_ETC_ROOT='/etc/no7-officer/staging'
      ;;
    production)
      NO7_ENVIRONMENT='production'
      NO7_ROOT='/opt/no7-officer'
      NO7_SERVICE_USER='no7officer'
      NO7_UNIT_PREFIX='no7-officer'
      NO7_ETC_ROOT='/etc/no7-officer/production'
      ;;
    *) fail 'environment must be staging or production' ;;
  esac
  NO7_RELEASES_ROOT="${NO7_ROOT}/releases"
  NO7_RUNTIME_ROOT="${NO7_ROOT}/runtime"
}

require_selected_environment() {
  [ -n "$NO7_ENVIRONMENT" ] || fail 'select a supported No7 environment before performing a VM100 action'
}

runtime_config_path() {
  require_selected_environment
  printf '%s\n' "${NO7_ROOT}/config/runtime.local.json"
}

api_environment_path() {
  require_selected_environment
  printf '%s\n' "${NO7_ETC_ROOT}/api.env"
}

require_root_controlled_directory() {
  local directory="$1" owner writable
  [ -d "$directory" ] && [ ! -L "$directory" ] || fail "directory must be a real directory: $directory"
  owner="$(stat -c '%u' "$directory")"
  [ "$owner" = '0' ] || fail "directory must be owned by root: $directory"
  writable="$(find "$directory" -maxdepth 0 -perm /022 -print -quit)"
  [ -z "$writable" ] || fail "directory must not be group/other-writable: $directory"
}

require_environment_roots() {
  require_selected_environment
  require_root_controlled_directory "$NO7_ROOT"
  require_root_controlled_directory "$NO7_RELEASES_ROOT"
}

approval_directory() {
  require_selected_environment
  printf '%s\n' "${NO7_ETC_ROOT}/approvals"
}

require_environment_approval_file() {
  local input="$1" directory resolved_directory resolved_file name
  directory="$(approval_directory)"
  require_root_controlled_directory "$NO7_ETC_ROOT"
  require_root_controlled_directory "$directory"
  resolved_directory="$(readlink -f "$directory")"
  resolved_file="$(readlink -f "$input" 2>/dev/null || true)"
  case "$resolved_file" in
    "$resolved_directory"/*) ;;
    *) fail "approval evidence must stay below the selected environment directory: $directory" ;;
  esac
  name="${resolved_file#"$resolved_directory"/}"
  case "$name" in *.json) ;; *) fail 'approval evidence must be a .json file' ;; esac
  case "$name" in ''|*/*|*[!A-Za-z0-9._-]*|.*|*..*) fail 'approval evidence filename is unsafe' ;; esac
  require_root_owned_private_file "$resolved_file"
  printf '%s\n' "$resolved_file"
}

backup_directory() {
  require_selected_environment
  printf '%s\n' "/var/backups/no7-officer/${NO7_ENVIRONMENT}"
}

postgres_port() {
  require_selected_environment
  case "$NO7_ENVIRONMENT" in
    staging) printf '%s\n' '5433' ;;
    production) printf '%s\n' '5432' ;;
  esac
}

require_root() {
  [ "$(id -u)" -eq 0 ] || fail 'run this setup/deploy action as root via an approved sudo policy'
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || fail "required command is missing: $1"
}

safe_release_id() {
  case "$1" in
    '' | *[!A-Za-z0-9._-]* | .* | *..) fail 'release id must be a short safe identifier' ;;
  esac
}

release_directory() {
  require_environment_roots
  safe_release_id "$1"
  local root candidate resolved
  root="$(readlink -f "$NO7_RELEASES_ROOT")"
  candidate="${NO7_RELEASES_ROOT}/$1"
  [ -d "$candidate" ] && [ ! -L "$candidate" ] || fail "release directory is not a real directory: $candidate"
  resolved="$(readlink -f "$candidate")"
  case "$resolved" in
    "$root"/*) printf '%s\n' "$resolved" ;;
    *) fail 'release directory escapes the project-owned releases root' ;;
  esac
}

current_release_directory() {
  require_environment_roots
  local root resolved
  [ -L "${NO7_ROOT}/current" ] || fail "${NO7_ROOT}/current is not a project-owned symlink"
  root="$(readlink -f "$NO7_RELEASES_ROOT")"
  resolved="$(readlink -f "${NO7_ROOT}/current")"
  [ -d "$resolved" ] || fail 'current release target is missing'
  case "$resolved" in
    "$root"/*) printf '%s\n' "$resolved" ;;
    *) fail 'current release escapes the project-owned releases root' ;;
  esac
}

current_points_to_release() {
  local expected="$1" actual
  [ -L "${NO7_ROOT}/current" ] || return 1
  actual="$(readlink -f "${NO7_ROOT}/current" 2>/dev/null || true)"
  [ "$actual" = "$expected" ]
}

replace_current_release() {
  local release="$1" purpose="$2" root pending existing
  require_environment_roots
  [ -n "$release" ] && [ -d "$release" ] && [ ! -L "$release" ] || fail 'replacement release must be a real directory'
  case "$purpose" in next|rollback|restore) ;; *) fail 'replacement purpose is invalid' ;; esac
  root="$(readlink -f "$NO7_RELEASES_ROOT")"
  case "$release" in "$root"/*) ;; *) fail 'replacement release escapes the project-owned releases root' ;; esac
  pending="${NO7_ROOT}/current.${purpose}"
  if [ -e "$pending" ] || [ -L "$pending" ]; then
    [ -L "$pending" ] || fail "refusing to remove a non-symlink pending release pointer: $pending"
    existing="$(readlink -f "$pending" 2>/dev/null || true)"
    [ "$existing" = "$release" ] || fail "pending release pointer targets an unexpected path: $pending"
    rm -f "$pending"
  fi
  ln -s "$release" "$pending"
  if ! mv -Tf "$pending" "${NO7_ROOT}/current"; then
    rm -f "$pending"
    return 1
  fi
}

require_immutable_release() {
  local directory="$1" owner writable nonroot
  [ -d "$directory" ] && [ ! -L "$directory" ] || fail "release must be a real directory: $directory"
  owner="$(stat -c '%u' "$directory")"
  [ "$owner" = '0' ] || fail "release directory must be owned by root: $directory"
  nonroot="$(find "$directory" -xdev ! -uid 0 -print -quit)"
  [ -z "$nonroot" ] || fail "release contains a path not owned by root: $nonroot"
  writable="$(find "$directory" -xdev -perm /022 -print -quit)"
  [ -z "$writable" ] || fail "release contains a group/other-writable path: $writable"
}

require_gateway_configuration_directory() {
  local directory="${NO7_RUNTIME_ROOT}/gateway"
  require_root_controlled_directory "$NO7_RUNTIME_ROOT"
  require_root_controlled_directory "$directory"
}

render_validated_gateway_config() {
  local runtime_script="$1" runtime_config="$2" directory destination temporary
  require_gateway_configuration_directory
  directory="${NO7_RUNTIME_ROOT}/gateway"
  destination="${directory}/Caddyfile"
  temporary="${directory}/.Caddyfile.next.$$"
  rm -f "$temporary"
  umask 077
  if ! python3 "$runtime_script" --config "$runtime_config" --environment "$NO7_ENVIRONMENT" render-caddy --output "$temporary"; then
    rm -f "$temporary"
    return 1
  fi
  if ! caddy validate --config "$temporary" --adapter caddyfile; then
    rm -f "$temporary"
    return 1
  fi
  chown root:"$NO7_SERVICE_USER" "$temporary"
  chmod 0640 "$temporary"
  mv -Tf "$temporary" "$destination"
}

project_units() {
  require_selected_environment
  printf '%s\n' \
    "${NO7_UNIT_PREFIX}-api.service" \
    "${NO7_UNIT_PREFIX}-kanbo.service" \
    "${NO7_UNIT_PREFIX}-lamplark.service" \
    "${NO7_UNIT_PREFIX}-gateway.service"
}

tunnel_unit() {
  require_selected_environment
  printf '%s\n' "${NO7_UNIT_PREFIX}-tunnel.service"
}

target_unit() {
  require_selected_environment
  printf '%s\n' "${NO7_UNIT_PREFIX}.target"
}

run_apply() {
  if [ "${APPLY:-0}" = '1' ]; then
    "$@"
  else
    printf '+ %q' "$1"
    shift
    for item in "$@"; do printf ' %q' "$item"; done
    printf '\n'
  fi
}

require_private_file() {
  local path="$1" mode
  [ -f "$path" ] && [ ! -L "$path" ] || fail "required regular file is missing: $path"
  mode="$(stat -c '%a' "$path")"
  [ "$mode" = '600' ] || fail "file must be mode 600: $path"
}

require_root_owned_private_file() {
  local path="$1" owner
  require_private_file "$path"
  owner="$(stat -c '%u' "$path")"
  [ "$owner" = '0' ] || fail "file must be owned by root: $path"
}

load_database_environment() {
  # Parse a restricted KEY=VALUE file without `source`/eval. The value is
  # exported as one literal argument, so shell substitutions in a password are
  # never executed.
  local path="$1" line key value
  require_root_owned_private_file "$path"
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in
      ''|'#'*) continue ;;
      PGHOST=*|PGPORT=*|PGUSER=*|PGDATABASE=*|PGPASSWORD=*)
        key="${line%%=*}"
        value="${line#*=}"
        [ -n "$value" ] || fail "database environment has an empty value for $key"
        export "$key=$value"
        ;;
      *) fail 'database environment may contain only PGHOST, PGPORT, PGUSER, PGDATABASE, and PGPASSWORD assignments' ;;
    esac
  done < "$path"
}
