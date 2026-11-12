from __future__ import annotations

import os
import stat
import subprocess
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE_FILE = REPO_ROOT / "infra" / "compose.yaml"
ENV_FILE = REPO_ROOT / ".env"
DEFAULT_BACKUP_DIR = REPO_ROOT / "backups"
DATABASE_NAME = "no7"
# Bounded so a stuck client cannot hang an operator session indefinitely.
COMMAND_TIMEOUT_SECONDS = 300.0
# Every pg_dump custom-format archive starts with this magic string.
CUSTOM_ARCHIVE_MAGIC = b"PGDMP"
# A dump may hold personal, project and audit data: private file, private directory.
BACKUP_FILE_MODE = 0o600
BACKUP_DIR_MODE = 0o700
# One transaction per restore: a failure halfway rolls back instead of leaving a half database.
RESTORE_FLAGS = ("--clean", "--if-exists", "--exit-on-error", "--single-transaction")

CommandRunner = Callable[..., subprocess.CompletedProcess]


def _compose_exec(*command: str) -> list[str]:
    return [
        "docker",
        "compose",
        "--project-directory",
        str(REPO_ROOT),
        "--env-file",
        str(ENV_FILE),
        "-f",
        str(COMPOSE_FILE),
        "exec",
        "-T",
        "postgres",
        *command,
    ]


def default_backup_path(now: datetime | None = None) -> Path:
    timestamp = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    return DEFAULT_BACKUP_DIR / f"no7-{timestamp}.dump"


