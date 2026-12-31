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


def test_parent_must_exist_and_cannot_be_self_or_cycle(tmp_path):
    for parents in [("missing", None), ("A", None), ("B", "A")]:
        items = [task("A"), task("B")]
        for item, parent in zip(items, parents, strict=True):
            item["parent_task_id"] = parent
        result = run_check(tmp_path, items)
        assert result.returncode == 1
        assert "parent" in " ".join(json.loads(result.stdout)["errors"])
        assert "Traceback" not in result.stderr


def test_parent_cannot_be_done_with_unaccepted_child(tmp_path):
    parent, child = task("A", "DONE", evidence=["report"]), task("B")
    child["parent_task_id"] = "A"
    result = run_check(tmp_path, [parent, child])
    assert result.returncode == 1
    assert "parent DONE" in " ".join(json.loads(result.stdout)["errors"])


def test_nested_packages_report_leaf_counts_without_changing_legacy_counts(tmp_path):
    parent, child = task("A"), task("B", "DONE", evidence=["report"])
    child["parent_task_id"] = "A"
    result = run_check(tmp_path, [parent, child])
    assert result.returncode == 0
    output = json.loads(result.stdout)
    assert output["registered_total"] == 2
    assert output["leaf_total"] == 1
    assert output["leaf_done"] == 1
    assert output["leaf_remaining"] == 0


def test_done_requires_accepted_dependencies(tmp_path):
    result = run_check(tmp_path, [task("A"), task("B", "DONE", ["A"], ["report"])])
    assert result.returncode == 1
    assert "DONE dependency not DONE" in " ".join(json.loads(result.stdout)["errors"])


def test_duplicate_and_blank_dependencies_are_rejected(tmp_path):
    for deps in [["A", "A"], [" "]]:
        result = run_check(tmp_path, [task("A"), task("B", dependencies=deps)])
        assert result.returncode == 1
        assert "dependencies" in " ".join(json.loads(result.stdout)["errors"])


def test_parent_and_dependency_edges_cannot_form_combined_deadlock(tmp_path):
    parent, child = task("A"), task("B", dependencies=["A"])
    child["parent_task_id"] = "A"
    result = run_check(tmp_path, [parent, child])
    assert result.returncode == 1
    assert "acceptance cycle" in " ".join(json.loads(result.stdout)["errors"])


def test_invalid_parent_type_does_not_traceback(tmp_path):
    item = task("A")
    item["parent_task_id"] = []
    result = run_check(tmp_path, [item])
    assert result.returncode == 1
    assert "parent" in " ".join(json.loads(result.stdout)["errors"])
    assert "Traceback" not in result.stderr


def test_deep_dependency_chain_is_valid_without_recursion_error(tmp_path):
    items = [task(str(i), dependencies=[str(i + 1)] if i < 1199 else []) for i in range(1200)]
    result = run_check(tmp_path, items)
    assert result.returncode == 0
    assert json.loads(result.stdout)["errors"] == []


def test_deep_dependency_cycle_reports_error_not_traceback(tmp_path):
    items = [task(str(i), dependencies=[str((i + 1) % 1200)]) for i in range(1200)]
    result = run_check(tmp_path, items)
    assert result.returncode == 1
    assert "cycle" in " ".join(json.loads(result.stdout)["errors"])
    assert "Traceback" not in result.stderr


def test_cancelled_approved_child_is_excluded_from_leaf_remaining(tmp_path):
    parent, child = task("A", "DONE", evidence=["report"]), task("B", "CANCELLED")
    child["parent_task_id"] = "A"
    child["cancellation_approval"] = "owner-approved-cancellation"
    result = run_check(tmp_path, [parent, child])
    assert result.returncode == 0
    output = json.loads(result.stdout)
    assert output["leaf_remaining"] == output["leaf_total"] == 0


