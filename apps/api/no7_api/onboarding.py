"""Read-only project onboarding: manifest validation and repository inspection.

Nothing here clones, checks out, writes, or executes repository content. Inspection
only checks which well-known build files exist so onboarding can report the detected
framework without reading source or secrets into any event.
"""

import json
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[3]
MANIFEST_SCHEMA_PATH = ROOT / "config" / "project-manifest.schema.json"
MANIFEST_RELATIVE_PATH = Path(".no7") / "project.yaml"
MAX_MANIFEST_BYTES = 32 * 1024

ECOSYSTEM_MARKERS: dict[str, tuple[str, ...]] = {
    "python": ("pyproject.toml", "requirements.txt", "setup.py"),
    "node": ("package.json",),
    "go": ("go.mod",),
    "rust": ("Cargo.toml",),
}


def _schema() -> dict[str, Any]:
    schema = json.loads(MANIFEST_SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def load_project_manifest(manifest_path: Path) -> dict[str, Any]:
    """Validate an onboarding manifest; raises ValueError instead of touching the repository."""
    if manifest_path.is_symlink():
        raise ValueError("project manifest must not be a symlink")
    if not manifest_path.is_file():
        raise ValueError("project manifest must be an existing regular file")
    if manifest_path.stat().st_size > MAX_MANIFEST_BYTES:
        raise ValueError(f"project manifest must be at most {MAX_MANIFEST_BYTES} bytes")

    try:
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError("project manifest is not valid YAML") from error
    if not isinstance(data, dict):
        raise ValueError("project manifest must be a YAML mapping")

    errors = sorted(
        Draft202012Validator(_schema()).iter_errors(data),
        key=lambda error: list(error.absolute_path),
    )
    if errors:
        location = "/".join(str(part) for part in errors[0].absolute_path) or "<root>"
        raise ValueError(f"project manifest is invalid at {location}: {errors[0].message}")
    return data


def inspect_repository(root: Path) -> dict[str, Any]:
    """Report onboarding facts about a repository path without modifying it."""
    if root.is_symlink():
        raise ValueError("repository path must not be a symlink")
    if not root.is_dir():
        raise ValueError("repository path must be an existing directory")

    ecosystems = sorted(
        name
        for name, markers in ECOSYSTEM_MARKERS.items()
        if any((root / marker).is_file() for marker in markers)
    )
    return {
        "ecosystems": ecosystems,
        "has_git_metadata": (root / ".git").exists(),
        "has_project_manifest": (root / MANIFEST_RELATIVE_PATH).is_file(),
    }


REPORT_VERSION = 1
# The report shape is a contract for operator scripts; changing it means bumping REPORT_VERSION.
REPORT_KEYS = ("report_version", "read_only", "repository", "manifest")
INSPECTION_KEYS = ("ecosystems", "has_git_metadata", "has_project_manifest")


def build_onboarding_report(
    repository: Path,
    manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Combine inspection and manifest validation into a read-only onboarding report."""
    repository_report = inspect_repository(repository)
    manifest_file = manifest_path or repository / MANIFEST_RELATIVE_PATH
    manifest: dict[str, Any] | None = None
    if manifest_file.exists() or manifest_file.is_symlink():
        manifest = load_project_manifest(manifest_file)
        resolved_repository = repository.resolve()
        source = (repository / manifest["paths"]["source"]).resolve()
        if not source.is_relative_to(resolved_repository):
            raise ValueError("manifest paths.source must stay inside the repository")
    return {
        "report_version": REPORT_VERSION,
        "read_only": True,
        "repository": repository_report,
        "manifest": manifest,
    }
