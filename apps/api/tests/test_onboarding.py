import importlib.util
import json
import os
from pathlib import Path

import pytest
import yaml
from no7_api import onboarding
from no7_api.onboarding import INSPECTION_KEYS, REPORT_KEYS, REPORT_VERSION, build_onboarding_report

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


def test_onboarding_report_combines_inspection_and_manifest(tmp_path: Path) -> None:
    repo = tmp_path / "pilot"
    repo.mkdir()
    (repo / "pyproject.toml").write_text("[project]\nname='pilot'\n", encoding="utf-8")
    write_manifest(repo / ".no7" / "project.yaml", MANIFEST)

    report = onboarding.build_onboarding_report(repo)

    assert report["read_only"] is True
    assert report["repository"] == {
        "ecosystems": ["python"],
        "has_git_metadata": False,
        "has_project_manifest": True,
    }
    assert report["manifest"]["project"]["name"] == "Pilot"


def test_onboarding_report_rejects_manifest_paths_escaping_the_repository(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "pilot"
    repo.mkdir()
    escaping = yaml.safe_load(yaml.safe_dump(MANIFEST))
    escaping["paths"]["source"] = "."
    write_manifest(repo / ".no7" / "project.yaml", escaping)
    outside = tmp_path / "outside"
    outside.mkdir()
    (repo / "linked").symlink_to(outside, target_is_directory=True)
    escaping["paths"]["source"] = "linked"
    write_manifest(repo / ".no7" / "project.yaml", escaping)

    with pytest.raises(ValueError, match="inside the repository"):
        onboarding.build_onboarding_report(repo)

    assert os.listdir(outside) == []


def test_onboarding_report_without_manifest_still_succeeds(tmp_path: Path) -> None:
    report = onboarding.build_onboarding_report(tmp_path)
    assert report == {
        "report_version": 1,
        "read_only": True,
        "repository": {
            "ecosystems": [],
            "has_git_metadata": False,
            "has_project_manifest": False,
        },
        "manifest": None,
    }


def load_onboarding_cli():
    script = Path(__file__).resolve().parents[3] / "scripts" / "onboard_project.py"
    spec = importlib.util.spec_from_file_location("no7_onboard_project", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_onboarding_cli_prints_a_read_only_json_report(tmp_path: Path, capsys) -> None:
    cli = load_onboarding_cli()
    repo = tmp_path / "pilot"
    repo.mkdir()
    write_manifest(repo / ".no7" / "project.yaml", MANIFEST)

    assert cli.main(["--repository", str(repo)]) == 0
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert report["read_only"] is True
    assert report["manifest"]["version"] == 1
    assert "nothing was written" in captured.err


def test_onboarding_cli_reports_invalid_input_without_writing(tmp_path: Path, capsys) -> None:
    cli = load_onboarding_cli()
    assert cli.main(["--repository", str(tmp_path / "missing")]) == 2
    captured = capsys.readouterr()
    assert "Onboarding inspection failed" in captured.err
    assert os.listdir(tmp_path) == []


def test_onboarding_report_shape_is_versioned_and_stable(tmp_path: Path) -> None:
    repo = tmp_path / "pilot"
    repo.mkdir()
    (repo / "package.json").write_text("{}\n", encoding="utf-8")

    report = build_onboarding_report(repo)

    # The shape is a contract for operator scripts: a change must be deliberate.
    assert tuple(sorted(report)) == tuple(sorted(REPORT_KEYS))
    assert report["report_version"] == REPORT_VERSION == 1
    assert tuple(sorted(report["repository"])) == tuple(sorted(INSPECTION_KEYS))
    assert report["manifest"] is None
    assert report["repository"]["ecosystems"] == ["node"]


def test_onboarding_cli_compact_output_is_one_json_line(tmp_path: Path, capsys) -> None:
    cli = load_onboarding_cli()
    repo = tmp_path / "pilot"
    repo.mkdir()
    write_manifest(repo / ".no7" / "project.yaml", MANIFEST)

    assert cli.main(["--repository", str(repo), "--compact"]) == 0
    captured = capsys.readouterr()
    lines = captured.out.strip().splitlines()
    assert len(lines) == 1
    report = json.loads(lines[0])
    assert report["report_version"] == 1
    assert report["manifest"]["version"] == 1
    assert "nothing was written" in captured.err


def test_declared_test_commands_are_data_only() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    runtime_sources = [
        *sorted((repo_root / "apps" / "api" / "no7_api").glob("*.py")),
        *sorted((repo_root / "scripts").glob("*.py")),
    ]
    assert runtime_sources, "expected to scan the runtime modules"

    # The schema keeps accepting the field ...
    schema = json.loads(
        (repo_root / "config" / "project-manifest.schema.json").read_text(encoding="utf-8")
    )
    assert "test_commands" in schema["properties"]["execution"]["properties"]

    # ... and no runtime module reads it, so declaring a command can never execute it.
    readers = [
        path.name for path in runtime_sources if "test_commands" in path.read_text(encoding="utf-8")
    ]
    assert readers == []


def test_report_exposes_declared_commands_without_executing_anything(tmp_path: Path) -> None:
    repo = tmp_path / "pilot"
    repo.mkdir()
    marker = repo / "pytest-ran.txt"
    manifest = {
        **MANIFEST,
        "execution": {
            "shell_default": "deny",
            "production_deploy": "deny",
            # If this were executed it would create the marker file.
            "test_commands": [f"touch {marker}"],
        },
    }
    write_manifest(repo / ".no7" / "project.yaml", manifest)

    report = build_onboarding_report(repo)

    assert report["manifest"]["execution"]["test_commands"] == [f"touch {marker}"]
    assert not marker.exists()
    assert sorted(os.listdir(repo)) == [".no7"]
