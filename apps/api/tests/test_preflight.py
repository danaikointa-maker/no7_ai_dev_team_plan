"""`scripts/preflight.py` answers the cheap questions before a bring-up, and never a secret.

The checks are filesystem and `--version` calls, so they can be tested exactly: a fake project
root, a fake docker, and one output assertion per failure mode. The one thing a test must always
prove is that the reason is readable: a preflight that says "failed" without saying what is useless
at 2 a.m.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "preflight.py"

COMPOSE = """services:
  postgres:
    image: postgres:16-alpine
  api:
    image: no7/api
    environment:
      NO7_DATABASE_PASSWORD: ${NO7_POSTGRES_PASSWORD:?set it in .env}
      NO7_REDIS_URL: ${NO7_REDIS_URL:-redis://redis:6379/0}
"""


def load_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("no7_preflight", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_docker(*, ok: bool = True, error: Exception | None = None):
    def runner(command, **kwargs):
        if error is not None:
            raise error
        return subprocess.CompletedProcess(
            command, 0 if ok else 1, stdout="Docker version 27.0.0, build test\n", stderr=""
        )

    return runner


def project(
    tmp_path: Path, *, env: str | None = "NO7_POSTGRES_PASSWORD=s3cret\n", mode: int = 0o600
):
    """A minimal repository that should pass every check."""
    (tmp_path / "infra" / "migrations").mkdir(parents=True)
    (tmp_path / "apps" / "api").mkdir(parents=True)
    (tmp_path / "apps" / "api" / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    (tmp_path / "alembic.ini").write_text("[alembic]\n", encoding="utf-8")
    (tmp_path / "infra" / "compose.yaml").write_text(COMPOSE, encoding="utf-8")
    if env is not None:
        env_file = tmp_path / ".env"
        env_file.write_text(env, encoding="utf-8")
        env_file.chmod(mode)
    return tmp_path


def by_name(checks: list[dict[str, str]], name: str) -> dict[str, str]:
    matched = [check for check in checks if check["name"] == name]
    assert len(matched) == 1, [check["name"] for check in checks]
    return matched[0]


def test_a_ready_repository_passes_and_says_what_it_did_not_check(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path)

    checks = module.run_checks(root=root, runner=fake_docker())

    assert all(check["status"] in {"ok", "skipped"} for check in checks), checks
    assert by_name(checks, "repository")["status"] == "ok"
    assert by_name(checks, "compose_file")["detail"] == "services: postgres, api"
    assert by_name(checks, "env_file")["status"] == "ok"
    assert by_name(checks, "docker")["status"] == "ok"
    assert by_name(checks, "backups")["status"] == "ok"
    migrations = by_name(checks, "migrations")
    assert migrations["status"] == "skipped"
    assert "smoke_check.py --check-migrations" in migrations["detail"]


def test_a_missing_artefact_is_named(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path)
    (root / "apps" / "api" / "Dockerfile").unlink()

    result = module.check_artefacts(root)

    assert result["status"] == "failed"
    assert "apps/api/Dockerfile" in result["detail"]


def test_a_compose_file_that_does_not_parse_fails_without_a_traceback(tmp_path: Path) -> None:
    module = load_module()
    compose = tmp_path / "compose.yaml"
    compose.write_text("services: [unclosed\n", encoding="utf-8")

    result, required = module.check_compose(compose)

    assert result["status"] == "failed"
    assert "does not parse" in result["detail"]
    assert required == []


def test_a_missing_env_file_tells_the_operator_where_to_start(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path, env=None)

    checks = module.run_checks(root=root, runner=fake_docker())

    result = by_name(checks, "env_file")
    assert result["status"] == "failed"
    assert "missing" in result["detail"] and ".env" in result["detail"]


def test_an_env_file_readable_by_others_fails(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path, mode=0o644)

    checks = module.run_checks(root=root, runner=fake_docker())

    result = by_name(checks, "env_file")
    assert result["status"] == "failed"
    assert "must be 600" in result["detail"]


def test_a_variable_the_compose_file_demands_is_named_but_its_value_is_not() -> None:
    module = load_module()

    required = module.required_variables(COMPOSE)
    assert required == ["NO7_POSTGRES_PASSWORD"], "a defaulted variable must not be demanded"

    checks = module.check_env_file(
        (Path(__file__).parent / "does-not-exist").with_name("dotenv-test"), required
    )
    assert checks[0]["status"] == "failed"


def test_the_required_variable_list_comes_from_the_compose_file(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path, env="SOMETHING_ELSE=1\n")

    checks = module.run_checks(root=root, runner=fake_docker())

    result = by_name(checks, "env_file")
    assert result["status"] == "failed"
    assert "NO7_POSTGRES_PASSWORD" in result["detail"]
    assert "s3cret" not in result["detail"], "a preflight must never echo a secret"


def test_missing_docker_reports_the_hint_instead_of_a_traceback(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path)

    checks = module.run_checks(root=root, runner=fake_docker(error=FileNotFoundError("docker")))

    for name in ("docker", "docker_compose"):
        result = by_name(checks, name)
        assert result["status"] == "failed"
        assert "Docker" in result["detail"] or "Compose" in result["detail"]


def test_a_shared_dump_fails_the_backup_check(tmp_path: Path) -> None:
    module = load_module()
    root = project(tmp_path)
    backups = root / "backups"
    backups.mkdir()
    shared = backups / "shared.dump"
    shared.write_bytes(b"PGDMP-test")
    shared.chmod(0o644)

    checks = module.run_checks(root=root, runner=fake_docker())

    result = by_name(checks, "backups")
    assert result["status"] == "failed"
    assert "too_open" in result["detail"] and "shared.dump" in result["detail"]


def test_the_json_mode_is_one_object_and_the_exit_code_carries_the_verdict(
    capsys, monkeypatch
) -> None:
    module = load_module()
    failure = module._check("env_file", False, "missing: /srv/.env")

    monkeypatch.setattr(module, "run_checks", lambda **kwargs: [failure])
    assert module.main(["--json"]) == 1
    out = capsys.readouterr().out
    document = json.loads(out)
    assert document["ok"] is False
    assert document["checks"] == [failure]

    monkeypatch.setattr(module, "run_checks", lambda **kwargs: [module.migrations_check()])
    assert module.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_the_operator_summary_explains_that_nothing_was_proven(capsys, monkeypatch) -> None:
    module = load_module()
    monkeypatch.setattr(module, "run_checks", lambda **kwargs: [module.migrations_check()])

    assert module.main([]) == 0

    out = capsys.readouterr().out
    assert "[skipped] migrations:" in out
    assert "proves nothing about the target" in out
    assert SCRIPT.is_file()


def test_a_misspelled_dotenv_key_is_named_as_a_typo(tmp_path: Path) -> None:
    """`NO7_DATABSE_HOST` looks right in review and leaves the real setting at its default."""
    module = load_module()
    root = project(tmp_path, env="NO7_POSTGRES_PASSWORD=s3cret\nNO7_DATABSE_HOST=db\n")

    checks = module.run_checks(root=root, runner=fake_docker())

    result = by_name(checks, "env_keys")
    assert result["status"] == "failed"
    assert "NO7_DATABSE_HOST" in result["detail"]
    assert "s3cret" not in result["detail"]


def test_a_dotenv_key_the_compose_file_reads_is_accepted(tmp_path: Path) -> None:
    module = load_module()
    env = "NO7_POSTGRES_PASSWORD=s3cret\nNO7_REDIS_URL=redis://redis:6379/0\n"
    root = project(tmp_path, env=env)

    checks = module.run_checks(root=root, runner=fake_docker())

    result = by_name(checks, "env_keys")
    assert result["status"] == "ok"
    assert result["detail"] == "2 keys, all known"


def test_the_known_names_come_from_the_settings_and_the_compose_file() -> None:
    module = load_module()

    known = module.known_variables(COMPOSE)

    # A Settings field the compose file never mentions is still real.
    assert "NO7_DATABASE_HOST" in known
    # A name the compose file reads through a default is real too.
    assert "NO7_REDIS_URL" in known
    assert "NO7_NONSENSE" not in known
