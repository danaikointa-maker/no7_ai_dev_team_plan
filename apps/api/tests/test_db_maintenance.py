import stat
import subprocess
from pathlib import Path

import pytest
from no7_api.db_maintenance import create_backup, restore_backup


def test_backup_writes_a_private_custom_dump_atomically(tmp_path: Path) -> None:
    target = tmp_path / "protected" / "no7.dump"

    def fake_runner(command, **kwargs):
        if "pg_dump" in command:
            assert command[command.index("pg_dump") + 1] == "--format=custom"
            kwargs["stdout"].write(b"PGDMP-test-data")
        else:
            assert command[-2:] == ["pg_restore", "--list"]
            assert kwargs["stdin"].read() == b"PGDMP-test-data"
        return subprocess.CompletedProcess(command, 0, stderr=b"")

    result = create_backup(target, runner=fake_runner)

    assert result == target
    assert target.read_bytes() == b"PGDMP-test-data"
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert list(target.parent.iterdir()) == [target]


def test_backup_is_not_published_when_archive_validation_fails(tmp_path: Path) -> None:
    target = tmp_path / "invalid.dump"
    calls = []

    def fake_runner(command, **kwargs):
        calls.append(command)
        if "pg_dump" in command:
            kwargs["stdout"].write(b"not a valid archive")
            return subprocess.CompletedProcess(command, 0, stderr=b"")
        assert kwargs["stdin"].read() == b"not a valid archive"
        return subprocess.CompletedProcess(command, 1, stderr=b"not an archive")

    with pytest.raises(RuntimeError, match="failed archive validation"):
        create_backup(target, runner=fake_runner)

    assert len(calls) == 2
    assert not target.exists()
    assert list(tmp_path.iterdir()) == []


def test_backup_refuses_overwrite_and_removes_partial_output(tmp_path: Path) -> None:
    target = tmp_path / "existing.dump"
    target.write_bytes(b"keep me")
    with pytest.raises(FileExistsError):
        create_backup(target, runner=lambda *_args, **_kwargs: pytest.fail("must not run"))
    assert target.read_bytes() == b"keep me"

    failed_target = tmp_path / "failed.dump"

    def failed_runner(command, *, stdout, **_kwargs):
        stdout.write(b"partial")
        return subprocess.CompletedProcess(command, 1, stderr=b"failure")

    with pytest.raises(RuntimeError, match="incomplete backup was discarded"):
        create_backup(failed_target, runner=failed_runner)
    assert not failed_target.exists()
    assert list(tmp_path.iterdir()) == [target]


def test_backup_does_not_clobber_destination_created_during_dump(tmp_path: Path) -> None:
    target = tmp_path / "raced.dump"

    def racing_runner(command, **kwargs):
        if "pg_dump" in command:
            kwargs["stdout"].write(b"new backup")
            target.write_bytes(b"concurrent file")
        else:
            assert kwargs["stdin"].read() == b"new backup"
        return subprocess.CompletedProcess(command, 0, stderr=b"")

    with pytest.raises(FileExistsError):
        create_backup(target, runner=racing_runner)

    assert target.read_bytes() == b"concurrent file"
    assert list(tmp_path.iterdir()) == [target]


def test_restore_defaults_to_validation_only(tmp_path: Path) -> None:
    dump = tmp_path / "backup.dump"
    dump.write_bytes(b"PGDMP-test-data")
    commands = []

    def fake_runner(command, *, stdin, **_kwargs):
        commands.append(command)
        assert stdin.read() == b"PGDMP-test-data"
        return subprocess.CompletedProcess(command, 0, stderr=b"")

    assert restore_backup(dump, runner=fake_runner) is False
    assert len(commands) == 1
    assert "--list" in commands[0]
    assert "--clean" not in commands[0]


def test_restore_requires_explicit_target_and_apply_confirmation(tmp_path: Path) -> None:
    dump = tmp_path / "backup.dump"
    dump.write_bytes(b"PGDMP-test-data")
    calls = []

    def fake_runner(command, *, stdin, **_kwargs):
        calls.append(command)
        assert stdin.read() == b"PGDMP-test-data"
        return subprocess.CompletedProcess(command, 0, stderr=b"")

    with pytest.raises(ValueError, match="requires --confirm-database no7"):
        restore_backup(dump, apply=True, runner=fake_runner)
    assert calls == []

    with pytest.raises(ValueError, match="requires --confirm-database no7"):
        restore_backup(dump, apply=True, confirm_database="production", runner=fake_runner)
    assert calls == []

    assert restore_backup(dump, apply=True, confirm_database="no7", runner=fake_runner) is True
    assert len(calls) == 2
    assert "--list" in calls[0]
    assert "--clean" in calls[1]
    assert "--exit-on-error" in calls[1]


