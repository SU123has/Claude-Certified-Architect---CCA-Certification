"""Make capstone src/ importable in tests + evals.

Sibling capstones expose top-level modules with the same name (e.g.
``schemas``). Because pytest loads every conftest before any test
module is imported, the last conftest to mutate ``sys.path`` would
win. We install a ``pytest_collectstart`` hook so that BEFORE each
collector inside this capstone runs, this capstone's ``src/`` is
first on ``sys.path`` and any stale sibling cache is evicted.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "src"
_SRC_STR = str(SRC)

if _SRC_STR not in sys.path:
    sys.path.insert(0, _SRC_STR)

_OWNED = (
    "schemas",
    "triage",
    "reviewer",
    "security",
    "aggregator",
    "gate",
    "pipeline",
    "telemetry",
    "cli",
    "batch_audit",
)


def _activate() -> None:
    if not sys.path or sys.path[0] != _SRC_STR:
        if _SRC_STR in sys.path:
            sys.path.remove(_SRC_STR)
        sys.path.insert(0, _SRC_STR)
    for name in _OWNED:
        mod = sys.modules.get(name)
        if mod is None:
            continue
        f = getattr(mod, "__file__", "") or ""
        if _SRC_STR not in f:
            sys.modules.pop(name, None)


def pytest_collectstart(collector) -> None:    # noqa: ANN001
    try:
        cpath = Path(str(collector.fspath))
    except Exception:
        return
    try:
        cpath.resolve().relative_to(HERE)
    except ValueError:
        return
    _activate()
