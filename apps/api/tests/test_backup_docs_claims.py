"""The backup page promises limits and guards a restore drill depends on — pin them to the code.

`docs/DEV_DATABASE_BACKUP.md` is read while someone is about to overwrite a development database, so
its numbers must be the ones the helper enforces: the command timeout, the file mode, the archive
magic, the restore flags and the confirmation string.
"""

from __future__ import annotations

import re
from pathlib import Path

from no7_api.db_maintenance import (
    BACKUP_DIR_MODE,
    BACKUP_FILE_MODE,
    COMMAND_TIMEOUT_SECONDS,
    CUSTOM_ARCHIVE_MAGIC,
    DATABASE_NAME,
    DEFAULT_BACKUP_DIR,
    RESTORE_FLAGS,
    default_backup_path,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKUP_DOC = REPO_ROOT / "docs" / "DEV_DATABASE_BACKUP.md"
MODULE_PATH = REPO_ROOT / "apps" / "api" / "no7_api" / "db_maintenance.py"


def doc() -> str:
    return BACKUP_DOC.read_text(encoding="utf-8")


def test_the_documented_timeout_is_the_command_timeout() -> None:
    quoted = f"{int(COMMAND_TIMEOUT_SECONDS)}-second timeout"

    assert quoted in doc(), f"the page should quote a {quoted}"


def test_the_documented_archive_magic_is_the_validated_one() -> None:
    magic = CUSTOM_ARCHIVE_MAGIC.decode()

    assert f"`{magic}`" in doc(), f"the page should name the {magic} archive magic"


def test_the_documented_file_modes_are_the_ones_enforced() -> None:
    text = doc()

    file_mode = f"{BACKUP_FILE_MODE:04o}"
    dir_mode = f"{BACKUP_DIR_MODE:04o}"

    assert f"`{file_mode}`" in text, f"the page should quote mode {file_mode}"
    assert f"`{dir_mode}`" in text, f"the page should quote directory mode {dir_mode}"


def test_the_documented_restore_flags_are_the_ones_passed_to_pg_restore() -> None:
    text = doc()

    missing = [flag for flag in RESTORE_FLAGS if flag not in text]
    assert not missing, f"restore flags missing from the page: {missing}"


def test_the_documented_confirmation_is_the_confirmation_the_gate_expects() -> None:
    assert f"--confirm-database {DATABASE_NAME}" in doc()


def test_the_documented_default_path_is_the_one_the_helper_writes() -> None:
    path = default_backup_path()

    assert path.parent == DEFAULT_BACKUP_DIR, path
    assert re.fullmatch(r"no7-\d{8}T\d{6}Z\.dump", path.name), path
    destination = f"`{DEFAULT_BACKUP_DIR.name}/no7-"
    assert destination in doc(), "the page should show the default destination"


def test_the_repository_really_ignores_the_backup_directory() -> None:
    ignored = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()

    assert "/backups/" in ignored, "dumps must stay out of Git"
    assert f"ignores `/{DEFAULT_BACKUP_DIR.name}/`" in doc()


def test_the_helper_keeps_the_password_out_of_the_command_line() -> None:
    source = MODULE_PATH.read_text(encoding="utf-8")

    assert '"--env-file"' in source, "the helper must read .env instead of accepting a password"
    assert "--password" not in source and "PGPASSWORD" not in source
    assert "do not accept passwords on the command line" in doc()


def test_the_backup_page_documents_the_restore_drill_and_its_guarantees() -> None:
    text = doc()

    assert "restore-drill" in text
    # The three guarantees a reader must be able to repeat: where it restores, what it compares,
    # and what it never touches.
    assert "no7_restore_drill" in text
    assert "tenants" in text and "projects" in text and "audit_logs" in text
    assert "only read" in text
    assert "exits `1`" in text
    assert "empty database" in text


def test_the_drill_compares_the_tables_the_documentation_names() -> None:
    from no7_api import db_maintenance

    assert db_maintenance.RESTORE_DRILL_TABLES == ("tenants", "projects", "audit_logs")
    assert db_maintenance.RESTORE_DRILL_DATABASE != db_maintenance.DATABASE_NAME
    assert db_maintenance.RESTORE_DRILL_DATABASE in doc()


def test_the_page_lists_every_field_the_drill_report_writes(tmp_path: Path) -> None:
    """A reader must be able to check the evidence file without running the drill first."""
    import importlib.util
    import json

    script = REPO_ROOT / "scripts" / "db_maintenance.py"
    spec = importlib.util.spec_from_file_location("no7_db_maintenance_cli_report", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    target = tmp_path / "drill.json"
    module.write_drill_report(
        {
            "backup": "/backups/no7.dump",
            "database": "no7",
            "scratch_database": "no7_restore_drill",
            "live": {"tenants": 1, "projects": 1, "audit_logs": 1},
            "restored": {"tenants": 1, "projects": 1, "audit_logs": 1},
            "matched": True,
        },
        target,
    )

    text = doc()
    keys = set(json.loads(target.read_text(encoding="utf-8")))
    missing = sorted(key for key in keys if f"`{key}`" not in text)
    assert not missing, f"the backup page never names these report fields: {missing}"
    assert module.DRILL_REPORT_VERSION >= 1
    assert "`report_version`" in text


def test_the_page_documents_the_schema_revision_check() -> None:
    from no7_api import db_maintenance

    assert "alembic_version" in db_maintenance.RESTORE_DRILL_REVISION_QUERY
    assert "alembic_version" in doc()
    for field in ("live_revision", "restored_revision", "schema_matched"):
        assert f"`{field}`" in doc(), f"the backup page never names `{field}`"
