#!/usr/bin/env bash
set -euo pipefail

# Read-only verification of the provisioned VM100 worker identity and runtime.
# Podman info may initialize empty rootless metadata, but it never pulls or runs an image.

readonly EXPECTED_HOST="ai-server"
readonly EXPECTED_OS="ubuntu"
readonly EXPECTED_OS_VERSION="22.04"
readonly WORKER_USER="no7-office-worker"
readonly WORKER_HOME="/var/lib/no7-office-worker"
readonly SUBID_START=231072
readonly SUBID_COUNT=65536

fail() {
  printf 'VM100 worker verification failed: %s\n' "$1" >&2
  exit 1
}

[[ "${EUID}" -eq 0 ]] || fail "run with sudo on the VM100 host"
[[ "$(hostname -s)" == "${EXPECTED_HOST}" ]] || fail "unexpected hostname"

# shellcheck disable=SC1091
. /etc/os-release
[[ "${ID:-}" == "${EXPECTED_OS}" && "${VERSION_ID:-}" == "${EXPECTED_OS_VERSION}" ]] \
  || fail "expected Ubuntu 22.04"

passwd_status="$(passwd -S "${WORKER_USER}" 2>/dev/null)" \
  || fail "worker account is missing"
[[ "$(awk '{print $2}' <<<"${passwd_status}")" == "L" ]] \
  || fail "worker password is not locked"

IFS=: read -r _ _ worker_uid worker_gid _ worker_home worker_shell \
  < <(getent passwd "${WORKER_USER}")
[[ "${worker_home}" == "${WORKER_HOME}" && "${worker_shell}" == "/usr/sbin/nologin" ]] \
  || fail "worker home or login shell does not match the reviewed policy"
[[ "$(stat -c '%a:%U:%G' "${WORKER_HOME}")" == "700:${WORKER_USER}:${WORKER_USER}" ]] \
  || fail "worker home owner or mode is unsafe"
if id -nG "${WORKER_USER}" | tr ' ' '\n' | grep -Eq '^(sudo|lxd|docker)$'; then
  fail "worker account has a privileged group"
fi

for mapping_file in /etc/subuid /etc/subgid; do
  awk -F: -v wanted_user="${WORKER_USER}" -v start="${SUBID_START}" \
    -v count="${SUBID_COUNT}" \
    '$1 == wanted_user && $2 == start && $3 == count { found = 1 }
     END { exit found ? 0 : 1 }' "${mapping_file}" \
    || fail "reviewed subordinate mapping is missing from ${mapping_file}"
done

apparmor_module="$(cat /sys/module/apparmor/parameters/enabled 2>/dev/null || true)"
apparmor_enforced_count=0
if command -v aa-status >/dev/null 2>&1; then
  apparmor_enforced_count="$(aa-status --enforced 2>/dev/null || printf '0')"
fi
if [[ ! "${apparmor_enforced_count}" =~ ^[0-9]+$ ]]; then
  apparmor_enforced_count=0
fi

runtime_dir="$(mktemp -d /run/no7-office-worker-check.XXXXXX)"
rootful_probe_dir="$(mktemp -d /tmp/no7-office-podman-rootful-check.XXXXXX)"
cleanup_runtime_dir() {
  case "${runtime_dir}" in
    /run/no7-office-worker-check.*)
      find "${runtime_dir}" -mindepth 1 -delete
      rmdir "${runtime_dir}"
      ;;
    *)
      printf 'Refusing to clean unexpected runtime path: %s\n' "${runtime_dir}" >&2
      return 1
      ;;
  esac
  case "${rootful_probe_dir}" in
    /tmp/no7-office-podman-rootful-check.*)
      find "${rootful_probe_dir}" -mindepth 1 -delete
      rmdir "${rootful_probe_dir}"
      ;;
    *)
      printf 'Refusing to clean unexpected rootful probe path: %s\n' "${rootful_probe_dir}" >&2
      return 1
      ;;
  esac
}
trap cleanup_runtime_dir EXIT
chown "${WORKER_USER}:${WORKER_USER}" "${runtime_dir}"
chmod 0700 "${runtime_dir}"
podman_stderr="${runtime_dir}/podman.stderr"