def create_backup(
    destination: Path | None = None,
    *,
    runner: CommandRunner = subprocess.run,
) -> Path:
    """Write a mode-0600 custom-format dump via the development Compose Postgres service."""
    output_path = destination or default_backup_path()
    output_path = output_path.expanduser().absolute()
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing backup: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True, mode=BACKUP_DIR_MODE)
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{output_path.name}.", suffix=".partial", dir=output_path.parent
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "wb") as dump_file:
            try:
                result = runner(
                    _compose_exec(
                        "pg_dump",
                        "--format=custom",
                        "--no-owner",
                        "--no-privileges",
                        "--username=no7",
                        f"--dbname={DATABASE_NAME}",
                    ),
                    stdout=dump_file,
                    stderr=subprocess.PIPE,
                    check=False,
                    timeout=COMMAND_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as error:
                raise RuntimeError("pg_dump timed out; incomplete backup was discarded") from error
            dump_file.flush()
            os.fsync(dump_file.fileno())
        if result.returncode != 0:
            raise RuntimeError("pg_dump failed; incomplete backup was discarded")
        if temp_path.stat().st_size == 0:
            raise RuntimeError("pg_dump produced an empty backup")
        with temp_path.open("rb") as dump_file:
            try:
                validation = runner(
                    _compose_exec("pg_restore", "--list"),
                    stdin=dump_file,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    check=False,
                    timeout=COMMAND_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as error:
                raise RuntimeError(
                    "archive validation timed out; incomplete backup was discarded"
                ) from error
        if validation.returncode != 0:
            raise RuntimeError(
                "pg_dump output failed archive validation; incomplete backup was discarded"
            )
        os.chmod(temp_path, BACKUP_FILE_MODE)
        # Linking is an atomic no-clobber publish; os.replace could overwrite a file
        # created by another process after the initial existence check.
        os.link(temp_path, output_path)
        temp_path.unlink()
        return output_path
    finally:
        temp_path.unlink(missing_ok=True)


# The drill restores into a scratch database, never into the live one. The name is fixed so a stale
# scratch database from an interrupted run is always the thing that gets dropped and recreated.
RESTORE_DRILL_DATABASE = "no7_restore_drill"
# Three numbers that prove the restore carried real content, not an empty schema.
RESTORE_DRILL_COUNT_QUERY = """
SELECT
    (SELECT count(*) FROM tenants),
    (SELECT count(*) FROM projects),
    (SELECT count(*) FROM audit_logs);
"""
RESTORE_DRILL_TABLES = ("tenants", "projects", "audit_logs")
# Matching counts are not enough: a dump taken before a migration can carry the same rows and still
# restore a schema the running code cannot use. Compare the Alembic revision on both sides too.
RESTORE_DRILL_REVISION_QUERY = """
SELECT coalesce((SELECT version_num FROM alembic_version LIMIT 1), 'none');
"""


def _count_rows(database: str, *, runner: CommandRunner = subprocess.run) -> dict[str, int]:
    """Read-only row counts for the three tables a drill compares."""
    result = runner(
        _compose_exec(
            "psql",
            "--username=no7",
            f"--dbname={database}",
            "--no-psqlrc",
            "--quiet",
            "--tuples-only",
            "--field-separator=|",
            "--command=" + RESTORE_DRILL_COUNT_QUERY.strip(),
        ),
        capture_output=True,
        text=True,
        check=False,
        timeout=COMMAND_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        raise RuntimeError(
            f"row count failed for {database}: {message[-1] if message else 'unknown error'}"
        )
    fields = [field.strip() for field in (result.stdout or "").strip().split("|")]
    if len(fields) != len(RESTORE_DRILL_TABLES):
        raise RuntimeError("row count query returned an unexpected shape")
    try:
        return {
            table: int(value) for table, value in zip(RESTORE_DRILL_TABLES, fields, strict=True)
        }
    except ValueError as error:
        raise RuntimeError("row count query returned a non-numeric count") from error


def _schema_revision(database: str, *, runner: CommandRunner = subprocess.run) -> str | None:
    """Read-only Alembic revision of a database, or None when it cannot be read.

    A database that never ran a migration has no `alembic_version` table, and a database restored
    from an unusually old dump may not have one either. That is reported as unknown rather than
    turned into an exception, so the drill still says what it did find.
    """
    result = runner(
        _compose_exec(
            "psql",
            "--username=no7",
            f"--dbname={database}",
            "--no-psqlrc",
            "--quiet",
            "--tuples-only",
            "--command=" + RESTORE_DRILL_REVISION_QUERY.strip(),
        ),
        capture_output=True,
        text=True,
        check=False,
        timeout=COMMAND_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        return None
    revision = (result.stdout or "").strip()
    return revision or None


def restore_drill(
    *,
    backup: Path | None = None,
    runner: CommandRunner = subprocess.run,
) -> dict[str, object]:
    """Prove a backup can be restored, without ever writing to the live database.

    The gap a backup test usually leaves is the one that matters: the archive is valid and the data
    comes back. The drill dumps the database, restores that dump into a scratch database, counts the
    same three tables on both sides and compares them. The live database is only read (the dump and
    the counts); the scratch database is dropped first, recreated, and dropped again afterwards even
    when the restore failed. An empty live database makes the drill meaningless, so it refuses.
    """
    backup_path = (
        backup.expanduser().absolute() if backup is not None else create_backup(runner=runner)
    )
    # The same local checks `verify` runs: refuse a symlink, an over-shared or a truncated dump
    # before the scratch database is dropped or created.
    _require_private_archive(backup_path)

    def run(*command: str, **kwargs: object) -> subprocess.CompletedProcess:
        return runner(_compose_exec(*command), **kwargs)

    def psql(database: str, statement: str) -> subprocess.CompletedProcess:
        return run(
            "psql",
            "--username=no7",
            f"--dbname={database}",
            "--no-psqlrc",
            "--quiet",
            "--command=" + statement,
        )

    live = _count_rows(DATABASE_NAME, runner=runner)
    if sum(live.values()) == 0:
        raise RuntimeError("live database is empty: a drill would prove nothing — seed it first")
    live_revision = _schema_revision(DATABASE_NAME, runner=runner)

    try:
        psql(DATABASE_NAME, f'DROP DATABASE IF EXISTS "{RESTORE_DRILL_DATABASE}"')
        created = psql(DATABASE_NAME, f'CREATE DATABASE "{RESTORE_DRILL_DATABASE}"')
        if created.returncode != 0:
            message = (created.stderr or "").strip().splitlines()
            raise RuntimeError(
                "could not create the scratch database: "
                f"{message[-1] if message else 'unknown error'}"
            )
        with backup_path.open("rb") as dump_file:
            try:
                restored = run(
                    "pg_restore",
                    "--no-owner",
                    "--no-privileges",
                    "--exit-on-error",
                    "--single-transaction",
                    "--username=no7",
                    f"--dbname={RESTORE_DRILL_DATABASE}",
                    stdin=dump_file,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                    timeout=COMMAND_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as error:
                raise RuntimeError("pg_restore timed out during the drill") from error
        if restored.returncode != 0:
            raise RuntimeError("pg_restore failed during the drill; see the restore output")
        scratch = _count_rows(RESTORE_DRILL_DATABASE, runner=runner)
        restored_revision = _schema_revision(RESTORE_DRILL_DATABASE, runner=runner)
    finally:
        # Cleanup runs even when the restore failed, or the next run starts from a half state.
        try:
            psql(DATABASE_NAME, f'DROP DATABASE IF EXISTS "{RESTORE_DRILL_DATABASE}"')
        except (OSError, RuntimeError):
            pass

    matched = live == scratch
    return {
        "backup": str(backup_path),
        "database": DATABASE_NAME,
        "scratch_database": RESTORE_DRILL_DATABASE,
        "live": live,
        "restored": scratch,
        "matched": matched,
        "live_revision": live_revision,
        "restored_revision": restored_revision,
        "schema_matched": live_revision is not None and live_revision == restored_revision,
    }


AUDIT_AGE_QUERY = """
SELECT
    count(*) AS total,
    count(*) FILTER (WHERE created_at < now() - make_interval(days => :days)) AS older_than_cutoff,
    coalesce(min(created_at)::date::text, '-') AS oldest,
    coalesce(max(created_at)::date::text, '-') AS newest
FROM audit_logs;
"""


# The grouping a retention decision needs: how much a cutoff would affect, split by month and by
# subject. Read-only by construction: no DELETE/UPDATE/DROP appears in the statement.
AUDIT_RETENTION_QUERY = """
SELECT
    date_trunc('month', created_at)::date::text AS month,
    coalesce(resource_type, 'none') AS resource_type,
    count(*) AS rows,
    count(*) FILTER (WHERE details ? 'request_id') AS with_request_id
FROM audit_logs
WHERE created_at < now() - make_interval(days => :days)
GROUP BY 1, 2
ORDER BY 1, 2;
"""


def audit_retention_plan(
    *,
    older_than_days: int = 365,
    runner: CommandRunner = subprocess.run,
) -> dict[str, object]:
    """Read-only plan for ADR-006: what a retention cutoff would touch, month by month.

    `audit_age` answers "how many rows are older than N days". A decision also needs shape: which
    months carry the weight, what the rows are about (`resource_type`) and how many still hold a
    `request_id` that ties them to an access-log line. Nothing is deleted, no row content is
    printed, and the cutoff travels as a psql variable, never inside the SQL text.
    """
    if older_than_days < 1:
        raise ValueError("older_than_days must be at least 1")

    try:
        result = runner(
            _compose_exec(
                "psql",
                "--username=no7",
                f"--dbname={DATABASE_NAME}",
                "--no-psqlrc",
                "--quiet",
                "--tuples-only",
                "--field-separator=|",
                "--set=days=" + str(older_than_days),
                "--command=" + AUDIT_RETENTION_QUERY.strip(),
            ),
            capture_output=True,
            text=True,
            check=False,
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("audit retention query timed out") from error
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        raise RuntimeError(
            f"audit retention query failed: {message[-1] if message else 'unknown error'}"
        )

    months: list[dict[str, str]] = []
    for line in (result.stdout or "").splitlines():
        if not line.strip():
            continue
        fields = [field.strip() for field in line.split("|")]
        if len(fields) != 4:
            raise RuntimeError("audit retention query returned an unexpected shape")
        month, resource_type, rows, with_request_id = fields
        months.append(
            {
                "month": month,
                "resource_type": resource_type,
                "rows": rows,
                "with_request_id": with_request_id,
            }
        )

    def total(key: str) -> int:
        try:
            return sum(int(row[key]) for row in months)
        except ValueError as error:
            raise RuntimeError("audit retention query returned a non-numeric count") from error

    return {
        "older_than_days": str(older_than_days),
        "buckets": len(months),
        "rows": str(total("rows")),
        "with_request_id": str(total("with_request_id")),
        "months": months,
    }


def audit_age(
    *,
    older_than_days: int = 365,
    runner: CommandRunner = subprocess.run,
) -> dict[str, str]:
    """Read-only age report for `audit_logs`, so a retention decision can be based on real numbers.

    Nothing is deleted and no row content is printed: the answer is four numbers (total, older than
    the cutoff, oldest date, newest date). It runs inside the development Compose Postgres, which is
    the only place with both the database and the credentials.
    """
    if older_than_days < 1:
        raise ValueError("older_than_days must be at least 1")

    try:
        result = runner(
            _compose_exec(
                "psql",
                "--username=no7",
                f"--dbname={DATABASE_NAME}",
                "--no-psqlrc",
                "--quiet",
                "--tuples-only",
                "--field-separator=|",
                "--set=days=" + str(older_than_days),
                "--command=" + AUDIT_AGE_QUERY.strip(),
            ),
            capture_output=True,
            text=True,
            check=False,
            timeout=COMMAND_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("audit age query timed out") from error
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        raise RuntimeError(f"audit age query failed: {message[-1] if message else 'unknown error'}")

    fields = (result.stdout or "").strip().split("|")
    if len(fields) != 4:
        raise RuntimeError("audit age query returned an unexpected shape")
    total, older, oldest, newest = (field.strip() for field in fields)
    return {
        "total": total,
        "older_than_days": str(older_than_days),
        "older_than_cutoff": older,
        "oldest": oldest,
        "newest": newest,
    }


BACKUP_STALE_AFTER_DAYS = 30


def backup_inventory(
    directory: Path = DEFAULT_BACKUP_DIR,
    *,
    older_than_days: int = BACKUP_STALE_AFTER_DAYS,
    now: datetime | None = None,
) -> dict[str, object]:
    """Read-only inventory of a dump directory: what is there, and what is wrong with it.

    `verify` judges one dump and starts a container; this starts no container, reads nothing but the
    five magic bytes of each dump, and never writes. It exists because the failure that hurts is a
    directory full of dumps where nobody noticed one is world-readable, truncated, or a symlink
    pointing somewhere else. Anything that is neither a `*.dump` regular file nor a symlink is
    counted as ignored.
    """
    if older_than_days < 1:
        raise ValueError("older_than_days must be at least 1")
    root = Path(directory).expanduser().absolute()
    moment = now or datetime.now(UTC)

    stale: list[str] = []
    too_open: list[str] = []
    not_archives: list[str] = []
    unreadable: list[str] = []
    symlinks: list[str] = []
    dumps: list[tuple[str, int, float]] = []  # name, size, mtime
    ignored = 0

    entries = sorted(root.iterdir()) if root.is_dir() else []
    for entry in entries:
        if entry.is_symlink():
            symlinks.append(entry.name)
            continue
        if not entry.is_file() or entry.suffix != ".dump":
            ignored += 1
            continue
        info = entry.stat()
        dumps.append((entry.name, info.st_size, info.st_mtime))
        if stat.S_IMODE(info.st_mode) & 0o077:
            too_open.append(entry.name)
        try:
            with entry.open("rb") as handle:
                head = handle.read(len(CUSTOM_ARCHIVE_MAGIC))
        except OSError:
            unreadable.append(entry.name)
            continue
        if head != CUSTOM_ARCHIVE_MAGIC:
            not_archives.append(entry.name)
        age_days = (moment - datetime.fromtimestamp(info.st_mtime, tz=UTC)).days
        if age_days >= older_than_days:
            stale.append(entry.name)

    oldest = min(dumps, key=lambda item: item[2])[0] if dumps else None
    newest = max(dumps, key=lambda item: item[2])[0] if dumps else None
    return {
        "directory": str(root),
        "exists": root.is_dir(),
        "count": len(dumps),
        "total_bytes": sum(size for _, size, _ in dumps),
        "older_than_days": older_than_days,
        "ignored": ignored,
        "oldest": oldest,
        "newest": newest,
        "stale": sorted(stale),
        "too_open": sorted(too_open),
        "not_archives": sorted(not_archives),
        "unreadable": sorted(unreadable),
        "symlinks": sorted(symlinks),
    }


def _require_private_archive(backup_path: Path) -> None:
    """The cheap local checks: a regular file, mode 600, non-empty, `PGDMP` magic.

    No container is started, so both `verify` and the drill can refuse a symlink, an over-shared or
    a truncated dump before anything is dropped, created or restored.
    """
    if backup_path.is_symlink() or not backup_path.is_file():
        raise ValueError("backup path must be an existing regular file, not a symlink")
    mode = stat.S_IMODE(backup_path.stat().st_mode)
    if mode & (stat.S_IRGRP | stat.S_IROTH):
        raise ValueError(
            f"backup file is readable by group or others (mode {mode:o}); restrict it to 600"
        )
    if backup_path.stat().st_size == 0:
        raise ValueError("backup file is empty")
    with backup_path.open("rb") as dump_file:
        if dump_file.read(len(CUSTOM_ARCHIVE_MAGIC)) != CUSTOM_ARCHIVE_MAGIC:
            raise ValueError("backup file is not a PostgreSQL custom-format archive")


def verify_backup(
    source: Path,
    *,
    runner: CommandRunner = subprocess.run,
) -> Path:
    """Check that an existing dump is a complete, private custom-format archive.

    Ordering matters: the cheap local checks run before the `pg_restore --list` call, so a truncated
    file, a symlink or a world-readable dump is rejected without starting a container.
    """
    backup_path = source.expanduser().absolute()
    _require_private_archive(backup_path)
    with backup_path.open("rb") as dump_file:
        try:
            validation = runner(
                _compose_exec("pg_restore", "--list"),
                stdin=dump_file,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=False,
                timeout=COMMAND_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            raise ValueError("backup validation timed out") from error
    if validation.returncode != 0:
        raise ValueError("backup archive validation failed")
    return backup_path


def restore_backup(
    source: Path,
    *,
    apply: bool = False,
    confirm_database: str | None = None,
    runner: CommandRunner = subprocess.run,
) -> bool:
    """Validate a dump, then optionally restore it destructively into the dev database.

    A restore is a no-op validation unless both ``apply`` and the exact database name are
    supplied. This helper targets only the repository's development Compose database.
    """
    backup_path = source.expanduser().absolute()
    if backup_path.is_symlink() or not backup_path.is_file():
        raise ValueError("backup path must be an existing regular file, not a symlink")
    if apply and confirm_database != DATABASE_NAME:
        raise ValueError(f"destructive restore requires --confirm-database {DATABASE_NAME}")

    with backup_path.open("rb") as dump_file:
        try:
            validation = runner(
                _compose_exec("pg_restore", "--list"),
                stdin=dump_file,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=False,
                timeout=COMMAND_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            raise ValueError("backup validation timed out; database was not changed") from error
    if validation.returncode != 0:
        raise ValueError("backup validation failed; database was not changed")
    if not apply:
        return False

    with backup_path.open("rb") as dump_file:
        try:
            result = runner(
                _compose_exec(
                    "pg_restore",
                    # One transaction: a failure halfway through must leave the database as it
                    # was, not dropped-and-half-restored. The migrations use no CONCURRENTLY index
                    # builds, which is the only thing that would make this impossible.
                    *RESTORE_FLAGS,
                    "--no-owner",
                    "--no-privileges",
                    "--username=no7",
                    f"--dbname={DATABASE_NAME}",
                ),
                stdin=dump_file,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=COMMAND_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired as error:
            raise RuntimeError(
                "pg_restore timed out; inspect the database before retrying"
            ) from error
    if result.returncode != 0:
        raise RuntimeError("pg_restore failed; inspect the database before retrying")
    return True
