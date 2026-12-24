"""Validate and render the safe native-runtime configuration for No7.

The configuration is deliberately limited to local loopback services and known
project commands. It is not a generic process runner and it never stores tunnel
tokens, credentials, private keys, database passwords, or API keys.

The generated files are inputs to Caddy and cloudflared. Rendering them does
not start a process or enable Cloudflare access; the PowerShell automation adds
separate operator confirmation gates for those actions.
"""

from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PROFILE_NAMES = frozenset({"development", "staging", "production"})
SERVICE_NAMES = ("kanbo", "lamplark", "api", "legacy_dashboard")
# The browser-facing product is deliberately one gateway with these three fixed
# routes. The legacy dashboard remains a loopback-only operator tool and must
# never become a fourth route through the unified user ingress.
UNIFIED_GATEWAY_ROUTE_CONTRACT: tuple[tuple[str, str, str], ...] = (
    ("kanbo", "/", "main_command_center"),
    ("lamplark", "/office", "ai_virtual_office"),
    ("api", "/api", "core_engine_api"),
)
UNIFIED_GATEWAY_SERVICE_NAMES = frozenset(route[0] for route in UNIFIED_GATEWAY_ROUTE_CONTRACT)
UNIFIED_GATEWAY_ACCEPTANCE_CONTRACT = "one_gateway_three_service_routes_v1"
UNIFIED_GATEWAY_ACCEPTANCE_BINDING_VERSION = 2
NO7_API_NAMESPACE = "/api/v1"
KANBO_API_NAMESPACE = "/api"
DEPENDENCY_NAMES = ("postgres", "redis", "ai_server")
PROFILE_GATEWAY_PORTS = {"development": 8080, "staging": 8081, "production": 8080}
PROFILE_PUBLIC_HOSTNAMES = {
    "development": "officer-dev.youridea168.com",
    "staging": "officer-stage.youridea168.com",
    "production": "officer.youridea168.com",
}
PROFILE_SERVICE_PORTS = {
    "development": {"kanbo": 3000, "lamplark": 3001, "api": 8000, "legacy_dashboard": 5173},
    "staging": {"kanbo": 3100, "lamplark": 3101, "api": 8100, "legacy_dashboard": 5174},
    "production": {"kanbo": 3000, "lamplark": 3001, "api": 8000, "legacy_dashboard": 5173},
}
PROFILE_DEPENDENCY_PORTS = {
    "development": {"postgres": 5432, "redis": 6379, "ai_server": 0},
    "staging": {"postgres": 5433, "redis": 6380, "ai_server": 0},
    "production": {"postgres": 5432, "redis": 6379, "ai_server": 0},
}
PROFILE_TUNNEL_NAMES = {
    "development": "no7-officer-team-development",
    "staging": "no7-officer-team-stage",
    "production": "no7-officer-team",
}
PROFILE_MANAGED_SERVICES = {
    "development": {"kanbo": True, "lamplark": True, "api": False, "legacy_dashboard": False},
    "staging": {"kanbo": True, "lamplark": True, "api": True, "legacy_dashboard": False},
    "production": {"kanbo": True, "lamplark": True, "api": True, "legacy_dashboard": False},
}
SERVICE_HEALTH_PATHS = {
    "kanbo": "/",
    "lamplark": "/office",
    "api": "/health/ready",
    "legacy_dashboard": "/",
}
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
SERVICE_EXECUTABLES = {
    "kanbo": frozenset({"npm"}),
    "lamplark": frozenset({"npm"}),
    "api": frozenset({"py", "python", "python.exe"}),
    "legacy_dashboard": frozenset({"npm"}),
}
SERVICE_ENVIRONMENT_NAMES = {
    "kanbo": frozenset({"NODE_ENV"}),
    "lamplark": frozenset({"NODE_ENV", "NEXT_PUBLIC_NO7_API_BASE"}),
    "api": frozenset({"PYTHONPATH", "NO7_ENVIRONMENT", "NO7_EXPOSE_DOCS"}),
    "legacy_dashboard": frozenset({"NODE_ENV"}),
}
STATIC_SERVICE_ENVIRONMENT = {
    "kanbo": {"NODE_ENV": "production"},
    "lamplark": {"NODE_ENV": "production", "NEXT_PUBLIC_NO7_API_BASE": "/api"},
    "legacy_dashboard": {"NODE_ENV": "production"},
}
SERVICE_WORKING_DIRECTORIES = {
    "kanbo": "resource/07-kanbo",
    "lamplark": "resource/134-lamplark",
    "api": ".",
    "legacy_dashboard": "apps/dashboard",
}
SENSITIVE_ENV_NAME = re.compile(r"(?:PASSWORD|SECRET|TOKEN|PRIVATE_KEY|API_KEY)$")
HOSTNAME_PATTERN = re.compile(r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?$")


class RuntimeConfigError(ValueError):
    """An unsafe or incomplete native-runtime configuration."""


@dataclass(frozen=True)
class RuntimeConfig:
    """Validated configuration plus paths resolved relative to the repository."""

    source_path: Path
    project_root: Path
    release_directory: Path
    state_directory: Path
    environments: dict[str, dict[str, Any]]


def _mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RuntimeConfigError(f"{label} must be an object")
    return value


def _list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise RuntimeConfigError(f"{label} must be a list")
    return value


def _string(value: Any, label: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise RuntimeConfigError(f"{label} must be a string")
    result = value.strip()
    if not result and not allow_empty:
        raise RuntimeConfigError(f"{label} must not be empty")
    return result


def _boolean(value: Any, label: str) -> bool:
    if not isinstance(value, bool):
        raise RuntimeConfigError(f"{label} must be true or false")
    return value


def _port(value: Any, label: str, *, allow_zero: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RuntimeConfigError(f"{label} must be an integer port")
    if value == 0 and allow_zero:
        return value
    if not 1 <= value <= 65535:
        raise RuntimeConfigError(f"{label} must be between 1 and 65535")
    return value


def _contract_error(label: str, missing: list[str], unknown: list[str]) -> RuntimeConfigError:
    return RuntimeConfigError(
        f"{label} fields do not match the supported contract; missing={missing} unknown={unknown}"
    )


def _is_loopback(host: str) -> bool:
    if host.lower() in LOOPBACK_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _is_private_or_loopback(host: str) -> bool:
    if _is_loopback(host):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_private


def _hostname(value: Any, label: str) -> str:
    hostname = _string(value, label).lower().rstrip(".")
    if not HOSTNAME_PATTERN.fullmatch(hostname) or ".." in hostname:
        raise RuntimeConfigError(f"{label} must be a DNS hostname without a scheme or path")
    return hostname


def _expand_windows_variables(value: str) -> str:
    """Expand both POSIX and Windows-style environment placeholders at runtime."""

    expanded = os.path.expandvars(value)

    def replace(match: re.Match[str]) -> str:
        return os.environ.get(match.group(1), match.group(0))

    return re.sub(r"%([A-Za-z_][A-Za-z0-9_]*)%", replace, expanded)


def _resolve_under_root(value: Any, label: str, project_root: Path) -> Path:
    raw = _string(value, label)
    candidate = Path(_expand_windows_variables(raw)).expanduser()
    resolved = (
        candidate.resolve() if candidate.is_absolute() else (project_root / candidate).resolve()
    )
    try:
        resolved.relative_to(project_root)
    except ValueError as error:
        raise RuntimeConfigError(f"{label} must stay under project_root") from error
    return resolved


def _resolve_external_secret_path(value: Any, label: str, project_root: Path) -> Path:
    """Resolve an operator-provisioned credential path without permitting it in source/state."""

    raw = _string(value, label)
    candidate = Path(_expand_windows_variables(raw)).expanduser()
    if not candidate.is_absolute():
        raise RuntimeConfigError(f"{label} must be an absolute path outside project_root")
    resolved = candidate.resolve()
    try:
        resolved.relative_to(project_root)
    except ValueError:
        return resolved
    raise RuntimeConfigError(f"{label} must stay outside project_root and outside the repository")


def _validate_command(value: Any, label: str, allowed_executables: frozenset[str]) -> list[str]:
    command = _list(value, label)
    if not command:
        raise RuntimeConfigError(f"{label} must name a supported executable")
    if any(not isinstance(part, str) or not part.strip() for part in command):
        raise RuntimeConfigError(f"{label} entries must be non-empty strings")
    executable = command[0].strip().lower()
    if executable not in allowed_executables:
        raise RuntimeConfigError(
            f"{label} executable {command[0]!r} is not approved for this service"
        )
    if any("\x00" in part or "\r" in part or "\n" in part for part in command):
        raise RuntimeConfigError(f"{label} must not contain control characters")
    return [part.strip() for part in command]


def _validate_environment(value: Any, label: str, allowed_names: frozenset[str]) -> dict[str, str]:
    environment = _mapping(value, label)
    result: dict[str, str] = {}
    for name, item in environment.items():
        if not isinstance(name, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            raise RuntimeConfigError(f"{label} contains an invalid environment name")
        if SENSITIVE_ENV_NAME.search(name) and not name.endswith("_KEY_ID"):
            raise RuntimeConfigError(
                f"{label}.{name} looks secret-bearing; inject it outside runtime.local.json"
            )
        if name not in allowed_names:
            raise RuntimeConfigError(f"{label}.{name} is not approved for this service")
        if not isinstance(item, str) or any(
            character in item for character in ("\x00", "\r", "\n")
        ):
            raise RuntimeConfigError(f"{label}.{name} must be a plain one-line string")
        result[name] = item
    return result


def _validate_service_working_directory(
    service_name: str, value: Any, release_directory: Path
) -> Path:
    working_directory = _resolve_under_root(
        value, f"services.{service_name}.working_directory", release_directory
    )
    expected = (release_directory / SERVICE_WORKING_DIRECTORIES[service_name]).resolve()
    if working_directory != expected:
        raise RuntimeConfigError(
            f"services.{service_name}.working_directory must be the approved release-relative path"
        )
    return working_directory


def _validate_service_command(
    service_name: str, command: list[str], host: str, port: int
) -> list[str]:
    if service_name in {"kanbo", "lamplark"}:
        expected = ["npm", "run", "start", "--", "--hostname", host, "--port", str(port)]
    elif service_name == "legacy_dashboard":
        expected = ["npm", "run", "preview", "--", "--host", host, "--port", str(port)]
    else:
        expected = [
            command[0],
            "-m",
            "uvicorn",
            "no7_api.main:app",
            "--host",
            host,
            "--port",
            str(port),
        ]
    if command != expected:
        raise RuntimeConfigError(
            f"services.{service_name}.command must match the approved fixed command template"
        )
    return command


def _validate_service_environment(
    service_name: str, environment: dict[str, str], profile_name: str
) -> dict[str, str]:
    if service_name == "api":
        expected = {
            "PYTHONPATH": "apps/api",
            "NO7_ENVIRONMENT": profile_name,
            "NO7_EXPOSE_DOCS": "false",
        }
    else:
        expected = STATIC_SERVICE_ENVIRONMENT[service_name]
    if environment != expected:
        raise RuntimeConfigError(
            f"services.{service_name}.environment must match the approved fixed runtime values"
        )
    return environment


def _validate_service(
    name: str,
    value: Any,
    release_directory: Path,
    used_ports: set[int],
    profile_name: str,
) -> dict[str, Any]:
    service = _mapping(value, f"services.{name}")
    required = {
        "managed",
        "working_directory",
        "host",
        "port",
        "scheme",
        "health_path",
        "command",
        "environment",
    }
    missing = sorted(required - set(service))
    unknown = sorted(set(service) - required)
    if missing or unknown:
        raise _contract_error(f"services.{name}", missing, unknown)
    host = _string(service["host"], f"services.{name}.host").lower()
    if host != "127.0.0.1":
        raise RuntimeConfigError(
            f"services.{name}.host must be the fixed loopback address 127.0.0.1"
        )
    port = _port(service["port"], f"services.{name}.port")
    if port != PROFILE_SERVICE_PORTS[profile_name][name]:
        raise RuntimeConfigError(f"services.{name}.port must match the fixed {profile_name} port")
    if port in used_ports:
        raise RuntimeConfigError(f"services.{name}.port duplicates another internal web service")
    used_ports.add(port)
    scheme = _string(service["scheme"], f"services.{name}.scheme").lower()
    if scheme != "http":
        raise RuntimeConfigError(f"services.{name}.scheme must be the fixed internal HTTP scheme")
    health_path = _string(service["health_path"], f"services.{name}.health_path")
    if health_path != SERVICE_HEALTH_PATHS[name]:
        raise RuntimeConfigError(
            f"services.{name}.health_path must match the approved fixed health path"
        )
    managed = _boolean(service["managed"], f"services.{name}.managed")
    if managed is not PROFILE_MANAGED_SERVICES[profile_name][name]:
        raise RuntimeConfigError(
            f"services.{name}.managed must match the fixed {profile_name} lifecycle plan"
        )
    command = _validate_service_command(
        name,
        _validate_command(
            service["command"], f"services.{name}.command", SERVICE_EXECUTABLES[name]
        ),
        host,
        port,
    )
    environment = _validate_service_environment(
        name,
        _validate_environment(
            service["environment"],
            f"services.{name}.environment",
            SERVICE_ENVIRONMENT_NAMES[name],
        ),
        profile_name,
    )
    return {
        "managed": managed,
        "working_directory": _validate_service_working_directory(
            name, service["working_directory"], release_directory
        ),
        "host": host,
        "port": port,
        "scheme": scheme,
        "health_path": health_path,
        "command": command,
        "environment": environment,
    }


def _validate_dependency(name: str, value: Any, profile_name: str) -> dict[str, Any]:
    dependency = _mapping(value, f"dependencies.{name}")
    required = {"host", "port", "health_path"}
    missing = sorted(required - set(dependency))
    unknown = sorted(set(dependency) - required)
    if missing or unknown:
        raise _contract_error(f"dependencies.{name}", missing, unknown)
    host = _string(dependency["host"], f"dependencies.{name}.host").lower()
    if name in {"postgres", "redis"} and host != "127.0.0.1":
        raise RuntimeConfigError(
            f"dependencies.{name}.host must be the fixed loopback address 127.0.0.1"
        )
    if name == "ai_server" and not _is_private_or_loopback(host):
        raise RuntimeConfigError(
            "dependencies.ai_server.host must be a private or loopback address"
        )
    port = _port(dependency["port"], f"dependencies.{name}.port", allow_zero=name == "ai_server")
    if port != PROFILE_DEPENDENCY_PORTS[profile_name][name]:
        raise RuntimeConfigError(
            f"dependencies.{name}.port must match the fixed {profile_name} port"
        )
    health_path = dependency["health_path"]
    if health_path is not None:
        health_path = _string(health_path, f"dependencies.{name}.health_path")
        if not health_path.startswith("/") or "://" in health_path:
            raise RuntimeConfigError(
                f"dependencies.{name}.health_path must be a relative URL path or null"
            )
    return {"host": host, "port": port, "health_path": health_path}


def _validate_security(value: Any, label: str, gateway: Mapping[str, Any]) -> dict[str, Any]:
    security = _mapping(value, label)
    required = {"allowed_origins", "oidc_redirect_uris", "csrf_protection_required"}
    missing = sorted(required - set(security))
    unknown = sorted(set(security) - required)
    if missing or unknown:
        raise _contract_error(label, missing, unknown)
    allowed_origins = [
        _string(origin, f"{label}.allowed_origins")
        for origin in _list(security["allowed_origins"], f"{label}.allowed_origins")
    ]
    redirect_uris = [
        _string(uri, f"{label}.oidc_redirect_uris")
        for uri in _list(security["oidc_redirect_uris"], f"{label}.oidc_redirect_uris")
    ]
    if len(set(allowed_origins)) != len(allowed_origins) or len(set(redirect_uris)) != len(
        redirect_uris
    ):
        raise RuntimeConfigError(f"{label} must not repeat origins or redirect URIs")
    local_origin = f"https://{gateway['local_hostname']}:{gateway['https_port']}"
    public_origin = f"https://{gateway['public_hostname']}"
    expected_origins = {local_origin, public_origin}
    if set(allowed_origins) != expected_origins:
        raise RuntimeConfigError(
            f"{label}.allowed_origins must contain exactly the local and public gateway origins"
        )
    expected_redirect_uris = {
        f"{local_origin}/auth/callback",
        f"{public_origin}/auth/callback",
    }
    if set(redirect_uris) != expected_redirect_uris:
        raise RuntimeConfigError(
            f"{label}.oidc_redirect_uris must contain exactly the approved HTTPS gateway callbacks"
        )
    for uri in redirect_uris:
        parsed = urlparse(uri)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if (
            parsed.scheme != "https"
            or origin not in expected_origins
            or parsed.path != "/auth/callback"
            or parsed.params
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise RuntimeConfigError(
                f"{label}.oidc_redirect_uris must be exact HTTPS gateway callback URLs"
            )
    csrf_protection_required = _boolean(
        security["csrf_protection_required"], f"{label}.csrf_protection_required"
    )
    if not csrf_protection_required:
        raise RuntimeConfigError(f"{label}.csrf_protection_required must remain true")
    return {
        "allowed_origins": allowed_origins,
        "oidc_redirect_uris": redirect_uris,
        "csrf_protection_required": csrf_protection_required,
    }


def _validate_profile(
    name: str,
    value: Any,
    project_root: Path,
    release_directory: Path,
    state_directory: Path,
) -> dict[str, Any]:
    profile = _mapping(value, f"environments.{name}")
    required = {
        "description",
        "external_access_enabled",
        "cloudflare_access_required",
        "gateway",
        "services",
        "dependencies",
        "tunnel",
        "security",
    }
    missing = sorted(required - set(profile))
    unknown = sorted(set(profile) - required)
    if missing or unknown:
        raise _contract_error(f"environments.{name}", missing, unknown)
    gateway_raw = _mapping(profile["gateway"], f"environments.{name}.gateway")
    gateway_required = {
        "listen_host",
        "https_port",
        "local_hostname",
        "public_hostname",
        "origin_server_name",
        "caddy_root_ca_path",
    }
    missing = sorted(gateway_required - set(gateway_raw))
    unknown = sorted(set(gateway_raw) - gateway_required)
    if missing or unknown:
        raise RuntimeConfigError(
            f"environments.{name}.gateway fields do not match the supported contract; "
            f"missing={missing} unknown={unknown}"
        )
    listen_host = _string(gateway_raw["listen_host"], f"environments.{name}.gateway.listen_host")
    if listen_host != "127.0.0.1":
        raise RuntimeConfigError("gateway.listen_host must be the fixed loopback address 127.0.0.1")
    gateway = {
        "listen_host": listen_host,
        "https_port": _port(gateway_raw["https_port"], f"environments.{name}.gateway.https_port"),
        "local_hostname": _hostname(
            gateway_raw["local_hostname"], f"environments.{name}.gateway.local_hostname"
        ),
        "public_hostname": _hostname(
            gateway_raw["public_hostname"], f"environments.{name}.gateway.public_hostname"
        ),
        "origin_server_name": _hostname(
            gateway_raw["origin_server_name"], f"environments.{name}.gateway.origin_server_name"
        ),
        "caddy_root_ca_path": _resolve_under_root(
            gateway_raw["caddy_root_ca_path"],
            f"environments.{name}.gateway.caddy_root_ca_path",
            project_root,
        ),
    }
    expected_caddy_root_ca = (
        state_directory / "caddy" / "pki" / "authorities" / "local" / "root.crt"
    ).resolve()
    if gateway["caddy_root_ca_path"] != expected_caddy_root_ca:
        raise RuntimeConfigError(
            "gateway.caddy_root_ca_path must use the selected environment runtime Caddy CA path"
        )
    if gateway["https_port"] != PROFILE_GATEWAY_PORTS[name]:
        raise RuntimeConfigError(f"gateway.https_port must match the fixed {name} port")
    if gateway["public_hostname"] != PROFILE_PUBLIC_HOSTNAMES[name]:
        raise RuntimeConfigError(f"gateway.public_hostname must match the approved {name} hostname")
    if gateway["local_hostname"] != "localhost":
        raise RuntimeConfigError(
            "gateway.local_hostname must remain localhost for the local trusted CA path"
        )
    if gateway["origin_server_name"] != gateway["local_hostname"]:
        raise RuntimeConfigError("gateway.origin_server_name must match gateway.local_hostname")
    if gateway["public_hostname"] == gateway["local_hostname"]:
        raise RuntimeConfigError("gateway.public_hostname must differ from localhost")

    services_raw = _mapping(profile["services"], f"environments.{name}.services")
    if set(services_raw) != set(SERVICE_NAMES):
        raise RuntimeConfigError(
            f"environments.{name}.services must contain exactly {', '.join(SERVICE_NAMES)}"
        )
    used_ports: set[int] = {gateway["https_port"]}
    services = {
        service_name: _validate_service(
            service_name, services_raw[service_name], release_directory, used_ports, name
        )
        for service_name in SERVICE_NAMES
    }
    dependencies_raw = _mapping(profile["dependencies"], f"environments.{name}.dependencies")
    if set(dependencies_raw) != set(DEPENDENCY_NAMES):
        raise RuntimeConfigError(
            f"environments.{name}.dependencies must contain exactly {', '.join(DEPENDENCY_NAMES)}"
        )
    dependencies = {
        dependency_name: _validate_dependency(
            dependency_name, dependencies_raw[dependency_name], name
        )
        for dependency_name in DEPENDENCY_NAMES
    }

    tunnel_raw = _mapping(profile["tunnel"], f"environments.{name}.tunnel")
    tunnel_required = {"name", "credentials_file", "config_path"}
    missing = sorted(tunnel_required - set(tunnel_raw))
    unknown = sorted(set(tunnel_raw) - tunnel_required)
    if missing or unknown:
        raise RuntimeConfigError(
            f"environments.{name}.tunnel fields do not match the supported contract; "
            f"missing={missing} unknown={unknown}"
        )
    tunnel_name = _string(tunnel_raw["name"], f"environments.{name}.tunnel.name")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", tunnel_name):
        raise RuntimeConfigError(
            f"environments.{name}.tunnel.name must be a safe tunnel identifier"
        )
    if tunnel_name != PROFILE_TUNNEL_NAMES[name]:
        raise RuntimeConfigError(
            f"environments.{name}.tunnel.name must match the approved tunnel name"
        )
    credentials_file = _string(
        tunnel_raw["credentials_file"],
        f"environments.{name}.tunnel.credentials_file",
        allow_empty=True,
    )
    tunnel = {
        "name": tunnel_name,
        "credentials_file": credentials_file,
        "config_path": _resolve_under_root(
            tunnel_raw["config_path"], f"environments.{name}.tunnel.config_path", project_root
        ),
    }
    expected_tunnel_config = (state_directory / "cloudflared" / f"{name}.yml").resolve()
    if tunnel["config_path"] != expected_tunnel_config:
        raise RuntimeConfigError(
            "tunnel.config_path must use the selected environment runtime cloudflared path"
        )
    external_access_enabled = _boolean(
        profile["external_access_enabled"], f"environments.{name}.external_access_enabled"
    )
    cloudflare_access_required = _boolean(
        profile["cloudflare_access_required"], f"environments.{name}.cloudflare_access_required"
    )
    if not cloudflare_access_required:
        raise RuntimeConfigError("Cloudflare Access must remain required in every runtime profile")
    if external_access_enabled and not tunnel["credentials_file"]:
        raise RuntimeConfigError(
            "external access requires a non-empty cloudflared credentials_file path"
        )
    if tunnel["credentials_file"]:
        tunnel["credentials_file"] = str(
            _resolve_external_secret_path(
                tunnel["credentials_file"],
                f"environments.{name}.tunnel.credentials_file",
                project_root,
            )
        )

    return {
        "description": _string(profile["description"], f"environments.{name}.description"),
        "external_access_enabled": external_access_enabled,
        "cloudflare_access_required": cloudflare_access_required,
        "gateway": gateway,
        "services": services,
        "dependencies": dependencies,
        "tunnel": tunnel,
        "security": _validate_security(
            profile["security"], f"environments.{name}.security", gateway
        ),
    }


def load_runtime_config(path: Path) -> RuntimeConfig:
    """Load configuration without checking whether optional external tools are installed."""

    source_path = path.expanduser().resolve()
    try:
        raw = json.loads(source_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise RuntimeConfigError(f"runtime config does not exist: {source_path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeConfigError(f"runtime config is not valid JSON: {error.msg}") from error
    document = _mapping(raw, "runtime config")
    required = {"version", "project_root", "release_directory", "state_directory", "environments"}
    missing = sorted(required - set(document))
    unknown = sorted(set(document) - required)
    if missing or unknown:
        raise _contract_error("runtime config", missing, unknown)
    if document["version"] != 1:
        raise RuntimeConfigError("runtime config version must be 1")
    default_root = source_path.parent.parent
    raw_root = Path(
        _expand_windows_variables(_string(document["project_root"], "project_root"))
    ).expanduser()
    project_root = (
        raw_root.resolve() if raw_root.is_absolute() else (default_root / raw_root).resolve()
    )
    if not project_root.is_dir():
        raise RuntimeConfigError(f"project_root does not exist: {project_root}")
    release_directory = _resolve_under_root(
        document["release_directory"], "release_directory", project_root
    )
    if not release_directory.is_dir():
        raise RuntimeConfigError(f"release_directory does not exist: {release_directory}")
    state_directory = _resolve_under_root(
        document["state_directory"], "state_directory", project_root
    )
    approved_state_directories = {
        (project_root / ".runtime").resolve(),
        (project_root / "runtime").resolve(),
    }
    if state_directory not in approved_state_directories:
        raise RuntimeConfigError(
            "state_directory must be the project .runtime or VM100 runtime directory"
        )
    environments_raw = _mapping(document["environments"], "environments")
    if set(environments_raw) != PROFILE_NAMES:
        raise RuntimeConfigError(
            "environments must contain development, staging, and production profiles"
        )
    return RuntimeConfig(
        source_path=source_path,
        project_root=project_root,
        release_directory=release_directory,
        state_directory=state_directory,
        environments={
            name: _validate_profile(
                name, environments_raw[name], project_root, release_directory, state_directory
            )
            for name in sorted(PROFILE_NAMES)
        },
    )


def profile_for(config: RuntimeConfig, environment: str) -> dict[str, Any]:
    if environment not in PROFILE_NAMES:
        raise RuntimeConfigError(f"environment must be one of {', '.join(sorted(PROFILE_NAMES))}")
    return config.environments[environment]


def _caddy_quote(value: str | Path) -> str:
    return json.dumps(str(value).replace("\\", "/"))


def _upstream(service: Mapping[str, Any]) -> str:
    return f"{service['scheme']}://{service['host']}:{service['port']}"


def unified_gateway_route_manifest(profile: Mapping[str, Any]) -> list[dict[str, str]]:
    """Expose the fixed three-route browser contract without starting any service.

    The route list is intentionally code-owned rather than configurable. A local
    runtime file may select only approved hosts/ports for the existing services;
    it cannot add a browser route, replace Kanbo's root shell, or expose the
    legacy dashboard.
    """

    services = profile.get("services")
    if not isinstance(services, Mapping):
        raise RuntimeConfigError("unified gateway profile must contain validated services")
    missing = UNIFIED_GATEWAY_SERVICE_NAMES - set(services)
    if missing:
        raise RuntimeConfigError(
            "unified gateway profile is missing routed services: " + ", ".join(sorted(missing))
        )
    return [
        {
            "path": path,
            "service": service_name,
            "role": role,
            "upstream": _upstream(services[service_name]),
        }
        for service_name, path, role in UNIFIED_GATEWAY_ROUTE_CONTRACT
    ]


def _canonical_sha256(payload: Mapping[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def unified_gateway_acceptance_runtime_profile(
    config: RuntimeConfig, environment: str
) -> dict[str, Any]:
    """Return the safe runtime subset that a blocked U9 plan may bind.

    It deliberately excludes source paths, commands, environment values, tunnel
    credentials, state paths, and all host evidence. Its SHA-256 is therefore a
    configuration-drift guard, not an attestation that any service is running.
    """

    profile = profile_for(config, environment)
    gateway = profile["gateway"]
    security = profile["security"]
    services = profile["services"]
    return {
        "binding_version": UNIFIED_GATEWAY_ACCEPTANCE_BINDING_VERSION,
        "cloudflare_access_required": profile["cloudflare_access_required"],
        "environment": environment,
        "external_access_enabled": profile["external_access_enabled"],
        "gateway": {
            "https_port": gateway["https_port"],
            "listen_host": gateway["listen_host"],
            "local_hostname": gateway["local_hostname"],
            "origin_server_name": gateway["origin_server_name"],
            "public_hostname": gateway["public_hostname"],
        },
        "security": {
            "allowed_origins": sorted(security["allowed_origins"]),
            "csrf_protection_required": security["csrf_protection_required"],
            "oidc_redirect_uris": sorted(security["oidc_redirect_uris"]),
        },
        "services": {
            name: {
                "health_path": services[name]["health_path"],
                "host": services[name]["host"],
                "managed": services[name]["managed"],
                "port": services[name]["port"],
                "scheme": services[name]["scheme"],
            }
            for name in SERVICE_NAMES
        },
    }


def unified_gateway_acceptance_route_manifest(
    config: RuntimeConfig, environment: str
) -> dict[str, Any]:
    """Return the fixed route subset that a blocked U9 plan may bind."""

    profile = profile_for(config, environment)
    return {
        "gateway_contract": UNIFIED_GATEWAY_ACCEPTANCE_CONTRACT,
        "api_namespace_policy": {
            "no7": NO7_API_NAMESPACE,
            "kanbo_fallback": KANBO_API_NAMESPACE,
            "preserve_prefix": True,
        },
        "legacy_dashboard_policy": "loopback_operator_only",
        "routes": unified_gateway_route_manifest(profile),
        "websocket_state": "disabled",
    }


def unified_gateway_acceptance_binding(config: RuntimeConfig, environment: str) -> dict[str, str]:
    """Compute a read-only U9 binding from one validated, still-private runtime profile.

    The binding deliberately refuses a profile with external access enabled. It
    never reads source evidence, release manifests, a host, or a process state;
    those remain separate human acceptance inputs.
    """

    profile = profile_for(config, environment)
    if profile["external_access_enabled"]:
        raise RuntimeConfigError(
            "gateway acceptance preparation requires external access to remain disabled"
        )
    return {
        "environment": environment,
        "expected_external_access_state": "disabled",
        "expected_gateway_contract": UNIFIED_GATEWAY_ACCEPTANCE_CONTRACT,
        "route_manifest_sha256": _canonical_sha256(
            unified_gateway_acceptance_route_manifest(config, environment)
        ),
        "runtime_config_sha256": _canonical_sha256(
            unified_gateway_acceptance_runtime_profile(config, environment)
        ),
    }


def validate_unified_gateway_preparation_runtime_binding(
    config: RuntimeConfig, environment: str, preparation: Mapping[str, Any]
) -> dict[str, str]:
    """Compare a contract-validated blocked U9 plan to the selected local profile.

    Callers must validate the U9 JSON Schema and semantic contract before this
    comparison. This function only detects static runtime/route drift; it does
    not grant acceptance or operate a gateway, service, browser, certificate,
    tunnel, source, or host.
    """

    if preparation.get("preparation_state") != "blocked_pending_owner_and_host_evidence":
        raise RuntimeConfigError(
            "gateway preparation must remain blocked before binding comparison"
        )
    runtime_binding = preparation.get("runtime_binding")
    if not isinstance(runtime_binding, Mapping):
        raise RuntimeConfigError("gateway preparation runtime_binding must be an object")
    expected_binding = unified_gateway_acceptance_binding(config, environment)
    for field_name, expected_value in expected_binding.items():
        if runtime_binding.get(field_name) != expected_value:
            raise RuntimeConfigError(
                f"gateway preparation runtime_binding.{field_name} does not match "
                "the selected validated runtime profile"
            )
    return expected_binding


def render_caddy(config: RuntimeConfig, environment: str) -> str:
    """Render the one gateway with ordered Kanbo, Lamplark, API and WebSocket routes."""

    profile = profile_for(config, environment)
    gateway = profile["gateway"]
    routes = {route["service"]: route for route in unified_gateway_route_manifest(profile)}
    api_path = NO7_API_NAMESPACE
    api_upstream = routes["api"]["upstream"]
    office_path = routes["lamplark"]["path"]
    office_upstream = routes["lamplark"]["upstream"]
    kanbo_upstream = routes["kanbo"]["upstream"]
    local_site = f"https://{gateway['local_hostname']}:{gateway['https_port']}"
    public_site = f"https://{gateway['public_hostname']}:{gateway['https_port']}"
    return f"""{{
    # Disable Caddy's unauthenticated administration API. The only supported
    # configuration path is a root-reviewed file followed by a scoped systemd restart.
    admin off
    auto_https disable_redirects
}}

# Generated by scripts/runtime_config.py. Do not hand-edit; change runtime.local.json instead.
# The listener is loopback-only. Cloudflare Tunnel is the only supported public ingress.
{local_site}, {public_site} {{
    bind {gateway["listen_host"]}
    tls internal
    encode zstd gzip

    header {{
        -Server
        X-Content-Type-Options "nosniff"
        X-Frame-Options "DENY"
        Referrer-Policy "no-referrer"
        Permissions-Policy "camera=(), microphone=(), geolocation=()"
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
    }}

    # Production builds must not expose source maps or Next development hot-reload endpoints.
    @source_maps path_regexp source_map \\.map$
    respond @source_maps 404
    @development_root_assets path /_next/webpack-hmr /_next/static/webpack/*
    respond @development_root_assets 404
    @development_office_assets path /office/_next/webpack-hmr /office/_next/static/webpack/*
    respond @development_office_assets 404

    # Reserve the versioned namespace for No7; never strip the request prefix.
    @api path {api_path} {api_path}/*
    handle @api {{
        header {{
            Cache-Control "no-store, private, max-age=0"
            Pragma "no-cache"
            Expires "0"
        }}
        reverse_proxy {api_upstream}
    }}

    # Kanbo owns its existing auth/task/AI APIs outside No7's reserved namespace.
    @kanbo_api path {KANBO_API_NAMESPACE} {KANBO_API_NAMESPACE}/*
    handle @kanbo_api {{
        header {{
            Cache-Control "no-store, private, max-age=0"
            Pragma "no-cache"
            Expires "0"
        }}
        reverse_proxy {kanbo_upstream}
    }}

    # WebSocket transport is deliberately closed until an authenticated service exists.
    @websocket path /ws /ws/*
    handle @websocket {{
        respond "WebSocket service is not configured." 404
    }}

    # Lamplark must use Next.js basePath=/office so /office/_next assets do not collide.
    @office path {office_path} {office_path}/*
    handle @office {{
        reverse_proxy {office_upstream}
    }}

    # Kanbo is the primary navigation shell and owns the root route last.
    handle {{
        reverse_proxy {kanbo_upstream}
    }}
}}
"""


def _yaml_quote(value: str | Path) -> str:
    """JSON strings are valid YAML double-quoted scalars and safely escape paths."""

    return json.dumps(str(value))


def render_tunnel(config: RuntimeConfig, environment: str) -> str:
    """Render a Cloudflare Tunnel config only after the config's explicit external gate."""

    profile = profile_for(config, environment)
    if not profile["external_access_enabled"]:
        raise RuntimeConfigError(
            "external access is disabled in this profile; "
            "complete acceptance gates before rendering a tunnel"
        )
    if not profile["cloudflare_access_required"]:
        raise RuntimeConfigError("Cloudflare Access must be required before rendering a tunnel")
    tunnel = profile["tunnel"]
    credential_path = tunnel["credentials_file"]
    if not credential_path:
        raise RuntimeConfigError(
            "tunnel.credentials_file is required and must stay outside the repository"
        )
    gateway = profile["gateway"]
    service = f"https://{gateway['local_hostname']}:{gateway['https_port']}"
    return f"""# Generated by scripts/runtime_config.py. Keep credentials outside the repository.
tunnel: {_yaml_quote(tunnel["name"])}
credentials-file: {_yaml_quote(_expand_windows_variables(credential_path))}

ingress:
  - hostname: {_yaml_quote(gateway["public_hostname"])}
    service: {_yaml_quote(service)}
    originRequest:
      # Caddy presents its trusted internal localhost certificate to cloudflared.
      originServerName: {_yaml_quote(gateway["origin_server_name"])}
      httpHostHeader: {_yaml_quote(gateway["public_hostname"])}
      caPool: {_yaml_quote(gateway["caddy_root_ca_path"])}
      noTLSVerify: false
      connectTimeout: 30s
  - service: http_status:404
"""


def public_description(config: RuntimeConfig, environment: str) -> dict[str, Any]:
    """Return operational facts only; intentionally omit commands and all secret fields."""

    profile = profile_for(config, environment)
    gateway = profile["gateway"]
    return {
        "environment": environment,
        "project_root": str(config.project_root),
        "release_directory": str(config.release_directory),
        "state_directory": str(config.state_directory),
        "external_access_enabled": profile["external_access_enabled"],
        "cloudflare_access_required": profile["cloudflare_access_required"],
        "gateway": {
            "local_url": f"https://{gateway['local_hostname']}:{gateway['https_port']}",
            "public_url": f"https://{gateway['public_hostname']}",
            "listen_host": gateway["listen_host"],
            "origin_server_name": gateway["origin_server_name"],
            "caddy_root_ca_path": str(gateway["caddy_root_ca_path"]),
            "routes": unified_gateway_route_manifest(profile),
        },
        "services": {
            name: {
                "url": f"{service['scheme']}://{service['host']}:{service['port']}{service['health_path']}",
                "managed": service["managed"],
                "working_directory": str(service["working_directory"]),
            }
            for name, service in profile["services"].items()
        },
        "dependencies": profile["dependencies"],
        "tunnel": {
            "name": profile["tunnel"]["name"],
            "config_path": str(profile["tunnel"]["config_path"]),
        },
        "security": profile["security"],
    }


def process_plan(config: RuntimeConfig, environment: str) -> dict[str, Any]:
    """Return the validated, non-secret process plan for project-owned lifecycle scripts.

    Secrets are intentionally excluded: operators inject them through the host
    secret store or service account environment after reviewing the deployment.
    The plan never starts a process by itself.
    """

    profile = profile_for(config, environment)
    gateway = profile["gateway"]
    caddyfile = config.state_directory / "gateway" / "Caddyfile"
    return {
        "environment": environment,
        "state_directory": str(config.state_directory),
        "gateway": {
            "name": "gateway",
            "host": gateway["listen_host"],
            "port": gateway["https_port"],
            "caddyfile": str(caddyfile),
            "command": ["caddy", "run", "--config", str(caddyfile), "--adapter", "caddyfile"],
            "working_directory": str(config.release_directory),
            "environment": {},
            "routes": unified_gateway_route_manifest(profile),
        },
        "services": {
            name: {
                "name": name,
                "managed": service["managed"],
                "host": service["host"],
                "port": service["port"],
                "health_url": (
                    f"{service['scheme']}://{service['host']}:{service['port']}"
                    f"{service['health_path']}"
                ),
                "working_directory": str(service["working_directory"]),
                "command": service["command"],
                "environment": service["environment"],
            }
            for name, service in profile["services"].items()
        },
        "tunnel": {
            "name": profile["tunnel"]["name"],
            "external_access_enabled": profile["external_access_enabled"],
            "config_path": str(profile["tunnel"]["config_path"]),
        },
    }


def _write_output(content: str, output: Path | None) -> None:
    if output is None:
        print(content, end="")
        return
    destination = output.expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8", newline="\n")
    temporary.replace(destination)
    print(destination)


def build_vm100_runtime_config(project_root: Path) -> dict[str, Any]:
    """Create the non-secret VM100 config which follows the atomic ``current`` release.

    This intentionally produces a file for `/opt/no7-officer/config`, outside a
    release directory. Runtime commands resolve frontend/API working directories
    under the `current` symlink while Caddy state remains stable under
    `/opt/no7-officer/runtime` across a deploy or rollback.
    """

    root = project_root.expanduser()
    if not root.is_absolute():
        raise RuntimeConfigError("VM100 project_root must be an absolute path")
    template = json.loads(
        (REPOSITORY_ROOT / "config" / "runtime.example.json").read_text(encoding="utf-8")
    )
    document = _mapping(template, "runtime example")
    document["project_root"] = str(root)
    document["release_directory"] = "current"
    document["state_directory"] = "runtime"
    for environment, profile in _mapping(
        document["environments"], "runtime example environments"
    ).items():
        gateway = _mapping(profile["gateway"], "runtime example gateway")
        gateway["caddy_root_ca_path"] = "runtime/caddy/pki/authorities/local/root.crt"
        tunnel = _mapping(profile["tunnel"], "runtime example tunnel")
        tunnel["config_path"] = f"runtime/cloudflared/{environment}.yml"
    return document


def write_vm100_runtime_config(project_root: Path, output: Path) -> Path:
    """Write a first-use VM100 runtime config without overwriting operator state."""

    destination = output.expanduser().resolve()
    if destination.exists() or destination.is_symlink():
        raise RuntimeConfigError(
            f"refusing to overwrite existing VM100 runtime config: {destination}"
        )
    document = build_vm100_runtime_config(project_root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8", newline="\n")
    temporary.chmod(0o600)
    temporary.replace(destination)
    return destination


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=REPOSITORY_ROOT / "config" / "runtime.local.json",
        help="runtime JSON file; setup.ps1 creates this local, ignored copy",
    )
    parser.add_argument("--environment", choices=sorted(PROFILE_NAMES), default="development")
    subcommands = parser.add_subparsers(dest="action", required=True)
    subcommands.add_parser("check", help="validate the central config without changing anything")
    subcommands.add_parser("describe", help="emit a sanitized runtime description as JSON")
    subcommands.add_parser(
        "gateway-acceptance-binding",
        help=(
            "emit a read-only U9 runtime/route digest binding while external access "
            "remains disabled"
        ),
    )
    subcommands.add_parser(
        "process-plan",
        help="emit the validated non-secret plan used by project-owned lifecycle scripts",
    )
    vm100 = subcommands.add_parser(
        "init-vm100-config",
        help="write a first-use, non-secret VM100 config that follows /opt/no7-officer/current",
    )
    vm100.add_argument(
        "--output", type=Path, required=True, help="new config path; existing files are refused"
    )
    vm100.add_argument(
        "--project-root",
        type=Path,
        default=Path("/opt/no7-officer"),
        help="absolute VM100 project root (default: /opt/no7-officer)",
    )
    for action in ("render-caddy", "render-tunnel"):
        command = subcommands.add_parser(
            action, help=f"render {action.removeprefix('render-')} configuration"
        )
        command.add_argument("--output", type=Path, help="write atomically to this generated file")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.action == "init-vm100-config":
            print(write_vm100_runtime_config(args.project_root, args.output))
            return 0
        config = load_runtime_config(args.config)
        if args.action == "check":
            print(
                json.dumps(public_description(config, args.environment), indent=2, sort_keys=True)
            )
        elif args.action == "describe":
            print(
                json.dumps(public_description(config, args.environment), indent=2, sort_keys=True)
            )
        elif args.action == "gateway-acceptance-binding":
            print(
                json.dumps(
                    unified_gateway_acceptance_binding(config, args.environment),
                    indent=2,
                    sort_keys=True,
                )
            )
        elif args.action == "process-plan":
            print(json.dumps(process_plan(config, args.environment), indent=2, sort_keys=True))
        elif args.action == "render-caddy":
            _write_output(render_caddy(config, args.environment), args.output)
        elif args.action == "render-tunnel":
            _write_output(render_tunnel(config, args.environment), args.output)
        else:  # pragma: no cover - argparse makes this unreachable.
            raise RuntimeConfigError(f"unsupported action {args.action!r}")
    except RuntimeConfigError as error:
        print(f"runtime-config: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
