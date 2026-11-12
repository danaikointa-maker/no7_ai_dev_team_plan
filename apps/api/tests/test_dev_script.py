"""Pin `scripts/dev.sh`, the one-command path the README tells a developer to use.

It is the only script in `scripts/` without a test: the Python ones are covered by argparse checks
and unit tests, but a shell script fails silently. These tests run it with a fake `docker` on PATH,
so every preflight refusal and the exact Compose invocation are checked without a daemon.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
DEV_SH = ROOT / "scripts" / "dev.sh"

FAKE_DOCKER = """#!/usr/bin/env sh
# Records what it was asked to do. `version` answers like Compose v2 unless told otherwise.
if [ "$1" = "compose" ] && [ "$2" = "version" ]; then
  echo "${FAKE_COMPOSE_VERSION:-Docker Compose version v2.29.1}"
  exit "${FAKE_COMPOSE_EXIT:-0}"
fi
echo "$*" >> "$FAKE_DOCKER_LOG"
"""


def shell_shims(tmp_path: Path) -> Path:
    """A PATH with `sh`, `env` and `stat` but never a real docker (CI runners do install one)."""
    shims = tmp_path / "shims"
    shims.mkdir()
    for name in ("sh", "env", "stat"):
        found = shutil.which(name)
        if found is not None:
            (shims / name).symlink_to(found)
    return shims


def fake_bin(
    tmp_path: Path, *, compose_exit: int = 0, with_docker: bool = True
) -> tuple[Path, Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "docker.log"
    if with_docker:
        docker = bin_dir / "docker"
        docker.write_text(FAKE_DOCKER, encoding="utf-8")
        docker.chmod(0o755)
    return bin_dir, log


def run(
    tmp_path: Path, *, args: list[str] | None = None, **kwargs
) -> subprocess.CompletedProcess[str]:
    bin_dir, log = fake_bin(tmp_path, **{k: v for k, v in kwargs.items() if k != "args"})
    # Only the shims and (optionally) the fake `docker`. A real docker left on PATH would break the
    # "docker is not installed" case and let the script call the runner's own CLI.
    environment = {
        "PATH": f"{bin_dir}:{shell_shims(tmp_path)}",
        "FAKE_DOCKER_LOG": str(log),
        "HOME": str(tmp_path),
    }
    if "compose_exit" in kwargs:
        environment["FAKE_COMPOSE_EXIT"] = str(kwargs["compose_exit"])
    return subprocess.run(
        ["/bin/sh", str(DEV_SH), *(args or [])],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def checkout(tmp_path: Path, *, env_file: bool = True) -> None:
    """A working directory shaped like the repository root."""
    (tmp_path / "infra").mkdir()
    (tmp_path / "infra" / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
    if env_file:
        env_file_path = tmp_path / ".env"
        env_file_path.write_text("NO7_POSTGRES_PASSWORD=test-only\n", encoding="utf-8")
        env_file_path.chmod(0o600)


def test_the_script_parses_as_posix_shell() -> None:
    shell = shutil.which("sh") or "/bin/sh"
    result = subprocess.run([shell, "-n", str(DEV_SH)], capture_output=True, text=True, check=False)

    assert result.returncode == 0, result.stderr
    assert "#!/usr/bin/env sh" in DEV_SH.read_text(encoding="utf-8")


def test_it_refuses_outside_the_repository_root(tmp_path: Path) -> None:
    result = run(tmp_path)

    assert result.returncode == 1
    assert "Run this from the repository root" in result.stderr
    assert not (tmp_path / "docker.log").exists()


def test_it_refuses_without_an_env_file(tmp_path: Path) -> None:
    checkout(tmp_path, env_file=False)

    result = run(tmp_path)

    assert result.returncode == 1
    assert "Missing .env" in result.stderr
    assert not (tmp_path / "docker.log").exists()


def test_it_refuses_without_docker(tmp_path: Path) -> None:
    checkout(tmp_path)

    result = run(tmp_path, with_docker=False)

    assert result.returncode == 1
    assert "docker is not installed" in result.stderr


def test_it_refuses_a_docker_without_the_compose_plugin(tmp_path: Path) -> None:
    checkout(tmp_path)

    result = run(tmp_path, compose_exit=1)

    assert result.returncode == 1
    assert "Compose v2 plugin is required" in result.stderr
    assert not (tmp_path / "docker.log").exists()


def test_it_runs_the_documented_compose_command(tmp_path: Path) -> None:
    checkout(tmp_path)

    result = run(tmp_path)

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "docker.log").read_text(encoding="utf-8").strip() == (
        "compose --env-file .env -f infra/compose.yaml up --build"
    )


@pytest.mark.parametrize("flag", ["--detach", "-d"])
def test_it_passes_detach_through(tmp_path: Path, flag: str) -> None:
    checkout(tmp_path)

    result = run(tmp_path, args=[flag])

    assert result.returncode == 0, result.stderr
    assert (
        (tmp_path / "docker.log")
        .read_text(encoding="utf-8")
        .strip()
        .endswith("up --build --detach")
    )
    # The flag itself is not forwarded twice: `--detach` is not a Compose `up` positional.
    assert "up --build --detach --detach" not in (tmp_path / "docker.log").read_text(
        encoding="utf-8"
    )


def test_a_world_readable_env_earns_a_warning_but_still_runs(tmp_path: Path) -> None:
    checkout(tmp_path)
    os.chmod(tmp_path / ".env", 0o644)

    result = run(tmp_path)

    assert result.returncode == 0, result.stderr
    assert "chmod 600 .env" in result.stderr
    assert (tmp_path / "docker.log").exists()


def test_the_readme_documents_what_the_script_does() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")

    for phrase in ("scripts/dev.sh", "--detach", "ตรวจก่อนหนึ่งครั้ง", "docker compose --env-file .env"):
        assert phrase in text, phrase