if ! podman_info="$(runuser -u "${WORKER_USER}" -- env \
  HOME="${WORKER_HOME}" \
  XDG_RUNTIME_DIR="${runtime_dir}" \
  PATH=/usr/bin:/bin \
  /bin/sh -c 'cd "$HOME" || exit; exec /usr/bin/podman --cgroup-manager=cgroupfs info --format json' \
  2>"${podman_stderr}")"; then
  printf 'RootlessPodmanError (first 20 lines):\n' >&2
  sed -n '1,20p' "${podman_stderr}" >&2
  printf 'RootlessPodmanOutput (first 20 lines):\n%s\n' \
    "$(sed -n '1,20p' <<<"${podman_info}")" >&2
  fail "rootless Podman info failed for worker account"
fi
if ! podman_report="$(python3 -c '
import json
import sys

try:
    info = json.loads(sys.stdin.read())
except json.JSONDecodeError as exc:
    print(f"invalid Podman JSON at line {exc.lineno}, column {exc.colno}", file=sys.stderr)
    raise SystemExit(1)
security = info.get("host", {}).get("security", {})
rootless = security.get("rootless") is True
seccomp = security.get("seccompEnabled") is True
apparmor = security.get("apparmorEnabled") is True
print("RootlessPodman=" + ("PASS" if rootless else "FAIL"))
print("Seccomp=" + ("PASS" if seccomp else "FAIL"))
print("PodmanAppArmor=" + ("PASS" if apparmor else "FAIL"))
print("PodmanPolicy=" + ("PASS" if rootless and seccomp and apparmor else "FAIL"))
' <<<"${podman_info}" 2>"${runtime_dir}/parse.stderr")"; then
  printf 'PodmanJsonError: %s\n' "$(cat "${runtime_dir}/parse.stderr")" >&2
  printf 'RootlessPodmanOutput (first 20 lines):\n%s\n' \
    "$(sed -n '1,20p' <<<"${podman_info}")" >&2
  fail "could not parse rootless Podman security information"
fi
if [[ -s "${podman_stderr}" ]]; then
  printf 'RootlessPodmanWarnings (first 20 lines):\n' >&2
  sed -n '1,20p' "${podman_stderr}" >&2
fi

rootful_podman_stderr="${rootful_probe_dir}/podman.stderr"
if ! rootful_podman_info="$(/usr/bin/podman \
  --root "${rootful_probe_dir}/storage" \
  --runroot "${rootful_probe_dir}/run" \
  --cgroup-manager=cgroupfs info --format json 2>"${rootful_podman_stderr}")"; then
  printf 'RootfulPodmanError (first 20 lines):\n' >&2
  sed -n '1,20p' "${rootful_podman_stderr}" >&2
  fail "rootful Podman temporary-storage info failed"
fi
if ! rootful_podman_report="$(python3 -c '
import json
import sys

try:
    info = json.loads(sys.stdin.read())
except json.JSONDecodeError as exc:
    print(f"invalid rootful Podman JSON at line {exc.lineno}, column {exc.colno}", file=sys.stderr)
    raise SystemExit(1)
security = info.get("host", {}).get("security", {})
print("RootfulPodman=" + ("PASS" if security.get("rootless") is False else "FAIL"))
print("RootfulSeccomp=" + ("PASS" if security.get("seccompEnabled") is True else "FAIL"))
print("RootfulAppArmor=" + ("PASS" if security.get("apparmorEnabled") is True else "FAIL"))
' <<<"${rootful_podman_info}" 2>"${rootful_probe_dir}/parse.stderr")"; then
  printf 'RootfulPodmanJsonError: %s\n' \
    "$(cat "${rootful_probe_dir}/parse.stderr")" >&2
  fail "could not parse rootful Podman security information"
fi

printf 'Account: %s (uid=%s gid=%s); locked password; nologin; home 0700.\n' \
  "${WORKER_USER}" "${worker_uid}" "${worker_gid}"
printf '%s\n' "${podman_report}"
printf '%s\n' "${rootful_podman_report}"
printf 'AppArmorModule=%s\nAppArmorEnforcedProfiles=%s\n' \
  "${apparmor_module:-unknown}" "${apparmor_enforced_count}"
printf 'No image was pulled, no container was started, and no persistent service was changed.\n'
[[ "${apparmor_module}" == "Y" && "${apparmor_enforced_count}" -gt 0 ]] \
  || fail "host AppArmor enforcement is not active"
grep -q '^PodmanPolicy=PASS$' <<<"${podman_report}" \
  || fail "rootless Podman policy does not satisfy isolation requirements"
