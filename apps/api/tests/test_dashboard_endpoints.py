"""Keep the dashboard's requests tied to the API it talks to.

The dashboard calls a handful of paths. If one stops existing the panel fails in the browser, where
no test looks; if the dashboard calls something the README never mentions, the table is stale. These
tests read the TypeScript sources as text, normalise the paths, and compare both directions with the
running app's OpenAPI schema.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from no7_api.audit import (
    AUDIT_ACTION_PATTERN,
    AUDIT_ACTION_PREFIX_PATTERN,
    AUDIT_QUERY_PARAMETERS,
    AUDIT_REQUEST_ID_PATTERN,
    AUDIT_RESOURCE_ID_PATTERN,
)
from no7_api.local_control_events import LOCAL_CONTROL_PROJECT_BOARD_DEFAULT_PAGE_SIZE
from no7_api.main import app
from no7_api.pagination import MAX_PAGE_SIZE

ROOT = Path(__file__).resolve().parents[3]
SOURCE_DIR = ROOT / "apps" / "dashboard" / "src"
DASHBOARD_STYLES = SOURCE_DIR / "styles.css"
VITE_CONFIG = ROOT / "apps" / "dashboard" / "vite.config.ts"
README_PATH = ROOT / "README.md"

# Paths the API serves outside its schema, or that a browser calls without a credential.
UNSCHEMAED = {"/health/live", "/health/ready", "/metrics"}

DASHBOARD_PATH = re.compile(r"""(['"`])(/(?:api|health|metrics)[^'"`\s]*)\1""")
PLACEHOLDER = re.compile(r"\{[^}]*\}|\$\{[^}]*\}")
PROXY_KEY = re.compile(r"'(/(?:api|health|metrics))':")


def sources() -> list[Path]:
    return sorted(path for path in SOURCE_DIR.glob("*.ts*") if not path.name.endswith(".test.ts"))


def dashboard_paths() -> set[str]:
    """Every local path the dashboard builds, with its query string and placeholders removed."""
    found: set[str] = set()
    for path in sources():
        for _, raw in DASHBOARD_PATH.findall(path.read_text(encoding="utf-8")):
            without_query = raw.split("?")[0]
            normalised = PLACEHOLDER.sub("{}", without_query)
            # `tenants${query}` is a query fragment, not a path segment: drop it, but keep `/x/{}`.
            found.add(re.sub(r"(?<=[a-z])\{\}$", "", normalised))
    return found


def api_paths() -> set[str]:
    schema: dict[str, Any] = app.openapi()
    return {PLACEHOLDER.sub("{}", path) for path in schema["paths"]} | UNSCHEMAED


def readme_dashboard_table() -> str:
    """README section 7, the table that lists what each panel calls."""
    text = README_PATH.read_text(encoding="utf-8")
    return text[text.index("## 7. ") : text.index("## 8. ")]


def test_the_dashboard_only_calls_paths_the_api_serves() -> None:
    called = dashboard_paths()
    served = api_paths()

    assert called, "no dashboard paths found — the scanner is broken"
    unknown = sorted(called - served)
    assert not unknown, f"the dashboard calls paths the API does not serve: {unknown}"


def test_the_dashboard_covers_every_panel_route_the_readme_lists() -> None:
    table = readme_dashboard_table()
    documented = set()
    for _, raw in DASHBOARD_PATH.findall(table):
        documented.add(PLACEHOLDER.sub("{}", raw.split("?")[0]))

    assert documented, "the README dashboard table names no route"
    missing = sorted(documented - dashboard_paths())
    assert not missing, f"the README promises panels the dashboard never calls: {missing}"


def test_every_path_the_dashboard_calls_is_proxied() -> None:
    proxied = set(PROXY_KEY.findall(VITE_CONFIG.read_text(encoding="utf-8")))

    for path in dashboard_paths():
        prefix = "/" + path.strip("/").split("/")[0]
        assert prefix in proxied, f"{path} is not proxied by vite (proxied: {sorted(proxied)})"


def test_only_central_task_panel_can_write_through_authorized_api() -> None:
    """M0 permits task metadata writes only; operator/approval panels remain read-only."""
    for path in sources():
        text = path.read_text(encoding="utf-8")
        if path.name == "Tasks.tsx":
            assert "'PATCH' : 'POST'" in text
            assert "version: selected.version" in text
            assert "bearerHeaders(token)" in text
            assert "taskPath(project)" in text
            assert "'DELETE'" not in text
            continue
        assert "method:" not in text, f"{path.name} sets a request method"
        for verb in ('"POST"', "'POST'", '"PATCH"', "'PATCH'", '"DELETE"', "'DELETE'"):
            assert verb not in text, f"{path.name} would {verb} something"


def test_the_dashboard_filters_are_the_patterns_the_api_enforces() -> None:
    """The page validates first so a bad value never earns a 422: the rules must match."""
    typescript = (SOURCE_DIR / "audit.ts").read_text(encoding="utf-8")

    assert AUDIT_ACTION_PATTERN in typescript
    assert AUDIT_ACTION_PREFIX_PATTERN in typescript
    assert AUDIT_REQUEST_ID_PATTERN in typescript
    assert AUDIT_RESOURCE_ID_PATTERN in typescript
    for resource_type in ("tenant", "project", "account"):
        assert f"'{resource_type}'" in typescript, resource_type
    assert f"AUDIT_MAX_PAGE_SIZE = {MAX_PAGE_SIZE}" in typescript


def test_every_audit_parameter_the_page_sends_is_one_the_api_declares() -> None:
    """A filter the page invents would be ignored or refused: the contract is the API's tuple."""
    typescript = (SOURCE_DIR / "audit.ts").read_text(encoding="utf-8")
    # `params.set(` is written across two lines for `limit`, so whitespace is part of the match.
    sent = set(re.findall(r"params\.set\(\s*'([a-z_]+)'", typescript))

    assert sent, "no audit parameter found in audit.ts"
    assert sent <= set(AUDIT_QUERY_PARAMETERS), sorted(sent - set(AUDIT_QUERY_PARAMETERS))
    # Paging is part of that contract too, not an extra the page invented.
    assert {"limit", "offset"} <= sent


def test_every_registry_parameter_the_page_sends_is_declared() -> None:
    """The registry page is paged too; a parameter it invents would be silently ignored."""
    parameters = app.openapi()["paths"]["/api/v1/platform/tenants"]["get"]["parameters"]
    declared = {parameter["name"] for parameter in parameters}
    typescript = (SOURCE_DIR / "operator.ts").read_text(encoding="utf-8")
    sent = set(re.findall(r"params\.set\(\s*'([a-z_]+)'", typescript))

    assert sent == {"status", "offset"}, sorted(sent)
    assert "limit: String(safeLimit)" in typescript
    assert sent | {"limit"} <= declared, sorted((sent | {"limit"}) - declared)


def test_every_project_parameter_the_page_sends_is_declared() -> None:
    """The projects panel pages now; a parameter it invents would be silently ignored."""
    parameters = app.openapi()["paths"]["/api/v1/projects"]["get"]["parameters"]
    declared = {parameter["name"] for parameter in parameters}
    typescript = (SOURCE_DIR / "operator.ts").read_text(encoding="utf-8")
    projects_query = typescript[typescript.index("export function projectsQuery") :]
    # The body ends at the next top-level export, so only this helper's parameters are collected.
    following = projects_query.find("\nexport ", 1)
    projects_query = projects_query[: following if following != -1 else len(projects_query)]
    sent = set(re.findall(r"params\.set\(\s*'([a-z_]+)'", projects_query))

    assert sent == {"offset", "status"}, sorted(sent)
    assert "limit: String(safeLimit)" in projects_query
    assert sent | {"limit"} <= declared, sorted((sent | {"limit"}) - declared)
    # Both panels page through the API, never through a filter the route does not accept.
    assert {"limit", "offset"} <= declared


def test_the_projects_status_filter_is_the_enum_the_route_declares() -> None:
    """A status the page invents is a 422: offer the API's lifecycle values, in its order."""
    parameter = next(
        parameter
        for parameter in app.openapi()["paths"]["/api/v1/projects"]["get"]["parameters"]
        if parameter["name"] == "status"
    )
    declared = next(option["enum"] for option in parameter["schema"]["anyOf"] if "enum" in option)
    typescript = (SOURCE_DIR / "operator.ts").read_text(encoding="utf-8")
    # The panel's list must be exactly the enum, in the route's order, not a superset.
    quoted = ", ".join(f"'{value}'" for value in declared)
    offered = f"PROJECT_STATUSES = [{quoted}]"
    assert offered in typescript, offered
    assert typescript.count("PROJECT_STATUSES = [") == 1


def test_the_p5_board_path_and_bounded_offsets_match_the_api_contract() -> None:
    """P5.2 may page the persisted board, but may not invent a remote filter or live feed."""

    path = "/api/v1/projects/{project_id}/control-events/board"
    parameters = app.openapi()["paths"][path]["get"]["parameters"]
    declared = {parameter["name"]: parameter for parameter in parameters}
    typescript = (SOURCE_DIR / "localControlBoard.ts").read_text(encoding="utf-8")
    app_typescript = (SOURCE_DIR / "App.tsx").read_text(encoding="utf-8")

    assert set(declared) == {"project_id", "limit", "offset"}
    assert declared["limit"]["schema"]["default"] == LOCAL_CONTROL_PROJECT_BOARD_DEFAULT_PAGE_SIZE
    assert declared["limit"]["schema"]["minimum"] == 1
    assert declared["limit"]["schema"]["maximum"] == MAX_PAGE_SIZE
    assert declared["offset"]["schema"]["minimum"] == 0
    assert (
        f"LOCAL_CONTROL_BOARD_PAGE_SIZE = {LOCAL_CONTROL_PROJECT_BOARD_DEFAULT_PAGE_SIZE}"
        in typescript
    )
    assert "/api/v1/projects/${projectId}/control-events/board?${params.toString()}" in typescript
    assert "new URLSearchParams({ limit: String(LOCAL_CONTROL_BOARD_PAGE_SIZE) })" in typescript
    sent = set(re.findall(r"params\.set\(\s*'([a-z_]+)'", typescript))
    assert sent == {"offset"}
    assert sent | {"limit"} <= set(declared)
    assert "localControlBoardPageStep" in typescript
    assert "localControlProjectBoardPath(project.id, offset)" in app_typescript
    # Search/marker controls are local to a parsed page: the board route gains no filter parameter.
    local_page_filter = (
        "localControlBoardVisibleSnapshots(controlBoard.snapshots, controlBoardFilter)"
    )
    assert local_page_filter in app_typescript


def test_the_p5_board_has_local_language_responsive_and_accessibility_fixtures() -> None:
    """These source-level fixtures protect semantics; they are not a claim of browser acceptance."""

    typescript = (SOURCE_DIR / "App.tsx").read_text(encoding="utf-8")
    styles = DASHBOARD_STYLES.read_text(encoding="utf-8")

    assert "lang={controlBoardLanguage}" in typescript
    assert '<fieldset className="control-board-filters"' in typescript
    assert "maxLength={LOCAL_CONTROL_BOARD_MAX_FILTER_QUERY_LENGTH}" in typescript
    assert 'role="region"' in typescript
    assert "tabIndex={0}" in typescript
    assert '<caption className="sr-only">' in typescript
    assert 'aria-live="polite"' in typescript
    for selector in (
        ".control-board-filter-fields",
        ".control-board-table-wrap",
        ".sr-only",
        "button:focus-visible",
        "@media (max-width: 760px)",
    ):
        assert selector in styles, selector


def test_the_vite_proxy_target_is_documented() -> None:
    config = VITE_CONFIG.read_text(encoding="utf-8")
    compose = yaml.safe_load((ROOT / "infra" / "compose.yaml").read_text(encoding="utf-8"))

    assert "VITE_API_PROXY_TARGET" in config
    assert "http://127.0.0.1:8000" in config
    assert (
        compose["services"]["dashboard"]["environment"]["VITE_API_PROXY_TARGET"]
        == "http://api:8000"
    )
    assert "`VITE_API_PROXY_TARGET`" in README_PATH.read_text(encoding="utf-8")
