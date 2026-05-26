"""
Per-capstone test isolation.

Several capstones in this repo share top-level module names (`schemas`, `tools`,
`prompts`, `telemetry`, `agent`, `router`, etc.).  When pytest collects across the
whole repo, the first capstone whose conftest runs would otherwise "win" sys.path
and freeze its modules in `sys.modules`, breaking later capstones.

We install a `pytest_collectstart` hook so that *just before* this capstone's tests
or evals are collected we (1) put OUR `src/` at the head of `sys.path` and (2) evict
any already-imported sibling modules whose `__file__` lives outside our tree.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_SRC = _HERE / "src"

_OWNED = (
    "schemas",
    "filesystem",
    "tools_catalog",
    "mcp_config",
    "router",
    "agent",
    "prompts",
    "telemetry",
)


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
