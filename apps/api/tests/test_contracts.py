import json
from pathlib import Path

import pytest
from jsonschema.exceptions import ValidationError
from no7_api.contracts import load_team_config, validate_event

ROOT = Path(__file__).resolve().parents[3]


def test_example_event_matches_schema() -> None:
    event = json.loads((ROOT / "examples" / "worker-event.json").read_text(encoding="utf-8"))
    validate_event(event)


def test_event_schema_rejects_unknown_or_invalid_fields() -> None:
    event = json.loads((ROOT / "examples" / "worker-event.json").read_text(encoding="utf-8"))
    event["unexpected"] = True
    with pytest.raises(ValidationError):
        validate_event(event)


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
