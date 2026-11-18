import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from no7_api.trading_readonly import PUBLIC_HEALTH, READ_ROUTES

ROOT = Path(__file__).resolve().parents[3]


def validate_event(event: dict[str, Any], schema_path: Path | None = None) -> None:
    path = schema_path or ROOT / "config" / "event-schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(event)


TRADING_EVENT_SCHEMAS = {
    "task-state-v1": "task-event-v1.schema.json",
    "insight-proposed-v1": "insight-proposed-v1.schema.json",
}


def validate_trading_event(event: dict[str, Any], contract: str) -> None:
    """Validate an advisory trading event against a bundled, versioned contract.

    This helper is offline and opt-in. It does not publish, persist, or execute
    events, and the allowlist prevents callers from choosing arbitrary schema paths.
    """
    filename = TRADING_EVENT_SCHEMAS.get(contract)
    if filename is None:
        raise ValueError("unknown trading event contract")
    path = ROOT / "config" / "trading" / filename
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(event)


def validate_trading_service_identity_policy(policy: dict[str, Any]) -> None:
    """Validate the disabled machine-identity policy without enabling it.

    The bundled v1 schema intentionally requires live access to remain disabled
    and has no token, certificate, issuer, or workspace binding configured.
    """
    path = ROOT / "config" / "trading" / "service-identity-policy-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(policy)
    expected_route_scopes = {
        PUBLIC_HEALTH: "public",
        "/api/market/symbols": "market:read",
        "/api/market/candles": "market:read",
        "/api/market/ticker": "market:read",
        "/api/analysis/{symbol}": "analysis:read",
    }
    if set(READ_ROUTES) != set(expected_route_scopes):
        raise ValueError("trading_read_route_allowlist_mismatch")
    if policy["authorization"]["route_scopes"] != expected_route_scopes:
        raise ValueError("trading_identity_route_scope_mismatch")
    if set(policy["authorization"]["requested_scopes"]) != {"market:read", "analysis:read"}:
        raise ValueError("trading_identity_scope_set_mismatch")


def validate_trading_team_policy(policy: dict[str, Any]) -> None:
    """Validate that Dev and Gold lanes remain separate and disabled by default."""
    path = ROOT / "config" / "trading-team-policy-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(policy)


def validate_trading_research_task(task: dict[str, Any]) -> None:
    """Validate a Gold research task envelope without queuing or executing it."""
    path = ROOT / "config" / "trading" / "research-task-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(task)
    created_at = datetime.fromisoformat(task["created_at"].replace("Z", "+00:00"))
    expires_at = datetime.fromisoformat(task["expires_at"].replace("Z", "+00:00"))
    if (
        created_at.tzinfo is None
        or created_at.utcoffset() is None
        or expires_at.tzinfo is None
        or expires_at.utcoffset() is None
    ):
        raise ValueError("research task timestamps must include a timezone")
    if expires_at <= created_at:
        raise ValueError("research task expiry must follow its creation time")


