"""Read-only, deny-by-default projection of declared team-agent capabilities.

The registry validates a local team configuration and returns only safe agent
identity, role, and declared planning permissions. It never creates a queue,
worker, assignment, source checkout, shell, network action, Kanbo mutation,
GitHub operation, release, deployment, or delivery capability. Every declared
permission remains inactive until a separate approved runtime exists.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

AGENT_CAPABILITY_REGISTRY_VERSION = 1
AGENT_CAPABILITY_REGISTRY_STATE = "declared_capabilities_not_activated"
MAX_DECLARED_AGENTS = 32
MAX_DECLARED_PERMISSIONS = 8
AGENT_ID = re.compile(r"^[a-z][a-z0-9_-]{0,63}$")
AGENT_ROLE = re.compile(r"^[a-z][a-z0-9-]{0,63}$")
ALLOWED_DECLARED_PERMISSIONS = frozenset(
    {
        "delegate",
        "patch",
        "plan",
        "propose_deployment",
        "propose_migration",
        "read",
        "run_tests",
    }
)
AGENT_FIELDS = frozenset({"id", "role", "permissions"})


class AgentCapabilityRegistryError(ValueError):
    """A team configuration cannot safely form an inactive agent registry."""


def _require_mapping(value: object, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise AgentCapabilityRegistryError(f"{field_name} must be an object")
    return value


def _require_bounded_name(value: object, pattern: re.Pattern[str], field_name: str) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise AgentCapabilityRegistryError(f"{field_name} is invalid")
    return value


def _validated_agents(team_config: Mapping[str, Any]) -> list[dict[str, Any]]:
    execution = _require_mapping(team_config.get("execution"), "execution")
    if execution.get("shell_default") != "deny":
        raise AgentCapabilityRegistryError("execution.shell_default must remain deny")
    if execution.get("production_deploy") != "deny":
        raise AgentCapabilityRegistryError("execution.production_deploy must remain deny")

    agents = team_config.get("agents")
    if not isinstance(agents, list):
        raise AgentCapabilityRegistryError("agents must be a list")
    if not 1 <= len(agents) <= MAX_DECLARED_AGENTS:
        raise AgentCapabilityRegistryError(
            f"agents must contain 1 to {MAX_DECLARED_AGENTS} declarations"
        )

    agent_ids: set[str] = set()
    normalized: list[dict[str, Any]] = []
    for agent in agents:
        agent_mapping = _require_mapping(agent, "agent")
        if set(agent_mapping) != AGENT_FIELDS:
            raise AgentCapabilityRegistryError("agent fields are not exactly the approved contract")
        agent_id = _require_bounded_name(agent_mapping.get("id"), AGENT_ID, "agent.id")
        if agent_id in agent_ids:
            raise AgentCapabilityRegistryError("agent ids must be unique")
        agent_ids.add(agent_id)
        role = _require_bounded_name(agent_mapping.get("role"), AGENT_ROLE, "agent.role")
        permissions = agent_mapping.get("permissions")
        if not isinstance(permissions, list):
            raise AgentCapabilityRegistryError("agent.permissions must be a list")
        if not 1 <= len(permissions) <= MAX_DECLARED_PERMISSIONS:
            raise AgentCapabilityRegistryError(
                f"agent.permissions must contain 1 to {MAX_DECLARED_PERMISSIONS} values"
            )
        if any(not isinstance(permission, str) for permission in permissions):
            raise AgentCapabilityRegistryError("agent.permissions must contain strings")
        permission_set = set(permissions)
        if len(permission_set) != len(permissions):
            raise AgentCapabilityRegistryError("agent.permissions must be unique")
        unknown_permissions = permission_set - ALLOWED_DECLARED_PERMISSIONS
        if unknown_permissions:
            raise AgentCapabilityRegistryError("agent.permissions contain an unapproved capability")
        if "read" not in permission_set:
            raise AgentCapabilityRegistryError("agent.permissions must include read")
        if "delegate" in permission_set and role != "orchestrator":
            raise AgentCapabilityRegistryError("delegate is limited to the orchestrator role")
        normalized.append(
            {
                "agent_id": agent_id,
                "role": role,
                "declared_permissions": sorted(permission_set),
            }
        )
    return sorted(normalized, key=lambda agent: agent["agent_id"])


def declared_agent_capability_registry(team_config: Mapping[str, Any]) -> dict[str, Any]:
    """Return an inactive, deterministic projection of declared agent capabilities.

    Permission names only describe what a future separately authorized runtime
    may consider. They do not grant source access, shell execution, test runs,
    mutations, network access, delivery, or deployment in this code path.
    """

    if not isinstance(team_config, Mapping):
        raise AgentCapabilityRegistryError("team configuration must be an object")
    agents = _validated_agents(team_config)
    return {
        "registry_version": AGENT_CAPABILITY_REGISTRY_VERSION,
        "registry_state": AGENT_CAPABILITY_REGISTRY_STATE,
        "agent_count": len(agents),
        "scheduler_state": "not_created",
        "queue_state": "not_created",
        "worker_runtime_state": "disabled",
        "agents": [
            {
                **agent,
                "assignment_state": "not_created",
                "execution_state": "disabled",
                "shell_state": "disabled",
                "source_access_state": "not_granted",
                "external_action_state": "disabled",
            }
            for agent in agents
        ],
    }
