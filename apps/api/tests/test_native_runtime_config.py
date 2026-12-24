"""Contract tests for the native Windows gateway configuration.

These tests run on Linux CI without pretending that Caddy, cloudflared, or a
Windows certificate store exists. They pin the generated configuration's
fail-closed boundaries and leave real native-tool validation to the Windows
operator scripts.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[3]
RUNTIME_CONFIG_PATH = ROOT / "config" / "runtime.example.json"
RUNTIME_SCHEMA_PATH = ROOT / "config" / "runtime.schema.json"
NETWORK_STATUS_SCHEMA_PATH = ROOT / "config" / "network-status.schema.json"
RUNTIME_SCRIPT_PATH = ROOT / "scripts" / "runtime_config.py"
FRONTEND_AUDIT_PATH = ROOT / "scripts" / "verify_frontend_gateway.py"


def load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


runtime = load_module("native_runtime_config", RUNTIME_SCRIPT_PATH)
frontend_audit = load_module("native_frontend_gateway_audit", FRONTEND_AUDIT_PATH)


def example_document() -> dict[str, object]:
    return json.loads(RUNTIME_CONFIG_PATH.read_text(encoding="utf-8"))


def write_config(tmp_path: Path, document: dict[str, object]) -> Path:
    config_directory = tmp_path / "config"
    config_directory.mkdir(parents=True)
    path = config_directory / "runtime.local.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_example_runtime_config_and_schema_are_valid_and_default_closed() -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    schema = json.loads(RUNTIME_SCHEMA_PATH.read_text(encoding="utf-8"))

    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert set(config.environments) == {"development", "staging", "production"}
    assert all(not profile["external_access_enabled"] for profile in config.environments.values())
    for profile in config.environments.values():
        assert profile["gateway"]["listen_host"] == "127.0.0.1"
    for environment in ("development", "production"):
        profile = config.environments[environment]
        assert profile["services"]["kanbo"]["port"] == 3000
        assert profile["services"]["lamplark"]["port"] == 3001
        assert profile["services"]["api"]["port"] == 8000
        assert profile["services"]["legacy_dashboard"]["port"] == 5173
    staging = config.environments["staging"]
    assert staging["gateway"]["https_port"] == 8081
    assert staging["services"]["kanbo"]["port"] == 3100
    assert staging["services"]["lamplark"]["port"] == 3101
    assert staging["services"]["api"]["port"] == 8100
    assert staging["services"]["legacy_dashboard"]["port"] == 5174
    assert staging["dependencies"]["postgres"]["port"] == 5433
    assert staging["dependencies"]["redis"]["port"] == 6380


def test_process_plan_is_validated_project_owned_and_contains_no_secret_material() -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    plan = runtime.process_plan(config, "development")
    serialized = json.dumps(plan).lower()

    assert plan["gateway"]["command"][0] == "caddy"
    assert plan["gateway"]["port"] == 8080
    assert "ports" not in plan["gateway"]
    assert plan["services"]["kanbo"]["managed"] is True
    assert plan["services"]["api"]["managed"] is False
    assert plan["tunnel"]["external_access_enabled"] is False
    assert "credentials_file" not in serialized
    assert "password" not in serialized
    assert "secret" not in serialized
    assert "token" not in serialized


def test_one_gateway_manifest_exposes_only_the_three_core_services() -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    expected_paths = ["/", "/office", "/api"]
    expected_services = ["kanbo", "lamplark", "api"]
    expected_roles = ["main_command_center", "ai_virtual_office", "core_engine_api"]

    for environment in ("development", "staging", "production"):
        profile = config.environments[environment]
        routes = runtime.public_description(config, environment)["gateway"]["routes"]
        process_routes = runtime.process_plan(config, environment)["gateway"]["routes"]

        assert routes == process_routes
        assert [route["path"] for route in routes] == expected_paths
        assert [route["service"] for route in routes] == expected_services
        assert [route["role"] for route in routes] == expected_roles
        assert all(route["upstream"].startswith("http://127.0.0.1:") for route in routes)
        assert {route["service"] for route in routes} <= set(profile["services"])
        assert "legacy_dashboard" not in {route["service"] for route in routes}

        rendered = runtime.render_caddy(config, environment)
        assert str(profile["services"]["legacy_dashboard"]["port"]) not in rendered


def test_vm100_runtime_config_follows_current_release_without_overwriting_operator_file(
    tmp_path: Path,
) -> None:
    root = tmp_path / "opt" / "no7-officer"
    release = root / "releases" / "20261202.1"
    release.mkdir(parents=True)
    (root / "current").symlink_to(release, target_is_directory=True)
    output = root / "config" / "runtime.local.json"

    written = runtime.write_vm100_runtime_config(root, output)
    config = runtime.load_runtime_config(written)

    assert config.project_root == root.resolve()
    assert config.release_directory == release.resolve()
    assert config.state_directory == (root / "runtime").resolve()
    assert (
        config.environments["production"]["services"]["api"]["working_directory"]
        == release.resolve()
    )
    assert (
        config.environments["production"]["gateway"]["caddy_root_ca_path"]
        == (root / "runtime" / "caddy" / "pki" / "authorities" / "local" / "root.crt").resolve()
    )
    staging_plan = runtime.process_plan(config, "staging")
    assert staging_plan["gateway"]["port"] == 8081
    assert staging_plan["tunnel"]["config_path"] == str(
        root / "runtime" / "cloudflared" / "staging.yml"
    )
    assert "ports" not in staging_plan["gateway"]
    assert staging_plan["services"]["api"]["port"] == 8100
    with pytest.raises(runtime.RuntimeConfigError, match="refusing to overwrite"):
        runtime.write_vm100_runtime_config(root, output)


def test_caddy_rendering_keeps_route_order_loopback_and_no_cache_api() -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    rendered = runtime.render_caddy(config, "development")

    assert "bind 127.0.0.1" in rendered
    assert "admin off" in rendered
    assert "admin 127.0.0.1" not in rendered
    assert "tls internal" in rendered
    assert "@api path /api/v1 /api/v1/*" in rendered
    assert "@kanbo_api path /api /api/*" in rendered
    assert "reverse_proxy http://127.0.0.1:8000" in rendered
    assert 'Cache-Control "no-store, private, max-age=0"' in rendered
    assert "@websocket path /ws /ws/*" in rendered
    assert "WebSocket service is not configured." in rendered
    assert "@office path /office /office/*" in rendered
    assert "reverse_proxy http://127.0.0.1:3001" in rendered
    assert "reverse_proxy http://127.0.0.1:3000" in rendered
    assert "path_regexp source_map \\.map$" in rendered
    assert (
        rendered.index("@api path")
        < rendered.index("@kanbo_api path")
        < rendered.index("@websocket path")
        < rendered.index("@office path")
    )
    assert "0.0.0.0" not in rendered
    staging = runtime.render_caddy(config, "staging")
    assert "https://localhost:8081" in staging
    assert "admin off" in staging
    assert "reverse_proxy http://127.0.0.1:8100" in staging
    assert "reverse_proxy http://127.0.0.1:3101" in staging
    assert "reverse_proxy http://127.0.0.1:3100" in staging


def test_tunnel_rendering_requires_explicit_external_gate_and_keeps_tls_verification() -> None:
    config = runtime.load_runtime_config(RUNTIME_CONFIG_PATH)
    with pytest.raises(runtime.RuntimeConfigError, match="external access is disabled"):
        runtime.render_tunnel(config, "production")

    enabled = copy.deepcopy(config)
    enabled.environments["production"]["external_access_enabled"] = True
    enabled.environments["production"]["tunnel"]["credentials_file"] = (
        "C:/ProgramData/cloudflared/no7.json"
    )
    rendered = runtime.render_tunnel(enabled, "production")

    assert 'tunnel: "no7-officer-team"' in rendered
    assert 'hostname: "officer.youridea168.com"' in rendered
    assert 'originServerName: "localhost"' in rendered
    assert 'httpHostHeader: "officer.youridea168.com"' in rendered
    assert "noTLSVerify: false" in rendered
    assert "noTLSVerify: true" not in rendered
    assert "caPool:" in rendered


def test_runtime_config_rejects_public_listener_and_unapproved_command(tmp_path: Path) -> None:
    public_listener = example_document()
    public_listener["environments"]["development"]["services"]["kanbo"]["host"] = "0.0.0.0"
    with pytest.raises(runtime.RuntimeConfigError, match="loopback"):
        runtime.load_runtime_config(write_config(tmp_path / "listener", public_listener))

    unexpected_staging_port = example_document()
    unexpected_staging_port["environments"]["staging"]["services"]["api"]["port"] = 8000
    with pytest.raises(runtime.RuntimeConfigError, match="fixed staging port"):
        runtime.load_runtime_config(write_config(tmp_path / "port", unexpected_staging_port))

    unapproved_state_directory = example_document()
    unapproved_state_directory["state_directory"] = "apps/api"
    with pytest.raises(runtime.RuntimeConfigError, match="state_directory must be"):
        runtime.load_runtime_config(
            write_config(tmp_path / "state-directory", unapproved_state_directory)
        )

    unexpected_public_hostname = example_document()
    unexpected_public_hostname["environments"]["production"]["gateway"]["public_hostname"] = (
        "unapproved.example.test"
    )
    with pytest.raises(runtime.RuntimeConfigError, match="approved production hostname"):
        runtime.load_runtime_config(write_config(tmp_path / "hostname", unexpected_public_hostname))

    csrf_disabled = example_document()
    csrf_disabled["environments"]["production"]["security"]["csrf_protection_required"] = False
    with pytest.raises(runtime.RuntimeConfigError, match="must remain true"):
        runtime.load_runtime_config(write_config(tmp_path / "csrf", csrf_disabled))

    arbitrary_command = example_document()
    arbitrary_command["environments"]["development"]["services"]["kanbo"]["command"] = [
        "powershell",
        "-Command",
        "whoami",
    ]
    with pytest.raises(runtime.RuntimeConfigError, match="not approved"):
        runtime.load_runtime_config(write_config(tmp_path / "command", arbitrary_command))

    tunnel_as_service = example_document()
    tunnel_as_service["environments"]["development"]["services"]["kanbo"]["command"] = [
        "cloudflared",
        "tunnel",
        "run",
    ]
    with pytest.raises(runtime.RuntimeConfigError, match="not approved for this service"):
        runtime.load_runtime_config(write_config(tmp_path / "tunnel-as-service", tunnel_as_service))

    altered_npm_script = example_document()
    altered_npm_script["environments"]["development"]["services"]["kanbo"]["command"][2] = "evil"
    with pytest.raises(runtime.RuntimeConfigError, match="fixed command template"):
        runtime.load_runtime_config(write_config(tmp_path / "altered-npm", altered_npm_script))

    altered_working_directory = example_document()
    altered_working_directory["environments"]["development"]["services"]["kanbo"][
        "working_directory"
    ] = "apps/api"
    with pytest.raises(runtime.RuntimeConfigError, match="approved release-relative path"):
        runtime.load_runtime_config(
            write_config(tmp_path / "altered-working-directory", altered_working_directory)
        )

    forbidden_admin_port = example_document()
    forbidden_admin_port["environments"]["staging"]["gateway"]["admin_port"] = 2020
    with pytest.raises(runtime.RuntimeConfigError, match="unknown"):
        runtime.load_runtime_config(write_config(tmp_path / "admin-port", forbidden_admin_port))

    forbidden_route_override = example_document()
    forbidden_route_override["environments"]["production"]["gateway"]["routes"] = [
        {"path": "/", "service": "legacy_dashboard"}
    ]
    with pytest.raises(runtime.RuntimeConfigError, match="unknown"):
        runtime.load_runtime_config(
            write_config(tmp_path / "route-override", forbidden_route_override)
        )

    in_repository_tunnel_credential = example_document()
    production = in_repository_tunnel_credential["environments"]["production"]
    production["external_access_enabled"] = True
    production["tunnel"]["credentials_file"] = "config/cloudflared/no7.json"
    with pytest.raises(runtime.RuntimeConfigError, match="absolute path outside project_root"):
        runtime.load_runtime_config(
            write_config(tmp_path / "tunnel-credential", in_repository_tunnel_credential)
        )

    external_tunnel_credential = example_document()
    production = external_tunnel_credential["environments"]["production"]
    production["external_access_enabled"] = True
    credential_path = (tmp_path / "operator-secrets" / "no7-production.json").as_posix()
    production["tunnel"]["credentials_file"] = credential_path
    accepted = runtime.load_runtime_config(
        write_config(tmp_path / "external-tunnel-credential", external_tunnel_credential)
    )
    assert Path(accepted.environments["production"]["tunnel"]["credentials_file"]) == Path(
        credential_path
    )


def test_runtime_config_rejects_secret_bearing_environment_values(tmp_path: Path) -> None:
    document = example_document()
    document["environments"]["production"]["services"]["api"]["environment"][
        "NO7_DATABASE_PASSWORD"
    ] = "not-allowed-here"

    with pytest.raises(runtime.RuntimeConfigError, match="secret-bearing"):
        runtime.load_runtime_config(write_config(tmp_path / "secret", document))

    path_override = example_document()
    path_override["environments"]["development"]["services"]["kanbo"]["environment"]["PATH"] = (
        "C:/unreviewed-bin"
    )
    with pytest.raises(runtime.RuntimeConfigError, match="not approved for this service"):
        runtime.load_runtime_config(write_config(tmp_path / "path-override", path_override))

    environment_value_override = example_document()
    environment_value_override["environments"]["development"]["services"]["kanbo"]["environment"][
        "NODE_ENV"
    ] = "development"
    with pytest.raises(runtime.RuntimeConfigError, match="approved fixed runtime values"):
        runtime.load_runtime_config(
            write_config(tmp_path / "environment-value", environment_value_override)
        )


def write_frontend_fixture(root: Path, name: str, next_config: str) -> Path:
    root.mkdir(parents=True)
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": name,
                "private": True,
                "scripts": {"build": "next build", "start": "next start"},
            }
        ),
        encoding="utf-8",
    )
    (root / "LICENSE").write_text("private license verified by fixture", encoding="utf-8")
    (root / "next.config.ts").write_text(next_config, encoding="utf-8")
    return root


def test_frontend_gateway_audit_requires_base_path_relative_urls_and_license(
    tmp_path: Path,
) -> None:
    kanbo = write_frontend_fixture(tmp_path / "kanbo", "kanbo", "export default {};\n")
    lamplark = write_frontend_fixture(
        tmp_path / "lamplark", "lamplark", 'export default { basePath: "/office" };\n'
    )

    assert frontend_audit.report(kanbo, lamplark)["ok"] is True

    app_directory = lamplark / "app"
    app_directory.mkdir()
    (app_directory / "page.tsx").write_text(
        'fetch("http://localhost:8000/api/v1/status"); <img src="/texture.png" />',
        encoding="utf-8",
    )
    findings = frontend_audit.report(kanbo, lamplark)
    codes = {finding["code"] for finding in findings["findings"]}
    assert findings["ok"] is False
    assert {"hardcoded_browser_localhost", "lamplark_rooted_asset"} <= codes


def test_powershell_gate_scripts_are_present_and_never_install_or_stop_global_tunnels() -> None:
    scripts = {
        name: (ROOT / "scripts" / name).read_text(encoding="utf-8")
        for name in (
            "check-environment.ps1",
            "setup.ps1",
            "setup-gateway.ps1",
            "setup-tunnel.ps1",
            "status.ps1",
            "start.ps1",
            "stop.ps1",
            "restart.ps1",
            "test.ps1",
            "doctor.ps1",
            "deploy-staging.ps1",
            "deploy-production.ps1",
        )
    }
    module = (ROOT / "scripts" / "lib" / "No7.Runtime.psm1").read_text(encoding="utf-8")

    assert "Invoke-Expression" not in module
    script_text = "\n".join(scripts.values()).lower()
    assert "docker.exe" not in script_text and "docker compose" not in script_text
    assert "wsl.exe" not in script_text
    assert "service install" not in scripts["setup-tunnel.ps1"].lower()
    assert " stop " not in scripts["setup-tunnel.ps1"].lower()
    assert "start any Windows cloudflared service" in scripts["setup-tunnel.ps1"]


def test_lifecycle_scripts_only_control_recorded_project_processes() -> None:
    start = (ROOT / "scripts" / "start.ps1").read_text(encoding="utf-8")
    stop = (ROOT / "scripts" / "stop.ps1").read_text(encoding="utf-8")
    restart = (ROOT / "scripts" / "restart.ps1").read_text(encoding="utf-8")
    module = (ROOT / "scripts" / "lib" / "No7.Runtime.psm1").read_text(encoding="utf-8")

    assert "verify_frontend_gateway.py" in start
    assert "Assert-ExternalApproval" in start
    assert "external_access_enabled" in start
    assert "Tunnel config differs from the validated current runtime configuration" in start
    assert "tunnel ingress validate" in start
    assert "Start-No7OwnedProcess" in start
    assert "Stop-No7OwnedProcess" in stop
    assert "stop.ps1" in restart and "start.ps1" in restart
    assert "Test-No7ProcessRecordOwnership" in module
    assert "taskkill.exe" in module
    assert "Refusing to take ownership of an unknown process" in module
    assert "Get-Service" not in "\n".join((start, stop, restart))
    assert "StrictHostKeyChecking=yes" in module
    assert "StrictHostKeyChecking=no" not in module
    assert "sudo -n --" in module
    assert "/opt/no7-officer-stage" in module
    assert "192.168.1.10" not in module
    assert "RemoteCertificateValidationCallback" not in module
    assert "AuthenticateAsClient($ServerName)" in module
    assert "-MaximumRedirection 0" in module
    assert "process-resolution environment variable" in module
    assert "PYTHONHOME" in module and "NODE_OPTIONS" in module
    assert "Assert-No7ApprovedProcessCommand" in module
    assert "approved command template" in module
    assert "Assert-No7RuntimeProjectRoot" in module
    assert "reviewed checkout" in module
    assert "ConvertTo-No7WindowsCommandLineArgument" in module
    assert "-ArgumentList $argumentLine" in module
    assert "$Plan.PSObject.Properties['ports']" in module
    assert "processes\\$Environment\\$Name.json" in module
    assert "$env:SystemRoot\\System32\\taskkill.exe" in module
    staging_deploy = (ROOT / "scripts" / "deploy-staging.ps1").read_text(encoding="utf-8")
    assert "Invoke-No7Vm100Deploy" in staging_deploy
    assert "/etc/no7-officer/staging/approvals/" in staging_deploy
    production = (ROOT / "scripts" / "deploy-production.ps1").read_text(encoding="utf-8")
    assert "/etc/no7-officer/production/approvals/" in production
    assert "ConfirmPublicHostname" in production
    assert "officer.youridea168.com" in production


def test_network_status_contract_is_measured_and_writeable_but_not_configuration() -> None:
    schema = json.loads(NETWORK_STATUS_SCHEMA_PATH.read_text(encoding="utf-8"))
    status_script = (ROOT / "scripts" / "status.ps1").read_text(encoding="utf-8")

    assert schema["title"] == "No7 Native Runtime Network Status v1"
    assert schema["properties"]["report_version"]["const"] == 1
    assert schema["properties"]["source"]["const"] == "native-runtime-status"
    assert "automation_logs" in schema["required"]
    assert "connection_logs" not in schema["required"]
    assert "Test-No7HttpEndpoint" in status_script
    assert "Test-No7TcpEndpoint" in status_script
    assert "Get-No7TlsCertificateStatus" in status_script
    assert "matching_process_detected" in status_script
    assert "automation_logs" in status_script
    assert "WriteStatusFile" in status_script
    assert "Move-Item" in status_script
