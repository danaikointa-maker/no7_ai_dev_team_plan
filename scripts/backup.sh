#!/usr/bin/env bash
# Create a verified PostgreSQL custom-format backup for exactly one VM100
# environment using its root-owned local database EnvironmentFile. No password
# is accepted on the command line or printed.

set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/server-common.sh
source "${SCRIPT_DIR}/lib/server-common.sh"

APPLY=0
ENVIRONMENT=''
while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --environment) shift; [ "$#" -gt 0 ] || fail '--environment requires staging or production'; ENVIRONMENT="$1" ;;
    --help)
      printf '%s\n' 'Usage: scripts/backup.sh --environment staging|production --apply'
      exit 0
      ;;
    *) fail "unknown option: $1" ;;
  esac
  shift
done

[ "$APPLY" = '1' ] || fail 'backup writes sensitive data; add --apply after selecting the environment and retention policy'
[ -n "$ENVIRONMENT" ] || fail '--environment is required'
case "$ENVIRONMENT" in staging|production) ;; *) fail '--environment must be staging or production' ;; esac
select_no7_environment "$ENVIRONMENT"
OUTPUT_DIRECTORY="$(backup_directory)"
DATABASE_ENVIRONMENT_FILE="${NO7_ETC_ROOT}/database.env"
require_root
for command in pg_dump pg_restore install stat date mv find; do require_command "$command"; done
require_root_controlled_directory "$NO7_ETC_ROOT"
load_database_environment "$DATABASE_ENVIRONMENT_FILE"
: "${PGHOST:?database env file must set PGHOST}"
: "${PGPORT:?database env file must set PGPORT}"
: "${PGUSER:?database env file must set PGUSER}"
: "${PGDATABASE:?database env file must set PGDATABASE}"
: "${PGPASSWORD:?database env file must set PGPASSWORD through a protected local file}"
case "$PGHOST" in 127.0.0.1|::1|localhost) ;; *) fail 'database backup host must be loopback for the selected environment' ;; esac
[ "$PGPORT" = "$(postgres_port)" ] || fail "database backup port must be $(postgres_port) for $ENVIRONMENT"

install -d -o root -g root -m 0700 "$OUTPUT_DIRECTORY"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
final_path="${OUTPUT_DIRECTORY}/no7-${ENVIRONMENT}-${stamp}.dump"
temporary_path="${final_path}.tmp"
(umask 077; pg_dump --format=custom --file "$temporary_path")
pg_restore --list "$temporary_path" >/dev/null
chmod 0600 "$temporary_path"
mv -n "$temporary_path" "$final_path" || fail "refusing to overwrite backup: $final_path"
printf 'verified %s backup created: %s\n' "$ENVIRONMENT" "$final_path"
