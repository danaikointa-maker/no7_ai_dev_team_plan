from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from uuid import UUID

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "office_rootful_podman_policy.py"
SPEC = importlib.util.spec_from_file_location("office_rootful_podman_policy", SCRIPT)
policy = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = policy
SPEC.loader.exec_module(policy)


def make_profile(seccomp_root: Path) -> policy.RuntimeProfile:
    seccomp_root.mkdir(parents=True, exist_ok=True)
    seccomp = seccomp_root / "office.json"
    seccomp.write_text("{}", encoding="utf-8")
    return policy.RuntimeProfile(
        profile_id="office-readwrite-v1",
        image_digest="ghcr.io/no7/office-worker@sha256:" + "a" * 64,
        apparmor_profile="no7-office-worker",
        seccomp_profile=seccomp,
        command=("/usr/local/bin/no7-office-runner", "--mode", "patch-proposal"),
    )


def make_worktree(root: Path) -> Path:
    worktree = root / "task-123"
    worktree.mkdir(parents=True)
    return worktree


def test_builds_only_a_fixed_nonroot_offline_podman_argv(tmp_path: Path) -> None:
    work_root = tmp_path / "worktrees"
    worktree = make_worktree(work_root)
    profile = make_profile(tmp_path / "seccomp")

    argv = policy.build_podman_argv(
        profile=profile,
        task_id=UUID(int=1),
        worktree=worktree,
        worktree_root=work_root,
        seccomp_root=tmp_path / "seccomp",
    )

    assert argv[0] == "/usr/bin/podman"
    assert "run" in argv
    assert "--pull=never" in argv
    assert "--network=none" in argv
    assert "--read-only" in argv
    assert "--user=998:998" in argv
    assert "--cap-drop=ALL" in argv
    assert "--security-opt=no-new-privileges" in argv
    assert "--security-opt=apparmor=no7-office-worker" in argv
    assert f"--security-opt=seccomp={profile.seccomp_profile}" in argv
    assert "--pids-limit=64" in argv
    assert "--memory=512m" in argv
    assert "--cpus=1.0" in argv
    assert f"type=bind,src={worktree},dst=/workspace,rw" in argv
    assert argv[-3:] == list(profile.command)
    assert not any("socket" in arg.lower() for arg in argv)


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"image_digest": "ghcr.io/no7/office-worker:latest"}, "image_digest_required"),
        ({"apparmor_profile": "unconfined"}, "apparmor_profile_unconfined"),
        ({"command": ("/bin/sh", "-c", "id")}, "profile_executable_invalid"),
        (
            {"command": ("/usr/local/bin/no7-office-runner", "-c", "id")},
            "shell_command_execution_forbidden",
        ),
    ],
)
def test_rejects_unsafe_administrator_profiles(tmp_path: Path, changes: dict, error: str) -> None:
    work_root = tmp_path / "worktrees"
    worktree = make_worktree(work_root)
    profile = make_profile(tmp_path / "seccomp")
    profile = policy.RuntimeProfile(**{**profile.__dict__, **changes})

    with pytest.raises(policy.RuntimePolicyError, match=error):
        policy.build_podman_argv(
            profile=profile,
            task_id=UUID(int=1),
            worktree=worktree,
            worktree_root=work_root,
            seccomp_root=tmp_path / "seccomp",
        )


def test_rejects_untrusted_task_command_and_invalid_task_id(tmp_path: Path) -> None:
    work_root = tmp_path / "worktrees"
    worktree = make_worktree(work_root)
    profile = make_profile(tmp_path / "seccomp")

    with pytest.raises(policy.RuntimePolicyError, match="task_id_invalid"):
        policy.build_podman_argv(
            profile=profile,
            task_id="1; touch /tmp/pwned",
            worktree=worktree,
            worktree_root=work_root,
            seccomp_root=tmp_path / "seccomp",
        )


def test_rejects_worktrees_outside_the_fixed_root(tmp_path: Path) -> None:
    work_root = tmp_path / "worktrees"
    work_root.mkdir()
    outside = make_worktree(tmp_path / "outside")

    with pytest.raises(policy.RuntimePolicyError, match="worktree_outside_root"):
        policy.build_podman_argv(
            profile=make_profile(tmp_path / "seccomp"),
            task_id=UUID(int=1),
            worktree=outside,
            worktree_root=work_root,
            seccomp_root=tmp_path / "seccomp",
        )


def test_rejects_symlink_worktree_and_seccomp_paths(tmp_path: Path) -> None:
    work_root = tmp_path / "worktrees"
    real = make_worktree(work_root)
    seccomp_root = tmp_path / "seccomp"
    profile = make_profile(seccomp_root)
    link = work_root / "task-link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")

    with pytest.raises(policy.RuntimePolicyError, match="worktree_path_symlink"):
        policy.build_podman_argv(
            profile=profile,
            task_id=UUID(int=1),
            worktree=link,
            worktree_root=work_root,
            seccomp_root=seccomp_root,
        )

    external_seccomp = tmp_path / "external.json"
    external_seccomp.write_text("{}", encoding="utf-8")
    profile = policy.RuntimeProfile(**{**profile.__dict__, "seccomp_profile": external_seccomp})
    with pytest.raises(policy.RuntimePolicyError, match="seccomp_profile_outside_root"):
        policy.build_podman_argv(
            profile=profile,
            task_id=UUID(int=1),
            worktree=real,
            worktree_root=work_root,
            seccomp_root=seccomp_root,
        )
