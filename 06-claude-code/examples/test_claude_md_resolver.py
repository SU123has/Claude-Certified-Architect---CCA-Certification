"""Tests for example 01 — CLAUDE.md cascade resolver."""

from __future__ import annotations

import importlib
import sys
import textwrap
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("01_claude_md_resolver")


@pytest.fixture
def repo(tmp_path: Path):
    """Return a tuple of (home, project_root, cwd, enterprise_or_None)."""
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    proot = tmp_path / "repo"
    proot.mkdir()
    return home, proot, proot, None


# --- Discovery ------------------------------------------------------------- #


def test_discover_all_layers_absent(repo) -> None:
    home, proot, cwd, ent = repo
    layers = ex.discover_layers(
        user_home=home, project_root=proot, cwd=cwd, enterprise_path=ent
    )
    assert [l.name for l in layers] == ["user", "project", "directory", "enterprise"]
    assert all(not l.exists for l in layers)


def test_discover_user_and_project(repo) -> None:
    home, proot, cwd, ent = repo
    (home / ".claude" / "CLAUDE.md").write_text("# user\n")
    (proot / "CLAUDE.md").write_text("# project\n")
    layers = ex.discover_layers(user_home=home, project_root=proot, cwd=cwd)
    by_name = {l.name: l for l in layers}
    assert by_name["user"].exists
    assert by_name["project"].exists
    assert not by_name["directory"].exists


def test_directory_layer_walks_up_from_cwd(repo) -> None:
    home, proot, _cwd, _ent = repo
    (proot / "backend").mkdir()
    (proot / "backend" / "deep").mkdir()
    (proot / "backend" / "CLAUDE.md").write_text("# backend\n")
    layers = ex.discover_layers(
        user_home=home, project_root=proot, cwd=proot / "backend" / "deep"
    )
    dir_layer = next(l for l in layers if l.name == "directory")
    assert dir_layer.exists
    assert dir_layer.path == proot / "backend" / "CLAUDE.md"


def test_directory_layer_stops_at_project_root(repo) -> None:
    home, proot, _cwd, _ent = repo
    (proot / "CLAUDE.md").write_text("# project\n")  # should be project, not directory
    layers = ex.discover_layers(user_home=home, project_root=proot, cwd=proot)
    dir_layer = next(l for l in layers if l.name == "directory")
    assert not dir_layer.exists


def test_enterprise_layer_when_provided(repo, tmp_path) -> None:
    home, proot, cwd, _ent = repo
    ent_path = tmp_path / "managed" / "CLAUDE.md"
    ent_path.parent.mkdir()
    ent_path.write_text("# enterprise\n")
    layers = ex.discover_layers(
        user_home=home, project_root=proot, cwd=cwd, enterprise_path=ent_path
    )
    ent_layer = next(l for l in layers if l.name == "enterprise")
    assert ent_layer.exists


# --- Imports --------------------------------------------------------------- #


def test_import_inlines_relative_to_importer(tmp_path) -> None:
    root = tmp_path / "r"
    (root / ".claude" / "rules").mkdir(parents=True)
    (root / ".claude" / "rules" / "py.md").write_text("rule-py-line\n")
    cm = root / "CLAUDE.md"
    cm.write_text("intro\n@.claude/rules/py.md\noutro\n")
    out = ex.expand_imports(cm, ex.ResolveContext())
    assert "intro" in out
    assert "rule-py-line" in out
    assert "outro" in out
    assert "@.claude" not in out  # import resolved, not echoed


def test_import_missing_raises(tmp_path) -> None:
    cm = tmp_path / "CLAUDE.md"
    cm.write_text("@./nope.md\n")
    with pytest.raises(ex.ImportNotFoundError):
        ex.expand_imports(cm, ex.ResolveContext())


