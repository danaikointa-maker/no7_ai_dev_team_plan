from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest
from no7_api.unified_gateway_acceptance_preparation import (
    compute_unified_gateway_acceptance_preparation_sha256,
)

ROOT = Path(__file__).resolve().parents[3]
RUNTIME_CONFIG_PATH = ROOT / "config" / "runtime.example.json"
RUNTIME_SCRIPT_PATH = ROOT / "scripts" / "runtime_config.py"
VERIFIER_SCRIPT_PATH = ROOT / "scripts" / "verify_gateway_acceptance_preparation.py"

DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runtime = load_module("runtime_config", RUNTIME_SCRIPT_PATH)
verifier = load_module("gateway_acceptance_verifier", VERIFIER_SCRIPT_PATH)


def preparation(config: object, environment: str = "development") -> dict:
    binding = runtime.unified_gateway_acceptance_binding(config, environment)
    record = {
        "schema_version": "1.0",
        "gateway_acceptance_plan_id": "ugap_runtime-bind-42",
        "mode": "gateway_acceptance_preparation_only",
        "preparation_state": "blocked_pending_owner_and_host_evidence",
        "runtime_binding": {
            **binding,
            "runtime_profile_slot_ref": "runtime-profile-slot-42",
            "release_manifest_sha256": DIGEST_A,
        },
        "owner_acceptance_gate": {
            "approval_state": "not_recorded",
            "eligible_roles": ["admin", "owner"],
            "approval_record_slot_ref": "gateway-owner-approval-slot-42",
            "approval_scope": "one_environment_one_reviewed_release",
        },
        "frontend_source_plan": {
            "collection_state": "not_collected",
            "components": [
                {
                    "component": "kanbo",
                    "component_source_sha256": DIGEST_A,
                    "source_provenance_slot_ref": "kanbo-provenance-slot-42",
                    "license_review_slot_ref": "kanbo-license-slot-42",
                    "production_build_slot_ref": "kanbo-build-slot-42",
                    "base_path_policy": "root_only",
                    "collection_state": "not_collected",
                },
                {
                    "component": "lamplark",
                    "component_source_sha256": DIGEST_B,
                    "source_provenance_slot_ref": "lamplark-provenance-slot-42",
                    "license_review_slot_ref": "lamplark-license-slot-42",
                    "production_build_slot_ref": "lamplark-build-slot-42",
                    "base_path_policy": "office_only",
                    "collection_state": "not_collected",
                },
            ],
        },
        "host_evidence_plan": {
            "host_reference": "windows-gateway-host-candidate-42",
            "collection_state": "not_collected",
            "evidence_slots": [
                {
                    "slot_id": "windows_gateway_host_inventory",
                    "slot_ref": "gateway-host-inventory-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "caddy_binary_provenance",
                    "slot_ref": "caddy-binary-slot-42",
                    "collection_mode": "owner_manual_read_only",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "caddy_configuration_validation_design",
                    "slot_ref": "caddy-validation-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "local_ca_browser_acceptance_design",
                    "slot_ref": "local-ca-browser-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
                {
                    "slot_id": "loopback_route_and_external_boundary_design",
                    "slot_ref": "route-boundary-design-slot-42",
                    "collection_mode": "owner_manual_policy_review",
                    "collection_state": "not_collected",
                },
            ],
        },
        "route_verification_plan": {
            "gateway_route_contract": "one_gateway_three_service_routes_v1",
            "kanbo_root_path": "/",
            "lamplark_base_path": "/office",
            "api_base_path": "/api",
            "websocket_state": "disabled",
            "verification_state": "not_run",
        },
        "gateway_policy_plan": {
            "gateway_listener_policy": "loopback_only",
            "internal_service_policy": "loopback_only",
            "legacy_dashboard_policy": "loopback_operator_only",
            "external_access_policy": "disabled_pending_separate_acceptance",
            "verification_state": "not_run",
        },
        "execution_constraints": {
            "gateway_start_state": "disabled",
            "service_start_state": "disabled",
            "tunnel_start_state": "disabled",
            "source_import_state": "disabled",
            "external_dispatch_state": "disabled",
        },
        "acceptance_plan_sha256": "0" * 64,
    }
    record["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(record)
    return record


def write_preparation(tmp_path: Path, record: dict) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "gateway-preparation.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def test_runtime_binding_is_deterministic_safe_and_route_sensitive() -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    first = runtime.unified_gateway_acceptance_binding(config, "development")
    second = runtime.unified_gateway_acceptance_binding(config, "development")

    assert first == second
    assert set(first) == {
        "environment",
        "expected_external_access_state",
        "expected_gateway_contract",
        "route_manifest_sha256",
        "runtime_config_sha256",
    }
    assert first["expected_external_access_state"] == "disabled"
    assert first["expected_gateway_contract"] == "one_gateway_three_service_routes_v1"
    assert all(len(first[key]) == 64 for key in ("runtime_config_sha256", "route_manifest_sha256"))

    changed = copy.deepcopy(config)
    changed.environments["development"]["services"]["api"]["port"] = 8999
    changed_binding = runtime.unified_gateway_acceptance_binding(changed, "development")
    assert changed_binding["runtime_config_sha256"] != first["runtime_config_sha256"]
    assert changed_binding["route_manifest_sha256"] != first["route_manifest_sha256"]


def test_verifier_accepts_a_matching_blocked_preparation_without_granting_acceptance(
    tmp_path: Path,
) -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    record = preparation(config)
    result = verifier.verify_gateway_acceptance_preparation(
        RUNTIME_CONFIG_PATH, "development", write_preparation(tmp_path, record)
    )

    assert result == {
        "admission_state": "blocked_pending_owner_and_host_evidence",
        "binding_state": "matches_validated_runtime_and_route_manifest",
        "environment": "development",
        "external_access_enabled": False,
        "host_acceptance": "not_granted",
    }
    serialized = json.dumps(result).lower()
    assert "slot" not in serialized and "sha256" not in serialized and "source" not in serialized


def test_verifier_cli_is_read_only_and_reports_only_a_blocked_result(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    preparation_path = write_preparation(tmp_path, preparation(config))

    exit_code = verifier.main(
        [
            "--config",
            str(RUNTIME_CONFIG_PATH),
            "--environment",
            "development",
            "--preparation",
            str(preparation_path),
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["admission_state"] == "blocked_pending_owner_and_host_evidence"
    assert payload["host_acceptance"] == "not_granted"
    assert preparation_path.read_text(encoding="utf-8")


def test_verifier_refuses_environment_and_runtime_route_drift(tmp_path: Path) -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    record = preparation(config)
    record["runtime_binding"]["route_manifest_sha256"] = DIGEST_A
    record["acceptance_plan_sha256"] = compute_unified_gateway_acceptance_preparation_sha256(record)
    with pytest.raises(runtime.RuntimeConfigError, match="route_manifest_sha256"):
        verifier.verify_gateway_acceptance_preparation(
            RUNTIME_CONFIG_PATH, "development", write_preparation(tmp_path, record)
        )

    matching_development = preparation(config)
    with pytest.raises(runtime.RuntimeConfigError, match="environment"):
        verifier.verify_gateway_acceptance_preparation(
            RUNTIME_CONFIG_PATH,
            "staging",
            write_preparation(tmp_path / "staging", matching_development),
        )


def test_binding_refuses_external_access_and_unsafe_preparation_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    enabled = copy.deepcopy(config)
    enabled.environments["development"]["external_access_enabled"] = True
    with pytest.raises(runtime.RuntimeConfigError, match="external access"):
        runtime.unified_gateway_acceptance_binding(enabled, "development")

    oversized = tmp_path / "oversized.json"
    oversized.write_bytes(b"{" + b"x" * verifier.MAX_PREPARATION_BYTES)
    with pytest.raises(verifier.GatewayAcceptanceVerificationError, match="1 to"):
        verifier.load_gateway_acceptance_preparation(oversized)

    malformed = tmp_path / "malformed.json"
    malformed.write_text('{"runtime_binding":', encoding="utf-8")
    with pytest.raises(verifier.GatewayAcceptanceVerificationError, match="valid UTF-8 JSON"):
        verifier.load_gateway_acceptance_preparation(malformed)

    duplicate_keys = tmp_path / "duplicate-keys.json"
    duplicate_keys.write_text('{"key":"first","key":"second"}', encoding="utf-8")
    with pytest.raises(verifier.GatewayAcceptanceVerificationError, match="duplicate JSON object"):
        verifier.load_gateway_acceptance_preparation(duplicate_keys)

    non_standard = tmp_path / "non-standard.json"
    non_standard.write_text('{"value":NaN}', encoding="utf-8")
    with pytest.raises(verifier.GatewayAcceptanceVerificationError, match="strict JSON"):
        verifier.load_gateway_acceptance_preparation(non_standard)

    regular = write_preparation(tmp_path / "real", preparation(config))
    symlink = tmp_path / "linked.json"
    symlink.symlink_to(regular)
    with pytest.raises(verifier.GatewayAcceptanceVerificationError, match="regular file"):
        verifier.load_gateway_acceptance_preparation(symlink)

    target = tmp_path / "identity-target.json"
    replacement = tmp_path / "identity-replacement.json"
    target.write_text('{"target":true}', encoding="utf-8")
    replacement.write_text('{"replacement":true}', encoding="utf-8")
    original_open = verifier.os.open

    def replace_before_open(path: str | Path, flags: int) -> int:
        if Path(path) == target:
            replacement.replace(target)
        return original_open(path, flags)

    monkeypatch.setattr(verifier.os, "open", replace_before_open)
    with pytest.raises(
        verifier.GatewayAcceptanceVerificationError, match="changed while it was being opened"
    ):
        verifier.load_gateway_acceptance_preparation(target)
