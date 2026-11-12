#!/usr/bin/env python3
"""Read-only go/no-go check before a target bring-up (the Proxmox VM, a fresh host).

Nothing here proves the platform works. It only answers the questions that waste an afternoon when
the answer is no: is the repository complete, does `.env` exist and is it private, does it define
every variable `infra/compose.yaml` demands, is Docker with the Compose plugin installed, and is the
backup directory free of dumps nobody should trust? `migrations` is reported as `skipped` on
purpose: it needs a running database, which is what `scripts/smoke_check.py --check-migrations` is
for *after* the bring-up.

It never writes, never starts a container, never prints a secret, and exits non-zero when any check
failed. Run it from the repository root with `PYTHONPATH=apps/api`.
"""

import argparse
import json
import re
import stat
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))

from no7_api.db_maintenance import backup_inventory  # noqa: E402 - path set up above
from no7_api.settings import Settings  # noqa: E402 - path set up above

REQUIRED_ARTEFACTS = (
    "infra/compose.yaml",
    "apps/api/Dockerfile",
    "infra/migrations",
    "alembic.ini",
)
# `infra/compose.yaml` fails fast on a variable it cannot default: `${NAME:?...}`. Those names are
# the contract this check reads, so the list cannot drift from the file the stack actually runs.
REQUIRED_VARIABLE_PATTERN = re.compile(r"\$\{([A-Z][A-Z0-9_]*):\?")
# Any name the compose file mentions, in a `${...}` default or as a key under `environment:`.
COMPOSE_VARIABLE_PATTERN = re.compile(r"\b(NO7_[A-Z0-9_]+)\b")
ENV_LINE_PATTERN = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
PRIVATE_ENV_MODES = 0o600, 0o400
Runner = Callable[..., subprocess.CompletedProcess]


def _check(name: str, ok: bool, detail: str, *, status: str | None = None) -> dict[str, str]:
    return {"name": name, "status": status or ("ok" if ok else "failed"), "detail": detail}


