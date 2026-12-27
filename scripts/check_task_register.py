"""Read-only preliminary task-register check; never changes task state."""

import argparse
import json
from collections import Counter
from pathlib import Path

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
    visiting, visited = set(), set()

    def visit(key):
        if key in visiting:
            errors.append(f"dependency cycle: {key}")
            return
        if key in visited:
            return
        visiting.add(key)
        for dep in by_id[key]["dependencies"]:
            if dep not in by_id:
                errors.append(f"missing dependency: {key} -> {dep}")
            else:
                visit(dep)
        visiting.remove(key)
        visited.add(key)

    for key in by_id:
        visit(key)
    unblocked = []
    for key, item in by_id.items():
        deps = item["dependencies"]
        satisfied = all(dep in by_id and by_id[dep].get("status") == "DONE" for dep in deps)
        if item.get("status") == "READY" and not satisfied:
            errors.append(f"READY dependency not DONE: {key}")
        if item.get("status") in ("WAITING", "DEFERRED") and deps and satisfied:
            unblocked.append(key)
    counts = Counter(item.get("status") for item in tasks if item.get("status") in STATUSES)
    cancelled = sum(
        item.get("status") == "CANCELLED"
        and isinstance(item.get("cancellation_approval"), str)
        and bool(item["cancellation_approval"].strip())
        for item in tasks
    )
    return {
        "counts": {status: counts[status] for status in STATUSES},
        "registered_total": len(tasks),
        "current_total": len(tasks) - cancelled,
        "remaining": len(tasks) - cancelled - counts["DONE"],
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
