from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "provision_vm100_office_worker.sh"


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
