"""Pytest configuration — makes `01-meta/lib` importable as `lib.*` everywhere.

We deliberately keep this minimal (no `setup.py`, no packaging) so the
curriculum stays beginner-friendly. The trade-off: a tiny path tweak here.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
META_DIR = ROOT / "01-meta"

if str(META_DIR) not in sys.path:
    sys.path.insert(0, str(META_DIR))
