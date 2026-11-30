"""Small immutable text-artifact store primitive; callers must authorize project scope first."""

import hashlib
import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

MAX_ARTIFACT_BYTES = 64 * 1024
ARTIFACT_KINDS = frozenset({"patch", "evidence", "rollback"})
SECRET_MARKERS = (
    re.compile(rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(rb"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(rb"\bAKIA[0-9A-Z]{16}\b"),
)


class ArtifactStoreError(ValueError):
    """Stable storage refusal suitable for conversion to an API error code."""


@dataclass(frozen=True)
class ArtifactReference:
    project_id: UUID
    approval_id: UUID
    kind: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class TaskArtifactReference:
    project_id: UUID
    task_id: UUID
    kind: str
    sha256: str
    size_bytes: int


class ImmutableArtifactStore:
    """Content-addressed storage for bounded UTF-8 review artifacts.

    The root is operator configured and must be mounted on persistent storage by the runtime.
    This class grants no project access by itself and never executes artifact content.
    """

    def __init__(self, root: str | Path):
        raw_root = Path(root).expanduser()
        if not raw_root.is_absolute():
            raise ArtifactStoreError("artifact_root_must_be_absolute")
        self.root = raw_root.resolve()

    @staticmethod
    def _validate(project_id: UUID, approval_id: UUID, kind: str) -> None:
        if not isinstance(project_id, UUID) or not isinstance(approval_id, UUID):
            raise ArtifactStoreError("invalid_artifact_scope")
        if kind not in ARTIFACT_KINDS:
            raise ArtifactStoreError("invalid_artifact_kind")

    def _path(self, reference: ArtifactReference) -> Path:
        return (
            self.root
            / str(reference.project_id)
            / str(reference.approval_id)
            / reference.kind
            / reference.sha256
        )

    def _task_path(self, reference: TaskArtifactReference) -> Path:
        return (
            self.root
            / str(reference.project_id)
            / "t"
            / str(reference.task_id)
            / reference.kind
            / reference.sha256
        )

    @staticmethod
    def _validate_task(project_id: UUID, task_id: UUID, kind: str) -> None:
        if not isinstance(project_id, UUID) or not isinstance(task_id, UUID):
            raise ArtifactStoreError("invalid_artifact_scope")
        if kind not in ARTIFACT_KINDS:
            raise ArtifactStoreError("invalid_artifact_kind")

    def _write_immutable(self, target: Path, content: bytes) -> bool:
        """Write beneath the configured root; return false if the digest path already exists."""
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            target.parent.relative_to(self.root)
        except ValueError as exc:
            raise ArtifactStoreError("artifact_path_unsafe") from exc
        # Create nested parents in one operation (the prior iterative mkdir path could
        # leave deeper parents absent on Windows). Recheck every component afterward.
        target.parent.mkdir(parents=True, exist_ok=True)
        self._reject_symlink_components(target.parent)
        if not target.parent.resolve().is_relative_to(self.root):
            raise ArtifactStoreError("artifact_path_unsafe")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(target, flags, 0o600)
        except FileExistsError:
            return False
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return True

    def _read_content(self, target: Path, *, expected_sha256: str) -> bytes:
        try:
            self._reject_symlink_components(target)
            if not target.resolve(strict=True).is_relative_to(self.root):
                raise ArtifactStoreError("artifact_path_unsafe")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(target, flags)
            with os.fdopen(descriptor, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise ArtifactStoreError("artifact_not_regular_file")
                content = stream.read(MAX_ARTIFACT_BYTES + 1)
        except FileNotFoundError as exc:
            raise ArtifactStoreError("artifact_not_found") from exc
        except OSError as exc:
            raise ArtifactStoreError("artifact_unavailable") from exc
        if len(content) > MAX_ARTIFACT_BYTES:
            raise ArtifactStoreError("artifact_size_changed")
        try:
            text = content.decode("utf-8", errors="strict")
            if "\x00" in text:
                raise ArtifactStoreError("artifact_must_be_text")
        except UnicodeDecodeError as exc:
            raise ArtifactStoreError("artifact_must_be_text") from exc
        if any(marker.search(content) for marker in SECRET_MARKERS):
            raise ArtifactStoreError("artifact_content_sensitive")
        if hashlib.sha256(content).hexdigest() != expected_sha256:
            raise ArtifactStoreError("artifact_digest_changed")
        return content

    def _reject_symlink_components(self, target: Path) -> None:
        current = self.root
        for part in target.relative_to(self.root).parts:
            current = current / part
            if current.is_symlink():
                raise ArtifactStoreError("artifact_path_unsafe")

    def put(
        self,
        *,
        project_id: UUID,
        approval_id: UUID,
        kind: str,
        content: bytes,
        expected_sha256: str,
    ) -> ArtifactReference:
        self._validate(project_id, approval_id, kind)
        if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_ARTIFACT_BYTES:
            raise ArtifactStoreError("artifact_size_invalid")
        try:
            text = content.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ArtifactStoreError("artifact_must_be_text") from exc
        if "\x00" in text:
            raise ArtifactStoreError("artifact_must_be_text")
        if any(marker.search(content) for marker in SECRET_MARKERS):
            raise ArtifactStoreError("artifact_content_sensitive")
        digest = hashlib.sha256(content).hexdigest()
        if not isinstance(expected_sha256, str) or digest != expected_sha256:
            raise ArtifactStoreError("artifact_digest_mismatch")
        reference = ArtifactReference(project_id, approval_id, kind, digest, len(content))
        target = self._path(reference)
        if not self._write_immutable(target, content):
            self.read(reference)
        return reference

    def put_task(
        self,
        *,
        project_id: UUID,
        task_id: UUID,
        kind: str,
        content: bytes,
        expected_sha256: str,
    ) -> TaskArtifactReference:
        self._validate_task(project_id, task_id, kind)
        if not isinstance(content, bytes) or not 1 <= len(content) <= MAX_ARTIFACT_BYTES:
            raise ArtifactStoreError("artifact_size_invalid")
        try:
            content.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            raise ArtifactStoreError("artifact_must_be_text") from exc
        if b"\x00" in content:
            raise ArtifactStoreError("artifact_must_be_text")
        if any(marker.search(content) for marker in SECRET_MARKERS):
            raise ArtifactStoreError("artifact_content_sensitive")
        digest = hashlib.sha256(content).hexdigest()
        if not isinstance(expected_sha256, str) or digest != expected_sha256:
            raise ArtifactStoreError("artifact_digest_mismatch")
        reference = TaskArtifactReference(project_id, task_id, kind, digest, len(content))
        if not self._write_immutable(self._task_path(reference), content):
            self.read_task(reference)
        return reference

    def read_task(self, reference: TaskArtifactReference) -> bytes:
        self._validate_task(reference.project_id, reference.task_id, reference.kind)
        if (
            len(reference.sha256) != 64
            or any(char not in "0123456789abcdef" for char in reference.sha256)
            or not 1 <= reference.size_bytes <= MAX_ARTIFACT_BYTES
        ):
            raise ArtifactStoreError("invalid_artifact_reference")
        content = self._read_content(self._task_path(reference), expected_sha256=reference.sha256)
        if len(content) != reference.size_bytes:
            raise ArtifactStoreError("artifact_size_changed")
        return content

    def read_task_digest(
        self, *, project_id: UUID, task_id: UUID, kind: str, expected_sha256: str
    ) -> tuple[TaskArtifactReference, bytes]:
        self._validate_task(project_id, task_id, kind)
        if (
            not isinstance(expected_sha256, str)
            or len(expected_sha256) != 64
            or any(char not in "0123456789abcdef" for char in expected_sha256)
        ):
            raise ArtifactStoreError("invalid_artifact_reference")
        reference = TaskArtifactReference(project_id, task_id, kind, expected_sha256, 1)
        content = self._read_content(self._task_path(reference), expected_sha256=expected_sha256)
        return TaskArtifactReference(
            project_id, task_id, kind, expected_sha256, len(content)
        ), content

    def read(self, reference: ArtifactReference) -> bytes:
        self._validate(reference.project_id, reference.approval_id, reference.kind)
        if (
            len(reference.sha256) != 64
            or any(char not in "0123456789abcdef" for char in reference.sha256)
            or not 1 <= reference.size_bytes <= MAX_ARTIFACT_BYTES
        ):
            raise ArtifactStoreError("invalid_artifact_reference")
        stored_reference, content = self.read_digest(
            project_id=reference.project_id,
            approval_id=reference.approval_id,
            kind=reference.kind,
            expected_sha256=reference.sha256,
        )
        if stored_reference.size_bytes != reference.size_bytes:
            raise ArtifactStoreError("artifact_size_changed")
        return content

    def read_digest(
        self, *, project_id: UUID, approval_id: UUID, kind: str, expected_sha256: str
    ) -> tuple[ArtifactReference, bytes]:
        self._validate(project_id, approval_id, kind)
        if (
            not isinstance(expected_sha256, str)
            or len(expected_sha256) != 64
            or any(char not in "0123456789abcdef" for char in expected_sha256)
        ):
            raise ArtifactStoreError("invalid_artifact_reference")
        reference = ArtifactReference(project_id, approval_id, kind, expected_sha256, 1)
        target = self._path(reference)
        try:
            self._reject_symlink_components(target)
            if not target.resolve(strict=True).is_relative_to(self.root):
                raise ArtifactStoreError("artifact_path_unsafe")
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(target, flags)
            with os.fdopen(descriptor, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise ArtifactStoreError("artifact_not_regular_file")
                content = stream.read(MAX_ARTIFACT_BYTES + 1)
        except FileNotFoundError as exc:
            raise ArtifactStoreError("artifact_not_found") from exc
        except OSError as exc:
            raise ArtifactStoreError("artifact_unavailable") from exc
        if len(content) > MAX_ARTIFACT_BYTES:
            raise ArtifactStoreError("artifact_size_changed")
        try:
            text = content.decode("utf-8", errors="strict")
            if "\x00" in text:
                raise ArtifactStoreError("artifact_must_be_text")
        except UnicodeDecodeError as exc:
            raise ArtifactStoreError("artifact_must_be_text") from exc
        if any(marker.search(content) for marker in SECRET_MARKERS):
            raise ArtifactStoreError("artifact_content_sensitive")
        if hashlib.sha256(content).hexdigest() != reference.sha256:
            raise ArtifactStoreError("artifact_digest_changed")
        return ArtifactReference(
            project_id, approval_id, kind, expected_sha256, len(content)
        ), content