def validate_trading_snapshot_fixture(manifest: dict[str, Any]) -> None:
    """Validate the synthetic snapshot manifest and its repository artifact digest."""
    path = ROOT / "config" / "trading" / "market-snapshot-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(manifest)

    source = manifest["source"]
    if manifest["status"] != "synthetic_only" or source["kind"] != "synthetic_fixture":
        raise ValueError("offline fixture validator accepts synthetic snapshots only")
    prefix = "synthetic-fixture:"
    artifact_ref = source["artifact_ref"]
    if not artifact_ref.startswith(prefix):
        raise ValueError("synthetic snapshot artifact reference is invalid")

    artifact_target = artifact_ref[len(prefix) :]
    artifact_name, separator, fragment = artifact_target.partition("#")
    if separator and fragment != "market_candles":
        raise ValueError("synthetic snapshot artifact fragment is not allowlisted")
    artifact_path = (ROOT / artifact_name).resolve()
    examples_root = (ROOT / "examples").resolve()
    try:
        artifact_path.relative_to(examples_root)
    except ValueError as error:
        raise ValueError("synthetic snapshot artifact must stay under examples") from error
    if not artifact_path.is_file():
        raise ValueError("synthetic snapshot artifact does not exist")
    artifact_bytes = artifact_path.read_bytes()
    actual_digest = hashlib.sha256(artifact_bytes).hexdigest()
    if actual_digest != source["sha256"]:
        raise ValueError("synthetic snapshot artifact digest mismatch")

    try:
        bundle = json.loads(artifact_bytes)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("synthetic snapshot artifact is not valid JSON") from error
    snapshot_data = bundle.get(fragment or "market_candles") if isinstance(bundle, dict) else None
    if not isinstance(snapshot_data, dict):
        raise ValueError("synthetic snapshot response is missing its candle data")
    if (
        snapshot_data.get("symbol") != manifest["symbol"]
        or snapshot_data.get("timeframe") != manifest["timeframe"]
    ):
        raise ValueError("synthetic snapshot symbol or timeframe does not match artifact")
    symbols_data = bundle.get("market_symbols")
    if not isinstance(symbols_data, dict) or symbols_data.get("broker_id") != manifest["broker_id"]:
        raise ValueError("synthetic snapshot broker does not match artifact")

    candles = snapshot_data.get("candles")
    if not isinstance(candles, list) or not candles:
        raise ValueError("synthetic snapshot artifact has no candles")
    timestamps = [candle.get("t") for candle in candles if isinstance(candle, dict)]
    if len(timestamps) != len(candles) or any(
        isinstance(timestamp, bool) or not isinstance(timestamp, int) for timestamp in timestamps
    ):
        raise ValueError("synthetic snapshot candle timestamps are invalid")
    if timestamps != sorted(set(timestamps)):
        raise ValueError("synthetic snapshot candle timestamps are not strictly increasing")
    for candle in candles:
        prices = {key: candle.get(key) for key in ("o", "h", "l", "c")}
        volume = candle.get("v")
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in (*prices.values(), volume)
        ):
            raise ValueError("synthetic snapshot candle values are invalid")
        if (
            prices["l"] > min(prices["o"], prices["c"])
            or prices["h"] < max(prices["o"], prices["c"])
            or prices["l"] > prices["h"]
            or volume < 0
        ):
            raise ValueError("synthetic snapshot candle OHLC or volume is inconsistent")
    data_window = manifest["data_window"]
    if (
        len(candles) != data_window["candle_count"]
        or timestamps[0] != data_window["first_candle_epoch_seconds"]
        or timestamps[-1] != data_window["last_candle_epoch_seconds"]
    ):
        raise ValueError("synthetic snapshot data window does not match artifact")
    ticker = snapshot_data.get("ticker")
    ticker_values = (
        {key: ticker.get(key) for key in ("t", "bid", "ask")} if isinstance(ticker, dict) else {}
    )
    if any(
        isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
        for value in ticker_values.values()
    ):
        raise ValueError("synthetic snapshot ticker timestamp is invalid")
    snapshot_time = datetime.fromisoformat(manifest["captured_at"].replace("Z", "+00:00"))
    if snapshot_time.timestamp() != ticker_values["t"]:
        raise ValueError("synthetic snapshot capture time does not match artifact")
    if ticker_values["t"] < timestamps[-1] or ticker_values["bid"] > ticker_values["ask"]:
        raise ValueError("synthetic snapshot ticker is stale or its spread is invalid")


def validate_trading_snapshot_reference(record: dict[str, Any], manifest: dict[str, Any]) -> None:
    """Require an offline task or insight to identify its exact synthetic snapshot."""
    validate_trading_snapshot_fixture(manifest)
    source = manifest["source"]
    if record.get("source_snapshot_id") != manifest["snapshot_id"]:
        raise ValueError("record snapshot ID does not match manifest")
    if record.get("source_snapshot_sha256") != source["sha256"]:
        raise ValueError("record snapshot digest does not match manifest")
    for field in ("tenant_id", "project_id", "trading_workspace_id", "symbol", "timeframe"):
        if field in record and record[field] != manifest[field]:
            raise ValueError(f"record {field} does not match snapshot manifest")

    occurred_at = record.get("occurred_at") or record.get("created_at")
    if occurred_at:
        event_time = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
        snapshot_time = datetime.fromisoformat(manifest["captured_at"].replace("Z", "+00:00"))
        if event_time < snapshot_time:
            raise ValueError("record predates its source snapshot")


def validate_trading_research_submission(
    task: dict[str, Any],
    snapshot_manifest: dict[str, Any],
) -> None:
    """Validate a research task and its snapshot binding without queueing the task."""
    validate_trading_research_task(task)
    validate_trading_snapshot_reference(task, snapshot_manifest)


def validate_trading_insight_proposal(
    insight: dict[str, Any],
    snapshot_manifest: dict[str, Any],
) -> None:
    """Validate an advisory insight and its snapshot binding without publishing it."""
    validate_trading_event(insight, "insight-proposed-v1")
    validate_trading_snapshot_reference(insight, snapshot_manifest)


def validate_trading_office_fixture(fixture: dict[str, Any]) -> None:
    """Validate the offline Gold Office fixture wrapper and its scoped events."""
    path = ROOT / "config" / "trading" / "office-fixture-v1.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(fixture)

    scope = fixture["scope"]
    observed_at = datetime.fromisoformat(fixture["observed_at"].replace("Z", "+00:00"))
    for event in fixture["events"]:
        validate_trading_event(event, "task-state-v1")
        if any(event[key] != scope[key] for key in scope):
            raise ValueError("office fixture event scope mismatch")
        occurred_at = datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00"))
        if occurred_at > observed_at:
            raise ValueError("office fixture event is later than observed_at")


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
