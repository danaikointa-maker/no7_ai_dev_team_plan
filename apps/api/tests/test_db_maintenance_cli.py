import importlib.util
from pathlib import Path

CLI_PATH = Path(__file__).resolve().parents[3] / "scripts" / "db_maintenance.py"
CLI_SPEC = importlib.util.spec_from_file_location("db_maintenance_cli", CLI_PATH)
assert CLI_SPEC is not None and CLI_SPEC.loader is not None
cli = importlib.util.module_from_spec(CLI_SPEC)
CLI_SPEC.loader.exec_module(cli)


def test_restore_cli_defaults_to_validation_only(monkeypatch, tmp_path: Path, capsys) -> None:
    backup = tmp_path / "backup.dump"
    calls = []

    def fake_restore(source, *, apply, confirm_database):
        calls.append((source, apply, confirm_database))
        return False

    monkeypatch.setattr(cli, "restore_backup", fake_restore)

    assert cli.main(["restore", str(backup)]) == 0
    assert calls == [(backup, False, None)]
    assert "Backup validated only" in capsys.readouterr().out


def test_restore_cli_forwards_explicit_destructive_confirmation(
    monkeypatch, tmp_path: Path, capsys
) -> None:
    backup = tmp_path / "backup.dump"
    calls = []

    def fake_restore(source, *, apply, confirm_database):
        calls.append((source, apply, confirm_database))
        return True

    monkeypatch.setattr(cli, "restore_backup", fake_restore)

    assert (
        cli.main(
            [
                "restore",
                str(backup),
                "--apply",
                "--confirm-database",
                "no7",
            ]
        )
        == 0
    )
    assert calls == [(backup, True, "no7")]
    assert "Development database restored" in capsys.readouterr().out


def test_cli_reports_backup_errors_without_traceback(monkeypatch, capsys) -> None:
    def fail_backup(_destination):
        raise FileExistsError("destination exists")

    monkeypatch.setattr(cli, "create_backup", fail_backup)

    assert cli.main(["backup"]) == 2
    error = capsys.readouterr().err
    assert "Database maintenance failed: destination exists" in error
    assert "Traceback" not in error
