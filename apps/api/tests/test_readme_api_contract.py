"""Pin the README's API table and refusal codes to the code they describe.

`README.md` §6 is what an operator reads before calling the API, so it has to be exact in both
directions: every route that exists is listed (nobody has to discover `/tenants/{id}/projects` from
the schema), and every route listed exists (nobody chases an endpoint that was removed). The same
goes for the refusal codes: the document must name every code the API can answer with, and it must
not keep a code the API no longer emits.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from no7_api import main

REPO_ROOT = Path(__file__).resolve().parents[3]
API_PACKAGE = REPO_ROOT / "apps" / "api" / "no7_api"
README_PATH = REPO_ROOT / "README.md"

ENDPOINT_ENTRY = re.compile(
    r"((?:GET|POST|PATCH|DELETE|PUT)(?:/(?:GET|POST|PATCH|DELETE|PUT))*)\s+(/[\w{}/.-]*)"
)
CODE_IN_BACKTICKS = re.compile(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`")
ROUTE_PARAM = re.compile(r"\{[^}]*\}")
# `/metrics` is served by the app but deliberately kept out of the OpenAPI schema.
SCHEMA_EXEMPT = {("GET", "/metrics")}


def readme_section(number: int) -> str:
    text = README_PATH.read_text(encoding="utf-8")
    start = text.index(f"## {number}. ")
    end = text.index(f"## {number + 1}. ", start)
    return text[start:end]


def normalise(route: str) -> str:
    return ROUTE_PARAM.sub("{}", route.rstrip("/"))


def documented_endpoints() -> set[tuple[str, str]]:
    endpoints: set[tuple[str, str]] = set()
    for line in readme_section(6).splitlines():
        if not line.startswith("|"):
            continue
        cells = line.split("|")
        if len(cells) < 3:
            continue
        for entry in ENDPOINT_ENTRY.finditer(cells[2]):
            methods, path = entry.group(1).split("/"), entry.group(2)
            endpoints |= {(method, normalise(path)) for method in methods}
    return endpoints


def documented_codes() -> set[str]:
    section = readme_section(6)
    table = section[section.index("รหัสข้อผิดพลาดที่ API ใช้") :]
    codes: set[str] = set()
    for line in table.splitlines():
        if not line.startswith("|"):
            continue
        codes |= set(CODE_IN_BACKTICKS.findall(line))
    return codes


def emitted_codes() -> set[str]:
    """Codes the API can answer with: `HTTPException(detail=...)` and the `_auth_failure` helper."""
    codes: set[str] = set()
    for path in sorted(API_PACKAGE.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None) or ""
            values = [
                keyword.value.value
                for keyword in node.keywords
                if keyword.arg == "detail" and isinstance(keyword.value, ast.Constant)
            ]
            second = node.args[1] if len(node.args) > 1 else None
            if "auth_failure" in name and isinstance(second, ast.Constant):
                values.append(second.value)
            # The review adapter centralizes HTTPException creation in refusal(code).
            if name == "refusal" and node.args and isinstance(node.args[0], ast.Constant):
                values.append(node.args[0].value)
            # ArtifactStoreError codes are translated into HTTP refusal details by the routes.
            if (
                name == "ArtifactStoreError"
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                values.append(node.args[0].value)
            codes |= {value for value in values if isinstance(value, str)}
    # These helper-only refusals cannot leave the API: configured-root validation and route UUIDs
    # map them to different bounded responses before any raw helper error is returned.
    return codes - {"artifact_root_must_be_absolute", "invalid_artifact_scope"}


def test_the_documented_endpoints_are_exactly_the_route_surface() -> None:
    schema = main.app.openapi()
    served = {
        (method.upper(), normalise(path))
        for path, operations in schema["paths"].items()
        for method in operations
    }
    documented = documented_endpoints() - SCHEMA_EXEMPT

    missing = sorted(served - documented)
    extra = sorted(documented - served)
    assert documented, "section 6 lists no endpoint"
    assert not missing, f"routes missing from README section 6: {missing}"
    assert not extra, f"README lists routes that do not exist: {extra}"


def test_the_endpoint_table_spells_paths_out() -> None:
    """`...` made the table ambiguous: base plus trailing segment can mean two different paths."""
    table = readme_section(6).split("รหัสข้อผิดพลาดที่ API ใช้")[0]

    assert "..." not in table, "write the full path: `...` cannot be parsed unambiguously"


def test_every_refusal_code_the_api_emits_is_documented() -> None:
    documented = documented_codes()
    emitted = emitted_codes()

    missing = sorted(emitted - documented)
    assert emitted, "no refusal code found in the API package"
    assert not missing, f"codes missing from README section 6: {missing}"


def test_every_documented_refusal_code_is_emitted() -> None:
    documented = documented_codes()
    emitted = emitted_codes()

    stale = sorted(documented - emitted)
    assert documented, "README section 6 documents no refusal code"
    assert not stale, f"README documents codes nothing emits: {stale}"


def test_the_documented_code_groups_cover_four_domains() -> None:
    rows = [
        line
        for line in readme_section(6).splitlines()
        if line.startswith("|") and CODE_IN_BACKTICKS.search(line)
    ]

    assert len(rows) >= 4, f"the refusal-code table has {len(rows)} row(s)"
    for domain in ("identity", "tenant", "project", "office task", "office worker", "audit"):
        assert any(f"| {domain} |" in row for row in rows), f"no {domain} row in the code table"
