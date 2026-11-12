import stat
import subprocess
from pathlib import Path

import pytest
from no7_api.db_maintenance import create_backup, restore_backup, verify_backup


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


def _dump(path: Path, *, mode: int = 0o600, payload: bytes = b"PGDMP-test-data") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    path.chmod(mode)
    return path


def _succeeding_runner(calls: list):
    def runner(command, **kwargs):
        calls.append(command)
        if "pg_restore" in command:
            kwargs["stdin"].read()
        return subprocess.CompletedProcess(command, 0, stderr=b"")

    return runner


def test_apply_restore_is_one_transaction_so_a_failure_cannot_leave_half_a_database(
    tmp_path: Path,
) -> None:
    dump = _dump(tmp_path / "backup.dump")
    calls: list = []

    assert restore_backup(
        dump, apply=True, confirm_database="no7", runner=_succeeding_runner(calls)
    )
    restore_command = calls[1]
    assert "pg_restore" in restore_command
    assert "--clean" in restore_command
    assert "--exit-on-error" in restore_command
    assert "--single-transaction" in restore_command


def test_validation_only_restore_never_asks_for_a_transaction(tmp_path: Path) -> None:
    dump = _dump(tmp_path / "backup.dump")
    calls: list = []

    assert restore_backup(dump, runner=_succeeding_runner(calls)) is False
    assert len(calls) == 1
    assert "--single-transaction" not in calls[0]


def test_verify_accepts_a_private_custom_archive(tmp_path: Path) -> None:
    path = _dump(tmp_path / "no7.dump")
    calls: list = []
    assert verify_backup(path, runner=_succeeding_runner(calls)) == path
    assert calls and calls[0][-2:] == ["pg_restore", "--list"]


def test_verify_rejects_files_that_are_not_private_custom_archives(tmp_path: Path) -> None:
    calls: list = []
    runner = _succeeding_runner(calls)

    missing = tmp_path / "absent.dump"
    with pytest.raises(ValueError, match="existing regular file"):
        verify_backup(missing, runner=runner)

    symlink = tmp_path / "link.dump"
    symlink.symlink_to(_dump(tmp_path / "target.dump"))
    with pytest.raises(ValueError, match="existing regular file"):
        verify_backup(symlink, runner=runner)

    empty = _dump(tmp_path / "empty.dump", payload=b"")
    with pytest.raises(ValueError, match="empty"):
        verify_backup(empty, runner=runner)

    wrong_format = _dump(tmp_path / "plain.dump", payload=b"-- SQL dump\n")
    with pytest.raises(ValueError, match="custom-format archive"):
        verify_backup(wrong_format, runner=runner)

    readable = _dump(tmp_path / "loose.dump", mode=0o644)
    with pytest.raises(ValueError, match="readable by group or others"):
        verify_backup(readable, runner=runner)

    # None of the local rejections reached the container.
    assert calls == []


def test_verify_surfaces_archive_failures_and_timeouts(tmp_path: Path) -> None:
    path = _dump(tmp_path / "no7.dump")

    def failing_runner(command, **kwargs):
        kwargs["stdin"].read()
        return subprocess.CompletedProcess(command, 1, stderr=b"not an archive")

    with pytest.raises(ValueError, match="archive validation failed"):
        verify_backup(path, runner=failing_runner)

    def timing_out_runner(command, **kwargs):
        raise subprocess.TimeoutExpired(cmd=command, timeout=300)

    with pytest.raises(ValueError, match="timed out"):
        verify_backup(path, runner=timing_out_runner)


