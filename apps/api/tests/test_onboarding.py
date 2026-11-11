import os
from pathlib import Path

import pytest
import yaml
from no7_api import onboarding

MANIFEST = {
    "version": 1,
    "project": {
        "name": "Pilot",
        "repository_url": "https://github.com/example/pilot",
        "default_branch": "main",
    },
    "paths": {"source": ".", "worktree_root": ".no7/worktrees"},
    "execution": {
        "shell_default": "deny",
        "production_deploy": "deny",
        "test_commands": ["python -m pytest"],
    },
}


def write_manifest(path: Path, manifest: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    return path


def test_example_manifest_and_schema_are_valid() -> None:
    example = onboarding.load_project_manifest(
        onboarding.ROOT / "examples" / "project-manifest.yaml"
    )
    assert example["execution"]["shell_default"] == "deny"
    assert example["paths"]["source"] == "."


def test_manifest_validation_rejects_unsafe_or_malformed_settings(tmp_path: Path) -> None:
    def manifest_with(**changes):
        manifest = yaml.safe_load(yaml.safe_dump(MANIFEST))
        for section, values in changes.items():
            if isinstance(values, dict):
                manifest[section].update(values)
            else:
                manifest[section] = values
        return manifest

    cases = {
        "shell enabled": manifest_with(execution={"shell_default": "allow"}),
        "deploy enabled": manifest_with(execution={"production_deploy": "allow"}),
        "http repository": (
            manifest_with(project={"repository_url": "http://github.com/example/pilot"})
        ),
        "credentials in url": (
            manifest_with(project={"repository_url": "https://user:pw@github.com/example"})
        ),
        "absolute path": manifest_with(paths={"source": "/srv/pilot"}),
        "windows drive": manifest_with(paths={"source": "C:/pilot"}),
        "backslash path": manifest_with(paths={"source": ".no7\\worktrees"}),
        "parent traversal": manifest_with(paths={"worktree_root": "../outside"}),
        "unknown field": manifest_with(extra="ignored"),
        "blank name": manifest_with(project={"name": "   "}),
        "too many commands": manifest_with(
            execution={"test_commands": ["pytest"] * 21},
        ),
    }

    for index, manifest in enumerate(cases.values()):
        target = write_manifest(tmp_path / f"case-{index}.yaml", manifest)
        with pytest.raises(ValueError, match="project manifest is invalid"):
            onboarding.load_project_manifest(target)


def test_manifest_loading_refuses_oversized_missing_and_symlinked_files(
    tmp_path: Path,
) -> None:
    oversized = tmp_path / "oversized.yaml"
    oversized.write_text("version: 1\n#" + "x" * onboarding.MAX_MANIFEST_BYTES, encoding="utf-8")
    with pytest.raises(ValueError, match="at most"):
        onboarding.load_project_manifest(oversized)

    with pytest.raises(ValueError, match="regular file"):
        onboarding.load_project_manifest(tmp_path / "missing.yaml")

    not_mapping = tmp_path / "list.yaml"
    not_mapping.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ValueError, match="YAML mapping"):
        onboarding.load_project_manifest(not_mapping)

    real = write_manifest(tmp_path / "real" / "project.yaml", MANIFEST)
    link = tmp_path / "link.yaml"
    link.symlink_to(real)
    with pytest.raises(ValueError, match="symlink"):
        onboarding.load_project_manifest(link)


def test_inspection_detects_ecosystems_without_writing(tmp_path: Path) -> None:
    repo = tmp_path / "pilot"
    (repo / ".git").mkdir(parents=True)
    (repo / "pyproject.toml").write_text("[project]\nname='pilot'\n", encoding="utf-8")
    (repo / "package.json").write_text("{}\n", encoding="utf-8")
    write_manifest(repo / ".no7" / "project.yaml", MANIFEST)
    (repo / "secrets.env").write_text("TOKEN=do-not-read\n", encoding="utf-8")

    before = {
        path.relative_to(repo): (path.stat().st_mtime_ns, path.read_bytes())
        for path in repo.rglob("*")
        if path.is_file()
    }

    report = onboarding.inspect_repository(repo)

    after = {
        path.relative_to(repo): (path.stat().st_mtime_ns, path.read_bytes())
        for path in repo.rglob("*")
        if path.is_file()
    }
    assert report == {
        "ecosystems": ["node", "python"],
        "has_git_metadata": True,
        "has_project_manifest": True,
    }
    assert before == after
    assert sorted(path.name for path in repo.rglob("*") if path.is_file()) == [
        "package.json",
        "project.yaml",
        "pyproject.toml",
        "secrets.env",
    ]


def test_inspection_rejects_symlinked_and_missing_roots(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    with pytest.raises(ValueError, match="symlink"):
        onboarding.inspect_repository(link)

    with pytest.raises(ValueError, match="existing directory"):
        onboarding.inspect_repository(tmp_path / "missing")

    file_path = tmp_path / "file.txt"
    file_path.write_text("content", encoding="utf-8")
    with pytest.raises(ValueError, match="existing directory"):
        onboarding.inspect_repository(file_path)


def test_inspection_does_not_require_a_manifest(tmp_path: Path) -> None:
    report = onboarding.inspect_repository(tmp_path)
    assert report == {
        "ecosystems": [],
        "has_git_metadata": False,
        "has_project_manifest": False,
    }
    assert os.listdir(tmp_path) == []
