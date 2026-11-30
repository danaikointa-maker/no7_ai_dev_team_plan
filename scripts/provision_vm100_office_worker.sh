#!/usr/bin/env bash
set -euo pipefail

# Minimal, fail-closed identity setup for the approved VM100 staging worker.
# This does not install packages, enable services, pull images, or run a container.

readonly EXPECTED_HOST="ai-server"
readonly EXPECTED_OS="ubuntu"
readonly EXPECTED_OS_VERSION="22.04"
readonly WORKER_USER="no7-office-worker"
readonly WORKER_HOME="/var/lib/no7-office-worker"
readonly SUBID_START=231072
readonly SUBID_COUNT=65536
readonly SUBID_END=$((SUBID_START + SUBID_COUNT - 1))
readonly SUBID_RANGE="${SUBID_START}-${SUBID_END}"
readonly MODE="${1:-provision}"

fail() {
  printf 'Refusing VM100 worker provisioning: %s\n' "$1" >&2
  exit 1
}

[[ "$#" -le 1 ]] || fail "usage: $0 [--check-only]"
[[ "${MODE}" == "provision" || "${MODE}" == "--check-only" ]] \
  || fail "usage: $0 [--check-only]"
if [[ "${MODE}" == "provision" ]]; then
  [[ "${EUID}" -eq 0 ]] || fail "run with sudo on the VM100 host"
fi
[[ "$(hostname -s)" == "${EXPECTED_HOST}" ]] || fail "unexpected hostname"

# shellcheck disable=SC1091
. /etc/os-release
[[ "${ID:-}" == "${EXPECTED_OS}" && "${VERSION_ID:-}" == "${EXPECTED_OS_VERSION}" ]] \
  || fail "expected Ubuntu 22.04"

[[ -x /usr/sbin/nologin ]] || fail "/usr/sbin/nologin is missing"
command -v useradd >/dev/null || fail "useradd is missing"
command -v usermod >/dev/null || fail "usermod is missing"
command -v podman >/dev/null || fail "Podman is missing; install it through a separate reviewed step"

range_available() {
  local file="$1"
  awk -F: -v wanted_user="${WORKER_USER}" -v start="${SUBID_START}" \
    -v count="${SUBID_COUNT}" '
      NF >= 3 && $2 ~ /^[0-9]+$/ && $3 ~ /^[0-9]+$/ {
        first = $2
        last = first + $3 - 1
        wanted_last = start + count - 1
        if ($1 != wanted_user && start <= last && wanted_last >= first) {
          conflict = 1
        }
      }
      END { exit conflict ? 1 : 0 }
    ' "${file}"
}

exact_mapping_exists() {
  local file="$1"
  awk -F: -v wanted_user="${WORKER_USER}" -v start="${SUBID_START}" \
    -v count="${SUBID_COUNT}" \
    '$1 == wanted_user && $2 == start && $3 == count { found = 1 }
     END { exit found ? 0 : 1 }' "${file}"
}

worker_account_exists=0
if getent passwd "${WORKER_USER}" >/dev/null; then
  worker_account_exists=1
  IFS=: read -r _ _ _ _ _ existing_home existing_shell < <(getent passwd "${WORKER_USER}")
  [[ "${existing_home}" == "${WORKER_HOME}" && "${existing_shell}" == "/usr/sbin/nologin" ]] \
    || fail "existing worker account has unexpected home or shell"
  if id -nG "${WORKER_USER}" | tr ' ' '\n' | grep -Eq '^(sudo|lxd|docker)$'; then
    fail "existing worker account has a privileged group"
  fi
else
  getent group "${WORKER_USER}" >/dev/null && fail "worker group exists without its account"
  [[ ! -e "${WORKER_HOME}" ]] || fail "worker home exists without the worker account"
fi

for mapping_file in /etc/subuid /etc/subgid; do
  [[ -f "${mapping_file}" ]] || fail "${mapping_file} is missing"
  if ! exact_mapping_exists "${mapping_file}"; then
    if grep -q "^${WORKER_USER}:" "${mapping_file}"; then
      fail "worker has an unexpected subordinate ID mapping in ${mapping_file}"
    fi
    range_available "${mapping_file}" || fail "approved subordinate ID range conflicts in ${mapping_file}"
  fi
done

if [[ "${MODE}" == "--check-only" ]]; then
  printf 'Preflight passed for %s on %s. No changes made.\n' "${WORKER_USER}" "${EXPECTED_HOST}"
  printf 'Provisioning will use subordinate UID/GID range %s.\n' "${SUBID_RANGE}"
  exit 0
fi

if [[ "${worker_account_exists}" -eq 0 ]]; then
  useradd --system --user-group --create-home --home-dir "${WORKER_HOME}" \
    --shell /usr/sbin/nologin --comment "No7 isolated Office worker" "${WORKER_USER}"
fi

if ! exact_mapping_exists /etc/subuid; then
  usermod --add-subuids "${SUBID_RANGE}" "${WORKER_USER}"
fi
if ! exact_mapping_exists /etc/subgid; then
  usermod --add-subgids "${SUBID_RANGE}" "${WORKER_USER}"
fi

passwd --lock "${WORKER_USER}" >/dev/null
chown "${WORKER_USER}:${WORKER_USER}" "${WORKER_HOME}"
chmod 0700 "${WORKER_HOME}"

IFS=: read -r _ _ _ _ _ verified_home verified_shell < <(getent passwd "${WORKER_USER}")
[[ "${verified_home}" == "${WORKER_HOME}" && "${verified_shell}" == "/usr/sbin/nologin" ]] \
  || fail "worker account verification failed"
exact_mapping_exists /etc/subuid || fail "subuid verification failed"
exact_mapping_exists /etc/subgid || fail "subgid verification failed"
if id -nG "${WORKER_USER}" | tr ' ' '\n' | grep -Eq '^(sudo|lxd|docker)$'; then
  fail "worker account has a privileged group"
fi

printf 'Worker account provisioned: %s\n' "${WORKER_USER}"
printf 'Home: %s (0700); login shell: /usr/sbin/nologin; password: locked\n' "${WORKER_HOME}"
printf 'Subordinate UID/GID range: %s (%s IDs)\n' "${SUBID_RANGE}" "${SUBID_COUNT}"
printf 'No package, service, container image, or container was changed or started.\n'