def test_verify_command_reports_success_and_failure(tmp_path: Path, capsys) -> None:
    import importlib.util

    script = Path(__file__).resolve().parents[3] / "scripts" / "db_maintenance.py"
    spec = importlib.util.spec_from_file_location("no7_db_maintenance_cli", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    path = _dump(tmp_path / "no7.dump")
    calls: list = []
    monkeypatch_runner = _succeeding_runner(calls)
    module.verify_backup = lambda source: __import__(
        "no7_api.db_maintenance", fromlist=["verify_backup"]
    ).verify_backup(source, runner=monkeypatch_runner)

    assert module.main(["verify", str(path)]) == 0
    assert "Backup verified" in capsys.readouterr().out

    path.write_bytes(b"-- plain SQL\n")
    path.chmod(0o600)
    assert module.main(["verify", str(path)]) == 2
    assert "Database maintenance failed" in capsys.readouterr().err


def test_audit_age_is_read_only_and_parses_four_numbers() -> None:
    from no7_api import db_maintenance

    seen: list[list[str]] = []

    def runner(command, **kwargs):
        seen.append(command)
        assert kwargs["capture_output"] is True
        return subprocess.CompletedProcess(
            command, 0, stdout="1200|300|2024-01-05|2026-11-09\n", stderr=""
        )

    report = db_maintenance.audit_age(older_than_days=365, runner=runner)

    assert report == {
        "total": "1200",
        "older_than_days": "365",
        "older_than_cutoff": "300",
        "oldest": "2024-01-05",
        "newest": "2026-11-09",
    }
    command = seen[0]
    assert command[:2] == ["docker", "compose"]
    assert str(db_maintenance.REPO_ROOT) in command
    assert "psql" in command
    # The query only reads; the cutoff travels as a psql variable, not as formatted SQL.
    sql = next(part for part in command if part.startswith("--command="))
    assert sql.count("audit_logs") == 1
    assert "DELETE" not in sql.upper() and "UPDATE" not in sql.upper()
    assert "--set=days=365" in command


def test_audit_age_rejects_a_bad_cutoff_and_surfaces_failures() -> None:
    from no7_api import db_maintenance

    with pytest.raises(ValueError, match="at least 1"):
        db_maintenance.audit_age(older_than_days=0, runner=lambda *a, **k: None)

    def failing_runner(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 1, stdout="", stderr="could not connect to server"
        )

    with pytest.raises(RuntimeError, match="could not connect to server"):
        db_maintenance.audit_age(runner=failing_runner)

    def odd_runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout="only-one-field\n", stderr="")

    with pytest.raises(RuntimeError, match="unexpected shape"):
        db_maintenance.audit_age(runner=odd_runner)


def test_the_retention_plan_is_read_only_and_totals_its_buckets() -> None:
    from no7_api import db_maintenance

    seen: list[list[str]] = []

    def runner(command, **kwargs):
        seen.append(command)
        assert kwargs["capture_output"] is True
        # A real psql answer: month | resource_type | rows | rows with a request_id.
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=("2024-01-01|tenant|40|38\n2024-01-01|project|60|59\n2024-02-01|tenant|5|0\n"),
            stderr="",
        )

    plan = db_maintenance.audit_retention_plan(older_than_days=365, runner=runner)

    assert plan["older_than_days"] == "365"
    assert plan["buckets"] == 3
    assert plan["rows"] == "105"
    assert plan["with_request_id"] == "97"
    assert plan["months"][0] == {
        "month": "2024-01-01",
        "resource_type": "tenant",
        "rows": "40",
        "with_request_id": "38",
    }

    command = seen[0]
    assert "psql" in command
    assert "--set=days=365" in command
    sql = next(part for part in command if part.startswith("--command=")).upper()
    for verb in ("DELETE", "UPDATE", "DROP", "TRUNCATE", "INSERT"):
        assert verb not in sql, verb
    # The decision needs shape, not just a total: month and subject are grouped.
    assert "DATE_TRUNC" in sql
    assert "RESOURCE_TYPE" in sql
    assert "REQUEST_ID" in sql


def test_the_retention_plan_rejects_a_bad_cutoff_and_surfaces_failures() -> None:
    from no7_api import db_maintenance

    with pytest.raises(ValueError, match="at least 1"):
        db_maintenance.audit_retention_plan(older_than_days=0, runner=lambda *a, **k: None)

    def failing_runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="permission denied")

    with pytest.raises(RuntimeError, match="permission denied"):
        db_maintenance.audit_retention_plan(runner=failing_runner)

    def odd_runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout="2024-01-01|tenant|40\n", stderr="")

    with pytest.raises(RuntimeError, match="unexpected shape"):
        db_maintenance.audit_retention_plan(runner=odd_runner)

    def text_runner(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 0, stdout="2024-01-01|tenant|many|1\n", stderr=""
        )

    with pytest.raises(RuntimeError, match="non-numeric"):
        db_maintenance.audit_retention_plan(runner=text_runner)


