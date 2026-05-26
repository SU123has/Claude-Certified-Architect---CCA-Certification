"""Example 01 — `CLAUDE.md` cascade resolver (Lesson 5.1).

A minimal implementation of the Claude Code config cascade:

- Discover `CLAUDE.md` at user, project, directory, enterprise layers.
- Resolve `@<path>` imports relative to the file doing the importing.
- Detect cycles; fail loudly.
- Dedupe identical imports.
- Concatenate in the canonical order: user → project → directory →
  enterprise.

The agent never sees this code; this is *infrastructure*. The output
is the resolved system context that *would* be passed to the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence


# --------------------------------------------------------------------------- #
# Errors                                                                       #
# --------------------------------------------------------------------------- #


class CascadeError(RuntimeError):
    """Base for any resolver failure."""


class ImportCycleError(CascadeError):
    pass


class ImportNotFoundError(CascadeError):
    pass


class ImportDepthExceeded(CascadeError):
    pass


# --------------------------------------------------------------------------- #
# Layer descriptor                                                             #
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Layer:
    name: str
    path: Path | None  # None ⇒ layer absent at this location

    @property
    def exists(self) -> bool:
        return self.path is not None and self.path.is_file()


# --------------------------------------------------------------------------- #
# Discovery                                                                    #
# --------------------------------------------------------------------------- #


def discover_layers(
    *,
    user_home: Path,
    project_root: Path,
    cwd: Path,
    enterprise_path: Path | None = None,
) -> list[Layer]:
    """Locate the `CLAUDE.md` for each scope.

    Returns layers in *application order* (user → project → directory →
    enterprise). Layers that don't have a file are still returned (with
    `path=None`) for explicit visibility.
    """
    user = user_home / ".claude" / "CLAUDE.md"
    project = project_root / "CLAUDE.md"

    # Directory layer: the CLAUDE.md *closest* to cwd, walking up to
    # project_root (exclusive). Returns None if no nested CLAUDE.md found.
    directory: Path | None = None
    cur = cwd.resolve()
    proot = project_root.resolve()
    if proot in cur.parents or cur == proot:
        # Walk from cwd up to (but not including) project_root.
        for ancestor in [cur, *cur.parents]:
            if ancestor == proot:
                break
            candidate = ancestor / "CLAUDE.md"
            if candidate.is_file():
                directory = candidate
                break

    return [
        Layer("user", user if user.is_file() else None),
        Layer("project", project if project.is_file() else None),
        Layer("directory", directory),
        Layer(
            "enterprise",
            enterprise_path if enterprise_path and enterprise_path.is_file() else None,
        ),
    ]


# --------------------------------------------------------------------------- #
# Import resolution                                                            #
# --------------------------------------------------------------------------- #


_IMPORT_RE = re.compile(r"^@([^\s]+)\s*$", re.MULTILINE)
DEFAULT_MAX_DEPTH = 3


@dataclass
class ResolveContext:
    seen: set[Path] = field(default_factory=set)  # for dedupe across whole resolution
    stack: list[Path] = field(default_factory=list)  # for cycle detection (DFS path)
    max_depth: int = DEFAULT_MAX_DEPTH


def expand_imports(file_path: Path, ctx: ResolveContext) -> str:
    """Read `file_path` and inline its `@<path>` imports recursively.

    Imports are resolved **relative to `file_path`**, deduplicated
    across the entire resolution (so the same imported file appears
    only once even if referenced from multiple layers), and checked
    for cycles via the DFS stack.
    """
    file_path = file_path.resolve()
    if file_path in ctx.stack:
        cycle = " -> ".join(str(p) for p in ctx.stack + [file_path])
        raise ImportCycleError(f"import cycle detected: {cycle}")
    if len(ctx.stack) >= ctx.max_depth:
        raise ImportDepthExceeded(
            f"import depth {ctx.max_depth} exceeded at {file_path}"
        )
    if file_path in ctx.seen:
        # Already inlined elsewhere — emit nothing to avoid duplication.
        return ""
    if not file_path.is_file():
        raise ImportNotFoundError(f"imported file not found: {file_path}")

    ctx.stack.append(file_path)
    ctx.seen.add(file_path)
    try:
        text = file_path.read_text(encoding="utf-8")
        out_lines: list[str] = []
        for line in text.splitlines():
            m = _IMPORT_RE.match(line.strip())
            if m is None:
                out_lines.append(line)
                continue
            target = (file_path.parent / m.group(1)).resolve()
            out_lines.append(expand_imports(target, ctx))
        return "\n".join(out_lines)
    finally:
        ctx.stack.pop()


# --------------------------------------------------------------------------- #
# Cascade resolver                                                             #
# --------------------------------------------------------------------------- #


@dataclass
class ResolvedCascade:
    layers: list[Layer]
    rendered: str  # the concatenated content the model would see
    imported_files: list[Path] = field(default_factory=list)


def resolve_cascade(
    layers: Sequence[Layer],
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> ResolvedCascade:
    """Resolve all present layers in order, inlining imports."""
    ctx = ResolveContext(max_depth=max_depth)
    sections: list[str] = []
    for layer in layers:
        if not layer.exists:
            continue
        assert layer.path is not None
        body = expand_imports(layer.path, ctx)
        if body.strip():
            sections.append(f"## [{layer.name}] {layer.path}\n{body}")
    return ResolvedCascade(
        layers=list(layers),
        rendered="\n\n".join(sections),
        imported_files=sorted(ctx.seen),
    )


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    import tempfile
    import textwrap

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        home = root / "home" / "user"
        repo = root / "repo"
        (home / ".claude").mkdir(parents=True)
        (home / ".claude" / "CLAUDE.md").write_text(
            "## User\n- No emojis in commit messages.\n"
        )
        repo.mkdir()
        (repo / ".claude" / "rules").mkdir(parents=True)
        (repo / ".claude" / "rules" / "python.md").write_text(
            "## Python rules\n- Use 4-space indent.\n- Type hints everywhere.\n"
        )
        (repo / "CLAUDE.md").write_text(
            textwrap.dedent("""\
                # Project conventions
                @.claude/rules/python.md

                ## Architecture
                - FastAPI + SQLAlchemy.
            """)
        )
        (repo / "backend").mkdir()
        (repo / "backend" / "CLAUDE.md").write_text(
            "## Backend-specific\n- DB access through repositories only.\n"
        )

        layers = discover_layers(
            user_home=home, project_root=repo, cwd=repo / "backend"
        )
        result = resolve_cascade(layers)
        print(result.rendered)


if __name__ == "__main__":
    main()
