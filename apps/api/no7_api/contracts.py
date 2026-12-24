import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from no7_api.dashboard_demo_e2e_admission import (
    validate_dashboard_demo_e2e_admission_semantics,
)
from no7_api.dashboard_read_model_admission import (
    validate_dashboard_read_model_admission_semantics,
)
from no7_api.delivery_readiness import validate_delivery_readiness_semantics
from no7_api.isolated_execution_acceptance_preparation import (
    validate_isolated_execution_acceptance_preparation_semantics,
)
from no7_api.isolated_execution_readiness import validate_isolated_execution_readiness_semantics
from no7_api.local_control_stream_transport_design import (
    validate_local_control_stream_transport_design_semantics,
)
from no7_api.local_control_stream_verification_design import (
    validate_local_control_stream_verification_design_semantics,
)
from no7_api.unified_gateway_acceptance_preparation import (
    validate_unified_gateway_acceptance_preparation_semantics,
)
from no7_api.unified_kanbo_proposals import validate_unified_work_kanbo_proposal_semantics
from no7_api.unified_quality import (
    validate_unified_qc_decision_semantics,
    validate_unified_work_evidence_semantics,
)
from no7_api.unified_reconciliation import (
    validate_unified_reconciliation_report_semantics,
    validate_unified_work_inventory_semantics,
)
from no7_api.unified_work import (
    validate_unified_work_intake_semantics,
    validate_unified_work_plan_semantics,
    validate_unified_work_runtime_task_semantics,
)
from no7_api.virtual_office_projection_admission import (
    validate_virtual_office_projection_admission_semantics,
)
from no7_api.virtual_office_scene_architecture_admission import (
    validate_virtual_office_scene_architecture_admission_semantics,
)

ROOT = Path(__file__).resolve().parents[3]


def _validate_json_event(event: dict[str, Any], path: Path) -> None:
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(event)


