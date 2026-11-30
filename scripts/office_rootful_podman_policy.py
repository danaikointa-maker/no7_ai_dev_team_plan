"""Build a fixed, unexecuted Podman argv for the P3 rootful broker candidate.

This module is policy scaffolding only. It does not claim tasks, invoke Podman, or grant privilege.
"""

from __future__ import annotations

import re
import stat
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

WORKER_UID = 998
WORKER_GID = 998
WORKTREE_ROOT = Path("/var/lib/no7-office/worktrees")
SECCOMP_ROOT = Path("/etc/no7/office/seccomp")
PODMAN = "/usr/bin/podman"
PINNED_IMAGE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9./:_-]*@sha256:[a-f0-9]{64}$")
PROFILE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
PROFILE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
SHELLS = {"/bin/sh", "/bin/bash", "/bin/dash", "/usr/bin/sh", "/usr/bin/bash"}


class RuntimePolicyError(ValueError):
    """A task, path, or administrator profile violates the runtime policy."""


@dataclass(frozen=True)
class RuntimeProfile:
    """Administrator-owned execution profile; never construct from task fields."""

    profile_id: str
    image_digest: str
    apparmor_profile: str
    seccomp_profile: Path
    command: tuple[str, ...]


def _validate_no_symlink_path(path: Path, *, label: str) -> Path:
    if not path.is_absolute() or ".." in path.parts:
        raise RuntimePolicyError(f"{label}_path_invalid")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError as exc:
            raise RuntimePolicyError(f"{label}_path_missing") from exc
        if stat.S_ISLNK(mode):
            raise RuntimePolicyError(f"{label}_path_symlink")
    return path


def _validate_profile(profile: RuntimeProfile, *, seccomp_root: Path) -> None:
    if not PROFILE_ID_PATTERN.fullmatch(profile.profile_id):
        raise RuntimePolicyError("profile_id_invalid")
    if not PINNED_IMAGE_PATTERN.fullmatch(profile.image_digest):
        raise RuntimePolicyError("image_digest_required")
    if not PROFILE_NAME_PATTERN.fullmatch(profile.apparmor_profile):
        raise RuntimePolicyError("apparmor_profile_invalid")
    if profile.apparmor_profile.lower() == "unconfined":
        raise RuntimePolicyError("apparmor_profile_unconfined")
    if not profile.command or len(profile.command) > 32:
        raise RuntimePolicyError("profile_command_invalid")
    if any(
        not isinstance(arg, str) or not arg or "\x00" in arg or len(arg) > 1024
        for arg in profile.command
    ):
        raise RuntimePolicyError("profile_command_invalid")
    executable = profile.command[0]
    if not executable.startswith("/") or executable in SHELLS:
        raise RuntimePolicyError("profile_executable_invalid")
    if any(arg in {"-c", "--command"} for arg in profile.command[1:]):
        raise RuntimePolicyError("shell_command_execution_forbidden")

    seccomp_root = _validate_no_symlink_path(seccomp_root, label="seccomp_root")
    seccomp_profile = _validate_no_symlink_path(profile.seccomp_profile, label="seccomp_profile")
    try:
        seccomp_profile.relative_to(seccomp_root)
    except ValueError as exc:
        raise RuntimePolicyError("seccomp_profile_outside_root") from exc
    if not stat.S_ISREG(seccomp_profile.lstat().st_mode):
        raise RuntimePolicyError("seccomp_profile_not_regular")


def _validated_worktree(worktree: Path, *, worktree_root: Path) -> Path:
    worktree_root = _validate_no_symlink_path(worktree_root, label="worktree_root")
    worktree = _validate_no_symlink_path(worktree, label="worktree")
    try:
        relative = worktree.relative_to(worktree_root)
    except ValueError as exc:
        raise RuntimePolicyError("worktree_outside_root") from exc
    if not relative.parts:
        raise RuntimePolicyError("worktree_must_be_child")
    if "," in str(worktree):
        raise RuntimePolicyError("worktree_mount_path_invalid")
    if not stat.S_ISDIR(worktree.lstat().st_mode):
        raise RuntimePolicyError("worktree_not_directory")
    return worktree


def build_podman_argv(
    *,
    profile: RuntimeProfile,
    task_id: UUID,
    worktree: Path,
    worktree_root: Path = WORKTREE_ROOT,
    seccomp_root: Path = SECCOMP_ROOT,
) -> list[str]:
    """Return a fixed-policy command vector; never invoke a shell or the Podman process."""
    if not isinstance(task_id, UUID):
        raise RuntimePolicyError("task_id_invalid")
    _validate_profile(profile, seccomp_root=seccomp_root)
    worktree = _validated_worktree(worktree, worktree_root=worktree_root)
    return [
        PODMAN,
        "run",
        "--rm",
        "--pull=never",
        f"--name=no7-office-{task_id.hex}",
        "--network=none",
        "--read-only",
        f"--user={WORKER_UID}:{WORKER_GID}",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        f"--security-opt=apparmor={profile.apparmor_profile}",
        f"--security-opt=seccomp={profile.seccomp_profile}",
        "--pids-limit=64",
        "--memory=512m",
        "--cpus=1.0",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=128m",
        "--workdir=/workspace",
        "--mount",
        f"type=bind,src={worktree},dst=/workspace,rw",
        profile.image_digest,
        *profile.command,
    ]
