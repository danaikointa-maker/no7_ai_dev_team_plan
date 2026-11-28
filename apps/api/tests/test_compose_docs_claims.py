"""Pin `docs/COMPOSE_BRINGUP.md` to the Compose file, the API image and the smoke check.

The bring-up page is the copy-paste sequence an operator runs on the target VM, so every service,
gate, port, volume and probe it quotes has to be the one `infra/compose.yaml` actually declares.
Nothing here proves the stack runs — the page itself says it has never been executed anywhere.
"""

from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
COMPOSE_PATH = ROOT / "infra" / "compose.yaml"
PAGE_PATH = ROOT / "docs" / "COMPOSE_BRINGUP.md"
DOCKERFILE_PATH = ROOT / "apps" / "api" / "Dockerfile"
SMOKE_CHECK_PATH = ROOT / "scripts" / "smoke_check.py"

# The gate each service waits on, as a condition on a named dependency.
DEPENDENCY_GATES = {
    "migrate": {"postgres": "service_healthy"},
    "api": {
        "migrate": "service_completed_successfully",
        "postgres": "service_healthy",
        "redis": "service_healthy",
    },
    "dashboard": {"api": "service_healthy"},
}

# The checks the page says run unchanged inside the API image.
DOCUMENTED_CHECKS = (
    "health_live",
    "health_ready",
    "api_status",
    "execution_disabled",
    "security_headers",
    "migrations_at_head",
)

PASSWORD_PLACEHOLDER = "${NO7_POSTGRES_PASSWORD:?Set NO7_POSTGRES_PASSWORD in .env}"


def page() -> str:
    """The page with runs of whitespace collapsed, so a wrapped sentence stays one string."""
    return " ".join(PAGE_PATH.read_text(encoding="utf-8").split())


def compose() -> dict[str, Any]:
    return yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))


def services() -> dict[str, Any]:
    return compose()["services"]