def test_the_retention_plan_command_prints_buckets_and_says_nothing_was_deleted(
    capsys, monkeypatch
) -> None:
    module = load_cli()

    monkeypatch.setattr(
        module,
        "audit_retention_plan",
        lambda older_than_days: {
            "older_than_days": str(older_than_days),
            "buckets": 1,
            "rows": "100",
            "with_request_id": "97",
            "months": [
                {
                    "month": "2024-01-01",
                    "resource_type": "tenant",
                    "rows": "100",
                    "with_request_id": "97",
                }
            ],
        },
    )

    assert module.main(["audit-retention-plan", "--older-than-days", "400"]) == 0
    out = capsys.readouterr().out
    assert "rows=100" in out and "with_request_id=97" in out
    assert "2024-01-01" in out and "tenant" in out
    assert "Read-only: nothing was deleted" in out


def load_cli():
    import importlib.util

    script = Path(__file__).resolve().parents[3] / "scripts" / "db_maintenance.py"
    spec = importlib.util.spec_from_file_location("no7_db_maintenance_cli_plan", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _drill_runner(
    calls: list,
    *,
    live=(10, 4, 300),
    scratch=(10, 4, 300),
    restore_exit=0,
    revision_live="20261110_07",
    revision_scratch="20261110_07",
):
    """Answer like psql/pg_restore would during a drill, recording every command."""

    def runner(command, **kwargs):
        calls.append((command, kwargs))
        joined = " ".join(command)
        if "--command=CREATE DATABASE" in joined:
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        if "--command=DROP DATABASE" in joined:
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        if "psql" in command and "SELECT" in joined:
            database = next(part for part in command if part.startswith("--dbname="))
            if "version_num" in joined:
                revision = revision_live if database.endswith("=no7") else revision_scratch
                if revision is None:
                    return subprocess.CompletedProcess(
                        command, 1, stdout="", stderr="psql: error: relation does not exist"
                    )
                return subprocess.CompletedProcess(command, 0, stdout=revision + "\n", stderr="")
            counts = live if database.endswith("=no7") else scratch
            return subprocess.CompletedProcess(
                command, 0, stdout="|".join(str(value) for value in counts) + "\n", stderr=""
            )
        if "pg_restore" in command:
            return subprocess.CompletedProcess(
                command,
                restore_exit,
                stdout=b"",
                stderr=b"pg_restore: error" if restore_exit else b"",
            )
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    return runner


def test_the_restore_drill_restores_into_a_scratch_database_and_compares_counts(
    tmp_path: Path,
) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")
    calls: list = []

    report = db_maintenance.restore_drill(backup=backup, runner=_drill_runner(calls))

    assert report["matched"] is True
    assert report["live"] == {"tenants": 10, "projects": 4, "audit_logs": 300}
    assert report["restored"] == report["live"]
    assert report["scratch_database"] == "no7_restore_drill"

    commands = [" ".join(call[0]) for call in calls]
    # The live database is only read: no pg_restore may target it.
    restores = [command for command in commands if "pg_restore" in command]
    assert restores, commands
    assert all("--dbname=no7_restore_drill" in command for command in restores)
    assert all(
        "--dbname=no7 " not in command and not command.endswith("--dbname=no7")
        for command in restores
    )
    # Create and drop both happen on the live connection (a database cannot be dropped from itself).
    assert any("CREATE DATABASE" in command and "--dbname=no7" in command for command in commands)
    assert sum("DROP DATABASE IF EXISTS" in command for command in commands) >= 2


def test_the_restore_drill_refuses_an_empty_database(tmp_path: Path) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")
    calls: list = []

    with pytest.raises(RuntimeError, match="live database is empty"):
        db_maintenance.restore_drill(backup=backup, runner=_drill_runner(calls, live=(0, 0, 0)))
    # Nothing was created or restored: the refusal happens before any write.
    assert not any("CREATE DATABASE" in " ".join(call[0]) for call in calls)


def test_the_restore_drill_drops_the_scratch_database_even_when_the_restore_fails(
    tmp_path: Path,
) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")
    calls: list = []

    with pytest.raises(RuntimeError, match="pg_restore failed during the drill"):
        db_maintenance.restore_drill(backup=backup, runner=_drill_runner(calls, restore_exit=1))

    drops = [command for command, _ in calls if "DROP DATABASE IF EXISTS" in " ".join(command)]
    assert len(drops) == 2, [command for command, _ in calls]


def test_the_restore_drill_reports_a_mismatch_instead_of_claiming_success(tmp_path: Path) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")
    calls: list = []

    report = db_maintenance.restore_drill(
        backup=backup, runner=_drill_runner(calls, scratch=(9, 4, 300))
    )

    assert report["matched"] is False
    assert report["restored"] == {"tenants": 9, "projects": 4, "audit_logs": 300}


def test_the_restore_drill_command_exits_non_zero_on_a_mismatch(capsys, monkeypatch) -> None:
    module = load_cli()

    monkeypatch.setattr(
        module,
        "restore_drill",
        lambda backup: {
            "backup": "/backups/no7.dump",
            "database": "no7",
            "scratch_database": "no7_restore_drill",
            "live": {"tenants": 10, "projects": 4, "audit_logs": 300},
            "restored": {"tenants": 9, "projects": 4, "audit_logs": 300},
            "matched": False,
            "live_revision": "20261110_07",
            "restored_revision": "20261110_07",
            "schema_matched": True,
        },
    )

    assert module.main(["restore-drill"]) == 1
    captured = capsys.readouterr()
    assert "Row counts differ" in captured.err
    assert "no7_restore_drill" in captured.out

    monkeypatch.setattr(
        module,
        "restore_drill",
        lambda backup: {
            "backup": "/backups/no7.dump",
            "database": "no7",
            "scratch_database": "no7_restore_drill",
            "live": {"tenants": 10, "projects": 4, "audit_logs": 300},
            "restored": {"tenants": 10, "projects": 4, "audit_logs": 300},
            "matched": True,
            "live_revision": "20261110_07",
            "restored_revision": "20261110_07",
            "schema_matched": True,
        },
    )

    assert module.main(["restore-drill"]) == 0
    assert "Row counts match" in capsys.readouterr().out


def _drill_report(*, matched: bool = True) -> dict:
    return {
        "backup": "/backups/no7-manual.dump",
        "database": "no7",
        "scratch_database": "no7_restore_drill",
        "live": {"tenants": 10, "projects": 4, "audit_logs": 300},
        "restored": {"tenants": 10 if matched else 9, "projects": 4, "audit_logs": 300},
        "matched": matched,
        "live_revision": "20261110_07",
        "restored_revision": "20261110_07",
        "schema_matched": True,
    }


def test_the_drill_report_is_a_private_json_file_with_the_counts(tmp_path: Path) -> None:
    import json
    from datetime import UTC, datetime

    module = load_cli()
    target = tmp_path / "evidence" / "drill-2026-11-10.json"
    target.parent.mkdir()

    written = module.write_drill_report(
        _drill_report(), target, now=datetime(2026, 11, 10, 12, 34, 56, tzinfo=UTC)
    )

    assert written == target
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    document = json.loads(target.read_text(encoding="utf-8"))
    assert document["report_version"] == 1
    assert document["tool"] == "scripts/db_maintenance.py restore-drill"
    assert document["recorded_at"] == "2026-11-10T12:34:56+00:00"
    assert document["backup"] == "/backups/no7-manual.dump"
    assert document["live"] == {"tenants": 10, "projects": 4, "audit_logs": 300}
    assert document["matched"] is True
    # The evidence file is a single pretty-printed JSON object ending in a newline.
    assert target.read_text(encoding="utf-8").endswith("}\n")


def test_the_drill_report_never_overwrites_earlier_evidence(tmp_path: Path) -> None:
    module = load_cli()
    target = tmp_path / "drill.json"
    module.write_drill_report(_drill_report(matched=False), target)
    original = target.read_text(encoding="utf-8")

    with pytest.raises(FileExistsError):
        module.write_drill_report(_drill_report(), target)

    assert target.read_text(encoding="utf-8") == original
    assert '"matched": false' in original
    assert list(tmp_path.iterdir()) == [target]


def test_the_drill_command_records_a_mismatch_as_evidence(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    module = load_cli()
    monkeypatch.setattr(module, "restore_drill", lambda backup: _drill_report(matched=False))
    target = tmp_path / "drill.json"

    assert module.main(["restore-drill", "--report", str(target)]) == 1

    captured = capsys.readouterr()
    assert "Row counts differ" in captured.err
    assert f"Drill report written: {target}" in captured.out
    assert '"matched": false' in target.read_text(encoding="utf-8")

    # A second run refuses to replace the evidence and says so instead of crashing.
    assert module.main(["restore-drill", "--report", str(target)]) == 2
    refused = capsys.readouterr()
    assert "Database maintenance failed" in refused.err
    assert "FileExistsError" not in refused.err, "the refusal must be explained, not a traceback"
    assert str(target) in refused.err


def _dump(path: Path, *, mode: int = 0o600, payload: bytes = b"PGDMP-inventory") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    path.chmod(mode)
    return path


def test_the_inventory_counts_private_dumps_and_sizes(tmp_path: Path) -> None:
    import os

    from no7_api.db_maintenance import backup_inventory

    older = _dump(tmp_path / "older.dump", payload=b"PGDMP" + b"a" * 10)
    newer = _dump(tmp_path / "newer.dump", payload=b"PGDMP" + b"b" * 20)
    # Explicit mtimes: two files written in the same instant must not make "newest" a coin flip.
    os.utime(older, (1_760_000_000, 1_760_000_000))
    os.utime(newer, (1_760_100_000, 1_760_100_000))
    (tmp_path / "notes.txt").write_text("not a dump", encoding="utf-8")

    inventory = backup_inventory(tmp_path)

    assert inventory["exists"] is True
    assert inventory["count"] == 2
    assert inventory["total_bytes"] == 2 * len(b"PGDMP") + 30
    assert inventory["ignored"] == 1
    assert inventory["oldest"] == "older.dump"
    assert inventory["newest"] == "newer.dump"
    assert inventory["too_open"] == []
    assert inventory["not_archives"] == []
    assert inventory["symlinks"] == []


def test_the_inventory_names_every_dump_that_should_not_be_trusted(tmp_path: Path) -> None:
    from no7_api.db_maintenance import backup_inventory

    _dump(tmp_path / "good.dump")
    _dump(tmp_path / "shared.dump", mode=0o644)
    _dump(tmp_path / "truncated.dump", payload=b"not an archive")
    _dump(tmp_path / "empty.dump", payload=b"")
    target = _dump(tmp_path / "real.dump")
    (tmp_path / "link.dump").symlink_to(target)

    inventory = backup_inventory(tmp_path)

    assert inventory["too_open"] == ["shared.dump"]
    assert inventory["not_archives"] == ["empty.dump", "truncated.dump"]
    assert inventory["symlinks"] == ["link.dump"]
    # The symlink is a finding, not a fifth dump: good, shared, truncated, empty and real.
    assert inventory["count"] == 5


def test_the_inventory_reports_stale_dumps_against_a_given_moment(tmp_path: Path) -> None:
    import os
    from datetime import UTC, datetime, timedelta

    from no7_api.db_maintenance import backup_inventory

    now = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
    fresh = _dump(tmp_path / "fresh.dump")
    stale = _dump(tmp_path / "stale.dump")
    os.utime(fresh, (now.timestamp() - 3600, now.timestamp() - 3600))
    os.utime(stale, ((now - timedelta(days=45)).timestamp(),) * 2)

    inventory = backup_inventory(tmp_path, older_than_days=30, now=now)

    assert inventory["stale"] == ["stale.dump"]
    assert inventory["older_than_days"] == 30
    assert backup_inventory(tmp_path, older_than_days=60, now=now)["stale"] == []
    with pytest.raises(ValueError, match="at least 1"):
        backup_inventory(tmp_path, older_than_days=0, now=now)


def test_the_inventory_of_a_missing_directory_is_empty_not_an_error(tmp_path: Path) -> None:
    from no7_api.db_maintenance import backup_inventory

    inventory = backup_inventory(tmp_path / "not-created-yet")

    assert inventory["exists"] is False
    assert inventory["count"] == 0
    assert inventory["oldest"] is None and inventory["newest"] is None
    assert not list(tmp_path.iterdir())


def test_the_inventory_command_fails_only_on_a_real_problem(tmp_path: Path, capsys) -> None:
    module = load_cli()
    _dump(tmp_path / "good.dump")

    assert module.main(["list-backups", "--directory", str(tmp_path)]) == 0
    clean = capsys.readouterr()
    assert "dumps=1" in clean.out
    assert "Read-only" in clean.out
    assert clean.err == ""

    _dump(tmp_path / "shared.dump", mode=0o644)
    assert module.main(["list-backups", "--directory", str(tmp_path)]) == 1
    dirty = capsys.readouterr()
    assert "readable by group or others" in dirty.err
    assert "shared.dump" in dirty.err
    assert "problems" in dirty.err.lower()


def _age_report() -> dict:
    return {
        "older_than_days": 365,
        "total": "4000",
        "older_than_cutoff": "12",
        "oldest": "2023-01-01",
        "newest": "2026-11-10",
    }


def test_the_audit_age_command_can_emit_one_json_object(capsys, monkeypatch) -> None:
    import json

    module = load_cli()
    monkeypatch.setattr(module, "audit_age", lambda older_than_days: _age_report())

    assert module.main(["audit-age", "--json", "--older-than-days", "365"]) == 0

    out = capsys.readouterr().out
    assert out.count("\n") == 1, "a single JSON object on one line, nothing else"
    document = json.loads(out)
    assert document["report_version"] == module.REPORT_VERSION
    assert document["tool"] == "scripts/db_maintenance.py audit-age"
    assert document["read_only"] is True
    assert document["total"] == "4000"
    assert document["older_than_cutoff"] == "12"

    # Without the flag the operator summary is unchanged.
    assert module.main(["audit-age"]) == 0
    summary = capsys.readouterr().out
    assert "audit_logs: total=4000" in summary
    assert "Read-only: nothing was deleted" in summary


def test_the_retention_plan_command_can_emit_one_json_object(capsys, monkeypatch) -> None:
    import json

    module = load_cli()
    monkeypatch.setattr(
        module,
        "audit_retention_plan",
        lambda older_than_days: {
            "older_than_days": str(older_than_days),
            "buckets": 1,
            "rows": "100",
            "with_request_id": "97",
            "months": [
                {
                    "month": "2024-01-01",
                    "resource_type": "tenant",
                    "rows": "100",
                    "with_request_id": "97",
                }
            ],
        },
    )

    assert module.main(["audit-retention-plan", "--json", "--older-than-days", "400"]) == 0

    out = capsys.readouterr().out
    assert out.count("\n") == 1
    document = json.loads(out)
    assert document["report_version"] == module.REPORT_VERSION
    assert document["tool"] == "scripts/db_maintenance.py audit-retention-plan"
    assert document["older_than_days"] == "400"
    assert document["months"][0]["resource_type"] == "tenant"
    assert document["read_only"] is True


def test_the_restore_drill_compares_the_schema_revision_too(tmp_path: Path) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")
    calls: list = []

    report = db_maintenance.restore_drill(backup=backup, runner=_drill_runner(calls))

    assert report["live_revision"] == "20261110_07"
    assert report["restored_revision"] == "20261110_07"
    assert report["schema_matched"] is True
    assert report["matched"] is True
    # Both revisions were read with a read-only statement, on each database in turn.
    revision_queries = [
        " ".join(command)
        for command, _ in calls
        if "psql" in command and "version_num" in " ".join(command)
    ]
    assert len(revision_queries) == 2, revision_queries
    assert any("--dbname=no7 " in query for query in revision_queries)
    assert any("--dbname=no7_restore_drill" in query for query in revision_queries)


def test_the_restore_drill_separates_a_count_mismatch_from_a_schema_mismatch(
    tmp_path: Path,
) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")

    report = db_maintenance.restore_drill(
        backup=backup,
        runner=_drill_runner([], revision_scratch="20261110_06"),
    )

    # Same rows, different migration revision: the counts match and the drill still refuses.
    assert report["matched"] is True
    assert report["schema_matched"] is False
    assert report["restored_revision"] == "20261110_06"


def test_an_unreadable_revision_is_unknown_rather_than_a_crash(tmp_path: Path) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "no7.dump")

    report = db_maintenance.restore_drill(
        backup=backup,
        runner=_drill_runner([], revision_live=None, revision_scratch=None),
    )

    assert report["live_revision"] is None
    assert report["restored_revision"] is None
    # "Unknown" is not "matched": a drill that could not read the revision must not claim it.
    assert report["schema_matched"] is False


def test_the_drill_command_exits_non_zero_when_only_the_schema_differs(capsys, monkeypatch) -> None:
    module = load_cli()
    report = _drill_report()
    report.update({"live_revision": "20261110_07", "restored_revision": "20261110_06"})
    report["schema_matched"] = False
    monkeypatch.setattr(module, "restore_drill", lambda backup: report)

    assert module.main(["restore-drill"]) == 1

    captured = capsys.readouterr()
    assert "Schema revisions differ" in captured.err
    assert "Row counts differ" not in captured.err
    assert "Schema revision: live=20261110_07 restored=20261110_06" in captured.out


def test_the_restore_drill_refuses_an_over_shared_dump_before_creating_anything(
    tmp_path: Path,
) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "shared.dump", mode=0o644)
    calls: list = []

    with pytest.raises(ValueError, match="readable by group or others"):
        db_maintenance.restore_drill(backup=backup, runner=_drill_runner(calls))

    assert calls == [], "a refused dump must not even reach psql or pg_restore"


