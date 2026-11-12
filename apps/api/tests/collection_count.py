"""A single place for the collected-test count shared by `conftest.py` and its guard test."""

from __future__ import annotations

COLLECTED_TOTAL = 0
COLLECTED_MODULES = 0


def record(total: int, modules: int) -> None:
    global COLLECTED_TOTAL, COLLECTED_MODULES
    COLLECTED_TOTAL = total
    COLLECTED_MODULES = modules