def smoke_check() -> ModuleType:
    """Load the script by path: `scripts/` is deliberately not on `PYTHONPATH`."""
    spec = importlib.util.spec_from_file_location("compose_claims_smoke_check", SMOKE_CHECK_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_names() -> set[str]:
    """Every literal name passed to `_check(...)`, read from the script's AST."""
    tree = ast.parse(SMOKE_CHECK_PATH.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "_check" and node.args:
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                names.add(first.value)
    return names


def test_the_page_still_says_the_sequence_was_never_executed() -> None:
    text = page()

    assert "not executed anywhere yet" in text
    assert "Do not tick" in text


def test_every_service_in_the_file_is_named_on_the_page() -> None:
    declared = services()

    assert set(declared) == {"postgres", "redis", "migrate", "api", "dashboard"}
    for name in declared:
        assert f"`{name}`" in page(), name


def test_published_ports_are_loopback_only_and_quoted_on_the_page() -> None:
    declared = services()

    for service, binding in (
        ("api", "127.0.0.1:8000:8000"),
        ("dashboard", "127.0.0.1:5173:5173"),
    ):
        assert declared[service]["ports"] == [binding]
        assert binding.startswith("127.0.0.1:")
        assert binding.rsplit(":", 1)[1] in page()
    for service in ("postgres", "redis"):
        assert "ports" not in declared[service], service
    assert "publishes no PostgreSQL port" in page()
    published = [item for spec in declared.values() for item in spec.get("ports", [])]
    assert not [item for item in published if item.startswith("0.0.0.0")]


def test_dependency_gates_are_the_ones_the_page_quotes() -> None:
    declared = services()

    for service, gates in DEPENDENCY_GATES.items():
        actual = {
            dependency: spec["condition"]
            for dependency, spec in declared[service]["depends_on"].items()
        }
        assert actual == gates, service

    text = page()
    assert "`migrate` waits for `postgres: service_healthy`" in text
    assert "`api` waits for `migrate: service_completed_successfully`" in text
    assert "`dashboard` waits for `api: service_healthy`" in text


def test_named_volumes_network_and_required_password_are_documented() -> None:
    declared = compose()
    text = page()

    assert set(declared["volumes"]) == {"no7-postgres-data", "no7-redis-data", "no7-artifact-data"}
    assert set(declared["networks"]) == {"no7-private"}
    for volume in declared["volumes"]:
        assert volume in text, volume
    assert "down -v" in text
    assert "DELETES" in text

    declared_services = services()
    assert declared_services["postgres"]["environment"]["POSTGRES_PASSWORD"] == PASSWORD_PLACEHOLDER
    for service in ("migrate", "api"):
        database_password = declared_services[service]["environment"]["NO7_DATABASE_PASSWORD"]
        assert database_password == PASSWORD_PLACEHOLDER, service
    assert "Set NO7_POSTGRES_PASSWORD in .env" in text


def test_images_and_probe_commands_are_quoted_on_the_page() -> None:
    declared = services()
    text = page()

    assert declared["postgres"]["image"] == "postgres:16-alpine"
    assert declared["redis"]["image"] == "redis:7-alpine"
    assert "`postgres:16-alpine`" in text
    assert "`redis:7-alpine`" in text

    for service, command in (("postgres", "pg_isready -U no7 -d no7"), ("redis", "redis-cli ping")):
        healthcheck = declared[service]["healthcheck"]
        probe = " ".join(str(part) for part in healthcheck["test"])
        assert command in probe, service
        assert healthcheck["interval"] == "5s"
        assert healthcheck["timeout"] == "3s"
        assert healthcheck["retries"] == 12
        assert f"`{command}`" in text, service

    api_probe = " ".join(declared["api"]["healthcheck"]["test"])
    assert "/health/ready" in api_probe
    assert declared["api"]["healthcheck"]["interval"] == "10s"
    assert declared["api"]["healthcheck"]["timeout"] == "3s"
    assert declared["api"]["healthcheck"]["retries"] == 6
    assert "`api` probes `/health/ready` every 10s with a 3s timeout and 6 retries" in text


def test_redis_url_and_dashboard_proxy_target_are_the_documented_ones() -> None:
    declared = services()
    text = page()

    assert declared["api"]["environment"]["NO7_REDIS_URL"] == "redis://redis:6379/0"
    assert declared["dashboard"]["environment"]["VITE_API_PROXY_TARGET"] == "http://api:8000"
    assert "`NO7_REDIS_URL`" in text
    assert "backend=redis" in text
    assert "`VITE_API_PROXY_TARGET`" in text
    assert "`http://api:8000`" in text


def test_the_api_image_contains_what_the_smoke_check_section_copies_in() -> None:
    dockerfile = DOCKERFILE_PATH.read_text(encoding="utf-8")
    text = page()

    for line in (
        "COPY alembic.ini",
        "COPY infra/migrations",
        "COPY scripts/smoke_check.py",
        "COPY config",
    ):
        assert line in dockerfile, line
    assert "`apps/api/Dockerfile` copies `scripts/smoke_check.py`" in text

    config_path = services()["api"]["environment"]["NO7_CONFIG_PATH"]
    relative = config_path.removeprefix("/app/")
    assert (ROOT / relative).is_file(), relative
    assert f"NO7_CONFIG_PATH: {config_path}" in text


def test_the_six_checks_the_page_lists_are_checks_the_script_returns() -> None:
    names = check_names()
    text = page()

    assert set(DOCUMENTED_CHECKS) <= names, sorted(set(DOCUMENTED_CHECKS) - names)
    for name in DOCUMENTED_CHECKS:
        assert name in text, name


def test_the_head_revision_the_page_confirms_is_the_script_head() -> None:
    head = smoke_check().script_head()
    assert head, "no head revision in infra/migrations/versions"

    short = "_".join(head.split("_")[:2])
    text = page()
    assert head in text
    assert short in text


def test_the_fail_closed_probe_count_matches_the_page() -> None:
    module = smoke_check()

    count = len(module.FAIL_CLOSED_PROBES)
    assert count == 5
    assert re.search(rf"(five|{count}) protected `GET` routes", page()), count
    # The nested route the panels call must be one of them, not only flat collections.
    paths = [path for _, path, _ in module.FAIL_CLOSED_PROBES]
    assert any("?" in path and path.count("/") > 4 for path in paths), paths