def test_restore_rejects_invalid_backup_without_modifying_database(tmp_path: Path) -> None:
    dump = tmp_path / "invalid.dump"
    dump.write_bytes(b"not a postgres archive")
    calls = []

    def failed_validation(command, **_kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, stderr=b"not an archive")

    with pytest.raises(ValueError, match="database was not changed"):
        restore_backup(
            dump,
            apply=True,
            confirm_database="no7",
            runner=failed_validation,
        )
    assert len(calls) == 1
    assert "--clean" not in calls[0]


def test_restore_rejects_missing_paths_and_symlinks(tmp_path: Path) -> None:
    missing = tmp_path / "missing.dump"
    with pytest.raises(ValueError, match="regular file"):
        restore_backup(missing, runner=lambda *_args, **_kwargs: pytest.fail("must not run"))

    real_dump = tmp_path / "real.dump"
    real_dump.write_bytes(b"PGDMP")
    link = tmp_path / "link.dump"
    link.symlink_to(real_dump)
    with pytest.raises(ValueError, match="not a symlink"):
        restore_backup(link, runner=lambda *_args, **_kwargs: pytest.fail("must not run"))


def test_backup_discards_partial_output_when_pg_dump_times_out(tmp_path: Path) -> None:
    target = tmp_path / "timed-out.dump"

    def timing_out_runner(command, *, stdout, timeout, **_kwargs):
        assert timeout == 300.0
        stdout.write(b"partial dump")
        raise subprocess.TimeoutExpired(command, timeout)

    with pytest.raises(RuntimeError, match="pg_dump timed out"):
        create_backup(target, runner=timing_out_runner)

    assert not target.exists()
    assert list(tmp_path.iterdir()) == []


def test_backup_is_not_published_when_archive_validation_times_out(tmp_path: Path) -> None:
    target = tmp_path / "validation-timeout.dump"

    def timing_out_runner(command, *, timeout, **kwargs):
        assert timeout == 300.0
        if "pg_dump" in command:
            kwargs["stdout"].write(b"PGDMP-test-data")
            return subprocess.CompletedProcess(command, 0, stderr=b"")
        raise subprocess.TimeoutExpired(command, timeout)

    with pytest.raises(RuntimeError, match="archive validation timed out"):
        create_backup(target, runner=timing_out_runner)

    assert not target.exists()
    assert list(tmp_path.iterdir()) == []


def test_restore_validation_timeout_leaves_database_untouched(tmp_path: Path) -> None:
    dump = tmp_path / "backup.dump"
    dump.write_bytes(b"PGDMP-test-data")
    calls = []

    def timing_out_runner(command, *, timeout, **_kwargs):
        calls.append(command)
        assert timeout == 300.0
        raise subprocess.TimeoutExpired(command, timeout)

    with pytest.raises(ValueError, match="validation timed out; database was not changed"):
        restore_backup(dump, apply=True, confirm_database="no7", runner=timing_out_runner)

    assert len(calls) == 1
    assert "--clean" not in calls[0]


def test_restore_apply_timeout_reports_recovery_step(tmp_path: Path) -> None:
    dump = tmp_path / "backup.dump"
    dump.write_bytes(b"PGDMP-test-data")
    calls = []

    def timing_out_runner(command, *, timeout, **kwargs):
        calls.append(command)
        assert timeout == 300.0
        if "--list" in command:
            assert kwargs["stdin"].read() == b"PGDMP-test-data"
            return subprocess.CompletedProcess(command, 0, stderr=b"")
        raise subprocess.TimeoutExpired(command, timeout)

    with pytest.raises(RuntimeError, match="pg_restore timed out"):
        restore_backup(dump, apply=True, confirm_database="no7", runner=timing_out_runner)

    assert len(calls) == 2
    assert "--clean" in calls[1]
