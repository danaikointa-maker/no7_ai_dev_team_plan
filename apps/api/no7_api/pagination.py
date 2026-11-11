"""Bounded pagination for collection endpoints.

Collection endpoints must never return an unbounded number of rows, so every
list route accepts a validated page size and offset.
"""

from typing import Annotated

from fastapi import Query

DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 200

PageLimit = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]
PageOffset = Annotated[int, Query(ge=0)]
