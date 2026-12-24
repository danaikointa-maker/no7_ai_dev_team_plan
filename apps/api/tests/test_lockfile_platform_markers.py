"""Keep the optional Unix event loop from blocking native Windows setup."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class LockfilePlatformMarkerTests(unittest.TestCase):
    def test_uvloop_pin_excludes_windows_in_both_lockfiles(self) -> None:
        for name in ("requirements.lock", "requirements-dev.lock"):
            with self.subTest(lockfile=name):
                lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
                uvloop = [line for line in lines if line.startswith("uvloop==")]
                self.assertEqual(uvloop, ['uvloop==0.23.0; sys_platform != "win32"'])


if __name__ == "__main__":
    unittest.main()
