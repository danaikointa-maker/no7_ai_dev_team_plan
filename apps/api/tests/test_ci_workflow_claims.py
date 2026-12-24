"""Keep `.github/workflows/ci.yml` and the pages that describe it in agreement.

The README tells a contributor which gates run in CI, and the phase report repeats the claim. A gate
that exists only in the workflow is invisible; a gate the page promises but the workflow does not
run is a lie. These tests read the workflow with `yaml.safe_load` and compare both directions.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType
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
    "scripts/smoke_check.py",
    "--junitxml",
    "json.tool",
    "yaml.safe_load",
    "npm ci",
    "npm audit --audit-level=moderate",
    "npm run dashboard:test",
    "npm run dashboard:build",
)

DOCUMENTED_JOBS = {"python", "dashboard"}
# The one CI step that runs the operator tool against a real server, named so a rename is caught.
SMOKE_STEP_NAME = "Boot the API and run the operator smoke check against it"
SMOKE_CHECK_PATH = ROOT / "scripts" / "smoke_check.py"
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

    for relative in (
        "config/event-schema.json",
        "config/cross-project-event-envelope.schema.json",
        "config/local-control-event-envelope.schema.json",
        "config/local-control-stream-transport-design.schema.json",
        "config/local-control-stream-verification-design.schema.json",
        "config/dashboard-read-model-admission.schema.json",
        "config/dashboard-demo-e2e-admission.schema.json",
        "config/virtual-office-projection-admission.schema.json",
        "config/virtual-office-scene-architecture-admission.schema.json",
        "config/project-manifest.schema.json",
        "config/runtime.schema.json",
        "config/runtime.example.json",
        "config/network-status.schema.json",
        "config/release-manifest.schema.json",
    ):
        assert (ROOT / relative).is_file(), relative
        assert relative in commands, relative
    assert "infra/compose.yaml" in commands


def test_the_ci_refuses_a_silently_skipped_opt_in_suite() -> None:
    """An opt-in suite that skipped is a gate that proves nothing, so CI counts the skips."""
    guard = [
        step for step in jobs()["python"]["steps"] if step.get("name") == "Refuse silent skips"
    ]
    assert len(guard) == 1
    run = guard[0]["run"]

    assert "/tmp/no7-pytest.xml" in run
    assert 'case.find("skipped")' in run
    assert "len(skipped) > 1" in run
    assert "sys.exit(1)" in run
    # The guard only makes sense after the tests wrote the report.
    runs = [step.get("run") for step in jobs()["python"]["steps"]]
    assert (
        runs.index(run)
        == runs.index("PYTHONPATH=apps/api pytest --junitxml=/tmp/no7-pytest.xml") + 1
    )


def smoke_step() -> dict[str, Any]:
    steps = jobs()["python"]["steps"]
    matched = [step for step in steps if step.get("name") == SMOKE_STEP_NAME]
    assert matched, f"the python job has no step named {SMOKE_STEP_NAME!r}"
    assert len(matched) == 1, "the smoke gate must be one step, not several"
    return matched[0]


def smoke_check_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("ci_claims_smoke_check", SMOKE_CHECK_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_smoke_gate_only_passes_flags_the_script_defines() -> None:
    parser = smoke_check_module().build_parser()
    known = {option for action in parser._actions for option in action.option_strings}
    used = set(re.findall(r"--[a-z][a-z0-9-]*", smoke_step()["run"]))
    check_flags = {flag for flag in used if flag.startswith("--check-")}

    assert "--base-url" in used, "the gate must point the tool at this server"
    assert check_flags, "the gate requests no check at all"
    assert check_flags <= known, (
        f"flags CI passes that the script does not define: {check_flags - known}"
    )
    # The dashboard lives in its own job: asking for it here would fail on a missing dev server.
    assert "--check-dashboard" not in used


def test_the_smoke_gate_boots_the_api_and_always_stops_it() -> None:
    run = smoke_step()["run"]

    assert "uvicorn no7_api.main:app" in run
    assert "PYTHONPATH=apps/api python -m uvicorn" in run
    assert "/health/live" in run, "the gate must wait for the API instead of racing it"
    assert "trap" in run and "kill" in run, "a leaked server would hold the runner open"
    assert "set -uo pipefail" in run
    # Actions' default shell is `bash -e`, which would abort before the annotations are written.
    assert smoke_step()["shell"] == "bash --noprofile --norc {0}"
    # No `-e`: the verdict is the document below, and an early abort would hide the annotations.
    assert "set -euo pipefail" not in run
    assert "the API never answered /health/live" in run


def test_a_failure_surfaces_its_reason_in_the_check_annotations() -> None:
    run = smoke_step()["run"]

    assert "::error title=smoke::" in run, "a gate that cannot say why it failed wastes a rerun"
    assert "> /tmp/no7-uvicorn.log" in run
    assert "title=smoke uvicorn::" in run, "the server log tail must reach the annotation"


def test_the_smoke_gate_fails_the_step_on_the_document_and_keeps_it() -> None:
    run = smoke_step()["run"]

    # The JSON the tool prints is the record: tee keeps it in the log, and the exit code comes from
    # the document itself, so "every check skipped" cannot pass as green.
    assert "tee /tmp/no7-smoke.json" in run
    assert 'document["ok"]' in run
    assert 'sys.exit(0 if document["ok"] else 1)' in run


def test_the_database_is_migrated_for_real_before_the_smoke_gate() -> None:
    runs = [step["run"] for step in jobs()["python"]["steps"] if "run" in step]

    # `--sql` only prints the statements; the smoke gate needs a migrated database to ask about.
    # `infra/migrations/env.py` imports `no7_api`, so the migration needs the API on the path too.
    migration = "PYTHONPATH=apps/api alembic upgrade head"
    assert migration in runs
    assert runs.index(migration) < runs.index(smoke_step()["run"])
    assert "scripts/smoke_check.py" in gates_section()


def test_ci_brings_up_the_same_redis_image_as_the_compose_stack() -> None:
    """`/health/ready` reports Redis, so a CI without Redis cannot make the smoke gate green."""
    redis = jobs()["python"]["services"]["redis"]
    compose = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
    options = " ".join(str(redis["options"]).split())

    assert redis["image"] == compose["services"]["redis"]["image"] == "redis:7-alpine"
    # The same definition of "Redis is ready" as the stack on the target VM.
    assert "redis-cli ping" in options
    compose_probe = " ".join(compose["services"]["redis"]["healthcheck"]["test"])
    assert "redis-cli ping" in compose_probe
    # Scoped to the smoke step: a job-wide URL would change the backend the test suite starts with,
    # and `test_startup_names_the_failure_limiter_backend` caught exactly that.
    assert "NO7_REDIS_URL" not in jobs()["python"]["env"]
    assert smoke_step()["env"]["NO7_REDIS_URL"] == "redis://127.0.0.1:6379/0"
    assert "redis:7-alpine" in gates_section(), "the README table must say where Redis comes from"

    # The service is only useful if a test asks for it: the real-Redis suite is opt-in.
    tests = [step for step in jobs()["python"]["steps"] if step.get("name") == "Run Python tests"]
    assert len(tests) == 1
    assert tests[0]["env"]["NO7_TEST_REDIS"] == "1"
    assert tests[0]["env"]["NO7_TEST_REDIS_URL"].startswith("redis://")
