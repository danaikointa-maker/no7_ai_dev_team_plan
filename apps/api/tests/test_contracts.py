import json
from pathlib import Path

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import load_team_config, validate_event, validate_office_task

ROOT = Path(__file__).resolve().parents[3]


def test_example_event_matches_schema() -> None:
    event = json.loads((ROOT / "examples" / "worker-event.json").read_text(encoding="utf-8"))
    validate_event(event)


def test_event_schema_rejects_unknown_or_invalid_fields() -> None:
    event = json.loads((ROOT / "examples" / "worker-event.json").read_text(encoding="utf-8"))
    event["unexpected"] = True
    with pytest.raises(ValidationError):
        validate_event(event)


def test_office_task_example_matches_schema() -> None:
    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    validate_office_task(task)


def test_office_task_rejects_trading_capabilities_and_unsafe_paths() -> None:
    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task["requested_capabilities"].append("mt5.order.send")
    with pytest.raises(ValidationError):
        validate_office_task(task)

    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task["resource_scope"]["allowed_paths"] = ["workspace/.env.production"]
    with pytest.raises(ValueError, match="restricted secret path"):
        validate_office_task(task)

    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task["resource_scope"]["allowed_paths"] = ["../../.env"]
    with pytest.raises(ValidationError):
        validate_office_task(task)


def test_office_task_rejects_unknown_fields_and_invalid_identity() -> None:
    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task["mt5_account"] = "demo"
    with pytest.raises(ValidationError):
        validate_office_task(task)


@pytest.mark.parametrize("capability", ["patch.propose", "test.run_allowlisted"])
def test_code_work_capabilities_require_an_immutable_base_sha(capability: str) -> None:
    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task["requested_capabilities"] = [capability]
    with pytest.raises(ValidationError):
        validate_office_task(task)

    task["base_sha"] = "a" * 40
    validate_office_task(task)

    task["base_sha"] = "main"
    with pytest.raises(ValidationError):
        validate_office_task(task)


@pytest.mark.parametrize(
    "field",
    [
        "command",
        "argv",
        "env",
        "container_image",
        "repository_url",
        "git_ref",
        "network",
        "secret_mounts",
    ],
)
def test_office_task_cannot_supply_worker_execution_or_host_configuration(field: str) -> None:
    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task[field] = "untrusted"
    with pytest.raises(ValidationError):
        validate_office_task(task)

    task = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    task["project_id"] = "not-a-uuid"
    with pytest.raises(ValidationError):
        validate_office_task(task)


def test_example_team_config_loads() -> None:
    config = load_team_config()
    assert config["team"]["max_parallel_workers"] == 3
    assert config["execution"]["production_deploy"] == "deny"


def test_team_config_rejects_unsafe_execution_defaults(tmp_path: Path) -> None:
    import yaml

    config = load_team_config()
    config["execution"]["production_deploy"] = "allow"
    path = tmp_path / "unsafe-team.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(ValueError, match="production_deploy must remain deny"):
        load_team_config(path)
