"""Document-wide gate: every diagram parses, every local link resolves, every page is indexed.

GitHub renders the mermaid blocks and follows the links, but nothing in the build checked either: a
typo became a red "syntax error" box, and a renamed page silently turned cross-references into dead
ends. These tests read `README.md` and `docs/*.md` as text and fail when the documentation drifts
from itself or from the code it describes.
"""

from __future__ import annotations

import re

from markdown_docs import (
    ARROW,
    FLOWCHART_TYPES,
    REPO_ROOT,
    SUPPORTED_TYPES,
    UnresolvedLink,
    blocks_of,
    defined_nodes,
    diagram_type,
    document_paths,
    headings,
    links,
    mermaid_blocks,
    referenced_nodes,
    resolve_link,
    shape_lines,
)
from no7_api import main
from no7_api.settings import Settings

ENDPOINT = re.compile(r"/(?:api/v1|health|metrics)[A-Za-z0-9_/{}-]*")
ENV_VAR = re.compile(r"NO7_[A-Z0-9_]+")
# Keys that exist only in Compose (they configure the container, not the app settings).
COMPOSE_ONLY_ENV = {"NO7_POSTGRES_PASSWORD"}
# Bare prefixes used by the dev proxy; they are not endpoints.
PROXY_PREFIXES = {"/api", "/health"}


def documents() -> list[tuple[str, str]]:
    return [(path.name, path.read_text(encoding="utf-8")) for path in document_paths()]


def normalise_path(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", path.rstrip("/"))


def api_paths() -> set[str]:
    schema = main.app.openapi()
    return {normalise_path(path) for path in schema["paths"]} | PROXY_PREFIXES | {"/metrics"}


def test_every_diagram_declares_a_supported_type_and_closes_its_subgraphs() -> None:
    diagrams = 0
    for name, text in documents():
        for block in mermaid_blocks(text):
            diagrams += 1
            kind = diagram_type(block)
            assert kind in SUPPORTED_TYPES, f"{name}: unsupported diagram type {kind}"
            if kind not in FLOWCHART_TYPES:
                continue
            lines = [
                line.strip()
                for line in block.splitlines()
                if line.strip() and not line.startswith("%%")
            ]
            opened = sum(1 for line in lines if line.startswith("subgraph "))
            closed = sum(1 for line in lines if line == "end")
            assert opened == closed, f"{name}: {opened} subgraph(s) but {closed} end(s)"
            assert "\t" not in block, f"{name}: tabs break Mermaid indentation"

    assert diagrams >= 21, f"only {diagrams} mermaid blocks across the documentation"


def test_flowchart_lines_are_well_formed() -> None:
    for name, text in documents():
        for block in blocks_of(text, *FLOWCHART_TYPES):
            for line in shape_lines(block):
                assert line.count('"') % 2 == 0, f"{name}: unbalanced quote in {line}"
                for opening, closing in ("[]", "{}", "()"):
                    assert line.count(opening) == line.count(closing), f"{name}: {line}"
                assert not ARROW.search(line.rstrip().rstrip("|")[-3:]), f"{name}: dangling arrow"
                assert not line.endswith(("|", "-", ">")), f"{name}: dangling edge in {line}"


def test_every_flowchart_node_is_declared_and_connected() -> None:
    for name, text in documents():
        for block in blocks_of(text, *FLOWCHART_TYPES):
            lines = shape_lines(block)
            declared = defined_nodes(lines)
            referenced = referenced_nodes(lines)

            extra = sorted(declared - referenced)
            missing = sorted(referenced - declared)
            assert not missing, f"{name}: used but never declared: {missing}"
            assert not extra, f"{name}: declared but never connected: {extra}"


def test_sequence_diagrams_declare_participants_and_use_them() -> None:
    for name, text in documents():
        for block in blocks_of(text, "sequenceDiagram"):
            lines = [
                line.strip()
                for line in block.splitlines()[1:]
                if line.strip() and not line.strip().startswith("%%")
            ]
            participants = {line.split()[1] for line in lines if line.startswith("participant ")}
            assert len(participants) >= 2, f"{name}: {participants}"

            for line in lines:
                if line.startswith(("autonumber", "participant ", "Note ")):
                    continue
                assert ":" in line, f"{name}: message without text: {line}"
                sender = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*(?:-->>|->>|-->|->)", line)
                assert sender and sender.group(1) in participants, f"{name}: bad sender: {line}"


def test_entity_relationships_use_valid_cardinality() -> None:
    for name, text in documents():
        for block in blocks_of(text, "erDiagram"):
            relations = [line for line in block.splitlines() if "--" in line and ":" in line]
            assert len(relations) >= 3, f"{name}: {relations}"
            for line in relations:
                pattern = r"\|\|--o\{|\|\|--\|\{|\}o--\|\||\}o--o\{"
                assert re.search(pattern, line), f"{name}: {line}"


def test_every_endpoint_in_a_diagram_exists_in_the_api() -> None:
    known = api_paths()
    mentioned: set[str] = set()
    for _, text in documents():
        for block in mermaid_blocks(text):
            mentioned |= {normalise_path(path) for path in ENDPOINT.findall(block)}

    unknown = sorted(mentioned - known)
    assert mentioned, "no endpoint is named in any diagram"
    assert not unknown, f"diagram names routes that do not exist: {unknown}"


def test_every_environment_variable_in_a_diagram_exists_in_settings() -> None:
    expected = {f"NO7_{name.upper()}" for name in Settings.model_fields} | COMPOSE_ONLY_ENV
    mentioned: set[str] = set()
    for _, text in documents():
        for block in mermaid_blocks(text):
            mentioned |= set(ENV_VAR.findall(block))

    unknown = sorted(mentioned - expected)
    assert mentioned, "no NO7_* variable is named in any diagram"
    assert not unknown, f"diagram names settings that do not exist: {unknown}"


def test_every_local_link_resolves_to_a_file_and_heading() -> None:
    broken: list[str] = []
    for path in document_paths():
        for target in links(path.read_text(encoding="utf-8")):
            try:
                resolve_link(path, target)
            except UnresolvedLink as error:
                broken.append(str(error))

    assert not broken, "dead links: " + ", ".join(broken)


def test_no_link_escapes_the_repository() -> None:
    outside: list[str] = []
    for path in document_paths():
        for target in links(path.read_text(encoding="utf-8")):
            path_part = target.partition("#")[0]
            if not path_part or re.match(r"^[a-z][a-z0-9+.-]*:", path_part, re.IGNORECASE):
                continue
            if not (path.parent / path_part).resolve().is_relative_to(REPO_ROOT):
                outside.append(f"{path.name}: {target}")

    assert not outside, f"links point outside the repository: {outside}"


def test_headings_are_unique_within_a_document() -> None:
    duplicated = {
        name: sorted({heading for heading in headings(text) if headings(text).count(heading) > 1})
        for name, text in documents()
    }
    duplicated = {name: values for name, values in duplicated.items() if values}
    assert not duplicated, f"duplicate headings make anchors ambiguous: {duplicated}"


def test_every_code_fence_is_closed() -> None:
    for name, text in documents():
        fences = sum(1 for line in text.splitlines() if line.strip().startswith("```"))
        assert fences % 2 == 0, f"{name}: {fences} fence markers, so one block never closes"


def test_every_page_in_docs_is_indexed_by_the_readme() -> None:
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    missing = sorted(
        path.name for path in sorted((REPO_ROOT / "docs").glob("*.md")) if path.name not in readme
    )
    assert not missing, f"docs pages nobody links to: {missing}"