def test_the_restore_drill_refuses_a_dump_that_is_not_an_archive(tmp_path: Path) -> None:
    from no7_api import db_maintenance

    backup = _dump(tmp_path / "truncated.dump", payload=b"PK\\x03\\x04 not postgres")
    calls: list = []

    with pytest.raises(ValueError, match="not a PostgreSQL custom-format archive"):
        db_maintenance.restore_drill(backup=backup, runner=_drill_runner(calls))

    assert calls == []
    # The refusal happens locally: no DROP/CREATE of the scratch database was attempted.
    assert not any(
        "CREATE DATABASE" in " ".join(call[0]) or "DROP DATABASE" in " ".join(call[0])
        for call in calls
    )


def test_the_inventory_command_can_emit_one_json_object(tmp_path: Path, capsys) -> None:
    import json

    module = load_cli()
    _dump(tmp_path / "good.dump")

    assert module.main(["list-backups", "--directory", str(tmp_path), "--json"]) == 0
    out = capsys.readouterr().out
    assert out.count("\n") == 1, "a single JSON object on one line, nothing else"
    document = json.loads(out)
    assert document["report_version"] == module.REPORT_VERSION
    assert document["tool"] == "scripts/db_maintenance.py list-backups"
    assert document["read_only"] is True
    assert document["count"] == 1
    assert document["problems"] == []


def test_the_inventory_json_still_reports_problems_through_the_exit_code(
    tmp_path: Path, capsys
) -> None:
    import json

    module = load_cli()
    _dump(tmp_path / "shared.dump", mode=0o644)

    assert module.main(["list-backups", "--directory", str(tmp_path), "--json"]) == 1
    captured = capsys.readouterr()
    document = json.loads(captured.out)
    assert document["problems"] == ["too_open"]
    assert document["too_open"] == ["shared.dump"]
    # Machine mode says everything once, in the JSON: no half-human stderr to parse.
    assert captured.err == ""
