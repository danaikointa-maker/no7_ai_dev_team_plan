"""Static and unit coverage for the VM100 deployment helpers.

No test calls systemctl, opens SSH, changes a symlink outside pytest's temporary
directory, starts Caddy/cloudflared, or creates a database backup.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]
GATE_PATH = ROOT / "scripts" / "deployment_gate.py"
SYSTEMD_DIRECTORY = ROOT / "infra" / "systemd"


def load_gate() -> ModuleType:
    spec = importlib.util.spec_from_file_location("native_deployment_gate", GATE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["native_deployment_gate"] = module
    spec.loader.exec_module(module)
    return module


gate = load_gate()


def release_fixture(tmp_path: Path, release_id: str = "20261202.1") -> tuple[Path, str]:
    releases = tmp_path / "releases"
    release = releases / release_id
    release.mkdir(parents=True)
    commit = "92f9643e26c44d65cb353d6c47df2e5aa99c0e0a"
    (release / "RELEASE_MANIFEST.json").write_text(
        json.dumps(
            {
                "release_id": release_id,
                "commit": commit,
                "created_at": "2026-12-02T00:00:00Z",
                "verification": {
                    "python_tests": "passed",
                    "frontend_tests": "passed",
                    "source_license": "approved",
                },
            }
        ),
        encoding="utf-8",
    )
    return releases, commit


def approval_fixture(
    tmp_path: Path, release_id: str, commit: str, *, expires_at: datetime | None = None
) -> Path:
    approval = tmp_path / "approval.json"
    approved_at = datetime.now(UTC) - timedelta(minutes=1)
    expires = expires_at or (approved_at + timedelta(hours=1))
    approval.write_text(
        json.dumps(
            {
                "environment": "staging",
                "release_id": release_id,
                "release_commit": commit,
                "approved_by": "owner@example.test",
                "approved_at": approved_at.isoformat(),
                "expires_at": expires.isoformat(),
                "acceptance_evidence": ["CI run 123", "staging security review"],
            }
        ),
        encoding="utf-8",
    )
    return approval


def test_release_and_expiring_approval_gate_accept_exact_reviewed_release(tmp_path: Path) -> None:
    releases, commit = release_fixture(tmp_path)
    approval = approval_fixture(tmp_path, "20261202.1", commit)

    result = gate.validate_gate(approval, releases, "20261202.1", "staging")

    assert result["ok"] is True
    assert result["release_commit"] == commit
    assert result["acceptance_evidence_count"] == 2


def test_release_gate_rejects_expired_mismatched_or_noncontract_evidence(tmp_path: Path) -> None:
    releases, commit = release_fixture(tmp_path)
    expired = approval_fixture(
        tmp_path, "20261202.1", commit, expires_at=datetime.now(UTC) - timedelta(seconds=1)
    )
    with pytest.raises(gate.DeploymentGateError, match="expired"):
        gate.validate_gate(expired, releases, "20261202.1", "staging")

    wrong = approval_fixture(tmp_path, "20261202.1", "abcdef0")
    with pytest.raises(gate.DeploymentGateError, match="does not match"):
        gate.validate_gate(wrong, releases, "20261202.1", "staging")

    long_lived = approval_fixture(
        tmp_path, "20261202.1", commit, expires_at=datetime.now(UTC) + timedelta(days=2)
    )
    with pytest.raises(gate.DeploymentGateError, match="must not exceed 24 hours"):
        gate.validate_gate(long_lived, releases, "20261202.1", "staging")

    release_manifest = releases / "20261202.1" / "RELEASE_MANIFEST.json"
    manifest = json.loads(release_manifest.read_text(encoding="utf-8"))
    manifest["unreviewed_extra"] = True
    release_manifest.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(gate.DeploymentGateError, match="unknown"):
        gate.validate_gate(
            approval_fixture(tmp_path, "20261202.1", commit), releases, "20261202.1", "staging"
        )


def test_release_gate_rejects_symlinked_release_directory(tmp_path: Path) -> None:
    releases, _ = release_fixture(tmp_path)
    target = releases / "20261202.1"
    alias = releases / "alias"
    alias.symlink_to(target, target_is_directory=True)

    with pytest.raises(gate.DeploymentGateError, match="safe identifier|real directory"):
        gate.release_directory(releases, "alias")


def test_server_shell_scripts_parse_and_keep_sensitive_operations_fail_closed() -> None:
    shell = shutil.which("bash") or "bash"
    if os.name == "nt":
        git = shutil.which("git")
        if git is not None:
            git_bash = Path(git).resolve().parents[1] / "bin" / "bash.exe"
            if git_bash.is_file():
                shell = str(git_bash)
    scripts = [
        ROOT / "scripts" / name
        for name in (
            "server-setup.sh",
            "deploy.sh",
            "rollback.sh",
            "health-check.sh",
            "backup.sh",
            "lib/server-common.sh",
        )
    ]
    for script in scripts:
        completed = subprocess.run(
            [shell, "-n", str(script)], check=False, capture_output=True, text=True
        )
        assert completed.returncode == 0, f"{script.name}: {completed.stderr}"
    for script in scripts[:-1]:  # the shared library is sourced, not invoked.
        if os.name == "nt":
            # NTFS stat does not expose POSIX execute bits; the Linux checkout uses Git's mode.
            tracked = subprocess.run(
                ["git", "ls-files", "--stage", "--", script.relative_to(ROOT).as_posix()],
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            assert tracked.stdout.startswith("100755 "), f"{script.name} must be executable"
        else:
            assert script.stat().st_mode & 0o111, f"{script.name} must be executable"

    combined = "\n".join(script.read_text(encoding="utf-8") for script in scripts).lower()
    assert "curl -k" not in combined
    assert "notlsverify" not in combined
    assert "docker compose" not in combined
    assert "docker.exe" not in combined
    assert 'source "$database_environment_file"' not in combined
    assert "load_database_environment" in combined
    assert "--apply" in combined
    assert "approval-file" in combined
    assert "require_root_owned_private_file" in combined
    assert "require_environment_approval_file" in combined
    assert "api_environment_path" in combined
    assert "approval evidence must stay below the selected environment directory" in combined
    assert "--initial-deployment" in (ROOT / "scripts" / "deploy.sh").read_text(encoding="utf-8")
    assert "current_release_directory" in combined
    assert "select_no7_environment" in combined
    assert "/opt/no7-officer-stage" in combined
    assert "/opt/no7-officer" in combined
    assert "no7staging" in combined
    assert "/var/backups/no7-officer/${no7_environment}" in combined
    assert "database backup host must be loopback" in combined
    assert "postgres_port" in combined
    assert "require_immutable_release" in combined
    assert "require_root_controlled_directory" in combined
    assert "render_validated_gateway_config" in combined
    assert "-perm /022" in combined
    assert "! -uid 0" in combined

    deploy = (ROOT / "scripts" / "deploy.sh").read_text(encoding="utf-8")
    rollback = (ROOT / "scripts" / "rollback.sh").read_text(encoding="utf-8")
    assert 'require_immutable_release "$RELEASE_DIRECTORY"' in deploy
    assert 'require_immutable_release "$PREVIOUS"' in deploy
    assert "render_validated_gateway_config" in deploy
    assert "render_validated_gateway_config" in rollback
    assert 'replace_current_release "$RELEASE_DIRECTORY" next' in deploy
    assert 'replace_current_release "$RELEASE_DIRECTORY" rollback' in rollback
    assert 'current_points_to_release "$RELEASE_DIRECTORY"' in deploy

    library = ROOT / "scripts" / "lib" / "server-common.sh"
    expected = {
        "staging": "/opt/no7-officer-stage|no7-officer-staging|5433",
        "production": "/opt/no7-officer|no7-officer|5432",
    }
    for environment, value in expected.items():
        selected = subprocess.run(
            [
                shell,
                "-c",
                (
                    'source "$1"; select_no7_environment "$2"; '
                    'printf "%s|%s|%s" "$NO7_ROOT" "$NO7_UNIT_PREFIX" "$(postgres_port)"'
                ),
                "bash",
                str(library),
                environment,
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert selected.returncode == 0, selected.stderr
        assert selected.stdout == value

    setup = (ROOT / "scripts" / "server-setup.sh").read_text(encoding="utf-8")
    assert "--environment" in setup and "--release-id" in setup
    assert 'chgrp -R "$NO7_SERVICE_USER" "$STAGED_RELEASE"' in setup
    assert 'chmod -R g=rX "$STAGED_RELEASE"' in setup
    assert "${NO7_ROOT}/current/infra/systemd" not in setup
    assert "192.168.1.10" not in combined


def test_systemd_units_are_loopback_scoped_and_staging_isolated_from_production() -> None:
    production = {
        name: (SYSTEMD_DIRECTORY / f"no7-officer-{name}.service").read_text(encoding="utf-8")
        for name in ("api", "kanbo", "lamplark", "gateway", "tunnel")
    }
    staging = {
        name: (SYSTEMD_DIRECTORY / f"no7-officer-staging-{name}.service").read_text(
            encoding="utf-8"
        )
        for name in ("api", "kanbo", "lamplark", "gateway", "tunnel")
    }
    production_target = (SYSTEMD_DIRECTORY / "no7-officer.target").read_text(encoding="utf-8")
    staging_target = (SYSTEMD_DIRECTORY / "no7-officer-staging.target").read_text(encoding="utf-8")

    assert "--host 127.0.0.1 --port 8000" in production["api"]
    assert "--hostname 127.0.0.1 --port 3000" in production["kanbo"]
    assert "--hostname 127.0.0.1 --port 3001" in production["lamplark"]
    assert "XDG_DATA_HOME=/opt/no7-officer/runtime" in production["gateway"]
    assert "/etc/no7-officer/production/api.env" in production["api"]

    assert "--host 127.0.0.1 --port 8100" in staging["api"]
    assert "--hostname 127.0.0.1 --port 3100" in staging["kanbo"]
    assert "--hostname 127.0.0.1 --port 3101" in staging["lamplark"]
    assert "XDG_DATA_HOME=/opt/no7-officer-stage/runtime" in staging["gateway"]
    assert "/etc/no7-officer/staging/api.env" in staging["api"]
    assert "/opt/no7-officer/current" not in "\n".join(staging.values())

    assert "cloudflared" in production["tunnel"]
    assert "cloudflared" in staging["tunnel"]
    assert "no7-officer-tunnel.service" not in production_target
    assert "no7-officer-staging-tunnel.service" not in staging_target
    for text in (*production.values(), *staging.values()):
        assert "NoNewPrivileges=true" in text
        assert "ProtectSystem=strict" in text

    for environment, units in (("production", production), ("staging", staging)):
        root = "/opt/no7-officer" if environment == "production" else "/opt/no7-officer-stage"
        api_example = (SYSTEMD_DIRECTORY / f"api.{environment}.env.example").read_text(
            encoding="utf-8"
        )
        assert f"/etc/no7-officer/{environment}/api.env" in api_example
        assert "NO7_DATABASE_PASSWORD=" not in api_example
        env_path = f"/etc/no7-officer/{environment}/api.env"
        assert f"ConditionPathExists={env_path}" in units["api"]
        assert units["api"].index(f"ConditionPathExists={env_path}") < units["api"].index(
            "[Service]"
        )
        assert f"EnvironmentFile={env_path}" in units["api"]
        assert "EnvironmentFile=-" not in units["api"]
        assert "ReadWritePaths=" not in units["api"]
        for name in ("kanbo", "lamplark"):
            assert "EnvironmentFile=" not in units[name]
            assert "/etc/no7-officer/" not in units[name]
            assert "ReadWritePaths=" not in units[name]
        assert f"ReadWritePaths={root}/runtime/caddy" in units["gateway"]
        assert "ExecReload=" not in units["gateway"]
        assert "ReadWritePaths=" not in units["tunnel"]
