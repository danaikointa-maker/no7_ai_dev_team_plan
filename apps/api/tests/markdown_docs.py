"""Parsing helpers shared by the documentation tests (README and `docs/*.md`).

The point of these helpers is to read Markdown the way GitHub does: fenced mermaid blocks, headings
turned into anchor slugs (Thai vowel marks included), and inline links. Everything here is pure text
work, so a test can fail on a broken diagram or a dangling link without rendering anything.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS_DIR = REPO_ROOT / "docs"
README_PATH = REPO_ROOT / "README.md"

MERMAID_BLOCK = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
SUPPORTED_TYPES = {"flowchart", "graph", "sequenceDiagram", "erDiagram"}
FLOWCHART_TYPES = {"flowchart", "graph"}
DIRECTIONS = {"TB", "TD", "BT", "LR", "RL"}
ARROW = re.compile(r"(-\.->|-{2,}>|--o|--x|==>|---|--|-\.-)")
NODE_ID = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*[\[({>]")
HEADING_LINE = re.compile(r"^(#{1,6}) (.+?)\s*$", re.MULTILINE)
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)")
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def document_paths() -> list[Path]:
    """Every document the repository publishes: the README first, then `docs/` in name order."""
    return [README_PATH, *sorted(DOCS_DIR.glob("*.md"))]


def mermaid_blocks(text: str) -> list[str]:
    return [match.group(1) for match in MERMAID_BLOCK.finditer(text)]


def diagram_type(block: str) -> str:
    return block.strip().splitlines()[0].strip().split()[0]


def blocks_of(text: str, *types: str) -> list[str]:
    return [block for block in mermaid_blocks(text) if diagram_type(block) in types]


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


def github_slug(heading: str) -> str:
    """Approximate GitHub's heading anchors: keep letters, digits, spaces and Thai vowel marks."""
    lowered = heading.strip().lower()
    without_punctuation = re.sub(r"[^\w\s\-\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]", "", lowered)
    return re.sub(r"\s+", "-", without_punctuation.strip())


def headings(text: str) -> list[str]:
    return [match.group(2) for match in HEADING_LINE.finditer(text)]


def anchors(text: str) -> Iterator[str]:
    """Yield one anchor per heading, with GitHub's `-1`, `-2` suffixes for repeated headings."""
    seen: dict[str, int] = {}
    for heading in headings(text):
        slug = github_slug(heading)
        if slug in seen:
            seen[slug] += 1
            yield f"{slug}-{seen[slug]}"
        else:
            seen[slug] = 0
            yield slug


def links(text: str) -> list[str]:
    """Inline link targets, with images excluded."""
    return [match.group(1) for match in LINK.finditer(text)]


def is_external(target: str) -> bool:
    return bool(SCHEME.match(target)) or target.startswith("//")


class UnresolvedLink(Exception):
    """A local link whose file or anchor does not exist."""


def resolve_link(source: Path, target: str) -> None:
    """Raise `UnresolvedLink` when a local link points at something that is not there."""
    if is_external(target):
        return

    path_part, _, anchor = target.partition("#")
    destination = (source.parent / path_part).resolve() if path_part else source
    if not destination.exists():
        raise UnresolvedLink(f"{source.name}: {target} (no such file)")
    if path_part and not destination.is_file():
        raise UnresolvedLink(f"{source.name}: {target} (not a file)")

    if anchor and destination.suffix == ".md":
        available = set(anchors(destination.read_text(encoding="utf-8")))
        if anchor not in available:
            raise UnresolvedLink(f"{source.name}: {target} (no such heading)")
