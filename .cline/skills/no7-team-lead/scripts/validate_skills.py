"""Read-only checks for this pack's intentionally simple frontmatter and local links.

Uses only the standard library. This is not a YAML parser or a security sandbox.
The pack uses unquoted, single-line name/description values by convention.
"""

import argparse
import re
from pathlib import Path


NAMES = (
    "no7-team-lead",
    "no7-business-analyst",
    "no7-system-architect",
    "no7-backend-dev",
    "no7-frontend-dev",
    "no7-qa-engineer",
    "no7-security-review",
    "no7-release-docs",
)
SECTIONS = ("Workflow", "Deliverables", "Acceptance", "Safety")
LINK = re.compile(r"\[[^\]]*\]\(([^\s)]+)\)")


def validate(root):
    """Return all pack errors without writing files or executing referenced content."""
    errors = []
    skills = root / ".cline" / "skills"
    policy = skills / "no7-team-lead" / "docs" / "team-policy.md"
    for name in NAMES:
        path = skills / name / "SKILL.md"
        if not path.is_file():
            errors.append(f"{name}: missing SKILL.md")
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            errors.append(f"{name}: cannot read: {error}")
            continue
        lines = text.splitlines()
        if not lines or lines[0] != "---" or "---" not in lines[1:]:
            errors.append(f"{name}: missing or unclosed frontmatter")
            continue
        end = lines.index("---", 1)
        metadata = {}
        for line in lines[1:end]:
            key, separator, value = line.partition(":")
            if not separator or key not in ("name", "description"):
                errors.append(f"{name}: unsupported metadata (use single-line name/description)")
                continue
            if key in metadata:
                errors.append(f"{name}: duplicate metadata: {key}")
            metadata[key] = value.strip()
        if metadata.get("name") != name:
            errors.append(f"{name}: name must match directory name")
        if not 1 <= len(metadata.get("description", "")) <= 1024:
            errors.append(f"{name}: description must contain 1..1024 characters")
        body = "\n".join(lines[end + 1 :])
        for section in SECTIONS:
            if f"## {section}" not in body.splitlines():
                errors.append(f"{name}: missing section: {section}")
        targets = []
        for destination in LINK.findall(body):
            if destination.startswith("#") or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", destination):
                continue
            target = (path.parent / destination.split("#", 1)[0]).resolve()
            targets.append(target)
            if not target.is_file():
                errors.append(f"{name}: broken local link: {destination}")
        if policy.resolve() not in targets:
            errors.append(f"{name}: missing shared policy link")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[4],
        help="Project root; defaults to the project containing this script.",
    )
    args = parser.parse_args()
    errors = validate(args.root.resolve())
    for error in errors:
        print(f"FAIL: {error}")
    if errors:
        return 1
    print(f"PASS: {len(NAMES)} No7 skills; metadata, sections and SKILL.md local links checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