def read_env_file(path: Path) -> dict[str, str]:
    """Parse a dotenv file into key/value pairs. Values are never printed or returned for output."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = ENV_LINE_PATTERN.match(line)
        if match:
            key, _, value = line.partition("=")
            values[match.group(1)] = value.strip().strip('"').strip("'")
    return values


def required_variables(compose_text: str) -> list[str]:
    """The variables the compose file refuses to start without, in file order."""
    return sorted(set(REQUIRED_VARIABLE_PATTERN.findall(compose_text)))


def check_artefacts(root: Path) -> dict[str, str]:
    missing = [name for name in REQUIRED_ARTEFACTS if not (root / name).exists()]
    if missing:
        return _check("repository", False, f"missing: {', '.join(missing)}")
    return _check("repository", True, f"{len(REQUIRED_ARTEFACTS)} required paths present")


def check_compose(compose_path: Path) -> tuple[dict[str, str], list[str]]:
    """`yaml.safe_load` the compose file and return the variables it demands."""
    try:
        import yaml
    except ImportError:  # pragma: no cover - PyYAML is a development dependency
        return _check("compose_file", False, "PyYAML is not installed"), []
    text = compose_path.read_text(encoding="utf-8")
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as error:
        return _check("compose_file", False, f"does not parse: {type(error).__name__}"), []
    services = list((document or {}).get("services") or {})
    if not services:
        return _check("compose_file", False, "no services declared"), []
    names = ", ".join(services)
    return _check("compose_file", True, f"services: {names}"), required_variables(text)


def known_variables(compose_text: str) -> set[str]:
    """Every name that means something: a `Settings` field or a variable the compose file reads.

    A dotenv key that is neither is a typo that silently does nothing — `NO7_DATABSE_HOST` looks
    right in review and leaves the real setting at its default. The allowed set is derived.
    """
    names = {f"NO7_{field.upper()}" for field in Settings.model_fields}
    names |= set(COMPOSE_VARIABLE_PATTERN.findall(compose_text))
    return names


def check_env_file(
    path: Path, required: list[str], *, known: set[str] | None = None
) -> list[dict[str, str]]:
    """`.env` must exist, be private, define every demanded variable, and not misspell a setting."""
    if not path.is_file():
        return [_check("env_file", False, f"missing: {path} (copy .env.example and fill it in)")]
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode not in PRIVATE_ENV_MODES:
        return [
            _check(
                "env_file",
                False,
                f"{path} has mode {mode:o}; it holds passwords and must be 600",
            )
        ]
    values = read_env_file(path)
    missing = [name for name in required if not values.get(name)]
    results = [_check("env_file", not missing, f"{path} exists, mode {mode:o}, {len(values)} keys")]
    if missing:
        # Names only: the values are the secret.
        results[0] = _check("env_file", False, f"{path} does not define: {', '.join(missing)}")
    if known is not None:
        unknown = sorted(name for name in values if name.startswith("NO7_") and name not in known)
        if unknown:
            results.append(
                _check(
                    "env_keys",
                    False,
                    f"{path} sets names nothing reads: {', '.join(unknown)} (a typo does nothing)",
                )
            )
        else:
            results.append(_check("env_keys", True, f"{len(values)} keys, all known"))
    return results


def check_docker(runner: Runner = subprocess.run) -> list[dict[str, str]]:
    """Docker and the Compose v2 plugin must both answer. Neither check needs a running daemon."""
    results: list[dict[str, str]] = []
    for name, command, hint in (
        ("docker", ["docker", "--version"], "install Docker before a bring-up"),
        (
            "docker_compose",
            ["docker", "compose", "version"],
            "the Compose v2 plugin is not installed",
        ),
    ):
        try:
            completed = runner(
                command,
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            results.append(_check(name, False, f"{type(error).__name__}: {hint}"))
            continue
        first = (completed.stdout or completed.stderr or "").strip().splitlines()
        results.append(
            _check(
                name,
                completed.returncode == 0,
                first[0] if first and completed.returncode == 0 else hint,
            )
        )
    return results


def check_backups(directory: Path) -> list[dict[str, str]]:
    """A directory nobody looked at is where an over-shared or truncated dump hides."""
    inventory = backup_inventory(directory)
    if not inventory["exists"]:
        return [
            _check(
                "backups",
                True,
                f"{directory} does not exist yet (it is created with the first backup)",
                status="ok",
            )
        ]
    problems = [
        f"{key}: {', '.join(inventory[key])}"
        for key in ("too_open", "not_archives", "unreadable", "symlinks")
        if inventory[key]
    ]
    detail = f"{inventory['count']} dumps, {len(inventory['stale'])} older than the cutoff"
    if problems:
        detail = f"{detail}; " + "; ".join(problems)
    return [_check("backups", not problems, detail)]


def migrations_check() -> dict[str, str]:
    return _check(
        "migrations",
        False,
        "not checked here: run scripts/smoke_check.py --check-migrations after the bring-up",
        status="skipped",
    )


def run_checks(
    *,
    root: Path = REPO_ROOT,
    env_file: Path | None = None,
    compose_file: Path | None = None,
    backup_directory: Path | None = None,
    runner: Runner = subprocess.run,
) -> list[dict[str, str]]:
    compose_path = compose_file or root / "infra" / "compose.yaml"
    env_path = env_file or root / ".env"
    backups = backup_directory or root / "backups"

    checks = [check_artefacts(root)]
    compose_result, required = check_compose(compose_path)
    checks.append(compose_result)
    checks.extend(
        check_env_file(
            env_path, required, known=known_variables(compose_path.read_text(encoding="utf-8"))
        )
    )
    checks.extend(check_docker(runner))
    checks.extend(check_backups(backups))
    checks.append(migrations_check())
    return checks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=Path,
        help="dotenv file to inspect (default: <repository>/.env)",
    )
    parser.add_argument(
        "--compose-file",
        type=Path,
        help="compose file to inspect (default: <repository>/infra/compose.yaml)",
    )
    parser.add_argument(
        "--backup-directory",
        type=Path,
        help="dump directory to inventory (default: <repository>/backups)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print one JSON object instead of the operator summary",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    checks = run_checks(
        env_file=args.env_file,
        compose_file=args.compose_file,
        backup_directory=args.backup_directory,
    )
    ok = all(check["status"] in {"ok", "skipped"} for check in checks)
    if args.json:
        print(json.dumps({"ok": ok, "checks": checks}, indent=2, sort_keys=True))
        return 0 if ok else 1

    for check in checks:
        print(f"[{check['status']:>7}] {check['name']}: {check['detail']}")
    print(
        "Preflight is read-only and proves nothing about the target: it only says the files, the "
        "environment file, Docker and the dump directory are ready for a bring-up."
    )
    if not ok:
        print(
            "Preflight failed: fix the rows marked failed first.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
