"""The onboarding page promises a read-only contract — pin it to the validator and the schema.

`docs/PROJECT_ONBOARDING.md` tells an operator what a manifest may contain and what the report looks
like, before any pilot repository is touched. The size limit, the manifest path, the report keys and
the schema bounds must be the ones the code enforces.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from no7_api.onboarding import (
    ECOSYSTEM_MARKERS,
    INSPECTION_KEYS,
    MANIFEST_RELATIVE_PATH,
    MANIFEST_SCHEMA_PATH,
    MAX_MANIFEST_BYTES,
    REPORT_KEYS,
    REPORT_VERSION,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
ONBOARDING_DOC = REPO_ROOT / "docs" / "PROJECT_ONBOARDING.md"
SECURITY_NOTES = REPO_ROOT / "docs" / "SECURITY_NOTES.md"


def onboarding_page() -> str:
    return ONBOARDING_DOC.read_text(encoding="utf-8")


def security_notes() -> str:
    return SECURITY_NOTES.read_text(encoding="utf-8")


def schema() -> dict[str, Any]:
    return json.loads(MANIFEST_SCHEMA_PATH.read_text(encoding="utf-8"))


def example_report() -> str:
    """The fenced JSON example in the page, so its keys can be read rather than assumed."""
    match = re.search(r"```json\n(.*?)```", onboarding_page(), re.DOTALL)
    assert match is not None, "the page no longer shows a report example"
    return match.group(1)


def test_the_documented_size_limit_is_the_code_constant() -> None:
    limit = f"{MAX_MANIFEST_BYTES // 1024} KiB"

    assert limit in onboarding_page(), f"the page should quote a {limit} limit"
    assert limit in security_notes(), f"the security notes should quote a {limit} limit"


def test_the_documented_manifest_path_is_the_one_the_helper_looks_for() -> None:
    relative = MANIFEST_RELATIVE_PATH.as_posix()

    assert "`.no7/project.yaml`" in security_notes() or relative in onboarding_page()
    assert relative in onboarding_page(), f"the page should name {relative}"


def test_the_documented_schema_is_the_one_the_validator_loads() -> None:
    relative = MANIFEST_SCHEMA_PATH.relative_to(REPO_ROOT).as_posix()

    assert MANIFEST_SCHEMA_PATH.is_file(), MANIFEST_SCHEMA_PATH
    assert relative in onboarding_page(), f"the page should link {relative}"


def test_the_documented_report_shape_is_the_one_the_helper_builds() -> None:
    page = onboarding_page()
    example = json.loads(example_report())

    assert example["report_version"] == REPORT_VERSION
    assert example["read_only"] is True
    assert set(example) == set(REPORT_KEYS), sorted(set(example) ^ set(REPORT_KEYS))
    assert set(example["repository"]) == set(INSPECTION_KEYS)
    for key in (*REPORT_KEYS, *INSPECTION_KEYS):
        assert key in page, f"the page does not explain the {key} key"


def test_the_documented_bounds_are_the_schema_bounds() -> None:
    properties = schema()["properties"]
    page = onboarding_page()

    commands = properties["execution"]["properties"]["test_commands"]
    resources = properties["resources"]["properties"]
    name = properties["project"]["properties"]["name"]

    assert f"at most {commands['maxItems']} test commands" in page
    assert f"{commands['items']['maxLength']} characters" in page
    parallel = resources["max_parallel_tasks"]
    run_minutes = resources["max_run_minutes"]
    assert f"({parallel['minimum']}\u2013{parallel['maximum']})" in page
    assert f"({run_minutes['minimum']}\u2013{run_minutes['maximum']})" in page
    assert f"1\u2013{name['maxLength']} characters" in page


def test_the_documented_execution_switches_stay_deny() -> None:
    execution = schema()["properties"]["execution"]["properties"]

    for field in ("shell_default", "production_deploy"):
        assert execution[field]["const"] == "deny", field
        assert f"`execution.{field}`" in onboarding_page()
    assert "must stay `deny`" in onboarding_page()
    assert "pins `execution.shell_default`" in security_notes()


def test_the_documented_ecosystems_are_ones_the_inspector_recognises() -> None:
    example = json.loads(example_report())
    listed = set(example["repository"]["ecosystems"])

    assert listed, "the example lists no ecosystem"
    unknown = listed - set(ECOSYSTEM_MARKERS)
    assert not unknown, f"unknown ecosystems in the example: {sorted(unknown)}"
