"""Count the collected tests so documentation that publishes the number cannot drift.

The README states how many backend tests exist. Counting by hand goes stale (it did: the summary
said 196 while the suite had grown to 205), so the count is captured once, at collection time, and
compared against the document in `test_readme_diagrams.py`. The number of collected modules is
recorded too, so a targeted run (`pytest -k …`, a single file) can tell it saw only part of the
suite and skip the comparison instead of failing on a misleading total.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from collection_count import record


def pytest_collection_modifyitems(items: list[Any]) -> None:
    modules = {Path(str(item.fspath)).name for item in items}
    record(len(items), len(modules))
