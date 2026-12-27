"""Read-only preliminary task-register check; never changes task state."""

import argparse
import json
from collections import Counter
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

STATUSES = (
    "TODO",
    "READY",
    "IN_PROGRESS",
    "WAITING",
    "DEFERRED",
    "BLOCKED",
    "IMPLEMENTED",
    "TESTING",
    "FAILED",
    "REVIEW",
    "DONE",
    "REOPENED",
    "CANCELLED",
)


def inspect(register):
    errors = []
    if not isinstance(register, dict):
        raise ValueError("register must be an object")
    # Unversioned diagnostic inputs retain legacy graph checks; real v1 registers
    # must satisfy the complete declared metadata shape before graph traversal.
    versioned = any(key in register for key in ("schema_version", "scope_completeness", "note"))
    if versioned:
        schema_path = Path(__file__).resolve().parents[1] / "config/task-register.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        for error in validator.iter_errors(register):
            # Never echo untrusted values or unknown property names in diagnostics.
            known = set(schema["properties"]) | set(schema["$defs"]["task"]["properties"])
            location = (
                "/".join(
                    str(part) if isinstance(part, int) or part in known else "?"
                    for part in error.absolute_path
                )
                or "$"
            )
            missing = ""
            if error.validator == "required" and isinstance(error.instance, dict):
                missing = " missing=" + ",".join(
                    key for key in error.validator_value if key not in error.instance
                )
            errors.append(f"schema {location}: {error.validator}{missing}")
        if errors:
            return {"errors": errors}
    tasks = register.get("tasks")
    if not isinstance(tasks, list):
        raise ValueError("tasks must be an array")
    by_id = {}
    for item in tasks:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not item["id"].strip()
        ):
            raise ValueError("each task needs an id")
        key = item["id"]
        if versioned:
            if item["phase_id"] != key.split("-")[0]:
                errors.append(f"phase_id does not match id: {key}")
            if item["updated_date"] < item["created_date"]:
                errors.append(f"updated_date precedes created_date: {key}")
            completed = item["completed_date"]
            if (item["status"] == "DONE") != (completed is not None):
                errors.append(f"completed_date inconsistent with status: {key}")
            if completed and not item["created_date"] <= completed <= item["updated_date"]:
                errors.append(f"completed_date outside created_date/updated_date: {key}")
        if key in by_id:
            errors.append(f"duplicate task id: {key}")
        else:
            by_id[key] = item
        if item.get("status") not in STATUSES:
            errors.append(f"invalid status: {key}")
        if not isinstance(item.get("dependencies"), list) or not all(
            isinstance(dep, str) for dep in item["dependencies"]
        ):
            raise ValueError(f"invalid dependencies: {key}")
        if any(not dep.strip() for dep in item["dependencies"]) or len(
            set(item["dependencies"])
        ) != len(item["dependencies"]):
            errors.append(f"blank or duplicate dependencies: {key}")
        acceptance = item.get("acceptance_criteria")
        if (
            not isinstance(acceptance, list)
            or not acceptance
            or not all(isinstance(value, str) and value.strip() for value in acceptance)
        ):
            errors.append(f"missing acceptance criteria: {key}")
        evidence = item.get("evidence")
        if item.get("status") == "DONE" and not (
            isinstance(evidence, list)
            and evidence
            and all(isinstance(value, str) and value.strip() for value in evidence)
        ):
            errors.append(f"missing DONE evidence: {key}")
        if item.get("status") == "CANCELLED" and not (
            isinstance(item.get("cancellation_approval"), str)
            and item["cancellation_approval"].strip()
        ):
            errors.append(f"missing cancellation approval: {key}")
    # Iterative elimination is safe beyond Python's recursion depth.
    dependency_graph = {}
    for key, item in by_id.items():
        dependency_graph[key] = {dep for dep in item["dependencies"] if dep in by_id}
        for dep in item["dependencies"]:
            if dep not in by_id:
                errors.append(f"missing dependency: {key} -> {dep}")
    pending_dependencies = set(dependency_graph)
    while pending_dependencies:
        ready_dependencies = {
            key
            for key in pending_dependencies
            if not (dependency_graph[key] & pending_dependencies)
        }
        if not ready_dependencies:
            errors.append("dependency cycle: " + ", ".join(sorted(pending_dependencies)))
            break
        pending_dependencies -= ready_dependencies
    children = {key: [] for key in by_id}
    for key, item in by_id.items():
        parent = item.get("parent_task_id")
        if parent is None:
            continue
        if not isinstance(parent, str) or parent not in by_id:
            errors.append(f"missing or invalid parent: {key}")
            continue
        if parent == key:
            errors.append(f"self parent: {key}")
            continue
        children[parent].append(key)
    # Walk parent edges iteratively: malformed deep graphs must not overflow recursion.
    for key in by_id:
        seen = {key}
        parent = by_id[key].get("parent_task_id")
        while isinstance(parent, str) and parent in by_id:
            if parent in seen:
                errors.append(f"parent cycle: {key}")
                break
            seen.add(parent)
            parent = by_id[parent].get("parent_task_id")
        if by_id[key].get("status") == "DONE" and any(
            by_id[child].get("status") != "DONE"
            and not (
                by_id[child].get("status") == "CANCELLED"
                and isinstance(by_id[child].get("cancellation_approval"), str)
                and by_id[child]["cancellation_approval"].strip()
            )
            for child in children[key]
        ):
            errors.append(f"parent DONE with unaccepted child: {key}")
    # Acceptance requires dependencies AND accepted children; either edge type
    # alone can be acyclic while their union deadlocks the work.
    graph = {
        key: set(child for child in children[key])
        | {dep for dep in item["dependencies"] if dep in by_id}
        for key, item in by_id.items()
    }
    pending = set(graph)
    while pending:
        ready = {key for key in pending if not (graph[key] & pending)}
        if not ready:
            errors.append("acceptance cycle: " + ", ".join(sorted(pending)))
            break
        pending -= ready
    unblocked = []
    for key, item in by_id.items():
        deps = item["dependencies"]
        satisfied = all(dep in by_id and by_id[dep].get("status") == "DONE" for dep in deps)
        if item.get("status") in ("READY", "DONE") and not satisfied:
            errors.append(f"{item['status']} dependency not DONE: {key}")
        if item.get("status") in ("WAITING", "DEFERRED") and deps and satisfied:
            unblocked.append(key)
    counts = Counter(item.get("status") for item in tasks if item.get("status") in STATUSES)
    cancelled = sum(
        item.get("status") == "CANCELLED"
        and isinstance(item.get("cancellation_approval"), str)
        and bool(item["cancellation_approval"].strip())
        for item in tasks
    )
    leaves = [item for key, item in by_id.items() if not children[key]]
    leaf_cancelled = sum(
        item.get("status") == "CANCELLED"
        and isinstance(item.get("cancellation_approval"), str)
        and bool(item["cancellation_approval"].strip())
        for item in leaves
    )
    leaf_done = sum(item.get("status") == "DONE" for item in leaves)
    return {
        "validation_mode": "versioned_v1" if versioned else "legacy_graph_only",
        "counts": {status: counts[status] for status in STATUSES},
        "registered_total": len(tasks),
        "current_total": len(tasks) - cancelled,
        "remaining": len(tasks) - cancelled - counts["DONE"],
        "leaf_total": len(leaves) - leaf_cancelled,
        "leaf_done": leaf_done,
        "leaf_remaining": len(leaves) - leaf_cancelled - leaf_done,
        "unblocked": sorted(unblocked),
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("register", type=Path)
    args = parser.parse_args()
    try:
        result = inspect(json.loads(args.register.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError) as exc:
        print(json.dumps({"errors": [str(exc)]}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
