"""Make capstone src/ importable in tests + evals.

Per-collector activation so siblings sharing module names don't trip
each other up.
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
    "tools",
    "subagent",
    "lead",
    "citations",
    "conflicts",
    "prompts",
    "telemetry",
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
