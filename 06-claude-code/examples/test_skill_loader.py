"""Tests for example 02 — skill loader & validator."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

ex = importlib.import_module("02_skill_loader")


VALID_DESC = (
    "Refactor pytest test files to mirror the source tree and enforce "
    "arrange/act/assert structure. USE WHEN the user asks to clean up "
    "tests. DO NOT USE for writing brand-new tests from scratch."
)


def _write_skill(tmp_path: Path, frontmatter: str, body: str = "Body.\n") -> Path:
    sk = tmp_path / "skill_dir"
    sk.mkdir(parents=True, exist_ok=True)
    p = sk / "SKILL.md"
    p.write_text(f"---\n{frontmatter}\n---\n{body}", encoding="utf-8")
    return p


def test_valid_skill_loads(tmp_path: Path) -> None:
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: refactor-tests\n"
            "description: |\n"
            f"  {VALID_DESC}\n"
            "context: fork\n"
            "allowed-tools: [Read, Edit, Bash(pytest:*)]\n"
            "argument-hint: optional path\n"
        ),
    )
    skill = ex.load_skill(p)
    assert skill.name == "refactor-tests"
    assert skill.context == "fork"
    assert "Bash(pytest:*)" in skill.allowed_tools
    assert skill.argument_hint == "optional path"
    assert "Body" in skill.body


def test_defaults_when_optional_fields_absent(tmp_path: Path) -> None:
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: minimal\n"
            "description: |\n"
            f"  {VALID_DESC}\n"
        ),
    )
    skill = ex.load_skill(p)
    assert skill.context == "fork"
    assert skill.allowed_tools == []
    assert skill.argument_hint is None


def test_name_must_match_pattern(tmp_path: Path) -> None:
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: Bad_Name\n"
            f"description: {VALID_DESC}\n"
        ),
    )
    with pytest.raises(ex.SkillValidationError, match="invalid `name`"):
        ex.load_skill(p)


def test_description_too_short(tmp_path: Path) -> None:
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: tiny\n"
            "description: too short USE WHEN x DO NOT USE y\n"
        ),
    )
    with pytest.raises(ex.SkillValidationError, match="≥80 chars"):
        ex.load_skill(p)


def test_description_must_include_use_when_and_do_not_use(tmp_path: Path) -> None:
    # Long enough but missing the calibration markers.
    desc = "A reasonable-length description that talks about doing things " * 3
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: nocal\n"
            f"description: {desc}\n"
        ),
    )
    with pytest.raises(ex.SkillValidationError, match="USE WHEN"):
        ex.load_skill(p)


def test_bash_wildcard_rejected(tmp_path: Path) -> None:
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: dangerous\n"
            "description: |\n"
            f"  {VALID_DESC}\n"
            "allowed-tools: [Bash(*)]\n"
        ),
    )
    with pytest.raises(ex.SkillValidationError, match="wildcard is forbidden"):
        ex.load_skill(p)


def test_invalid_context_value(tmp_path: Path) -> None:
    p = _write_skill(
        tmp_path,
        frontmatter=(
            "name: ctx-bad\n"
            "description: |\n"
            f"  {VALID_DESC}\n"
            "context: shared\n"
        ),
    )
    with pytest.raises(ex.SkillValidationError, match="context"):
        ex.load_skill(p)


def test_load_skills_dir(tmp_path: Path) -> None:
    root = tmp_path / "skills"
    for nm in ("alpha", "beta"):
        d = root / nm
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(
            "---\n"
            f"name: {nm}\n"
            "description: |\n"
            f"  {VALID_DESC}\n"
            "---\nbody\n"
        )
    skills = ex.load_skills_dir(root)
    assert [s.name for s in skills] == ["alpha", "beta"]


def test_load_skills_dir_missing_returns_empty(tmp_path: Path) -> None:
    assert ex.load_skills_dir(tmp_path / "nope") == []


def test_pick_skill_by_keyword_overlap(tmp_path: Path) -> None:
    skills = []
    for nm, kw in [("refactor-tests", "Refactor existing pytest tests"),
                   ("open-pr", "Open a pull request against main")]:
        p = _write_skill(
            tmp_path / nm,
            frontmatter=(
                f"name: {nm}\n"
                "description: |\n"
                f"  {kw}. {VALID_DESC}\n"
            ),
        )
        skills.append(ex.load_skill(p))
    chosen = ex.pick_skill(skills, "Please refactor my pytest tests")
    assert chosen is not None
    assert chosen.name == "refactor-tests"


def test_missing_frontmatter_rejected(tmp_path: Path) -> None:
    p = tmp_path / "skill_dir" / "SKILL.md"
    p.parent.mkdir()
    p.write_text("no frontmatter here\n")
    with pytest.raises(ex.SkillValidationError, match="missing frontmatter"):
        ex.load_skill(p)


def test_unterminated_frontmatter_rejected(tmp_path: Path) -> None:
    p = tmp_path / "skill_dir" / "SKILL.md"
    p.parent.mkdir()
    p.write_text("---\nname: x\ndescription: " + VALID_DESC + "\n")  # no closing ---
    with pytest.raises(ex.SkillValidationError, match="unterminated"):
        ex.load_skill(p)
