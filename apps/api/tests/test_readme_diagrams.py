"""The README publishes diagrams, a table of contents and a test count — keep all of it true.

The structural checks live in `test_docs_markdown.py` (they cover every document). This file holds
what only the README promises: seventeen labelled diagrams of the right kinds, a table of contents
that matches the headings, paths that exist, prose that points at the right diagram, and a test
count equal to what pytest actually collects.
"""

from __future__ import annotations

import re
from pathlib import Path

import collection_count  # populated at collection time by conftest.py
import pytest
from markdown_docs import (
    README_PATH,
    REPO_ROOT,
    blocks_of,
    github_slug,
    mermaid_blocks,
)

TOC_LINK = re.compile(r"^(\d+)\. \[(.+?)\]\(#(.+?)\)$", re.MULTILINE)
HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
PATH_TOKEN = re.compile(
    r"(?:apps|docs|infra|scripts|config|examples|prompts)/[A-Za-z0-9_./-]+\.[a-z]+"
)
TEST_COUNT_CLAIM = re.compile(r"(\d+) tests?\b")


def readme() -> str:
    return README_PATH.read_text(encoding="utf-8")


def test_the_readme_still_carries_diagrams_of_every_kind() -> None:
    text = readme()
    counts = {
        "flowchart": len(blocks_of(text, "flowchart", "graph")),
        "sequenceDiagram": len(blocks_of(text, "sequenceDiagram")),
        "erDiagram": len(blocks_of(text, "erDiagram")),
    }

    assert counts["flowchart"] >= 5, counts
    assert counts["sequenceDiagram"] >= 1, counts
    assert counts["erDiagram"] >= 1, counts


def test_every_diagram_has_a_numbered_caption() -> None:
    numbers = [int(value) for value in re.findall(r"^\*\*ภาพที่ (\d+) —", readme(), re.MULTILINE)]

    assert numbers == list(range(1, len(numbers) + 1)), f"captions out of sequence: {numbers}"
    assert len(numbers) == len(mermaid_blocks(readme())), "every diagram needs a numbered caption"


def test_prose_that_points_at_a_diagram_names_the_one_above_it() -> None:
    """`อ่านภาพที่ N` sits under caption N; renumbering captions used to leave three of them behind."""
    lines = readme().splitlines()
    caption = re.compile(r"^\*\*ภาพที่ (\d+) —")
    reference = re.compile(r"อ่านภาพที่ (\d+):")

    nearest: int | None = None
    stale: list[str] = []
    for line in lines:
        found = caption.match(line)
        if found:
            nearest = int(found.group(1))
            continue
        for value in reference.findall(line):
            if nearest is None or int(value) != nearest:
                stale.append(f"line references ภาพที่ {value} but the caption above is {nearest}")

    assert not stale, stale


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
