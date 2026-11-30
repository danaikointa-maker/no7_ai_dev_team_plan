from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest
from no7_api.artifact_store import (
    MAX_ARTIFACT_BYTES,
    ArtifactReference,
    ArtifactStoreError,
    ImmutableArtifactStore,
)


def put(store: ImmutableArtifactStore, content: bytes = b"diff --git a/a b/a\n"):
    return store.put(
        project_id=uuid4(),
        approval_id=uuid4(),
        kind="patch",
        content=content,
        expected_sha256=sha256(content).hexdigest(),
    )


def test_artifact_is_content_addressed_and_read_verifies_digest(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    reference = put(store)

    assert store.read(reference) == b"diff --git a/a b/a\n"
    assert (
        store.put(
            project_id=reference.project_id,
            approval_id=reference.approval_id,
            kind=reference.kind,
            content=b"diff --git a/a b/a\n",
            expected_sha256=reference.sha256,
        )
        == reference
    )
    assert len(list((tmp_path / "artifacts").rglob(reference.sha256))) == 1


def test_artifact_rejects_digest_changes_size_and_non_text(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    with pytest.raises(ArtifactStoreError, match="artifact_digest_mismatch"):
        store.put(
            project_id=uuid4(),
            approval_id=uuid4(),
            kind="patch",
            content=b"patch",
            expected_sha256="0" * 64,
        )
    with pytest.raises(ArtifactStoreError, match="artifact_size_invalid"):
        store.put(
            project_id=uuid4(),
            approval_id=uuid4(),
            kind="patch",
            content=b"x" * (MAX_ARTIFACT_BYTES + 1),
            expected_sha256=sha256(b"x" * (MAX_ARTIFACT_BYTES + 1)).hexdigest(),
        )
    with pytest.raises(ArtifactStoreError, match="artifact_must_be_text"):
        store.put(
            project_id=uuid4(),
            approval_id=uuid4(),
            kind="patch",
            content=b"\xff",
            expected_sha256=sha256(b"\xff").hexdigest(),
        )


def test_artifact_rejects_private_key_and_provider_token_markers(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    for content in (
        b"-----BEGIN OPENSSH PRIVATE KEY-----\nredacted\n",
        b"example token=ghp_" + b"a" * 32,
    ):
        with pytest.raises(ArtifactStoreError, match="artifact_content_sensitive"):
            store.put(
                project_id=uuid4(),
                approval_id=uuid4(),
                kind="evidence",
                content=content,
                expected_sha256=sha256(content).hexdigest(),
            )


def test_artifact_kind_reference_and_root_are_restricted(tmp_path: Path):
    with pytest.raises(ArtifactStoreError, match="artifact_root_must_be_absolute"):
        ImmutableArtifactStore("relative/path")
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    with pytest.raises(ArtifactStoreError, match="invalid_artifact_kind"):
        store.put(
            project_id=uuid4(),
            approval_id=uuid4(),
            kind="../../secret",
            content=b"x",
            expected_sha256=sha256(b"x").hexdigest(),
        )


def test_artifact_refuses_changed_content_and_untrusted_reference(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    reference = put(store)
    store._path(reference).write_bytes(b"tampered")
    with pytest.raises(ArtifactStoreError, match="artifact_digest_changed"):
        store.read(reference)

    invalid = ArtifactReference(
        project_id=reference.project_id,
        approval_id=reference.approval_id,
        kind="patch",
        sha256="../" + "0" * 61,
        size_bytes=1,
    )
    with pytest.raises(ArtifactStoreError, match="invalid_artifact_reference"):
        store.read(invalid)


def test_artifact_read_does_not_follow_symlinks(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    reference = put(store)
    target = store._path(reference)
    target.unlink()
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    try:
        target.symlink_to(outside)
    except OSError as exc:
        pytest.skip(f"symlink creation unavailable on this runner: {exc}")
    with pytest.raises(ArtifactStoreError, match="artifact_path_unsafe"):
        store.read(reference)


def test_artifact_read_rejects_symlinked_parent_even_inside_root(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    reference = put(store)
    target = store._path(reference)
    content = target.read_bytes()
    target.unlink()

    other_project_dir = store.root / str(uuid4()) / str(uuid4()) / "patch"
    other_project_dir.mkdir(parents=True)
    (other_project_dir / reference.sha256).write_bytes(content)
    target.parent.rmdir()
    try:
        target.parent.symlink_to(other_project_dir, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"directory symlink creation unavailable on this runner: {exc}")
    with pytest.raises(ArtifactStoreError, match="artifact_path_unsafe"):
        store.read(reference)


def test_task_artifact_uses_shared_store_with_a_separate_scope_and_immutability(tmp_path: Path):
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    project_id = uuid4()
    task_id = uuid4()
    content = b"diff --git a/a b/a\n"
    digest = sha256(content).hexdigest()

    reference = store.put_task(
        project_id=project_id,
        task_id=task_id,
        kind="patch",
        content=content,
        expected_sha256=digest,
    )

    assert store.read_task(reference) == content
    loaded, actual = store.read_task_digest(
        project_id=project_id,
        task_id=task_id,
        kind="patch",
        expected_sha256=digest,
    )
    assert loaded == reference
    assert actual == content
    assert store._task_path(reference).is_file()
    assert not store._path(
        ArtifactReference(project_id, task_id, "patch", digest, len(content))
    ).exists()

    with pytest.raises(ArtifactStoreError, match="artifact_digest_mismatch"):
        store.put_task(
            project_id=project_id,
            task_id=task_id,
            kind="patch",
            content=b"different",
            expected_sha256=digest,
        )


def test_task_artifact_migration_adds_manifest_and_guards_nonempty_downgrade(tmp_path: Path):
    import importlib.util

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, inspect, text

    migration_path = (
        Path(__file__).resolve().parents[3]
        / "infra/migrations/versions/20261130_17_office_task_artifacts.py"
    )
    spec = importlib.util.spec_from_file_location("office_task_artifacts", migration_path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = create_engine("sqlite:///" + str(tmp_path / "task-artifacts.db"))
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE office_tasks (id INTEGER PRIMARY KEY)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        assert "artifact_manifest" in {
            column["name"] for column in inspect(connection).get_columns("office_tasks")
        }

        connection.execute(
            text("INSERT INTO office_tasks (artifact_manifest) VALUES (:manifest)"),
            {"manifest": '{"patch":{"sha256":"' + "a" * 64 + '"}}'},
        )
        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(RuntimeError, match="resolve task artifact manifests"):
                migration.downgrade()
        assert "artifact_manifest" in {
            column["name"] for column in inspect(connection).get_columns("office_tasks")
        }

        connection.execute(text("DELETE FROM office_tasks"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
        assert "artifact_manifest" not in {
            column["name"] for column in inspect(connection).get_columns("office_tasks")
        }
    engine.dispose()
