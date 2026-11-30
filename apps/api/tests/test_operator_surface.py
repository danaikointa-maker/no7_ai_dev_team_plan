"""The operator surface — environment variables and script flags — must match the code.

An operator copies commands out of `README.md` and `docs/`. A flag that was renamed, or a variable
that never existed, fails at the worst moment: during an incident. These tests read the documented
commands and compare them with the `Settings` model and the `argparse` definitions in `scripts/`.
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from pathlib import Path

from no7_api.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = REPO_ROOT / "scripts"
SETTINGS_ENV = {f"NO7_{name.upper()}" for name in Settings.model_fields}
# Set by Compose for the database container, and never read by the app.
COMPOSE_ONLY_ENV = {"NO7_POSTGRES_PASSWORD"}
# `NO7_API` is a shell variable in the runbook (`$NO7_API/api/v1/...`), not configuration.
SHELL_VARIABLES = {"NO7_API"}
# Switches the test suite reads, not the application: an operator may be told how to turn them on.
TEST_ONLY_VARIABLES = {"NO7_TEST_POSTGRES", "NO7_TEST_REDIS", "NO7_TEST_REDIS_URL"}
# Scoped client credentials/origin read by the one-shot expiry CLI, not API Settings.
SCRIPT_ONLY_VARIABLES = {"NO7_OFFICE_TASK_API_ORIGIN", "NO7_OFFICE_TASK_WORKER_TOKEN"}
# Documents an operator acts on. Historical reports and blueprints are allowed to discuss
# hypothetical variables, so they are out of scope here.
OPERATIONAL_DOCS = (
    "README.md",
    "docs/OPERATOR_RUNBOOK.md",
    "docs/COMPOSE_BRINGUP.md",
    "docs/SECURITY_NOTES.md",
    "docs/PROJECT_ONBOARDING.md",
    "docs/DEV_DATABASE_BACKUP.md",
)

ENV_VAR = re.compile(r"NO7_[A-Z0-9_]+")
FLAG = re.compile(r"--[a-z][a-z0-9-]*")
BASH_BLOCK = re.compile(r"```bash\n(.*?)```", re.DOTALL)
SCRIPT_IN_COMMAND = re.compile(r"scripts/([a-z0-9_]+)\.py(.*)")
SUFFIX_VAR = re.compile(r"^_[A-Z0-9_]+$")


def operational_text(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


def readme_env_table() -> str:
    text = operational_text("README.md")
    start = text.index("### 9.5 ")
    end = text.index("### 9.6 ")
    return text[start:end]


def documented_setting_vars() -> set[str]:
    """Variables in the README table, expanding the `_PORT`-style siblings of the first name."""
    documented: set[str] = set()
    for line in readme_env_table().splitlines():
        cells = line.split("|")
        if len(cells) < 2:
            continue
        names = re.findall(r"`([A-Z_][A-Z0-9_]*)`", cells[1])
        full = [name for name in names if name.startswith("NO7_")]
        if not full:
            continue
        prefix = full[0].rsplit("_", 1)[0]
        for name in names:
            documented.add(prefix + name if SUFFIX_VAR.match(name) else name)
    return documented


def script_flags() -> dict[str, set[str]]:
    """Long options each CLI script defines, read from its `add_argument` calls."""
    flags: dict[str, set[str]] = {}
    for path in sorted(SCRIPTS.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found: set[str] = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
            first = node.args[0] if node.args else None
            if name != "add_argument" or not isinstance(first, ast.Constant):
                continue
            if isinstance(first.value, str) and first.value.startswith("--"):
                found.add(first.value)
        flags[path.stem] = found
    return flags


def script_subcommands() -> set[str]:
    tree = ast.parse((SCRIPTS / "db_maintenance.py").read_text(encoding="utf-8"))
    commands = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
        first = node.args[0] if node.args else None
        is_name = isinstance(first, ast.Constant) and isinstance(first.value, str)
        if name == "add_parser" and is_name:
            commands.add(first.value)
    return commands


def documented_flags() -> dict[str, set[str]]:
    """Flags the documents tell an operator to pass to `scripts/<name>.py`."""
    documented: dict[str, set[str]] = defaultdict(set)
    for document in OPERATIONAL_DOCS:
        text = operational_text(document)
        for block in BASH_BLOCK.findall(text):
            joined = block.replace("\\\n", " ")
            for line in joined.splitlines():
                for command in re.split(r"&&|;", line):
                    match = SCRIPT_IN_COMMAND.search(command)
                    if match:
                        documented[match.group(1)] |= set(FLAG.findall(match.group(2)))
    return documented


def test_the_readme_environment_table_lists_exactly_the_settings() -> None:
    documented = documented_setting_vars()
    known = SETTINGS_ENV | COMPOSE_ONLY_ENV

    assert documented, "section 9.5 lists no variable"
    assert not SETTINGS_ENV - documented, (
        f"settings missing from the table: {sorted(SETTINGS_ENV - documented)}"
    )
    extra = sorted(documented - known)
    assert not extra, f"the table documents settings that do not exist: {extra}"


def test_no_operational_document_names_an_unknown_setting() -> None:
    unknown: dict[str, set[str]] = {}
    for document in OPERATIONAL_DOCS:
        text = operational_text(document)
        # A name ending in `_` is a wildcard such as `NO7_OIDC_*`, not a variable.
        named = {name for name in ENV_VAR.findall(text) if not name.endswith("_")}
        extra = (
            named
            - SETTINGS_ENV
            - COMPOSE_ONLY_ENV
            - SHELL_VARIABLES
            - TEST_ONLY_VARIABLES
            - SCRIPT_ONLY_VARIABLES
        )
        if extra:
            unknown[document] = extra

    assert not unknown, f"documents name settings that do not exist: {unknown}"


def test_every_documented_script_flag_is_accepted_by_that_script() -> None:
    defined = script_flags()
    documented = documented_flags()

    wrong: dict[str, set[str]] = {}
    for script, flags in documented.items():
        assert script in defined, f"documentation calls scripts/{script}.py, which does not exist"
        extra = flags - defined[script]
        if extra:
            wrong[script] = extra

    assert documented, "no script invocation is documented"
    assert not wrong, f"documented flags the scripts do not accept: {wrong}"


def test_every_script_flag_is_documented_somewhere() -> None:
    documented = documented_flags()

    undocumented = {
        script: sorted(flags - documented.get(script, set()))
        for script, flags in script_flags().items()
        if flags - documented.get(script, set())
    }

    assert not undocumented, f"flags nobody documents: {undocumented}"


def test_every_db_maintenance_subcommand_is_documented() -> None:
    text = "\n".join(operational_text(document) for document in OPERATIONAL_DOCS)
    missing = sorted(command for command in script_subcommands() if f" {command}" not in text)

    assert not missing, f"subcommands nobody documents: {missing}"
