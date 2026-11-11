#!/usr/bin/env python3
"""Read-only onboarding report: validate .no7/project.yaml and inspect a repository.

Nothing is cloned, checked out, written, or executed. Test commands declared in the
manifest are reported as data only.
"""

import argparse
import json
import sys
from pathlib import Path

from no7_api.onboarding import build_onboarding_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repository",
        required=True,
        type=Path,
        help="approved repository directory to inspect (never modified)",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="manifest path (default: <repository>/.no7/project.yaml)",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="print the report as a single JSON line for operator scripts",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = build_onboarding_report(args.repository, args.manifest)
    except ValueError as error:
        print(f"Onboarding inspection failed: {error}", file=sys.stderr)
        return 2
    if args.compact:
        print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    else:
        print(json.dumps(report, indent=2, sort_keys=True))
    print("Read-only report: nothing was written, cloned, or executed.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
