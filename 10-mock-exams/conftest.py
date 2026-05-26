"""
Per-module test isolation for 10-mock-exams.
Same pattern as the capstone conftests.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_SRC = _HERE / "src"

_OWNED = ("schema", "runner", "bank", "mocks", "stats")


def _activate() -> None:
    src = str(_SRC)
    if src in sys.path:
        sys.path.remove(src)
    sys.path.insert(0, src)
    for name in list(sys.modules):
        if name.split(".")[0] in _OWNED:
            mod = sys.modules[name]
            mod_file = getattr(mod, "__file__", None) or ""
            try:
                inside = Path(mod_file).resolve().is_relative_to(_SRC)
            except (ValueError, OSError):
                inside = False
            if not inside:
                del sys.modules[name]


_activate()


def pytest_collectstart(collector) -> None:  # noqa: D401 - pytest hook
    try:
        path = Path(str(collector.path)).resolve()
    except Exception:
        return
    try:
        path.relative_to(_HERE)
    except ValueError:
        return
    _activate()
