#!/usr/bin/env python3
"""Safe development-only PostgreSQL backup/restore helper for the Compose stack."""

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from no7_api.db_maintenance import (
    BACKUP_STALE_AFTER_DAYS,
    DEFAULT_BACKUP_DIR,
    audit_age,
    audit_retention_plan,
    backup_inventory,
    create_backup,
    restore_backup,
    restore_drill,
    verify_backup,
)

# The drill report is evidence an operator keeps next to the dump, outside Git.
DRILL_REPORT_VERSION = 1
# The read-only reports are also machine-readable, so a decision input can be filed verbatim.
REPORT_VERSION = 1


# What each inventory problem means, in the words an operator needs.
KEY_LABELS = {
    "too_open": "readable by group or others (mode must be 600)",
    "not_archives": "not a PostgreSQL custom-format archive",
    "unreadable": "could not be read",
    "symlinks": "symlink, not a dump written by this tool",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    backup = commands.add_parser("backup", help="write a custom-format dump to a protected file")
    backup.add_argument(
        "--output",
        type=Path,
        help="destination (default: backups/no7-<UTC timestamp>.dump)",
    )

    verify = commands.add_parser(
        "verify", help="check an existing dump: regular file, mode 600, non-empty, valid archive"
    )
    verify.add_argument("backup", type=Path, help="custom-format dump to check")

    restore = commands.add_parser("restore", help="validate or restore a dump")
    restore.add_argument("backup", type=Path, help="custom-format dump to validate/restore")
    restore.add_argument(
        "--apply",
        action="store_true",
        help="perform the destructive restore (without this, only validate the dump)",
    )
    restore.add_argument(
        "--confirm-database",
        help="must exactly match 'no7' to authorize a destructive dev-database restore",
    )

    age = commands.add_parser(
        "audit-age",
        help="read-only count of audit rows older than a cutoff (no rows are deleted or printed)",
    )
    age.add_argument(
        "--older-than-days",
        type=int,
        default=365,
        help="cutoff in days, at least 1 (default: 365)",
    )
    age.add_argument(
        "--json",
        action="store_true",
        help="print one JSON object instead of the operator summary (for a ticket or a script)",
    )

    inventory = commands.add_parser(
        "list-backups",
        help="read-only inventory of the dump directory (no container, nothing changed)",
    )
    inventory.add_argument(
        "--directory",
        type=Path,
        default=DEFAULT_BACKUP_DIR,
        help=f"directory to inspect (default: {DEFAULT_BACKUP_DIR})",
    )
    inventory.add_argument(
        "--older-than-days",
        type=int,
        default=BACKUP_STALE_AFTER_DAYS,
        help=f"report dumps at least this old, at least 1 (default: {BACKUP_STALE_AFTER_DAYS})",
    )
    inventory.add_argument(
        "--json",
        action="store_true",
        help="print one JSON object instead of the summary (the exit code still reports problems)",
    )

    drill = commands.add_parser(
        "restore-drill",
        help="restore a backup into a scratch database and compare row counts (live DB only read)",
    )
    drill.add_argument(
        "--backup",
        type=Path,
        help="dump to restore (default: take a fresh dump first)",
    )
    drill.add_argument(
        "--report",
        type=Path,
        help="write the result to this new JSON file as evidence (mode 0600, never overwritten)",
    )

    plan = commands.add_parser(
        "audit-retention-plan",
        help="read-only month-by-month view of a retention cutoff (deletes nothing)",
    )
    plan.add_argument(
        "--older-than-days",
        type=int,
        default=365,
        help="cutoff in days, at least 1 (default: 365)",
    )
    plan.add_argument(
        "--json",
        action="store_true",
        help="print one JSON object instead of the table (for a ticket or a script)",
    )
    return parser


def _json_document(payload: dict, *, tool: str) -> str:
    """One JSON object for a read-only report: the numbers, which tool said so, and the version."""
    document = {
        "report_version": REPORT_VERSION,
        "tool": tool,
        "read_only": True,
        **payload,
    }
    return json.dumps(document, ensure_ascii=False, sort_keys=True)


def write_drill_report(report: dict, path: Path, *, now: datetime | None = None) -> Path:
    """Write a drill result as JSON evidence, refusing to overwrite an existing file.

    The file is created with `O_EXCL` and mode 0600 in one step, so two operators cannot race
    each other into a half-written report and a second run cannot quietly replace the evidence of
    the first. A mismatch is recorded too — evidence that the backup did not reproduce the
    database is exactly what an operator needs to keep.
    """
    path = Path(path)
    document = {
        "report_version": DRILL_REPORT_VERSION,
        "tool": "scripts/db_maintenance.py restore-drill",
        "recorded_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        **report,
    }
    payload = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(payload)
    return path


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "backup":
            path = create_backup(args.output)
            print(f"Development database backup created: {path}")
            print("This file may contain personal/project data; keep it private and out of Git.")
            return 0

        if args.command == "audit-age":
            report = audit_age(older_than_days=args.older_than_days)
            if args.json:
                print(_json_document(report, tool="scripts/db_maintenance.py audit-age"))
                return 0
            print(
                "audit_logs: "
                f"total={report['total']} "
                f"older_than_days={report['older_than_days']} "
                f"older_than_cutoff={report['older_than_cutoff']} "
                f"oldest={report['oldest']} newest={report['newest']}"
            )
            print("Read-only: nothing was deleted. See docs/ARCHITECTURE_DECISIONS.md (ADR-006).")
            return 0

        if args.command == "list-backups":
            inventory = backup_inventory(args.directory, older_than_days=args.older_than_days)
            problems = [
                key
                for key in ("too_open", "not_archives", "unreadable", "symlinks")
                if inventory[key]
            ]
            if args.json:
                print(
                    _json_document(
                        {**inventory, "problems": problems},
                        tool="scripts/db_maintenance.py list-backups",
                    )
                )
                return 1 if problems else 0
            if not inventory["exists"]:
                print(
                    f"Backup directory does not exist yet: {inventory['directory']} "
                    "(nothing to inspect)"
                )
                return 0
            print(
                f"Backup directory: {inventory['directory']} "
                f"dumps={inventory['count']} bytes={inventory['total_bytes']} "
                f"ignored={inventory['ignored']}"
            )
            print(
                f"oldest={inventory['oldest']} newest={inventory['newest']} "
                f"older_than_days={inventory['older_than_days']}"
            )
            for name in inventory["stale"]:
                print(f"  stale: {name} is at least {inventory['older_than_days']} days old")
            for key in problems:
                print(f"  {KEY_LABELS[key]}: {', '.join(inventory[key])}", file=sys.stderr)
            print("Read-only: nothing was restored, moved, deleted or fixed.")
            if problems:
                print(
                    "Backup directory has problems: fix them before trusting these dumps.",
                    file=sys.stderr,
                )
                return 1
            return 0

        if args.command == "restore-drill":
            report = restore_drill(backup=args.backup)
            print(f"Backup: {report['backup']}")
            print(f"Live database: {report['database']} rows={report['live']}")
            print(f"Restored into: {report['scratch_database']} rows={report['restored']}")
            print(
                f"Schema revision: live={report['live_revision']} "
                f"restored={report['restored_revision']}"
            )
            if args.report is not None:
                written = write_drill_report(report, args.report)
                print(f"Drill report written: {written} (mode 0600, keep it out of Git)")
            if not report["matched"]:
                print(
                    "Row counts differ: the backup did NOT reproduce the live database",
                    file=sys.stderr,
                )
                return 1
            if not report["schema_matched"]:
                print(
                    "Schema revisions differ: the backup restores a different migration revision "
                    "than the live database",
                    file=sys.stderr,
                )
                return 1
            print("Row counts match. The scratch database was dropped again.")
            print("Evidence for the backup→restore row: save this output next to the dump path.")
            return 0

        if args.command == "audit-retention-plan":
            plan = audit_retention_plan(older_than_days=args.older_than_days)
            if args.json:
                print(_json_document(plan, tool="scripts/db_maintenance.py audit-retention-plan"))
                return 0
            print(
                "audit_logs older than "
                f"{plan['older_than_days']} days: rows={plan['rows']} "
                f"with_request_id={plan['with_request_id']} buckets={plan['buckets']}"
            )
            for bucket in plan["months"]:
                print(
                    f"  {bucket['month']}  {bucket['resource_type']:<8} "
                    f"rows={bucket['rows']:>8}  with_request_id={bucket['with_request_id']:>8}"
                )
            print("Read-only: nothing was deleted. See docs/ARCHITECTURE_DECISIONS.md (ADR-006).")
            return 0

        if args.command == "verify":
            path = verify_backup(args.backup)
            print(f"Backup verified: {path}")
            return 0

        restored = restore_backup(
            args.backup,
            apply=args.apply,
            confirm_database=args.confirm_database,
        )
        if restored:
            print(f"Development database restored from {args.backup}")
        else:
            print(f"Backup validated only; database unchanged: {args.backup}")
            print("To overwrite the dev database, rerun with --apply --confirm-database no7")
        return 0
    except (FileExistsError, OSError, RuntimeError, ValueError) as exc:
        print(f"Database maintenance failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
