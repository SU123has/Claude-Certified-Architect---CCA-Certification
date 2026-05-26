"""
Deterministic in-memory filesystem used by every tool handler.

A real Agent SDK Read/Write/Edit/Grep/Glob would hit the host filesystem.  For
unit tests we want hermetic behaviour, so everything routes through this object.
The handlers in `tools_catalog` never touch `os` or `pathlib` directly.
"""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass, field
from typing import Iterable, Mapping


@dataclass
class VirtualFS:
    """Tiny sandboxed FS: path -> file contents."""

    files: dict[str, str] = field(default_factory=dict)

    # -- core ops ----------------------------------------------------------- #

    def exists(self, path: str) -> bool:
        return path in self.files

    def read(self, path: str) -> str | None:
        return self.files.get(path)

    def write(self, path: str, content: str) -> None:
        self.files[path] = content

    def edit(self, path: str, old: str, new: str) -> tuple[bool, str]:
        """
        In-place substitution.  Returns (ok, reason).  `old` must appear exactly
        once; this is the same contract as the real Edit tool.
        """
        content = self.files.get(path)
        if content is None:
            return False, "not_found"
        occurrences = content.count(old)
        if occurrences == 0:
            return False, "old_string_not_found"
        if occurrences > 1:
            return False, "old_string_ambiguous"
        self.files[path] = content.replace(old, new, 1)
        return True, "ok"

    # -- search ops --------------------------------------------------------- #

    def glob(self, pattern: str) -> list[str]:
        return sorted(p for p in self.files if fnmatch.fnmatch(p, pattern))

    def grep(self, pattern: str, path_glob: str | None = None) -> list[Mapping[str, object]]:
        regex = re.compile(pattern)
        paths: Iterable[str] = (
            self.glob(path_glob) if path_glob else sorted(self.files)
        )
        hits: list[Mapping[str, object]] = []
        for path in paths:
            for lineno, line in enumerate(self.files[path].splitlines(), start=1):
                if regex.search(line):
                    hits.append({"path": path, "line": lineno, "text": line})
        return hits

    # -- seeding ------------------------------------------------------------ #

    @classmethod
    def seeded(cls) -> "VirtualFS":
        """A small representative repo used by tests and golden cases."""

        fs = cls()
        fs.write(
            "src/app.py",
            "from utils import greet\n"
            "\n"
            "def main():\n"
            "    print(greet('world'))\n"
            "\n"
            "if __name__ == '__main__':\n"
            "    main()\n",
        )
        fs.write(
            "src/utils.py",
            "def greet(name: str) -> str:\n"
            "    return f'hello, {name}'\n",
        )
        fs.write(
            "config.json",
            '{\n'
            '  "service": "demo",\n'
            '  "port": 8080\n'
            '}\n',
        )
        fs.write(
            "tests/test_app.py",
            "from src.utils import greet\n"
            "\n"
            "def test_greet():\n"
            "    assert greet('x') == 'hello, x'\n",
        )
        fs.write("README.md", "# demo\n")
        return fs