def test_import_cycle_detected(tmp_path) -> None:
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    a.write_text("@./b.md\n")
    b.write_text("@./a.md\n")
    with pytest.raises(ex.ImportCycleError):
        ex.expand_imports(a, ex.ResolveContext())


def test_import_depth_capped(tmp_path) -> None:
    # Chain: a → b → c → d (depth 3 if we count the entry; the resolver
    # raises when stack length would exceed max_depth).
    a = tmp_path / "a.md"; a.write_text("@./b.md\n")
    b = tmp_path / "b.md"; b.write_text("@./c.md\n")
    c = tmp_path / "c.md"; c.write_text("@./d.md\n")
    d = tmp_path / "d.md"; d.write_text("leaf\n")
    with pytest.raises(ex.ImportDepthExceeded):
        ex.expand_imports(a, ex.ResolveContext(max_depth=3))


def test_import_dedup_same_file_across_layers(tmp_path) -> None:
    (tmp_path / ".claude" / "rules").mkdir(parents=True)
    (tmp_path / ".claude" / "rules" / "shared.md").write_text("SHARED-LINE\n")
    a = tmp_path / "a.md"
    a.write_text("@.claude/rules/shared.md\n")
    b = tmp_path / "b.md"
    b.write_text("@.claude/rules/shared.md\n")
    ctx = ex.ResolveContext()
    out_a = ex.expand_imports(a, ctx)
    out_b = ex.expand_imports(b, ctx)
    assert out_a.count("SHARED-LINE") == 1
    assert out_b.count("SHARED-LINE") == 0  # deduped on second use


# --- Full cascade ---------------------------------------------------------- #


def test_resolve_cascade_application_order(tmp_path) -> None:
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    (home / ".claude" / "CLAUDE.md").write_text("USER\n")
    proot = tmp_path / "repo"
    proot.mkdir()
    (proot / "CLAUDE.md").write_text("PROJECT\n")
    (proot / "backend").mkdir()
    (proot / "backend" / "CLAUDE.md").write_text("DIRECTORY\n")
    ent = tmp_path / "managed" / "CLAUDE.md"
    ent.parent.mkdir()
    ent.write_text("ENTERPRISE\n")

    layers = ex.discover_layers(
        user_home=home, project_root=proot, cwd=proot / "backend",
        enterprise_path=ent,
    )
    result = ex.resolve_cascade(layers)
    # Order: user → project → directory → enterprise.
    idx = {key: result.rendered.find(key) for key in
           ["USER", "PROJECT", "DIRECTORY", "ENTERPRISE"]}
    assert idx["USER"] < idx["PROJECT"] < idx["DIRECTORY"] < idx["ENTERPRISE"]
    assert all(v >= 0 for v in idx.values())


def test_resolve_cascade_skips_absent_layers(tmp_path) -> None:
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    proot = tmp_path / "repo"
    proot.mkdir()
    (proot / "CLAUDE.md").write_text("PROJECT\n")

    layers = ex.discover_layers(user_home=home, project_root=proot, cwd=proot)
    result = ex.resolve_cascade(layers)
    assert "PROJECT" in result.rendered
    assert "USER" not in result.rendered  # no user file
    # Should not crash on absent layers.


def test_resolve_cascade_with_nested_imports(tmp_path) -> None:
    home = tmp_path / "home"
    (home / ".claude").mkdir(parents=True)
    proot = tmp_path / "repo"
    proot.mkdir()
    (proot / ".claude" / "rules").mkdir(parents=True)
    (proot / ".claude" / "rules" / "git.md").write_text("- Conventional commits\n")
    (proot / "CLAUDE.md").write_text(
        textwrap.dedent("""\
            # project
            @.claude/rules/git.md
        """)
    )
    layers = ex.discover_layers(user_home=home, project_root=proot, cwd=proot)
    result = ex.resolve_cascade(layers)
    assert "Conventional commits" in result.rendered
    assert (proot / ".claude" / "rules" / "git.md").resolve() in result.imported_files
