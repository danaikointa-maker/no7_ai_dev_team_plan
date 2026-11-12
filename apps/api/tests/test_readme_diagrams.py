"""The README publishes diagrams, a table of contents and a test count — keep all of it true.

GitHub renders the mermaid blocks, but nothing in the build checked them: a typo became a red
"syntax error" box on the repository front page, and a diagram could keep naming an endpoint or a
`NO7_*` variable that no longer exists. These tests read the document the way a reader does and
fail when it drifts from the code.
"""

from __future__ import annotations

import re
from pathlib import Path

import collection_count  # populated at collection time by conftest.py
import pytest
from no7_api import main
from no7_api.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
README_PATH = REPO_ROOT / "README.md"

MERMAID_BLOCK = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
SUPPORTED_TYPES = {"flowchart", "graph", "sequenceDiagram", "erDiagram"}
FLOWCHART_TYPES = {"flowchart", "graph"}
DIRECTIONS = {"TB", "TD", "BT", "LR", "RL"}
ARROW = re.compile(r"(-\.->|-{2,}>|--o|--x|==>|---|--|-\.-)")
NODE_ID = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*[\[({>]")
ENDPOINT = re.compile(r"/(?:api/v1|health|metrics)[A-Za-z0-9_/{}-]*")
ENV_VAR = re.compile(r"NO7_[A-Z0-9_]+")
# Keys that exist only in Compose (they configure the container, not the app settings).
COMPOSE_ONLY_ENV = {"NO7_POSTGRES_PASSWORD"}
# Bare prefixes used by the dev proxy; they are not endpoints.
PROXY_PREFIXES = {"/api", "/health"}
TOC_LINK = re.compile(r"^(\d+)\. \[(.+?)\]\(#(.+?)\)$", re.MULTILINE)
HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
PATH_TOKEN = re.compile(
    r"(?:apps|docs|infra|scripts|config|examples|prompts)/[A-Za-z0-9_./-]+\.[a-z]+"
)
TEST_COUNT_CLAIM = re.compile(r"(\d+) tests?\b")


def readme() -> str:
    return README_PATH.read_text(encoding="utf-8")


def mermaid_blocks() -> list[str]:
    return [match.group(1) for match in MERMAID_BLOCK.finditer(readme())]


def diagram_type(block: str) -> str:
    return block.strip().splitlines()[0].strip().split()[0]


def blocks_of(*types: str) -> list[str]:
    return [block for block in mermaid_blocks() if diagram_type(block) in types]


def shape_lines(block: str) -> list[str]:
    """Content lines of a flowchart, with comments, styling and `subgraph` bookkeeping removed."""
    kept = []
    for raw in block.strip().splitlines()[1:]:
        line = raw.strip()
        if not line or line.startswith("%%"):
            continue
        if line.startswith(("classDef ", "class ", "style ", "linkStyle ")):
            continue
        if line.startswith("subgraph ") or line == "end" or line.split()[0] in DIRECTIONS:
            continue
        kept.append(line)
    return kept


def unlabel(line: str) -> str:
    """Drop edge labels (`|...|`) and quoted node labels so only ids and shapes remain."""
    without_edge_labels = re.sub(r"\|[^|]*\|", "|", line)
    return re.sub(r'"[^"]*"', '""', without_edge_labels)


def defined_nodes(lines: list[str]) -> set[str]:
    return {name for line in lines for name in NODE_ID.findall(unlabel(line))}


def referenced_nodes(lines: list[str]) -> set[str]:
    referenced = set()
    for line in lines:
        parts = ARROW.split(unlabel(line))
        if len(parts) < 2:
            continue
        for part in parts:
            match = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)", part.lstrip("| "))
            if match:
                referenced.add(match.group(1))
    return referenced


def normalise_path(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", path.rstrip("/"))


def api_paths() -> set[str]:
    schema = main.app.openapi()
    return {normalise_path(path) for path in schema["paths"]} | PROXY_PREFIXES | {"/metrics"}


def github_slug(heading: str) -> str:
    """Approximate GitHub's heading anchors: keep letters, digits, spaces and Thai vowel marks."""
    lowered = heading.strip().lower()
    without_punctuation = re.sub(r"[^\w\s\-\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]", "", lowered)
    return re.sub(r"\s+", "-", without_punctuation.strip())


def test_the_readme_still_carries_diagrams_of_every_kind() -> None:
    counts = {kind: len(blocks_of(kind)) for kind in ("flowchart", "sequenceDiagram", "erDiagram")}

    assert counts["flowchart"] >= 4, counts
    assert counts["sequenceDiagram"] >= 1, counts
    assert counts["erDiagram"] >= 1, counts


def test_every_diagram_declares_a_supported_type_and_closes_its_subgraphs() -> None:
    blocks = mermaid_blocks()
    assert len(blocks) >= 8, f"only {len(blocks)} mermaid blocks found"

    for block in blocks:
        kind = diagram_type(block)
        assert kind in SUPPORTED_TYPES, f"unsupported diagram type: {kind}"
        if kind in FLOWCHART_TYPES:
            lines = [
                line.strip()
                for line in block.splitlines()
                if line.strip() and not line.startswith("%%")
            ]
            opened = sum(1 for line in lines if line.startswith("subgraph "))
            closed = sum(1 for line in lines if line == "end")
            assert opened == closed, f"{opened} subgraph(s) but {closed} end(s)"
            assert "\t" not in block, "tabs break Mermaid indentation"


def test_every_diagram_has_a_numbered_caption() -> None:
    numbers = [int(value) for value in re.findall(r"^\*\*ภาพที่ (\d+) —", readme(), re.MULTILINE)]

    assert numbers == list(range(1, len(numbers) + 1)), f"captions out of sequence: {numbers}"
    assert len(numbers) == len(mermaid_blocks()), "every diagram needs a numbered caption"


def test_flowchart_lines_are_well_formed() -> None:
    for block in blocks_of(*FLOWCHART_TYPES):
        for line in shape_lines(block):
            assert line.count('"') % 2 == 0, f"unbalanced quote: {line}"
            for opening, closing in ("[]", "{}", "()"):
                assert line.count(opening) == line.count(closing), f"unbalanced {opening}: {line}"
            assert not ARROW.search(line.rstrip().rstrip("|")[-3:]), f"dangling arrow: {line}"
            assert not line.endswith(("|", "-", ">")), f"dangling edge: {line}"


def test_every_flowchart_node_is_declared_and_connected() -> None:
    for block in blocks_of(*FLOWCHART_TYPES):
        lines = shape_lines(block)
        declared = defined_nodes(lines)
        referenced = referenced_nodes(lines)

        assert referenced <= declared, f"used but never declared: {sorted(referenced - declared)}"
        assert declared <= referenced, f"never connected: {sorted(declared - referenced)}"


def test_sequence_diagrams_declare_participants_and_use_them() -> None:
    for block in blocks_of("sequenceDiagram"):
        lines = [
            line.strip()
            for line in block.splitlines()[1:]
            if line.strip() and not line.strip().startswith("%%")
        ]
        participants = {line.split()[1] for line in lines if line.startswith("participant ")}
        assert len(participants) >= 2, participants

        for line in lines:
            if line.startswith(("autonumber", "participant ", "Note ")):
                continue
            assert ARROW.search(line.replace("->>", "-->")) or "->>" in line, f"no arrow: {line}"
            assert ":" in line, f"message without text: {line}"
            sender = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:-->>|->>|-->|->)", line)
            assert sender and sender.group(1) in participants, f"undeclared participant: {line}"


def test_entity_relationships_use_valid_cardinality() -> None:
    for block in blocks_of("erDiagram"):
        relations = [line for line in block.splitlines() if "--" in line and ":" in line]
        assert len(relations) >= 3, relations
        for line in relations:
            assert re.search(r"\|\|--o\{|\|\|--\|\{|\}o--\|\||\}o--o\{", line), line


def test_every_endpoint_in_a_diagram_exists_in_the_api() -> None:
    known = api_paths()
    mentioned: set[str] = set()
    for block in mermaid_blocks():
        mentioned |= {normalise_path(path) for path in ENDPOINT.findall(block)}

    unknown = sorted(mentioned - known)
    assert mentioned, "no endpoint is named in any diagram"
    assert not unknown, f"diagram names routes that do not exist: {unknown}"


def test_every_environment_variable_in_a_diagram_exists_in_settings() -> None:
    expected = {f"NO7_{name.upper()}" for name in Settings.model_fields} | COMPOSE_ONLY_ENV
    mentioned: set[str] = set()
    for block in mermaid_blocks():
        mentioned |= set(ENV_VAR.findall(block))

    unknown = sorted(mentioned - expected)
    assert mentioned, "no NO7_* variable is named in any diagram"
    assert not unknown, f"diagram names settings that do not exist: {unknown}"


def test_the_table_of_contents_matches_the_headings() -> None:
    text = readme()
    toc = TOC_LINK.findall(text)
    headings = HEADING.findall(text)

    assert len(toc) >= 20, f"table of contents looks truncated: {len(toc)} entries"
    assert [number for number, _, _ in toc] == [number for number, _ in headings]
    assert [title for _, title in headings] == [title for _, title, _ in toc]

    for number, title, anchor in toc:
        expected = github_slug(f"{number} {title}")
        assert anchor == expected, f"anchor for '{title}' should be #{expected}"
        assert f"## {number}. {title}" in text, f"section {number} is missing its heading"


def test_every_internal_link_resolves_to_a_heading() -> None:
    text = readme()
    anchors = {github_slug(heading) for heading in re.findall(r"^## (.+)$", text, re.MULTILINE)}
    anchors |= {github_slug(f"{number} {title}") for number, title in HEADING.findall(text)}

    linked = set(re.findall(r"\]\(#([^)]+)\)", text))
    unresolved = sorted(linked - anchors)
    assert linked, "the document has no internal links"
    assert not unresolved, f"links point at headings that do not exist: {unresolved}"


def test_every_repository_path_named_in_the_readme_exists() -> None:
    missing = sorted(
        {token for token in PATH_TOKEN.findall(readme()) if not (REPO_ROOT / token).exists()}
    )

    assert not missing, f"README points at paths that do not exist: {missing}"


def test_the_readme_publishes_the_collected_test_count() -> None:
    claims = {
        int(match.group(1))
        for line in readme().splitlines()
        if "pytest -q" in line
        for match in TEST_COUNT_CLAIM.finditer(line)
    }

    assert len(claims) == 1, f"the README states more than one pytest count: {sorted(claims)}"

    expected_modules = len(list(Path(__file__).parent.glob("test_*.py")))
    total = collection_count.COLLECTED_TOTAL
    if collection_count.COLLECTED_MODULES < expected_modules:
        collected = collection_count.COLLECTED_MODULES
        pytest.skip(f"partial run: {collected} of {expected_modules} modules collected")

    assert total, "pytest did not report a collected total"
    assert claims == {total}, f"the README says {sorted(claims)} tests but pytest collects {total}"
