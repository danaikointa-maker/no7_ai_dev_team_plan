#!/usr/bin/env python3
"""Read-only validation of the disabled Dev/Gold lane policy example."""

import json
import sys
from pathlib import Path

import yaml
from jsonschema import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))

from no7_api.contracts import validate_trading_team_policy  # noqa: E402


def main() -> int:
    policy_path = REPO_ROOT / "config" / "trading-team.example.yaml"
    try:
        policy = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
        validate_trading_team_policy(policy)
    except (OSError, yaml.YAMLError, ValidationError, ValueError, TypeError) as error:
        # Report only an error class; don't echo config values into logs.
        print(
            json.dumps(
                {"policy_contract": "invalid", "error_type": type(error).__name__},
                sort_keys=True,
            )
        )
        return 2

    print(
        json.dumps(
            {
                "policy_contract": "valid_disabled",
                "development_lane_enabled": policy["lanes"]["development"]["enabled"],
                "gold_research_lane_enabled": policy["lanes"]["gold_research"]["enabled"],
                "gold_agent_roles": len(policy["agents"]),
                "execution_authority": policy["integration"]["execution_authority"],
                "runtime_loaded": False,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
