#!/usr/bin/env python3
"""Read-only offline check of the disabled Trading Pro service-identity policy.

This validates the committed policy contract only. It never contacts Keycloak, Vault,
Trading Pro, or a broker, and it cannot enable live requests. Output intentionally
contains no endpoint values or credentials.
"""

import json
import sys
from pathlib import Path

from jsonschema import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps" / "api"))

from no7_api.contracts import validate_trading_service_identity_policy  # noqa: E402


def main() -> int:
    policy_path = REPO_ROOT / "config" / "trading" / "service-identity.example.json"
    try:
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        validate_trading_service_identity_policy(policy)
    except (OSError, json.JSONDecodeError, ValidationError, ValueError, TypeError) as error:
        # Don't include exception text: malformed policy content may contain sensitive data.
        print(
            json.dumps(
                {
                    "policy_contract": "invalid",
                    "error_type": type(error).__name__,
                    "live_requests_enabled": False,
                },
                sort_keys=True,
            )
        )
        return 2

    provider = policy["provider_plan"]
    oauth = policy["oauth"]
    authorization = policy["authorization"]
    configured = all(
        (
            oauth["issuer"],
            oauth["token_endpoint"],
            provider["deployment_endpoint"],
            provider["realm"],
            provider["pki_mount"],
            provider["pki_role"],
            provider["certificate_rotation_owner"],
        )
    )
    print(
        json.dumps(
            {
                "policy_contract": "valid_disabled",
                "live_requests_enabled": policy["transport"]["live_requests_enabled"],
                "provisioning_metadata_present": bool(configured),
                "certificate_bound_client_credentials_proof_recorded": provider[
                    "token_binding_verified_for_client_credentials"
                ],
                "workspace_binding_count": len(authorization["workspace_bindings"]),
                "runtime_readiness": "not_verified",
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
