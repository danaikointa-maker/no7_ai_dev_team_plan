import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "provision_vm100_office_worker.sh"
VERIFY_SCRIPT = ROOT / "scripts" / "verify_vm100_office_worker.sh"


def test_vm100_worker_provisioner_is_locked_to_the_reviewed_host_and_account() -> None:
    script = SCRIPT.read_text(encoding="utf-8")

    assert 'EXPECTED_HOST="ai-server"' in script
    assert 'EXPECTED_OS_VERSION="22.04"' in script
    assert 'WORKER_USER="no7-office-worker"' in script
    assert 'WORKER_HOME="/var/lib/no7-office-worker"' in script
    assert "SUBID_START=231072" in script
    assert "SUBID_COUNT=65536" in script
    assert '[[ "${EUID}" -eq 0 ]]' in script
    assert "--shell /usr/sbin/nologin" in script
    assert "passwd --lock" in script
    assert "range_available" in script
    assert "exact_mapping_exists" in script
    assert 'MODE="${1:-provision}"' in script
    assert 'if [[ "${MODE}" == "--check-only" ]]' in script
    assert "^(sudo|lxd|docker)$" in script


def test_vm100_worker_provisioner_does_not_install_or_start_runtime_services() -> None:
    script = SCRIPT.read_text(encoding="utf-8").lower()

    for forbidden in (
        "apt install",
        "apt-get install",
        "curl ",
        "wget ",
        "docker run",
        "podman run",
        "systemctl enable",
        "systemctl start",
        "loginctl enable-linger",
    ):
        assert forbidden not in script


def test_vm100_worker_verifier_checks_isolation_without_running_an_image() -> None:
    script = VERIFY_SCRIPT.read_text(encoding="utf-8")

    assert 'EXPECTED_HOST="ai-server"' in script
    assert 'WORKER_USER="no7-office-worker"' in script
    assert "passwd -S" in script
    assert "XDG_RUNTIME_DIR" in script
    assert "runuser -u" in script
    assert "aa-status --enforced" in script
    assert 'security.get("seccompEnabled") is True' in script
    assert 'security.get("apparmorEnabled") is True' in script
    assert 'cd "$HOME" || exit' in script
    assert "--cgroup-manager=cgroupfs" in script
    assert '2>"${podman_stderr}")"' in script
    assert '2>&1)"' not in script
    assert "PodmanJsonError:" in script
    assert 'find "${runtime_dir}" -mindepth 1 -delete' in script
    assert 'info.get("host", {}).get("security", {})' in script
    assert "{'PASS'" not in script
    assert "/etc/subuid" in script
    assert "/etc/subgid" in script
    assert "RootlessPodmanError (first 20 lines):" in script
    assert '--root "${rootful_probe_dir}/storage"' in script
    assert '--runroot "${rootful_probe_dir}/run"' in script
    assert "RootfulAppArmor=" in script
    assert "RootfulSeccomp=" in script


def test_vm100_worker_verifier_is_read_only_except_temporary_runtime_metadata() -> None:
    script = VERIFY_SCRIPT.read_text(encoding="utf-8").lower()

    for forbidden in (
        "apt install",
        "apt-get install",
        "curl ",
        "wget ",
        "podman pull",
        "podman run",
        "docker run",
        "systemctl enable",
        "systemctl start",
        "loginctl enable-linger",
    ):
        assert forbidden not in script


def test_vm100_worker_verifier_reports_runtime_security_before_failing_policy_gates() -> None:
    script = VERIFY_SCRIPT.read_text(encoding="utf-8")

    assert 'apparmor_module="$(cat /sys/module/apparmor/parameters/enabled' in script
    assert 'apparmor_enforced_count="$(aa-status --enforced' in script
    assert 'print("PodmanPolicy="' in script
    assert "AppArmorModule=%s" in script
    assert "AppArmorEnforcedProfiles=%s" in script


def test_vm100_worker_verifier_parses_podman_json_without_shell_quote_breakage() -> None:
    script = VERIFY_SCRIPT.read_text(encoding="utf-8")
    marker = "podman_report=\"$(python3 -c '\n"
    start = script.index(marker) + len(marker)
    end = script.index("\n' <<<\"${podman_info}", start)
    python_source = script[start:end]
    payload = json.dumps(
        {
            "host": {
                "security": {
                    "rootless": True,
                    "seccompEnabled": True,
                    "apparmorEnabled": True,
                }
            }
        }
    )

    assert "'" not in python_source
    result = subprocess.run(
        [sys.executable, "-c", python_source],
        input=payload,
        capture_output=True,
        check=True,
        text=True,
    )
    assert result.stdout.splitlines() == [
        "RootlessPodman=PASS",
        "Seccomp=PASS",
        "PodmanAppArmor=PASS",
        "PodmanPolicy=PASS",
    ]


def test_vm100_worker_verifier_parses_rootful_candidate_without_shell_quote_breakage() -> None:
    script = VERIFY_SCRIPT.read_text(encoding="utf-8")
    marker = "rootful_podman_report=\"$(python3 -c '\n"
    start = script.index(marker) + len(marker)
    end = script.index("\n' <<<\"${rootful_podman_info}", start)
    python_source = script[start:end]
    payload = json.dumps(
        {"host": {"security": {"rootless": False, "seccompEnabled": True, "apparmorEnabled": True}}}
    )

    assert "'" not in python_source
    result = subprocess.run(
        [sys.executable, "-c", python_source],
        input=payload,
        capture_output=True,
        check=True,
        text=True,
    )
    assert result.stdout.splitlines() == [
        "RootfulPodman=PASS",
        "RootfulSeccomp=PASS",
        "RootfulAppArmor=PASS",
    ]
