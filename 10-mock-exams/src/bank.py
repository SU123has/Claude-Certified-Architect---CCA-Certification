"""Aggregate the three mock question sets into a single bank.

Each `mocks/mock_N.py` exposes a `MOCK: list[Question]` (50 entries).  This
shim re-exports them at module scope as MOCK_1 / MOCK_2 / MOCK_3 so the runner
and tests don't need to know how authorship was sharded.
"""

from __future__ import annotations

from mocks.mock_1 import MOCK as MOCK_1  # noqa: F401
from mocks.mock_2 import MOCK as MOCK_2  # noqa: F401
from mocks.mock_3 import MOCK as MOCK_3  # noqa: F401

ALL_QUESTIONS = MOCK_1 + MOCK_2 + MOCK_3
