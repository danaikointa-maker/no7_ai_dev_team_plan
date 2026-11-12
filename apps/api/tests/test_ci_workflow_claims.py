"""Keep `.github/workflows/ci.yml` and the pages that describe it in agreement.

The README tells a contributor which gates run in CI, and the phase report repeats the claim. A gate
that exists only in the workflow is invisible; a gate the page promises but the workflow does not
run is a lie. These tests read the workflow with `yaml.safe_load` and compare both directions.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from no7_api.settings import Settings

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"
README_PATH = ROOT / "README.md"
COMPOSE_PATH = ROOT / "infra" / "compose.yaml"

# Each gate as an operator would type it. Both the workflow and the README section 13 must show it.
GATES = (
    "ruff check apps/api scripts",
    "ruff format --check apps/api scripts",
    "pip check",
    "pytest",
    "alembic upgrade head --sql",
    "json.tool",
    "yaml.safe_load",
    "npm ci",
    "npm audit --audit-level=moderate",
    "npm run dashboard:test",
    "npm run dashboard:build",
)

DOCUMENTED_JOBS = {"python", "dashboard"}
SETTINGS_ENV = {f"NO7_{name.upper()}" for name in Settings.model_fields}


def workflow() -> dict[str, Any]:
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def jobs() -> dict[str, Any]:
    return workflow()["jobs"]


def run_commands() -> list[str]:
    return [
        step["run"]
        for job in jobs().values()
        for step in job["steps"]
        if isinstance(step, dict) and "run" in step
    ]


def readme() -> str:
    return README_PATH.read_text(encoding="utf-8")


def gates_section() -> str:
    """README section 13, the table that promises which gates run."""
    text = readme()
    start = text.index("## 13.")
    return text[start : text.index("## 14.")]


def test_the_workflow_still_runs_the_two_documented_jobs() -> None:
    assert set(jobs()) == DOCUMENTED_JOBS
    text = readme()
    for name in DOCUMENTED_JOBS:
        assert f"`{name}`" in text, name
    assert "2 job" in text


def test_every_gate_is_in_the_workflow_and_in_the_readme_table() -> None:
    commands = "\n".join(run_commands())
    section = gates_section()

    missing_in_ci = [gate for gate in GATES if gate not in commands]
    missing_in_readme = [gate for gate in GATES if gate not in section]
    assert not missing_in_ci, f"documented gates that CI does not run: {missing_in_ci}"
    assert not missing_in_readme, f"gates CI runs that the README table omits: {missing_in_readme}"


def test_the_toolchain_versions_are_the_documented_ones() -> None:
    steps = [step for job in jobs().values() for step in job["steps"]]
    python = [
        step for step in steps if str(step.get("uses", "")).startswith("actions/setup-python")
    ]
    node = [step for step in steps if str(step.get("uses", "")).startswith("actions/setup-node")]

    assert python and python[0]["with"]["python-version"] == "3.11"
    assert node and node[0]["with"]["node-version"] == "22"
    text = readme()
    assert "Python **3.11+**" in text
    assert "Node **22**" in text


def test_ci_uses_the_same_postgres_image_and_probe_as_the_compose_stack() -> None:
    postgres = jobs()["python"]["services"]["postgres"]
    options = " ".join(str(postgres["options"]).split())
    compose_healthy = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
    compose_probe = " ".join(
        str(part) for part in compose_healthy["services"]["postgres"]["healthcheck"]["test"]
    )

    assert (
        postgres["image"]
        == compose_healthy["services"]["postgres"]["image"]
        == "postgres:16-alpine"
    )
    # One definition of "PostgreSQL is ready", so CI and the target VM cannot disagree.
    assert "pg_isready -U no7 -d no7" in options
    assert "pg_isready -U no7 -d no7" in compose_probe
    assert "--health-interval 5s" in options
    assert "--health-retries 12" in options
    assert "PostgreSQL 16 service" in readme()


def test_every_ci_database_variable_is_a_real_setting() -> None:
    env = jobs()["python"]["env"]

    for name in env:
        if not name.startswith("NO7_"):
            continue
        assert name in SETTINGS_ENV or name == "NO7_TEST_POSTGRES", name
    # The database settings the suite reads are the ones the API reads.
    for name in (
        "NO7_DATABASE_HOST",
        "NO7_DATABASE_PORT",
        "NO7_DATABASE_USER",
        "NO7_DATABASE_NAME",
    ):
        assert name in SETTINGS_ENV, name
        assert name in env, name


def test_the_workflow_stays_read_only_and_bounded() -> None:
    declared = workflow()

    assert declared["permissions"] == {"contents": "read"}
    for job, spec in jobs().items():
        assert spec["timeout-minutes"] <= 20, f"{job} has no usable timeout"


def test_the_dashboard_job_runs_the_documented_sequence_in_order() -> None:
    runs = [step["run"] for step in jobs()["dashboard"]["steps"] if "run" in step]

    assert runs == [
        "npm ci",
        "npm audit --audit-level=moderate",
        "npm run dashboard:test",
        "npm run dashboard:build",
    ]
    assert "`npm ci` → `npm run dashboard:test` → `npm run dashboard:build`" in gates_section()


def test_the_manifest_parsing_step_covers_the_files_the_repository_ships() -> None:
    commands = "\n".join(run_commands())

    for relative in ("config/event-schema.json", "config/project-manifest.schema.json"):
        assert (ROOT / relative).is_file(), relative
        assert relative in commands, relative
    assert "infra/compose.yaml" in commands
