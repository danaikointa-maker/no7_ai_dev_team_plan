#!/usr/bin/env python3
"""Safe development-only PostgreSQL backup/restore helper for the Compose stack."""

import argparse
import sys
from pathlib import Path

from no7_api.db_maintenance import create_backup, restore_backup, verify_backup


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "backup":
            path = create_backup(args.output)
            print(f"Development database backup created: {path}")
            print("This file may contain personal/project data; keep it private and out of Git.")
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
