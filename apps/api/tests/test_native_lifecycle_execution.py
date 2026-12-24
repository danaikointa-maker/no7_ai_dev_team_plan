"""Run isolated PowerShell regression checks without starting application services."""

from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path


class NativeLifecycleExecutionTests(unittest.TestCase):
    def test_offline_powershell_lifecycle_regressions(self) -> None:
        shell = shutil.which("pwsh")
        if shell is None:
            self.skipTest("PowerShell 7 is required for native lifecycle execution checks")
        harness = Path(__file__).with_name("native_lifecycle_regression.ps1")
        result = subprocess.run(
            [shell, "-NoProfile", "-NonInteractive", "-File", str(harness)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS native lifecycle offline harness (9 scenarios)", result.stdout)


if __name__ == "__main__":
    unittest.main()
