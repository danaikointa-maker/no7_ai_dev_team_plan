import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "check_task_register.py"


def task(task_id, status="TODO", dependencies=None, evidence=None):
    return {
        "id": task_id,
        "status": status,
        "dependencies": dependencies or [],
        "acceptance_criteria": ["An observable outcome"],
        "evidence": evidence or [],
    }


def run_check(tmp_path, tasks):
    register = tmp_path / "register.json"
    register.write_text(json.dumps({"tasks": tasks}), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(register)], capture_output=True, text=True, check=False
    )


def test_counts_and_unblocked_deferred(tmp_path):
    result = run_check(
        tmp_path, [task("A", "DONE", evidence=["report"]), task("B", "WAITING", ["A"])]
    )
    assert result.returncode == 0
    output = json.loads(result.stdout)
    assert output["counts"]["DONE"] == 1
    assert output["remaining"] == 1
    assert output["unblocked"] == ["B"]


def test_invalid_register_is_rejected(tmp_path):
    items = [task("A", "DONE", ["B"]), task("B", "BAD", ["A", "MISSING"]), task("A")]
    result = run_check(tmp_path, items)
    assert result.returncode == 1
    errors = " ".join(json.loads(result.stdout)["errors"])
    for expected in ("duplicate", "status", "missing dependency", "cycle", "evidence"):
        assert expected in errors


def test_missing_acceptance_and_unready_ready_are_rejected(tmp_path):
    item = task("B", "READY", ["A"])
    item["acceptance_criteria"] = []
    result = run_check(tmp_path, [task("A"), item])
    assert result.returncode == 1
    errors = " ".join(json.loads(result.stdout)["errors"])
    assert "acceptance" in errors
    assert "dependency" in errors


def test_blank_acceptance_and_done_evidence_are_rejected(tmp_path):
    item = task("A", "DONE", evidence=["  "])
    item["acceptance_criteria"] = [""]
    result = run_check(tmp_path, [item])
    assert result.returncode == 1
    assert "acceptance" in result.stdout and "evidence" in result.stdout


def test_cancellation_without_approval_is_not_excluded(tmp_path):
    result = run_check(tmp_path, [task("A", "CANCELLED")])
    assert result.returncode == 1
    output = json.loads(result.stdout)
    assert output["current_total"] == 1
    assert "approval" in " ".join(output["errors"])


def test_non_object_json_fails_cleanly(tmp_path):
    register = tmp_path / "invalid.json"
    register.write_text("[]", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(register)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 1
    assert json.loads(result.stdout)["errors"]
    assert "Traceback" not in result.stderr


def test_non_string_status_fails_cleanly(tmp_path):
    item = task("A")
    item["status"] = {"bad": "status"}
    result = run_check(tmp_path, [item])
    assert result.returncode == 1
    assert json.loads(result.stdout)["errors"]
    assert "Traceback" not in result.stderr


def test_whitespace_task_id_is_rejected(tmp_path):
    result = run_check(tmp_path, [task("  ")])
    assert result.returncode == 1
    assert json.loads(result.stdout)["errors"]


def test_unhashable_status_preserves_validation_errors(tmp_path):
    item = task("A")
    item["status"] = []
    item["acceptance_criteria"] = []
    result = run_check(tmp_path, [item])
    assert result.returncode == 1
    output = json.loads(result.stdout)
    assert "invalid status: A" in output["errors"]
    assert "missing acceptance criteria: A" in output["errors"]
    assert "Traceback" not in result.stderr
