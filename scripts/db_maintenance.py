#!/usr/bin/env python3
"""Safe development-only PostgreSQL backup/restore helper for the Compose stack."""

import argparse
import sys
from pathlib import Path

from no7_api.db_maintenance import (
    audit_age,
    audit_retention_plan,
    create_backup,
    restore_backup,
    restore_drill,
    verify_backup,
)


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

    drill = commands.add_parser(
        "restore-drill",
        help="restore a backup into a scratch database and compare row counts (live DB only read)",
    )
    drill.add_argument(
        "--backup",
        type=Path,
        help="dump to restore (default: take a fresh dump first)",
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
    return parser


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
            print(
                "audit_logs: "
                f"total={report['total']} "
                f"older_than_days={report['older_than_days']} "
                f"older_than_cutoff={report['older_than_cutoff']} "
                f"oldest={report['oldest']} newest={report['newest']}"
            )
            print("Read-only: nothing was deleted. See docs/ARCHITECTURE_DECISIONS.md (ADR-006).")
            return 0

        if args.command == "restore-drill":
            report = restore_drill(backup=args.backup)
            print(f"Backup: {report['backup']}")
            print(f"Live database: {report['database']} rows={report['live']}")
            print(f"Restored into: {report['scratch_database']} rows={report['restored']}")
            if not report["matched"]:
                print(
                    "Row counts differ: the backup did NOT reproduce the live database",
                    file=sys.stderr,
                )
                return 1
            print("Row counts match. The scratch database was dropped again.")
            print("Evidence for the backup→restore row: save this output next to the dump path.")
            return 0

        if args.command == "audit-retention-plan":
            plan = audit_retention_plan(older_than_days=args.older_than_days)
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
