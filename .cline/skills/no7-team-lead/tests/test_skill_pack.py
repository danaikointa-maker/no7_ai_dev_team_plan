"""Regression tests for the standalone, read-only No7 skill-pack validator."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[4]
VALIDATOR = Path(__file__).resolve().parents[1] / "scripts" / "validate_skills.py"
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


class SkillPackTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.skills = self.root / ".cline" / "skills"
        for name in NAMES:
            path = self.skills / name / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text(
                f"---\nname: {name}\ndescription: Use for {name} tasks.\n---\n"
                "# Test skill\n"
                "[Policy](../no7-team-lead/docs/team-policy.md)\n"
                "## Workflow\nInspect then plan.\n"
                "## Deliverables\nReport evidence.\n"
                "## Acceptance\nCheck results.\n"
                "## Safety\nDo not deploy.\n",
                encoding="utf-8",
            )
        policy = self.skills / "no7-team-lead" / "docs" / "team-policy.md"
        policy.parent.mkdir()
        policy.write_text("# Shared policy\n", encoding="utf-8")

    def run_validator(self, root=None):
        return subprocess.run(
            [sys.executable, str(VALIDATOR), "--root", str(root or self.root)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def change(self, old, new):
        path = self.skills / "no7-backend-dev" / "SKILL.md"
        path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")

    def assert_invalid(self, expected):
        result = self.run_validator()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(expected, result.stdout)
        self.assertNotIn("PASS", result.stdout)

    def test_real_project_pack(self):
        result = self.run_validator(PROJECT_ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS: 8 No7 skills", result.stdout)

    def test_valid_fixture_and_no_file_changes(self):
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        result = self.run_validator()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_missing_skill(self):
        (self.skills / "no7-backend-dev" / "SKILL.md").unlink()
        self.assert_invalid("missing SKILL.md")

    def test_directory_name_must_match(self):
        self.change("name: no7-backend-dev", "name: wrong-name")
        self.assert_invalid("name must match")

    def test_description_must_be_nonempty_and_bounded(self):
        for value in ("", "x" * 1025):
            with self.subTest(length=len(value)):
                path = self.skills / "no7-backend-dev" / "SKILL.md"
                original = path.read_text(encoding="utf-8")
                self.change("description: Use for no7-backend-dev tasks.", "description: " + value)
                self.assert_invalid("description must contain 1..1024 characters")
                path.write_text(original, encoding="utf-8")

    def test_frontmatter_is_required(self):
        self.change("---\nname:", "name:")
        self.assert_invalid("frontmatter")

    def test_duplicate_metadata_is_rejected(self):
        self.change("name: no7-backend-dev", "name: no7-backend-dev\nname: no7-backend-dev")
        self.assert_invalid("duplicate metadata")

    def test_required_section(self):
        self.change("## Acceptance", "## Other")
        self.assert_invalid("missing section: Acceptance")

    def test_broken_relative_link(self):
        self.change("## Safety", "[Broken](missing.md)\n## Safety")
        self.assert_invalid("broken local link")

    def test_policy_reference_is_required(self):
        self.change("[Policy](../no7-team-lead/docs/team-policy.md)", "")
        self.assert_invalid("missing shared policy link")

    def test_invalid_utf8_reports_failure_without_traceback(self):
        (self.skills / "no7-backend-dev" / "SKILL.md").write_bytes(b"\xff")
        self.assert_invalid("cannot read")

    def test_missing_root(self):
        result = self.run_validator(self.root / "absent")
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing SKILL.md", result.stdout)


if __name__ == "__main__":
    unittest.main()
