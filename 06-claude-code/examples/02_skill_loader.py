"""Example 02 — Skill loader & validator (Lesson 5.2).

Parses `SKILL.md` files for:

- YAML-style frontmatter (`---\\n…\\n---`).
- Required fields: `name`, `description`.
- Optional fields: `context` (fork|inherit, default fork),
  `allowed-tools` (list, default [] meaning "deny all"),
  `argument-hint` (str).

Validates:

- `name` matches `[a-z][a-z0-9-]*`.
- `description` ≥ 80 chars (so the model can decide when to load).
- `description` contains both "USE WHEN" and "DO NOT USE" hints (a
  calibration check we recommend in L5.2).
- `allowed-tools` patterns are either bare tool names or
  `Tool(scope:*)` shape; no bare `Bash(*)`.
- `context` is one of the allowed enum values.

Also provides a tiny `SkillRegistry` that picks a skill for a given
goal by checking `description` overlap with the goal text — a stand-in
for what Claude Code does internally with the model.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


class SkillValidationError(ValueError):
    pass


SKILL_NAME_RE = re.compile(r"^[a-z][a-z0-9-]*$")
TOOL_PATTERN_RE = re.compile(r"^([A-Z][A-Za-z]*)(\(([^()*]+|[^()]*:\*)\))?$")
# Valid examples:  Read  Edit  Glob  Grep  Bash(pytest:*)  Bash(git status:*)
# Invalid:         Bash(*)   *   read   bash:*


@dataclass
class Skill:
    name: str
    description: str
    path: Path
    context: Literal["fork", "inherit"] = "fork"
    allowed_tools: list[str] = field(default_factory=list)
    argument_hint: str | None = None
    body: str = ""


# --------------------------------------------------------------------------- #
# Frontmatter parser                                                           #
# --------------------------------------------------------------------------- #


def _parse_frontmatter(text: str) -> tuple[dict[str, object], str]:
    """Hand-rolled tiny YAML subset parser for SKILL.md frontmatter.

    Supports:
      key: value
      key: |
        multi-line
        block
      key: [a, b, c]

    Deliberately tiny (no full-YAML deps); failures are explicit.
    """
    if not text.startswith("---"):
        raise SkillValidationError("missing frontmatter (expected leading '---')")
    end = text.find("\n---", 3)
    if end == -1:
        raise SkillValidationError("unterminated frontmatter (no closing '---')")
    fm_block = text[3:end].lstrip("\n").rstrip()
    body = text[end + 4 :].lstrip("\n")

    data: dict[str, object] = {}
    lines = fm_block.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z][A-Za-z0-9_\-]*):\s*(.*)$", line)
        if not m:
            raise SkillValidationError(f"unparseable frontmatter line: {line!r}")
        key, rest = m.group(1), m.group(2).strip()
        if rest == "|":
            # Multi-line block: subsequent indented lines.
            block_lines: list[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or lines[i] == ""):
                block_lines.append(lines[i][2:] if lines[i].startswith("  ") else "")
                i += 1
            data[key] = "\n".join(block_lines).rstrip()
            continue
        if rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            data[key] = (
                [item.strip() for item in inner.split(",") if item.strip()] if inner else []
            )
            i += 1
            continue
        # Strip surrounding quotes if any.
        if (rest.startswith('"') and rest.endswith('"')) or (
            rest.startswith("'") and rest.endswith("'")
        ):
            rest = rest[1:-1]
        data[key] = rest
        i += 1
    return data, body


# --------------------------------------------------------------------------- #
# Validation                                                                   #
# --------------------------------------------------------------------------- #


def _validate(data: dict[str, object], path: Path) -> Skill:
    name = data.get("name")
    if not isinstance(name, str) or not SKILL_NAME_RE.match(name):
        raise SkillValidationError(
            f"{path}: invalid `name` {name!r} (must match {SKILL_NAME_RE.pattern})"
        )

    desc = data.get("description")
    if not isinstance(desc, str) or len(desc) < 80:
        raise SkillValidationError(
            f"{path}: `description` must be ≥80 chars (got {len(desc) if isinstance(desc, str) else 0})"
        )
    lower = desc.lower()
    if "use when" not in lower or "do not use" not in lower:
        raise SkillValidationError(
            f"{path}: `description` must include both 'USE WHEN' and 'DO NOT USE' hints"
        )

    ctx_raw = data.get("context", "fork")
    if ctx_raw not in ("fork", "inherit"):
        raise SkillValidationError(
            f"{path}: `context` must be 'fork' or 'inherit', got {ctx_raw!r}"
        )

    tools_raw = data.get("allowed-tools", [])
    if not isinstance(tools_raw, list):
        raise SkillValidationError(f"{path}: `allowed-tools` must be a list")
    for tool in tools_raw:
        if not isinstance(tool, str):
            raise SkillValidationError(f"{path}: invalid allowed-tools entry {tool!r}")
        # Wildcard check FIRST (clearer error message than the regex miss).
        if tool.endswith("(*)") or "(*)" in tool:
            raise SkillValidationError(
                f"{path}: `Bash(*)`-style wildcard is forbidden ({tool!r}); "
                f"narrow the scope, e.g. Bash(pytest:*)"
            )
        if not TOOL_PATTERN_RE.match(tool):
            raise SkillValidationError(
                f"{path}: invalid allowed-tools entry {tool!r}"
            )

    arg_hint = data.get("argument-hint")
    if arg_hint is not None and not isinstance(arg_hint, str):
        raise SkillValidationError(f"{path}: `argument-hint` must be a string")

    return Skill(
        name=name,
        description=desc,
        path=path,
        context=ctx_raw,  # type: ignore[arg-type]
        allowed_tools=list(tools_raw),
        argument_hint=arg_hint,
    )


# --------------------------------------------------------------------------- #
# Public loader                                                                #
# --------------------------------------------------------------------------- #


def load_skill(skill_md_path: Path) -> Skill:
    """Load a single `SKILL.md` file → validated `Skill`."""
    text = skill_md_path.read_text(encoding="utf-8")
    data, body = _parse_frontmatter(text)
    skill = _validate(data, skill_md_path)
    skill.body = body
    return skill


def load_skills_dir(skills_root: Path) -> list[Skill]:
    """Load every `<root>/<name>/SKILL.md` under `skills_root`."""
    if not skills_root.is_dir():
        return []
    out: list[Skill] = []
    for child in sorted(skills_root.iterdir()):
        candidate = child / "SKILL.md"
        if candidate.is_file():
            out.append(load_skill(candidate))
    return out


# --------------------------------------------------------------------------- #
# Tiny picker (stand-in for what Claude Code's model decides internally).      #
# --------------------------------------------------------------------------- #


def pick_skill(skills: list[Skill], goal: str) -> Skill | None:
    """Return the skill whose `description` keywords best match `goal`.

    A toy heuristic for testing. Production picks are made by the
    model, not by lexical overlap.
    """
    goal_words = {w.lower() for w in re.findall(r"[a-zA-Z]+", goal) if len(w) > 3}
    if not goal_words:
        return None
    best: tuple[int, Skill] | None = None
    for s in skills:
        desc_words = {w.lower() for w in re.findall(r"[a-zA-Z]+", s.description) if len(w) > 3}
        score = len(goal_words & desc_words)
        if score == 0:
            continue
        if best is None or score > best[0]:
            best = (score, s)
    return best[1] if best else None


# --------------------------------------------------------------------------- #
# Demo                                                                         #
# --------------------------------------------------------------------------- #


def main() -> None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / ".claude" / "skills"
        sk = root / "refactor-tests"
        sk.mkdir(parents=True)
        (sk / "SKILL.md").write_text(
            "---\n"
            "name: refactor-tests\n"
            "description: |\n"
            "  Refactor pytest tests to mirror the source tree and enforce "
            "arrange/act/assert blocks. USE WHEN user asks to clean up or "
            "reorganize tests. DO NOT USE for writing new tests from scratch.\n"
            "context: fork\n"
            "allowed-tools: [Read, Edit, Glob, Grep, Bash(pytest:*)]\n"
            "argument-hint: Optional path scope\n"
            "---\n"
            "Body goes here.\n"
        )
        skill = load_skill(sk / "SKILL.md")
        print(skill)


if __name__ == "__main__":
    main()
