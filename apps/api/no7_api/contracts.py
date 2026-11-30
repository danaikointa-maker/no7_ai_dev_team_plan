import json
import re
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[3]
SENSITIVE_OFFICE_PATH = re.compile(
    r"(?i)(?:^|/)(?:\.env[^/]*|\.git|\.ssh|secrets?|credentials?|"
    r"id_(?:rsa|ed25519)[^/]*|[^/]*\.(?:pem|key))(?:/|$)"
)


def validate_event(event: dict[str, Any], schema_path: Path | None = None) -> None:
    path = schema_path or ROOT / "config" / "event-schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(event)


def validate_office_task(task: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate an Office queue request against its versioned, capability-limited contract.

    This is contract validation only. It does not authorize a project member, persist a task, or
    grant a worker any capability; API routes must perform those checks independently.
    """
    path = schema_path or ROOT / "config" / "office-task-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(task)
    paths = task.get("resource_scope", {}).get("allowed_paths", [])
    if any(SENSITIVE_OFFICE_PATH.search(path) for path in paths):
        raise ValueError("office task scope contains a restricted secret path")


def load_team_config(path: Path | None = None) -> dict[str, Any]:
    config_path = path or ROOT / "config" / "team.example.yaml"
    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError("team config is not valid YAML") from error
    if not isinstance(data, dict):
        raise ValueError("team config must be a YAML mapping")
    _validate_team_config(data)
    return data


def _validate_team_config(data: dict[str, Any]) -> None:
    required_sections = {
        "version",
        "team",
        "execution",
        "model_router",
        "observability",
        "virtual_office",
        "agents",
    }
    missing = required_sections - data.keys()
    if missing:
        raise ValueError(f"team config is missing required sections: {', '.join(sorted(missing))}")
    if data["version"] != 1:
        raise ValueError("unsupported team config version")

    team = data["team"]
    if not isinstance(team, dict) or not team.get("name"):
        raise ValueError("team.name is required")
    max_workers = team.get("max_parallel_workers")
    if not isinstance(max_workers, int) or isinstance(max_workers, bool) or max_workers < 1:
        raise ValueError("team.max_parallel_workers must be a positive integer")
    retries = team.get("max_retry_per_task")
    if not isinstance(retries, int) or isinstance(retries, bool) or retries < 0:
        raise ValueError("team.max_retry_per_task must be a non-negative integer")

    execution = data["execution"]
    if not isinstance(execution, dict):
        raise ValueError("execution must be a mapping")
    if execution.get("shell_default") != "deny":
        raise ValueError("execution.shell_default must remain deny")
    if execution.get("production_deploy") != "deny":
        raise ValueError("execution.production_deploy must remain deny")

    agents = data["agents"]
    if not isinstance(agents, list) or not agents:
        raise ValueError("team config must define at least one agent")
    agent_ids: set[str] = set()
    for agent in agents:
        valid_id = isinstance(agent, dict) and isinstance(agent.get("id"), str)
        if not valid_id or not agent["id"].strip():
            raise ValueError("each agent must have a non-empty string id")
        if agent["id"] in agent_ids:
            raise ValueError(f"duplicate agent id: {agent['id']}")
        agent_ids.add(agent["id"])
        if not isinstance(agent.get("permissions"), list):
            raise ValueError(f"agent {agent['id']} permissions must be a list")