def validate_event(event: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate the existing No7 worker-event-v1 contract unchanged."""
    _validate_json_event(event, schema_path or ROOT / "config" / "event-schema.json")


def validate_cross_project_event(event: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate the separate Kanbo/Lamplark cross-project envelope v1.

    This intentionally does not replace ``event-schema.json``. Worker-event-v1
    remains the internal worker contract; the cross-project envelope is a
    signed, display-safe transport boundary with its own event registry.
    """
    _validate_json_event(
        event,
        schema_path or ROOT / "config" / "cross-project-event-envelope.schema.json",
    )


def validate_local_control_event(event: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate a bounded, human-authenticated local control-plane event.

    This is intentionally a third, distinct event contract. It does not wire
    the future worker-event-v1 producer contract into a runtime, and it is not
    the signed Kanbo transport. The allowed ``control.*`` payloads contain
    fixed metadata states only; no source, command, agent, worker, log, test,
    network, or external-dispatch data can reach the local event ledger.
    """
    _validate_json_event(
        event,
        schema_path or ROOT / "config" / "local-control-event-envelope.schema.json",
    )


def validate_local_control_stream_transport_design(
    design: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only P4.2 WebSocket transport design record.

    The record binds the still-unresolved authentication, origin, privacy,
    reconnect and gateway-evidence decisions to P4.1's safe local control
    stream. It does not register ``/ws`` or authorize a WebSocket connection.
    """
    _validate_json_event(
        design,
        schema_path or ROOT / "config" / "local-control-stream-transport-design.schema.json",
    )
    validate_local_control_stream_transport_design_semantics(design)


def validate_local_control_stream_verification_design(
    design: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only P4.3 local-control stream verification design.

    This accepts only an unexecuted matrix of safety requirements bound to the
    P4.1/P4.2 contracts. It does not create a fixture runner, connect to
    ``/ws``, or authorize a load, browser, gateway, or target-hardware test.
    """
    _validate_json_event(
        design,
        schema_path or ROOT / "config" / "local-control-stream-verification-design.schema.json",
    )
    validate_local_control_stream_verification_design_semantics(design)


def validate_dashboard_read_model_admission(
    admission: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only admission design for a dashboard expansion.

    A valid record only names missing source/RBAC/privacy/evidence contracts.
    It cannot expose an additional dashboard response, select a source, or
    register a route, poller, subscription, worker, or dispatch path.
    """
    _validate_json_event(
        admission,
        schema_path or ROOT / "config" / "dashboard-read-model-admission.schema.json",
    )
    validate_dashboard_read_model_admission_semantics(admission)


def validate_dashboard_demo_e2e_admission(
    admission: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only P5.3 demo/E2E admission design.

    A valid record names only missing model, pilot, truthfulness, evidence, and
    Owner/Admin prerequisites. It cannot create a demo, fixture, route, UI,
    browser run, poller, subscription, worker, or dispatch path.
    """
    _validate_json_event(
        admission,
        schema_path or ROOT / "config" / "dashboard-demo-e2e-admission.schema.json",
    )
    validate_dashboard_demo_e2e_admission_semantics(admission)


def validate_virtual_office_projection_admission(
    admission: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only P6.2 office-projection admission design.

    A valid record names only missing persisted state, privacy, truthfulness,
    accessibility, source, evidence, and Owner/Admin prerequisites. It cannot
    create a reducer, scene, asset, UI, route, browser run, worker, or runtime.
    """
    _validate_json_event(
        admission,
        schema_path or ROOT / "config" / "virtual-office-projection-admission.schema.json",
    )
    validate_virtual_office_projection_admission_semantics(admission)


def validate_virtual_office_scene_architecture_admission(
    admission: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only P6.1 scene-architecture admission design.

    A valid record names only missing state, source/license, asset, truthfulness,
    evidence, and Owner/Admin prerequisites. It cannot import a source, install
    a dependency, create a scene/asset/UI/route, build a frontend, or run one.
    """
    _validate_json_event(
        admission,
        schema_path or ROOT / "config" / "virtual-office-scene-architecture-admission.schema.json",
    )
    validate_virtual_office_scene_architecture_admission_semantics(admission)


def validate_unified_work_intake(intake: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate a metadata-only intake for the future unified work lifecycle.

    The contract deliberately accepts opaque references plus a digest, not task
    text, source content, paths, credentials, commands, or an execution request.
    """
    _validate_json_event(
        intake,
        schema_path or ROOT / "config" / "unified-work-intake.schema.json",
    )
    validate_unified_work_intake_semantics(intake)


def validate_unified_work_plan(plan: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate a proposal-only work plan and its explicit approval gates."""
    _validate_json_event(
        plan,
        schema_path or ROOT / "config" / "unified-work-plan.schema.json",
    )
    validate_unified_work_plan_semantics(plan)


def validate_unified_work_runtime_task(
    task: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate an immutable U14 control record without admitting queued work."""
    _validate_json_event(
        task,
        schema_path or ROOT / "config" / "unified-work-runtime-task.schema.json",
    )
    validate_unified_work_runtime_task_semantics(task)


def validate_unified_work_inventory(
    inventory: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a provenance-bound, metadata-only inventory from one source system."""
    _validate_json_event(
        inventory,
        schema_path or ROOT / "config" / "unified-work-inventory.schema.json",
    )
    validate_unified_work_inventory_semantics(inventory)


def validate_unified_reconciliation_report(
    report: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a read-only reconciliation report; it has no mutation semantics."""
    _validate_json_event(
        report,
        schema_path or ROOT / "config" / "unified-work-reconciliation-report.schema.json",
    )
    validate_unified_reconciliation_report_semantics(report)


def validate_unified_work_kanbo_proposal(
    proposal: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate an approved Kanbo task proposal while the adapter remains disabled."""
    _validate_json_event(
        proposal,
        schema_path or ROOT / "config" / "unified-work-kanbo-command-proposal.schema.json",
    )
    validate_unified_work_kanbo_proposal_semantics(proposal)


def validate_unified_work_evidence(
    evidence: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate one redacted metadata-only implementation, QA, or security evidence record."""
    _validate_json_event(
        evidence,
        schema_path or ROOT / "config" / "unified-work-evidence.schema.json",
    )
    validate_unified_work_evidence_semantics(evidence)


def validate_unified_qc_decision(decision: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate an independent QC decision with delivery dispatch still disabled."""
    _validate_json_event(
        decision,
        schema_path or ROOT / "config" / "unified-work-qc-decision.schema.json",
    )
    validate_unified_qc_decision_semantics(decision)


def validate_isolated_execution_readiness(
    readiness: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only prerequisite record for a future isolated worker pilot."""
    _validate_json_event(
        readiness,
        schema_path or ROOT / "config" / "isolated-execution-readiness.schema.json",
    )
    validate_isolated_execution_readiness_semantics(readiness)


def validate_isolated_execution_acceptance_preparation(
    preparation: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only plan for manual Owner/Admin host-acceptance collection."""
    _validate_json_event(
        preparation,
        schema_path or ROOT / "config" / "isolated-execution-acceptance-preparation.schema.json",
    )
    validate_isolated_execution_acceptance_preparation_semantics(preparation)


def validate_unified_gateway_acceptance_preparation(
    preparation: dict[str, Any], schema_path: Path | None = None
) -> None:
    """Validate a blocked-only plan for manual unified-gateway acceptance collection."""
    _validate_json_event(
        preparation,
        schema_path or ROOT / "config" / "unified-gateway-acceptance-preparation.schema.json",
    )
    validate_unified_gateway_acceptance_preparation_semantics(preparation)


def validate_delivery_readiness(readiness: dict[str, Any], schema_path: Path | None = None) -> None:
    """Validate a blocked-only delivery readiness record with no external dispatch."""
    _validate_json_event(
        readiness,
        schema_path or ROOT / "config" / "unified-work-delivery-readiness.schema.json",
    )
    validate_delivery_readiness_semantics(readiness)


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