def test_versioned_register_rejects_invalid_metadata_and_missing_fields(tmp_path):
    source = SCRIPT.parent.parent / "docs/unified/19-MASTER-TASK-REGISTER.json"
    for field, value in [
        ("retry_count", -1),
        ("execution_order", True),
        ("updated_date", "2026-02-30"),
        ("name", "  "),
        ("changed_files", "not-an-array"),
    ]:
        document = json.loads(source.read_text())
        document["tasks"][0][field] = value
        target = tmp_path / "versioned.json"
        target.write_text(json.dumps(document))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True, check=False
        )
        assert result.returncode == 1, field
        assert field in " ".join(json.loads(result.stdout)["errors"])
    document = json.loads(source.read_text())
    del document["tasks"][0]["objective"]
    target.write_text(json.dumps(document))
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 1
    assert "objective" in result.stdout


def test_unsupported_register_version_fails_closed(tmp_path):
    target = tmp_path / "future.json"
    target.write_text(json.dumps({"schema_version": 999, "tasks": [task("A")]}))
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 1
    assert "schema_version" in result.stdout


def test_schema_diagnostics_do_not_echo_untrusted_values(tmp_path):
    document = json.loads(
        (SCRIPT.parent.parent / "docs/unified/19-MASTER-TASK-REGISTER.json").read_text()
    )
    document["tasks"][0]["retry_count"] = "PRIVATE_CANARY_VALUE"
    target = tmp_path / "private.json"
    target.write_text(json.dumps(document))
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "PRIVATE_CANARY_VALUE" not in result.stdout + result.stderr
    assert "retry_count" in result.stdout


def test_versioned_register_cannot_silently_downgrade_by_removing_version(tmp_path):
    document = json.loads(
        (SCRIPT.parent.parent / "docs/unified/19-MASTER-TASK-REGISTER.json").read_text()
    )
    del document["schema_version"]
    target = tmp_path / "downgrade.json"
    target.write_text(json.dumps(document))
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True
    )
    assert result.returncode == 1
    assert "schema_version" in result.stdout


def test_versioned_dates_and_phase_match_are_coherent(tmp_path):
    for field, value in [
        ("updated_date", "2020-01-01"),
        ("phase_id", "P12"),
        ("completed_date", "2026-12-26"),
    ]:
        document = json.loads(
            (SCRIPT.parent.parent / "docs/unified/19-MASTER-TASK-REGISTER.json").read_text()
        )
        document["tasks"][0][field] = value
        target = tmp_path / "coherence.json"
        target.write_text(json.dumps(document))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True
        )
        assert result.returncode == 1, field
        assert field in result.stdout


def test_validation_scope_is_explicit(tmp_path):
    output = json.loads(run_check(tmp_path, [task("A")]).stdout)
    assert output["validation_mode"] == "legacy_graph_only"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(SCRIPT.parent.parent / "docs/unified/19-MASTER-TASK-REGISTER.json"),
        ],
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout)["validation_mode"] == "versioned_v1"


def test_versioned_paused_tasks_require_handoff_metadata(tmp_path):
    source = SCRIPT.parent.parent / "docs/unified/19-MASTER-TASK-REGISTER.json"
    document = json.loads(source.read_text())
    item = dict(document["tasks"][0])
    document["tasks"] = [item]
    target = tmp_path / "paused.json"
    for status, reason_field in [("BLOCKED", "blocker"), ("DEFERRED", "deferred_reason")]:
        item.update(status=status, blocker=None, deferred_reason=None)
        item[reason_field] = "Awaiting scoped review"
        item["resume_condition"] = "Review evidence recorded"
        for missing_field in (None, reason_field, "resume_condition"):
            case = {**item} if missing_field is None else {**item, missing_field: None}
            target.write_text(json.dumps({**document, "tasks": [case]}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(target)], capture_output=True, text=True
            )
            output = json.loads(result.stdout)
            if missing_field is None:
                assert result.returncode == 0 and output["errors"] == []
            else:
                assert result.returncode == 1, (status, missing_field)
                assert any(missing_field in error for error in output["errors"])
