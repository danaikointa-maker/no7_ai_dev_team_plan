from __future__ import annotations

import json
from copy import deepcopy

import pytest
from no7_api.agent_capability_registry import (
    AGENT_CAPABILITY_REGISTRY_STATE,
    AgentCapabilityRegistryError,
    declared_agent_capability_registry,
)
from no7_api.contracts import load_team_config


def team_config() -> dict:
    return deepcopy(load_team_config())


def test_declared_agent_registry_is_deterministic_and_all_capabilities_stay_inactive() -> None:
    config = team_config()

    first = declared_agent_capability_registry(config)
    second = declared_agent_capability_registry(deepcopy(config))

    assert first == second
    assert set(first) == {
        "registry_version",
        "registry_state",
        "agent_count",
        "scheduler_state",
        "queue_state",
        "worker_runtime_state",
        "agents",
    }
    assert first["registry_state"] == AGENT_CAPABILITY_REGISTRY_STATE
    assert first["agent_count"] == len(config["agents"])
    assert first["scheduler_state"] == "not_created"
    assert first["queue_state"] == "not_created"
    assert first["worker_runtime_state"] == "disabled"
    assert [agent["agent_id"] for agent in first["agents"]] == sorted(
        agent["id"] for agent in config["agents"]
    )

    lead = next(agent for agent in first["agents"] if agent["agent_id"] == "lead")
    assert lead["declared_permissions"] == ["delegate", "plan", "read"]
    for agent in first["agents"]:
        assert set(agent) == {
            "agent_id",
            "role",
            "declared_permissions",
            "assignment_state",
            "execution_state",
            "shell_state",
            "source_access_state",
            "external_action_state",
        }
        assert agent["assignment_state"] == "not_created"
        assert agent["execution_state"] == "disabled"
        assert agent["shell_state"] == "disabled"
        assert agent["source_access_state"] == "not_granted"
        assert agent["external_action_state"] == "disabled"

    serialized = json.dumps(first).lower()
    assert "no7_" not in serialized
    assert "api_key" not in serialized
    assert "command" not in serialized


def test_registry_rejects_unknown_or_malformed_capabilities() -> None:
    unsafe = team_config()
    unsafe["agents"][0]["permissions"].append("shell")
    with pytest.raises(AgentCapabilityRegistryError, match="unapproved capability"):
        declared_agent_capability_registry(unsafe)

    missing_read = team_config()
    missing_read["agents"][0]["permissions"] = ["plan"]
    with pytest.raises(AgentCapabilityRegistryError, match="must include read"):
        declared_agent_capability_registry(missing_read)

    non_orchestrator_delegate = team_config()
    non_orchestrator_delegate["agents"][1]["permissions"].append("delegate")
    with pytest.raises(AgentCapabilityRegistryError, match="orchestrator"):
        declared_agent_capability_registry(non_orchestrator_delegate)

    extra_agent_field = team_config()
    extra_agent_field["agents"][0]["command"] = "deploy --production"
    with pytest.raises(AgentCapabilityRegistryError, match="exactly the approved contract"):
        declared_agent_capability_registry(extra_agent_field)


def test_registry_rejects_duplicate_agents_and_relaxed_execution_defaults() -> None:
    duplicate_agent = team_config()
    duplicate_agent["agents"].append(deepcopy(duplicate_agent["agents"][0]))
    with pytest.raises(AgentCapabilityRegistryError, match="ids must be unique"):
        declared_agent_capability_registry(duplicate_agent)

    unsafe_shell = team_config()
    unsafe_shell["execution"]["shell_default"] = "allow"
    with pytest.raises(AgentCapabilityRegistryError, match="shell_default must remain deny"):
        declared_agent_capability_registry(unsafe_shell)

    unsafe_deploy = team_config()
    unsafe_deploy["execution"]["production_deploy"] = "allow"
    with pytest.raises(AgentCapabilityRegistryError, match="production_deploy must remain deny"):
        declared_agent_capability_registry(unsafe_deploy)
